"""
Recording Manager - Handles video recording with audio support
"""

import subprocess
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
import json
import os

# Import Logger
try:
    from utils.logger import setup_logger
    logger = setup_logger('recording_manager')
except ImportError:
    import logging
    logger = logging.getLogger('recording_manager')

"""
Recording Manager - Handles video recording with audio support
"""

import subprocess
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
import json
import os

# Database
from database import DatabaseManager

# Import Logger
try:
    from utils.logger import setup_logger
    logger = setup_logger('recording_manager')
except ImportError:
    import logging
    logger = logging.getLogger('recording_manager')

class RecordingManager:
    def __init__(self, recordings_path='./recordings'):
        self.recordings_path = Path(recordings_path)
        self.recordings_path.mkdir(exist_ok=True)
        self.processes = {}
        self.recording_threads = {}
        self.db = DatabaseManager()
        self.settings = self.db.get_settings()
    
    def update_settings(self, new_settings):
        """Update settings dynamically"""
        self.settings.update(new_settings)
        logger.info(f"Settings updated: {self.settings}")
        
    def start_recording(self, camera_id, rtsp_url):
        """Start recording from a camera with audio"""
        if camera_id in self.recording_threads:
            return True
        
        # Create camera directory
        camera_dir = self.recordings_path / camera_id
        camera_dir.mkdir(exist_ok=True)
        
        # Start recording thread
        thread = threading.Thread(
            target=self._recording_worker,
            args=(camera_id, rtsp_url, camera_dir),
            daemon=True
        )
        # Add to recording_threads BEFORE starting (important!)
        self.recording_threads[camera_id] = thread
        thread.start()
        
        return True
    
    def _recording_worker(self, camera_id, rtsp_url, camera_dir):
        """Worker thread for continuous recording with segment rotation and auto-restart"""
        retry_count = 0
        max_retries = 10
        base_delay = 5
        max_delay = 60
        last_error = None
        
        while camera_id in self.recording_threads:
            try:
                # Calculate retry delay with exponential backoff
                retry_delay = min(base_delay * (2 ** min(retry_count, 4)), max_delay)
                
                # Check if we've exceeded max retries - enter cooldown mode
                if retry_count >= max_retries:
                    logger.warning(f"Recording for {camera_id} failed {max_retries} times. Last error: {last_error}. Waiting {max_delay}s before retry...")
                    time.sleep(max_delay)
                    retry_count = 0  # Reset for next batch of attempts
                    continue
                
                segment_duration = int(self.settings.get('segment_duration', 600))
                video_format = self.settings.get('video_format', 'mp4')
                video_codec = self.settings.get('video_codec', 'copy')
                audio_codec = self.settings.get('audio_codec', 'aac')
                audio_bitrate = self.settings.get('audio_bitrate', '128k')
                
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                ext = video_format if not video_format.startswith('.') else video_format[1:]
                output_file = camera_dir / f"{timestamp}.{ext}"
                
                logger.info(f"Starting recording segment for {camera_id}: {output_file.name}")
                
                # FFmpeg command for recording with audio
                # Using RTSP-specific options that work with newer FFmpeg versions
                cmd = [
                    'ffmpeg',
                    '-hide_banner',              # Hide banner for cleaner output
                    '-loglevel', 'error',        # Only show errors
                    '-rtsp_transport', 'tcp',    # Use TCP for RTSP (more reliable)
                    '-rtsp_flags', 'prefer_tcp', # Prefer TCP
                    '-analyzeduration', '10000000',  # Analyze duration: 10 seconds (in microseconds)
                    '-probesize', '10000000',    # Probe size: 10MB
                    '-fflags', '+genpts',        # Generate pts if missing
                    '-i', rtsp_url,
                    '-c:v', video_codec,
                    '-c:a', audio_codec,
                    '-b:a', audio_bitrate,
                    '-t', str(segment_duration),
                    '-f', 'mp4' if ext == 'mp4' else ext,
                    '-y',
                    str(output_file)
                ]
                
                # Add movflags for mp4-like containers
                if ext in ['mp4', 'mov', 'mkv']:
                     cmd.insert(-2, '-movflags')
                     cmd.insert(-2, '+faststart')

                # Remove empty strings from cmd just in case
                cmd = [str(c) for c in cmd if c]
                
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True  # Use text mode for easier string handling
                )
                
                self.processes[camera_id] = process
                
                # Wait for segment to complete with a timeout
                # Timeout = segment duration + 30 seconds buffer for connection/cleanup
                try:
                    stdout, stderr = process.communicate(timeout=segment_duration + 30)
                    return_code = process.returncode
                except subprocess.TimeoutExpired:
                    logger.warning(f"Recording process timed out for {camera_id}, terminating...")
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                    last_error = "Process timeout"
                    retry_count += 1
                    time.sleep(retry_delay)
                    continue
                
                if return_code == 0:
                    # Check if file was actually created and has content
                    if output_file.exists() and output_file.stat().st_size > 10000:  # At least 10KB
                        self._save_metadata(camera_id, output_file, timestamp, segment_duration)
                        logger.info(f"✓ Recording segment completed for {camera_id}: {output_file.stat().st_size / 1024:.1f} KB")
                        retry_count = 0  # Reset retry count on success
                        last_error = None
                    else:
                        logger.warning(f"Recording for {camera_id} completed but file is too small or missing")
                        if output_file.exists():
                            try:
                                output_file.unlink()
                            except:
                                pass
                        retry_count += 1
                        last_error = "Output file too small"
                        time.sleep(retry_delay)
                        continue
                else:
                    # Parse stderr for specific error types
                    error_msg = stderr.strip() if stderr else "Unknown error"
                    last_error = self._parse_ffmpeg_error(error_msg)
                    
                    if 'Connection refused' in error_msg or 'Connection timed out' in error_msg:
                        logger.warning(f"Camera {camera_id} offline: Connection refused/timed out")
                    elif 'No route to host' in error_msg:
                        logger.warning(f"Camera {camera_id} unreachable: No route to host")
                    elif 'Invalid data found' in error_msg:
                        logger.warning(f"Camera {camera_id}: Invalid stream data received")
                    elif 'Server returned 4' in error_msg or 'Server returned 5' in error_msg:
                        logger.warning(f"Camera {camera_id}: RTSP server error - check credentials or URL")
                    elif 'does not contain any stream' in error_msg:
                        logger.warning(f"Camera {camera_id}: No video stream found at URL")
                    else:
                        logger.warning(f"Recording failed for {camera_id} (code {return_code}): {last_error}")
                        if len(error_msg) < 500:
                            logger.debug(f"FFmpeg stderr: {error_msg}")
                    
                    retry_count += 1
                    
                    # Clean up empty/failed output file
                    if output_file.exists() and output_file.stat().st_size < 10000:
                        try:
                            output_file.unlink()
                            logger.debug(f"Cleaned up failed recording file: {output_file.name}")
                        except:
                            pass
                    
                    time.sleep(retry_delay)
                    continue
                
                # Clean up old recordings (use retention from settings)
                retention_days = int(self.settings.get('retention_days', 7))
                self._cleanup_old_recordings(camera_id, camera_dir, days=retention_days)
                
            except Exception as e:
                logger.error(f"Error in recording worker for {camera_id}: {e}")
                last_error = str(e)
                retry_count += 1
                retry_delay = min(base_delay * (2 ** min(retry_count, 4)), max_delay)
                logger.info(f"Retrying recording for {camera_id} in {retry_delay}s...")
                time.sleep(retry_delay)
        
        logger.info(f"Recording worker stopped for {camera_id}")
    
    def _parse_ffmpeg_error(self, stderr):
        """Parse FFmpeg stderr and return a concise error message"""
        if not stderr:
            return "Unknown error"
        
        # Common error patterns
        error_patterns = [
            ('Connection refused', 'Connection refused'),
            ('Connection timed out', 'Connection timeout'),
            ('No route to host', 'Host unreachable'),
            ('Invalid data found', 'Invalid stream data'),
            ('Server returned 401', 'Authentication failed'),
            ('Server returned 403', 'Access forbidden'),
            ('Server returned 404', 'Stream not found'),
            ('does not contain any stream', 'No stream found'),
            ('Could not find codec', 'Codec not found'),
            ('Protocol not found', 'Invalid URL protocol'),
            ('Name or service not known', 'DNS lookup failed'),
        ]
        
        for pattern, message in error_patterns:
            if pattern in stderr:
                return message
        
        # Return first line of error if no pattern matched
        first_line = stderr.split('\n')[0][:100]
        return first_line if first_line else "Recording failed"
    
    def _save_metadata(self, camera_id, video_file, timestamp, duration):
        """Save recording metadata to database"""
        try:
            file_size = video_file.stat().st_size if video_file.exists() else 0
            start_time = datetime.strptime(timestamp, '%Y%m%d_%H%M%S').isoformat()
            
            metadata = {
                'camera_id': camera_id,
                'filename': video_file.name,
                'timestamp': timestamp,
                'start_time': start_time,
                'duration': duration,
                'size': file_size
            }
            
            self.db.add_recording(metadata)
        except Exception as e:
            logger.error(f"Failed to save metadata for {video_file}: {e}")
    
    def _cleanup_old_recordings(self, camera_id, camera_dir, days=7):
        """Remove recordings older than specified days"""
        cutoff_time = datetime.now() - timedelta(days=days)
        
        # 1. Clean up Physical Files
        for file in camera_dir.glob('*.mp4'):
            try:
                file_time = datetime.fromtimestamp(file.stat().st_mtime)
                if file_time < cutoff_time:
                    try:
                        file.unlink()
                        logger.info(f"Deleted old recording file: {file}")
                        # Also delete from DB
                        self.db.delete_recording_metadata(file.name)
                    except FileNotFoundError:
                        pass
            except Exception as e:
                logger.warning(f"Error checking/deleting {file}: {e}")

        # 2. Clean up Orphaned DB Entries (Optional, but good for consistency)
        try:
            self.db.delete_old_recordings_metadata(camera_id, cutoff_time)
        except Exception as e:
            logger.error(f"Error cleaning up old DB metadata: {e}")

    def stop_recording(self, camera_id):
        """Stop recording for a camera"""
        if camera_id in self.processes:
            try:
                self.processes[camera_id].terminate()
                self.processes[camera_id].wait(timeout=5)
            except:
                try:
                    self.processes[camera_id].kill()
                except:
                    pass
            del self.processes[camera_id]
        
        if camera_id in self.recording_threads:
            del self.recording_threads[camera_id]
    
    def get_recordings(self, camera_id):
        """Get all recordings for a camera from DB"""
        return self.db.get_recordings(camera_id)
    
    def get_timeline_data(self, camera_id, date_str):
        """Get timeline data for a specific date from DB"""
        return self.db.get_timeline(camera_id, date_str)
