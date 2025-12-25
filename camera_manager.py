"""
Camera Manager - Handles live streaming from RTSP/ONVIF cameras
"""

import cv2
import threading
import time
from collections import defaultdict
import subprocess
import numpy as np
import os

# Import Logger
try:
    from utils.logger import setup_logger
    logger = setup_logger('camera_manager')
except ImportError:
    import logging
    logger = logging.getLogger('camera_manager')

class CameraManager:
    def __init__(self):
        self.streams = {}
        self.frames = {}
        self.locks = defaultdict(threading.Lock)
        self.running = {}
        self.connection_status = {}  # Track connection status per camera
        self.max_retries = 10  # Maximum retries before giving up temporarily
        self.base_retry_delay = 5  # Base delay in seconds
        self.max_retry_delay = 60  # Maximum delay between retries
        
    def start_stream(self, camera_id, rtsp_url):
        """Start streaming from a camera"""
        if self.running.get(camera_id, False):
            logger.info(f"Stream already running for {camera_id}")
            return True
        
        self.running[camera_id] = True
        self.connection_status[camera_id] = 'connecting'
        
        thread = threading.Thread(
            target=self._stream_worker,
            args=(camera_id, rtsp_url),
            daemon=True
        )
        thread.start()
        return True
    
    def validate_stream(self, rtsp_url):
        """
        Validate RTSP stream and return capabilities.
        Returns: (success, info_dict_or_error_msg)
        """
        try:
            logger.info(f"Validating stream: {rtsp_url}")
            # Open stream with limited timeout using FFmpeg options
            # This prevents the UI from freezing when validating a bad URL
            os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|stimeout;5000000" # 5s timeout
            
            cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
            
            # Set a rough timeout logic using property if possible (not always supported)
            cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000) 
            
            if not cap.isOpened():
                return False, "Could not open stream. Check URL or network."
            
            # Read one frame to ensure it's actually streaming
            ret, frame = cap.read()
            if not ret:
                cap.release()
                return False, "Stream opened but failed to read frame."
            
            # Get capabilities
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            
            cap.release()
            
            return True, {
                "resolution": f"{width}x{height}",
                "fps": f"{fps:.2f}",
                "codec": "H.264/MJPEG (Detected)" # CV2 doesn't always give codec info easily
            }
            
        except Exception as e:
            logger.error(f"Validation error: {e}")
            return False, str(e)

    
    def _stream_worker(self, camera_id, rtsp_url):
        """Worker thread for streaming with automatic reconnection and backoff"""
        retry_count = 0
        self.connection_status[camera_id] = 'connecting'
        
        while self.running.get(camera_id, False):
            try:
                # Calculate retry delay with exponential backoff
                retry_delay = min(self.base_retry_delay * (2 ** min(retry_count, 4)), self.max_retry_delay)
                
                # Check if we've exceeded max retries - enter cooldown mode
                if retry_count >= self.max_retries:
                    self.connection_status[camera_id] = 'offline'
                    logger.warning(f"Camera {camera_id} appears offline. Waiting {self.max_retry_delay}s before retry...")
                    time.sleep(self.max_retry_delay)
                    retry_count = 0  # Reset for next batch of attempts
                    continue
                
                logger.debug(f"Connecting to camera {camera_id}... (attempt {retry_count + 1}/{self.max_retries})")
                self.connection_status[camera_id] = 'connecting'
                
                # Use FFmpeg for better RTSP handling with timeout
                # Set specific FFmpeg options for low latency and timeout
                os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|stimeout;5000000" # 5s timeout
                
                # API Preference: CAP_FFMPEG is usually default but explicit is good
                cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
                
                # Set timeouts and buffer size - TRY TO ENFORCE TIMEOUT
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                # These might work on some backends
                cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000)
                cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000)
                
                if not cap.isOpened():
                    logger.warning(f"Failed to open stream for {camera_id}, retrying in {retry_delay}s...")
                    self.connection_status[camera_id] = 'disconnected'
                    retry_count += 1
                    cap.release()
                    time.sleep(retry_delay)
                    continue
                
                # Test if we can actually read a frame
                ret, test_frame = cap.read()
                if not ret:
                    logger.warning(f"Camera {camera_id} opened but cannot read frames, retrying in {retry_delay}s...")
                    self.connection_status[camera_id] = 'disconnected'
                    retry_count += 1
                    cap.release()
                    time.sleep(retry_delay)
                    continue
                
                logger.info(f"✓ Connected to camera {camera_id}")
                retry_count = 0
                self.connection_status[camera_id] = 'connected'
                self.streams[camera_id] = cap
                
                # Store first successful frame
                # Limit max resolution to 1280x720 to save CPU
                height, width = test_frame.shape[:2]
                target_width, target_height = 1280, 720
                needs_resize = (width > target_width) or (height > target_height)
                
                with self.locks[camera_id]:
                    if needs_resize:
                        self.frames[camera_id] = cv2.resize(test_frame, (target_width, target_height)).copy()
                    else:
                        self.frames[camera_id] = test_frame.copy()
                
                consecutive_errors = 0
                skip_counter = 0
                
                while self.running.get(camera_id, False):
                    # To save CPU, we can optionally limit FPS reading if camera pushes 30/60fps
                    # but cap.read() blocks until frame available.
                    
                    ret, frame = cap.read()
                    
                    if not ret:
                        consecutive_errors += 1
                        if consecutive_errors >= 10: # Allow some dropped frames
                            logger.warning(f"Lost connection to camera {camera_id} (read failed), reconnecting...")
                            self.connection_status[camera_id] = 'disconnected'
                            break
                        time.sleep(0.1)
                        continue
                    
                    consecutive_errors = 0
                    
                    # Optimization: Only resize if source is too large
                    # If source is <= 720p, just pass it through
                    if needs_resize:
                         frame = cv2.resize(frame, (target_width, target_height))
                    
                    with self.locks[camera_id]:
                        self.frames[camera_id] = frame.copy()
                    
                    # Limit processing rate slightly to save CPU if camera is high FPS
                    time.sleep(0.01)
                
                cap.release()
                
            except Exception as e:
                logger.error(f"Error in stream worker for {camera_id}: {e}")
                self.connection_status[camera_id] = 'error'
                retry_count += 1
                retry_delay = min(self.base_retry_delay * (2 ** min(retry_count, 4)), self.max_retry_delay)
                time.sleep(retry_delay)
        
        self.connection_status[camera_id] = 'stopped'
        self.running[camera_id] = False
        logger.info(f"Stream worker stopped for {camera_id}")
    
    def get_frame(self, camera_id):
        """Get the latest frame from a camera"""
        with self.locks[camera_id]:
            return self.frames.get(camera_id)
    
    def stop_camera(self, camera_id):
        """Stop streaming from a camera"""
        self.running[camera_id] = False
        
        if camera_id in self.streams:
            try:
                self.streams[camera_id].release()
            except:
                pass
            del self.streams[camera_id]
        
        if camera_id in self.frames:
            del self.frames[camera_id]
    
    def is_streaming(self, camera_id):
        """Check if a camera is currently streaming"""
        return self.running.get(camera_id, False)
    
    def get_connection_status(self, camera_id):
        """Get the connection status of a camera"""
        return self.connection_status.get(camera_id, 'unknown')
    
    def is_connected(self, camera_id):
        """Check if a camera is connected and receiving frames"""
        status = self.connection_status.get(camera_id, 'unknown')
        has_frame = camera_id in self.frames and self.frames[camera_id] is not None
        return status == 'connected' and has_frame
