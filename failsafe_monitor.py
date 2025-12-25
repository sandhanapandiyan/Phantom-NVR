"""
Failsafe Monitor - Automatic Error Detection and Recovery System
Monitors camera streaming, recording, and system health with auto-recovery
"""

import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
import subprocess
import psutil
import json

# Import Logger
try:
    from utils.logger import setup_logger
    logger = setup_logger('failsafe_monitor')
except ImportError:
    import logging
    logger = logging.getLogger('failsafe_monitor')


class FailsafeMonitor:
    """Monitors system health and performs automatic recovery"""
    
    def __init__(self, app=None, camera_manager=None, recording_manager=None, db=None):
        self.app = app
        self.camera_manager = camera_manager
        self.recording_manager = recording_manager
        self.db = db
        self.running = False
        self.monitor_thread = None
        self.last_check = {}
        self.recovery_attempts = {}
        self.max_retries = 3
        
        # Health thresholds
        self.thresholds = {
            'cpu_percent': 85,           # CPU usage percentage
            'memory_percent': 80,        # Memory usage percentage
            'disk_percent': 90,          # Disk usage percentage
            'recording_stale_minutes': 2, # Minutes without new recording
            'stream_error_count': 5,     # Consecutive stream errors
        }
        
        logger.info("✓ Failsafe Monitor initialized")
    
    def start(self):
        """Start the failsafe monitoring system"""
        if self.running:
            logger.warning("Failsafe monitor already running")
            return
        
        self.running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        logger.info("✓ Failsafe monitor started")
    
    def stop(self):
        """Stop the failsafe monitoring system"""
        self.running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("✓ Failsafe monitor stopped")
    
    def _monitor_loop(self):
        """Main monitoring loop - runs every 30 seconds"""
        logger.info("Failsafe monitor loop started")
        
        while self.running:
            try:
                # Check system resources
                self._check_system_resources()
                
                # Check camera streaming
                self._check_camera_streaming()
                
                # Check recording status
                self._check_recording_status()
                
                # Check exports folder
                self._check_exports_folder()
                
                # Clean up old exports
                self._cleanup_old_exports()
                
                # Sleep before next check
                time.sleep(30)
                
            except Exception as e:
                logger.error(f"Error in failsafe monitor loop: {e}", exc_info=True)
                time.sleep(30)
    
    def _check_system_resources(self):
        """Monitor CPU, memory, and disk usage"""
        try:
            # CPU Usage
            cpu_percent = psutil.cpu_percent(interval=1)
            if cpu_percent > self.thresholds['cpu_percent']:
                logger.warning(f"⚠️ HIGH CPU: {cpu_percent}% (threshold: {self.thresholds['cpu_percent']}%)")
                self._handle_high_cpu()
            
            # Memory Usage
            memory = psutil.virtual_memory()
            if memory.percent > self.thresholds['memory_percent']:
                logger.warning(f"⚠️ HIGH MEMORY: {memory.percent}% (threshold: {self.thresholds['memory_percent']}%)")
                self._handle_high_memory()
            
            # Disk Usage
            disk = psutil.disk_usage('/')
            if disk.percent > self.thresholds['disk_percent']:
                logger.warning(f"⚠️ HIGH DISK: {disk.percent}% (threshold: {self.thresholds['disk_percent']}%)")
                self._handle_high_disk()
        
        except Exception as e:
            logger.error(f"Error checking system resources: {e}")
    
    def _check_camera_streaming(self):
        """Check if camera streams are active"""
        try:
            if not self.camera_manager or not self.db:
                return
            
            # Get cameras from database
            cameras = self.db.get_cameras()
            for camera in cameras:
                camera_id = camera.get('id') or camera.get('camera_id')
                if not camera_id:
                    logger.warning("⚠️ Camera dict missing 'id' field")
                    continue
                
                try:
                    # Check if stream is running
                    is_running = self.camera_manager.running.get(camera_id, False)
                    status = self.camera_manager.get_connection_status(camera_id)
                    has_frame = camera_id in self.camera_manager.frames
                    
                    # If manually stopped, don't recover
                    if not is_running:
                        continue
                        
                    # If currently connecting, give it time
                    if status == 'connecting':
                        # Optional: Could add timeout check here if connecting for too long
                        continue
                    
                    # If supposed to be running but disconnected or no frames
                    if status == 'disconnected' or not has_frame:
                        logger.warning(f"⚠️ STREAM DEAD: {camera_id} (status={status}, has_frame={has_frame}) - attempting recovery")
                        self._recover_camera_stream(camera_id, camera)
                
                except Exception as e:
                    logger.error(f"Error checking camera {camera_id}: {e}")
        
        except Exception as e:
            logger.error(f"Error checking camera streaming: {e}")
    
    def _recover_camera_stream(self, camera_id, camera):
        """Attempt to recover a dead camera stream"""
        try:
            retry_key = f"stream_{camera_id}"
            retries = self.recovery_attempts.get(retry_key, 0)
            
            if retries >= self.max_retries:
                logger.error(f"❌ MAX RETRIES EXCEEDED for {camera_id}")
                self.recovery_attempts[retry_key] = 0
                return
            
            logger.info(f"🔄 Recovering stream for {camera_id} (attempt {retries + 1}/{self.max_retries})")
            
            # Stop the stream
            if self.camera_manager:
                try:
                    self.camera_manager.stop_camera(camera_id)
                    time.sleep(1)
                except Exception as e:
                    logger.warning(f"Error stopping camera {camera_id}: {e}")
            
            # Restart the stream
            try:
                rtsp_url = camera.get('rtsp_url') if camera else None
                if self.camera_manager and rtsp_url:
                    self.camera_manager.start_stream(camera_id, rtsp_url)
                    self.recovery_attempts[retry_key] = retries + 1
                    logger.info(f"✓ Stream recovered for {camera_id}")
                else:
                    logger.warning(f"Cannot recover {camera_id} - no RTSP URL")
            except Exception as e:
                logger.error(f"Failed to restart stream for {camera_id}: {e}")
        
        except Exception as e:
            logger.error(f"Error recovering camera stream {camera_id}: {e}", exc_info=True)
    
    def _check_recording_status(self):
        """Check if recording is active and recent"""
        try:
            if not self.camera_manager or not self.db:
                return
            
            # Get cameras from database
            cameras = self.db.get_cameras()
            stale_threshold = timedelta(minutes=self.thresholds['recording_stale_minutes'])
            
            for camera in cameras:
                camera_id = camera.get('id') or camera.get('camera_id')
                if not camera_id:
                    continue
                try:
                    # Check if recording is enabled
                    if not camera.get('recording', True):
                        continue
                    
                    # Check if last recording is recent
                    recordings_path = Path(f'./recordings/{camera_id}')
                    if recordings_path.exists():
                        # Find latest mp4 file
                        files = list(recordings_path.glob('*.mp4'))
                        if files:
                            latest_file = max(files, key=lambda f: f.stat().st_mtime)
                            last_modified = datetime.fromtimestamp(latest_file.stat().st_mtime)
                            age = datetime.now() - last_modified
                            
                            if age > stale_threshold:
                                logger.warning(f"⚠️ STALE RECORDING: {camera_id} - last update {age.total_seconds():.0f}s ago")
                                self._recover_recording(camera_id, camera)
                        else:
                            # No files yet? If it's been running for a while, this is suspicious
                            pass

                
                except Exception as e:
                    logger.error(f"Error checking recording for {camera_id}: {e}")
        
        except Exception as e:
            logger.error(f"Error checking recording status: {e}")
    
    def _recover_recording(self, camera_id, camera):
        """Attempt to recover a stale recording"""
        try:
            retry_key = f"recording_{camera_id}"
            retries = self.recovery_attempts.get(retry_key, 0)
            
            if retries >= self.max_retries:
                logger.error(f"❌ MAX RETRIES EXCEEDED for recording {camera_id}")
                self.recovery_attempts[retry_key] = 0
                return
            
            logger.info(f"🔄 Recovering recording for {camera_id} (attempt {retries + 1}/{self.max_retries})")
            
            # Stop current recording
            if self.recording_manager:
                try:
                    self.recording_manager.stop_recording(camera_id)
                    time.sleep(1)
                except Exception as e:
                    logger.warning(f"Error stopping recording for {camera_id}: {e}")
            
            # Restart recording
            if self.recording_manager and camera:
                try:
                    rtsp_url = camera.get('rtsp_url') or camera.get('url')
                    if rtsp_url:
                        self.recording_manager.start_recording(camera_id, rtsp_url)
                        self.recovery_attempts[retry_key] = retries + 1
                        logger.info(f"✓ Recording recovered for {camera_id}")
                    else:
                        logger.warning(f"Cannot recover recording for {camera_id} - no RTSP URL")
                except Exception as e:
                    logger.error(f"Failed to restart recording for {camera_id}: {e}")
        
        except Exception as e:
            logger.error(f"Error recovering recording {camera_id}: {e}", exc_info=True)
    
    def _check_exports_folder(self):
        """Verify exports folder exists and is writable"""
        try:
            exports_path = Path('./exports')
            
            # Create if doesn't exist
            if not exports_path.exists():
                exports_path.mkdir(parents=True, exist_ok=True)
                logger.info("✓ Created missing exports folder")
            
            # Test write permission
            test_file = exports_path / '.test'
            try:
                test_file.write_text('test')
                test_file.unlink()
            except Exception as e:
                logger.warning(f"⚠️ EXPORTS FOLDER NOT WRITABLE: {e}")
        
        except Exception as e:
            logger.error(f"Error checking exports folder: {e}")
    
    def _cleanup_old_exports(self):
        """Remove export files older than 7 days"""
        try:
            exports_path = Path('./exports')
            if not exports_path.exists():
                return
            
            cutoff_time = time.time() - (7 * 24 * 60 * 60)  # 7 days
            
            for file_path in exports_path.glob('*'):
                if file_path.is_file() and file_path.stat().st_mtime < cutoff_time:
                    try:
                        file_path.unlink()
                        logger.info(f"🗑️ Cleaned up old export: {file_path.name}")
                    except Exception as e:
                        logger.warning(f"Could not delete {file_path.name}: {e}")
        
        except Exception as e:
            logger.error(f"Error cleaning up exports: {e}")
    
    def _handle_high_cpu(self):
        """Handle high CPU usage"""
        try:
            # Reduce background processes if possible
            logger.warning("Attempting to reduce CPU load...")
            # Could implement: disable non-essential features, reduce resolution, etc.
        except Exception as e:
            logger.error(f"Error handling high CPU: {e}")
    
    def _handle_high_memory(self):
        """Handle high memory usage"""
        try:
            logger.warning("Attempting to free memory...")
            # Could implement: clear caches, gc.collect(), close unused streams
            import gc
            gc.collect()
            logger.info("✓ Garbage collection triggered")
        except Exception as e:
            logger.error(f"Error handling high memory: {e}")
    
    def _handle_high_disk(self):
        """Handle high disk usage"""
        try:
            logger.warning("Attempting to free disk space...")
            # Clean up old recordings (keep last 7 days)
            cutoff_time = time.time() - (7 * 24 * 60 * 60)
            recordings_path = Path('./recordings')
            
            if recordings_path.exists():
                for camera_dir in recordings_path.iterdir():
                    if camera_dir.is_dir():
                        for segment_file in camera_dir.glob('*.mp4'):
                            if segment_file.stat().st_mtime < cutoff_time:
                                try:
                                    segment_file.unlink()
                                    logger.info(f"🗑️ Deleted old segment: {segment_file.name}")
                                except Exception as e:
                                    logger.warning(f"Could not delete {segment_file.name}: {e}")
        
        except Exception as e:
            logger.error(f"Error handling high disk: {e}")
    
    def get_status(self):
        """Get current failsafe monitor status"""
        try:
            cameras_count = 0
            if self.db:
                try:
                    cameras = self.db.get_cameras()
                    cameras_count = len(cameras) if cameras else 0
                except:
                    pass
            
            return {
                'running': self.running,
                'cpu_percent': psutil.cpu_percent(interval=0.1),
                'memory_percent': psutil.virtual_memory().percent,
                'disk_percent': psutil.disk_usage('/').percent,
                'cameras_monitored': cameras_count,
                'last_check': self.last_check,
                'recovery_attempts': self.recovery_attempts,
            }
        except Exception as e:
            logger.error(f"Error getting failsafe status: {e}")
            return {'error': str(e)}
