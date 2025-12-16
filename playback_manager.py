"""
Playback Manager - Handles video playback and export
"""

import subprocess
from datetime import datetime
from pathlib import Path
import json

# Database
from database import DatabaseManager

# Import Logger
try:
    from utils.logger import setup_logger
    logger = setup_logger('playback_manager')
except ImportError:
    import logging
    logger = logging.getLogger('playback_manager')

class PlaybackManager:
    def __init__(self, recordings_path='./recordings', exports_path='./exports'):
        self.recordings_path = Path(recordings_path)
        self.exports_path = Path(exports_path)
        self.exports_path.mkdir(exist_ok=True)
        self.db = DatabaseManager()
    
    def export_segment(self, camera_id, start_time, end_time):
        """Export a video segment between start and end times"""
        try:
            start_dt = datetime.fromisoformat(start_time)
            end_dt = datetime.fromisoformat(end_time)
            
            camera_dir = self.recordings_path / camera_id
            
            if not camera_dir.exists():
                return None
            
            # Fetch recordings from DB that might overlap
            # Optimization: Get recordings for the dates spanned by request
            # For simplicity, we get all and filter in Python (DB manages thousands well enough)
            # A real world scenario would do range query in SQL
            
            all_recordings = self.db.get_recordings(camera_id) 
            # Note: get_recordings orders by DESC usually
            
            relevant_files = []
            
            # Since get_recordings is DESC, reverse to iterate chronologically
            for rec in reversed(all_recordings):
                try:
                    rec_start = datetime.fromisoformat(rec['start_time'])
                    rec_duration = rec.get('duration', 600)
                    rec_end = rec_start.replace(second=rec_start.second + int(rec_duration))
                    
                    # Check overlap
                    if rec_start <= end_dt and rec_end >= start_dt:
                        video_path = camera_dir / rec['filename']
                        if video_path.exists():
                             relevant_files.append(str(video_path))
                        else:
                            logger.warning(f"File found in DB but missing on disk: {rec['filename']}")
                            
                except Exception as e:
                    logger.debug(f"Error processing DB entry {rec}: {e}")
            
            if not relevant_files:
                logger.warning(f"No relevant files found for export window {start_time} - {end_time}")
                return None
            
            # Create export filename
            export_filename = f"export_{camera_id}_{start_dt.strftime('%Y%m%d_%H%M%S')}_to_{end_dt.strftime('%H%M%S')}.mp4"
            export_path = self.exports_path / export_filename
            
            # If single file, use trim
            if len(relevant_files) == 1:
                self._trim_video(relevant_files[0], export_path, start_dt, end_dt)
            else:
                # Multiple files, concatenate then trim
                self._concatenate_and_trim(relevant_files, export_path, start_dt, end_dt)
            
            return export_path
            
        except Exception as e:
            logger.error(f"Error exporting segment: {e}")
            return None
    
    def _trim_video(self, input_file, output_file, start_time, end_time):
        """Trim a single video file"""
        # Calculate duration
        duration = (end_time - start_time).total_seconds()
        
        # Get file start time
        try:
             # Try parsing from filename as fallback/double-check
            file_start = datetime.strptime(Path(input_file).stem, '%Y%m%d_%H%M%S')
        except:
             # If filename logic fails, we might rely on passed-in metadata, 
             # but here we assume filename convention holds.
             logger.error(f"Could not parse timestamp from filename: {input_file}")
             return

        # Calculate offset
        offset = (start_time - file_start).total_seconds()
        offset = max(0, offset)
        
        cmd = [
            'ffmpeg',
            '-i', input_file,
            '-ss', str(offset),
            '-t', str(duration),
            '-c', 'copy',
            '-y',
            str(output_file)
        ]
        
        subprocess.run(cmd, check=True, capture_output=True)
    
    def _concatenate_and_trim(self, input_files, output_file, start_time, end_time):
        """Concatenate multiple files and trim to requested duration"""
        # Create concat file
        concat_file = self.exports_path / 'concat_list.txt'
        
        try:
            with open(concat_file, 'w') as f:
                for file in input_files:
                    f.write(f"file '{file}'\n")
            
            # Concatenate
            temp_output = self.exports_path / 'temp_concat.mp4'
            
            cmd = [
                'ffmpeg',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(concat_file),
                '-c', 'copy',
                '-y',
                str(temp_output)
            ]
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            # Now trim the concatenated file
            # Approximate start time based on first file
            first_file_start = datetime.strptime(Path(input_files[0]).stem, '%Y%m%d_%H%M%S')
            offset = (start_time - first_file_start).total_seconds()
            offset = max(0, offset)
            
            duration = (end_time - start_time).total_seconds()
            
            cmd = [
                'ffmpeg',
                '-i', str(temp_output),
                '-ss', str(offset),
                '-t', str(duration),
                '-c', 'copy',
                '-y',
                str(output_file)
            ]
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            # Cleanup
            if temp_output.exists():
                temp_output.unlink()
                
        finally:
            if concat_file.exists():
                concat_file.unlink()
    
    def get_video_info(self, video_path):
        """Get video information using ffprobe"""
        cmd = [
            'ffprobe',
            '-v', 'quiet',
            '-print_format', 'json',
            '-show_format',
            '-show_streams',
            str(video_path)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            return json.loads(result.stdout)
        
        return None
