"""
NVR System - Main Application
Supports RTSP/ONVIF cameras with recording, playback, and export
Optimized for Raspberry Pi 3B+
"""

import eventlet
eventlet.monkey_patch()

from flask import Flask, render_template, request, jsonify, send_file, Response
from flask_socketio import SocketIO, emit

import os
import json
import threading
import time
from datetime import datetime, timedelta
import cv2
import subprocess
from pathlib import Path
import shutil
import io
import zipfile

# Import Logger
try:
    from utils.logger import setup_logger, log_execution_time
    logger = setup_logger('app')
except ImportError:
    # Fallback if utils not found (e.g. running from wrong dir)
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger('app')
    def log_execution_time(f): return f

# Database
from database import DatabaseManager

from camera_manager import CameraManager
from recording_manager import RecordingManager
from playback_manager import PlaybackManager
from failsafe_monitor import FailsafeMonitor

app = Flask(__name__)
app.config['SECRET_KEY'] = 'nvr-secret-key-change-in-production'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

# Authentication Setup
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from auth_manager import User

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.get(user_id)

# Initialize DB first
db_manager = DatabaseManager()

# Initialize managers
camera_manager = CameraManager()
recording_manager = RecordingManager() # Will rely on DB via updated implementation
playback_manager = PlaybackManager()

# Initialize Failsafe Monitor
failsafe_monitor = FailsafeMonitor(
    app=app,
    camera_manager=camera_manager,
    recording_manager=recording_manager,
    db=db_manager
)

# Configuration
RECORDINGS_PATH = Path('./recordings')
EXPORTS_PATH = Path('./exports')

# Ensure directories exist
RECORDINGS_PATH.mkdir(exist_ok=True)
EXPORTS_PATH.mkdir(exist_ok=True)


@app.route('/login', methods=['GET', 'POST'])
def login():
    from flask import flash, redirect, url_for
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.get_by_username(username)
        if user and user.check_password(password):
            login_user(user)
            logger.info(f"User {username} logged in")
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password')
            logger.warning(f"Failed login attempt for {username}")
            
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    from flask import redirect, url_for
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    """Main dashboard"""
    return render_template('index.html')

@app.route('/api/cameras', methods=['GET'])
@login_required
@log_execution_time
def get_cameras():
    """Get all configured cameras"""
    cameras = db_manager.get_cameras()
    logger.info(f"API get_cameras returning {len(cameras)} cameras: {cameras}")
    return jsonify(cameras)

@app.route('/api/cameras', methods=['POST'])
@login_required
@log_execution_time
def add_camera():
    """Add a new camera"""
    data = request.json
    logger.info(f"Adding new camera: {data.get('name')}")
    
    # Generate unique ID
    camera_id = f"cam_{int(time.time())}"
    
    camera = {
        'id': camera_id,
        'name': data.get('name', 'Camera'),
        'rtsp_url': data.get('rtsp_url'),
        'type': data.get('type', 'rtsp'),  # rtsp or onvif
        'recording': False, 
        'streaming': False,
        'added_at': datetime.now().isoformat()
    }
    
    # Save to DB first
    db_manager.add_camera(camera)
    
    # Automatically start streaming
    try:
        success_stream = camera_manager.start_stream(camera_id, camera['rtsp_url'])
        if success_stream:
            db_manager.update_camera_status(camera_id, streaming=True)
            camera['streaming'] = True
            logger.info(f"Auto-started streaming for {camera_id}")
    except Exception as e:
        logger.error(f"Failed to auto-start stream: {e}")
    
    # Automatically start recording
    try:
        success_record = recording_manager.start_recording(camera_id, camera['rtsp_url'])
        if success_record:
            db_manager.update_camera_status(camera_id, recording=True)
            camera['recording'] = True
            logger.info(f"Auto-started recording for {camera_id}")
    except Exception as e:
        logger.error(f"Failed to auto-start recording: {e}")
    
    return jsonify({'success': True, 'camera': camera})


@app.route('/api/cameras/<camera_id>', methods=['DELETE'])
@login_required
@log_execution_time
def delete_camera(camera_id):
    """Delete a camera"""
    logger.info(f"Deleting camera: {camera_id}")
    try:
        camera = db_manager.get_camera(camera_id)
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        # Stop any active streams/recordings first
        try:
            camera_manager.stop_camera(camera_id)
        except Exception as e:
            logger.error(f"Error stopping camera stream: {e}")
        
        try:
            recording_manager.stop_recording(camera_id)
        except Exception as e:
            logger.error(f"Error stopping recording: {e}")
        
        # Remove from Database (cascades to recordings metadata)
        db_manager.delete_camera(camera_id)
        
        # Remove physical files
        camera_recording_dir = RECORDINGS_PATH / camera_id
        if camera_recording_dir.exists():
            try:
                shutil.rmtree(camera_recording_dir)
                logger.info(f"Deleted recordings directory for camera {camera_id}")
            except Exception as e:
                logger.warning(f"Could not delete recordings directory: {e}")
        
        return jsonify({'success': True, 'message': 'Camera deleted successfully'})
    except Exception as e:
        logger.error(f"Error deleting camera: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/cameras/<camera_id>/start-stream', methods=['POST'])
@login_required
@log_execution_time
def start_stream(camera_id):
    """Start streaming from a camera"""
    try:
        camera = db_manager.get_camera(camera_id)
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        if camera.get('streaming', False):
            return jsonify({'success': True, 'message': 'Already streaming'})
        
        success = camera_manager.start_stream(camera_id, camera['rtsp_url'])
        
        if success:
            db_manager.update_camera_status(camera_id, streaming=True)
            logger.info(f"Stream started for {camera_id}")
            return jsonify({'success': True, 'message': 'Stream started'})
        else:
            return jsonify({'success': False, 'error': 'Failed to start stream'}), 500
    except Exception as e:
        logger.error(f"Error starting stream: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/cameras/<camera_id>/stop-stream', methods=['POST'])
@login_required
@log_execution_time
def stop_stream(camera_id):
    """Stop streaming from a camera"""
    try:
        camera_manager.stop_camera(camera_id)
        db_manager.update_camera_status(camera_id, streaming=False)
        
        logger.info(f"Stream stopped for {camera_id}")
        return jsonify({'success': True, 'message': 'Stream stopped'})
    except Exception as e:
        logger.error(f"Error stopping stream: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/cameras/<camera_id>/start-recording', methods=['POST'])
@login_required
@log_execution_time
def start_recording(camera_id):
    """Start recording from a camera"""
    try:
        camera = db_manager.get_camera(camera_id)
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        if camera.get('recording', False):
            return jsonify({'success': True, 'message': 'Already recording'})
        
        success = recording_manager.start_recording(camera_id, camera['rtsp_url'])
        
        if success:
            db_manager.update_camera_status(camera_id, recording=True)
            logger.info(f"Recording started for {camera_id}")
            return jsonify({'success': True, 'message': 'Recording started'})
        else:
            return jsonify({'success': False, 'error': 'Failed to start recording'}), 500
    except Exception as e:
        logger.error(f"Error starting recording: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/cameras/<camera_id>/stop-recording', methods=['POST'])
@login_required
@log_execution_time
def stop_recording_endpoint(camera_id):
    """Stop recording from a camera"""
    try:
        recording_manager.stop_recording(camera_id)
        db_manager.update_camera_status(camera_id, recording=False)
        
        logger.info(f"Recording stopped for {camera_id}")
        return jsonify({'success': True, 'message': 'Recording stopped'})
    except Exception as e:
        logger.error(f"Error stopping recording: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/recordings/<camera_id>')
@login_required
@log_execution_time
def get_recordings(camera_id):
    """Get all recordings for a camera"""
    recordings = recording_manager.get_recordings(camera_id)
    return jsonify(recordings)

@app.route('/api/timeline/<camera_id>')
@login_required
@log_execution_time
def get_timeline(camera_id):
    """Get timeline data for a camera"""
    date_str = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    timeline_data = recording_manager.get_timeline_data(camera_id, date_str)
    return jsonify(timeline_data)

@app.route('/api/recordings/available-dates/<camera_id>')
@login_required
@log_execution_time
def get_available_recording_dates(camera_id):
    """Get all available dates with recordings for a camera"""
    try:
        # Check if camera directory exists
        camera_dir = RECORDINGS_PATH / camera_id
        if not camera_dir.exists():
            return jsonify({'dates': []})
        
        # Get all recordings from database
        recordings = db_manager.get_recordings(camera_id)
        
        # Extract unique dates
        dates_set = set()
        for rec in recordings:
            try:
                start_time = datetime.fromisoformat(rec['start_time'])
                date_str = start_time.strftime('%Y-%m-%d')
                dates_set.add(date_str)
            except Exception as e:
                logger.debug(f"Error parsing date from recording: {e}")
                continue
        
        # Sort dates in descending order
        dates_list = sorted(list(dates_set), reverse=True)
        
        logger.info(f"Available recording dates for {camera_id}: {len(dates_list)} dates")
        return jsonify({'dates': dates_list})
    except Exception as e:
        logger.error(f"Error getting available dates: {e}")
        return jsonify({'dates': [], 'error': str(e)}), 500

@app.route('/api/playback/<camera_id>/<recording_id>')
@login_required
def playback_video(camera_id, recording_id):
    """Stream a recorded video for playback"""
    video_path = RECORDINGS_PATH / camera_id / f"{recording_id}.mp4"
    
    if not video_path.exists():
        return jsonify({'error': 'Recording not found'}), 404
    
    return send_file(str(video_path), mimetype='video/mp4')

@app.route('/api/export/<camera_id>', methods=['POST'])
@login_required
@log_execution_time
def export_video(camera_id):
    """Export video segment"""
    try:
        data = request.json
        start_time = data.get('start_time')
        end_time = data.get('end_time')
        
        logger.info(f"Export requested for {camera_id} from {start_time} to {end_time}")
        
        if not start_time or not end_time:
            logger.error("Missing start_time or end_time")
            return jsonify({'success': False, 'error': 'Start and end times required'}), 400
        
        export_path = playback_manager.export_segment(
            camera_id, 
            start_time, 
            end_time
        )
        
        if export_path:
            logger.info(f"Export successful: {export_path}")
            return jsonify({
                'success': True, 
                'export_path': str(export_path),
                'download_url': f'/api/download/{export_path.name}'
            })
        
        logger.error("Export failed - no path returned")
        return jsonify({'success': False, 'error': 'Export failed - could not create file'}), 500
    except Exception as e:
        logger.error(f"Export error: {str(e)}", exc_info=True)
        return jsonify({'success': False, 'error': f'Export failed: {str(e)}'}), 500

@app.route('/api/quick-export/<camera_id>', methods=['POST'])
@login_required
@log_execution_time
def quick_export_video(camera_id):
    """Quick export - download merged video segments as single file"""
    concat_file = None
    try:
        data = request.json
        start_time = data.get('start_time')
        end_time = data.get('end_time')
        
        logger.info(f"Quick export requested for {camera_id} from {start_time} to {end_time}")
        
        if not start_time or not end_time:
            return jsonify({'success': False, 'error': 'Start and end times required'}), 400
        
        try:
            start_dt = datetime.fromisoformat(start_time)
            end_dt = datetime.fromisoformat(end_time)
        except ValueError as e:
            logger.error(f"Invalid datetime format: {e}")
            return jsonify({'success': False, 'error': 'Invalid date/time format'}), 400
        
        camera_dir = RECORDINGS_PATH / camera_id
        if not camera_dir.exists():
            logger.warning(f"Camera directory not found: {camera_dir}")
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        # Find all segment files in the date range
        relevant_files = []
        for segment_file in sorted(camera_dir.glob('*.mp4')):
            try:
                file_time = datetime.strptime(segment_file.stem, '%Y%m%d_%H%M%S')
                # Include if segment starts within or overlaps the time range
                if start_dt <= file_time <= end_dt:
                    relevant_files.append(segment_file)
                    logger.debug(f"Including segment: {segment_file.name}")
            except ValueError:
                logger.debug(f"Skipping invalid filename: {segment_file.name}")
                continue
        
        if not relevant_files:
            logger.warning(f"No recordings found between {start_time} and {end_time}")
            return jsonify({'success': False, 'error': 'No recordings found in selected time range'}), 404
        
        logger.info(f"Found {len(relevant_files)} segments to export")
        
        # If only one file, send it directly
        if len(relevant_files) == 1:
            segment_file = relevant_files[0]
            filename = f"export_{camera_id}_{segment_file.stem}.mp4"
            logger.info(f"Exporting single segment: {segment_file}")
            
            return send_file(
                str(segment_file),
                as_attachment=True,
                download_name=filename,
                mimetype='video/mp4'
            )
        
        # Multiple files - merge them into a single video
        logger.info(f"Merging {len(relevant_files)} segments into single video")
        
        export_filename = f"export_{camera_id}_{start_dt.strftime('%Y%m%d_%H%M%S')}_to_{end_dt.strftime('%H%M%S')}.mp4"
        export_path = EXPORTS_PATH / export_filename
        
        # Remove old export if it exists
        if export_path.exists():
            try:
                export_path.unlink()
                logger.info(f"Removed old export file: {export_path}")
            except Exception as e:
                logger.warning(f"Could not remove old file: {e}")
        
        # Create concat demuxer file with absolute paths
        concat_file = EXPORTS_PATH / f'concat_{camera_id}_{int(datetime.now().timestamp())}.txt'
        try:
            with open(concat_file, 'w') as f:
                for file_path in relevant_files:
                    abs_path = file_path.absolute()
                    f.write(f"file '{abs_path}'\n")
            logger.info(f"Created concat list with {len(relevant_files)} files: {concat_file}")
        except Exception as e:
            logger.error(f"Failed to create concat file: {e}", exc_info=True)
            return jsonify({'success': False, 'error': f'Failed to prepare export: {str(e)[:100]}'}), 500
        
        # Use FFmpeg concat demuxer to merge videos
        try:
            cmd = [
                'ffmpeg',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(concat_file),
                '-c', 'copy',
                '-loglevel', 'warning',
                '-y',
                str(export_path)
            ]
            
            logger.info(f"Running FFmpeg merge: {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            
            if result.returncode != 0:
                error_msg = result.stderr if result.stderr else "Unknown FFmpeg error"
                logger.error(f"FFmpeg failed with code {result.returncode}: {error_msg}")
                if export_path.exists():
                    try:
                        export_path.unlink()
                    except:
                        pass
                return jsonify({'success': False, 'error': f'Merge failed: {error_msg[:100]}'}), 500
            
            if not export_path.exists() or export_path.stat().st_size == 0:
                logger.error(f"Export file was not created or is empty: {export_path}")
                return jsonify({'success': False, 'error': 'Merge produced no output file'}), 500
            
            file_size_mb = export_path.stat().st_size / (1024 * 1024)
            logger.info(f"✓ Export successful: {export_filename} ({file_size_mb:.2f} MB)")
            
            return send_file(
                str(export_path),
                as_attachment=True,
                download_name=export_filename,
                mimetype='video/mp4'
            )
                    
        except subprocess.TimeoutExpired:
            logger.error("FFmpeg timeout - segments took too long to merge")
            if export_path.exists():
                try:
                    export_path.unlink()
                except:
                    pass
            return jsonify({'success': False, 'error': 'Merge timeout - segments too large'}), 500
        except Exception as e:
            logger.error(f"FFmpeg merge error: {str(e)}", exc_info=True)
            if export_path.exists():
                try:
                    export_path.unlink()
                except:
                    pass
            return jsonify({'success': False, 'error': f'Export failed: {str(e)}'}), 500


    
    except Exception as e:
        logger.error(f"Quick export error: {str(e)}", exc_info=True)
        return jsonify({'success': False, 'error': f'Export failed: {str(e)[:100]}'}), 500
    finally:
        # Always cleanup concat file
        if concat_file and concat_file.exists():
            try:
                concat_file.unlink()
                logger.debug(f"Cleaned up concat file: {concat_file}")
            except Exception as e:
                logger.warning(f"Failed to cleanup concat file: {e}")

@app.route('/api/validate-camera', methods=['POST'])
@login_required
def validate_camera():
    data = request.json
    rtsp_url = data.get('rtsp_url')
    
    if not rtsp_url:
        return jsonify({'success': False, 'error': 'RTSP URL is required'}), 400
        
    success, result = camera_manager.validate_stream(rtsp_url)
    
    if success:
        return jsonify({'success': True, 'capabilities': result})
    else:
        return jsonify({'success': False, 'error': result})

@app.route('/api/exports')
@login_required
@log_execution_time
def list_exports():
    """List all exported video files"""
    try:
        exports = []
        
        if EXPORTS_PATH.exists():
            for file in sorted(EXPORTS_PATH.glob('*'), key=lambda x: x.stat().st_mtime, reverse=True):
                if file.is_file() and file.suffix.lower() in ['.mp4', '.mkv', '.mov', '.avi', '.ts']:
                    exports.append({
                        'name': file.name,
                        'size': file.stat().st_size,
                        'modified': file.stat().st_mtime
                    })
        
        return jsonify({'exports': exports})
    except Exception as e:
        logger.error(f"Error listing exports: {e}")
        return jsonify({'exports': [], 'error': str(e)}), 500

@app.route('/api/download/<filename>')
@login_required
def download_export(filename):
    """Download exported video"""
    file_path = EXPORTS_PATH / filename
    
    if not file_path.exists():
        return jsonify({'error': 'File not found'}), 404
    
    return send_file(str(file_path), as_attachment=True)

@app.route('/api/failsafe-status', methods=['GET'])
@login_required
@log_execution_time
def get_failsafe_status():
    """Get failsafe monitor status"""
    try:
        status = failsafe_monitor.get_status()
        return jsonify(status)
    except Exception as e:
        logger.error(f"Error getting failsafe status: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/settings', methods=['GET'])
@login_required
def get_settings():
    """Get current settings"""
    settings = db_manager.get_settings()
    return jsonify(settings)

@app.route('/api/settings', methods=['POST'])
@login_required
@log_execution_time
def update_settings():
    """Update settings"""
    try:
        new_settings = request.json
        logger.info(f"Updating settings: {new_settings}")
        
        # Validate settings
        if 'segment_duration' in new_settings:
            new_settings['segment_duration'] = int(new_settings['segment_duration'])
            if new_settings['segment_duration'] < 60:
                return jsonify({'success': False, 'error': 'Segment duration must be at least 60 seconds'}), 400
        
        if 'retention_days' in new_settings:
            new_settings['retention_days'] = int(new_settings['retention_days'])
            if new_settings['retention_days'] < 1:
                return jsonify({'success': False, 'error': 'Retention must be at least 1 day'}), 400
        
        # Save settings to DB
        db_manager.update_settings(new_settings)
        
        # Retrieve full updated settings to propagate
        current_settings = db_manager.get_settings()
        
        # Update recording manager with new settings
        recording_manager.update_settings(current_settings)
        
        return jsonify({'success': True, 'settings': current_settings})
    except Exception as e:
        logger.error(f"Error updating settings: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# Pre-generate offline placeholder to save CPU
offline_placeholder = None

def get_offline_placeholder():
    global offline_placeholder
    if offline_placeholder is None:
        import numpy as np
        placeholder = np.zeros((720, 1280, 3), dtype=np.uint8)
        # Add text indicating camera is offline
        cv2.putText(placeholder, 'Camera Offline', (440, 360), 
                   cv2.FONT_HERSHEY_SIMPLEX, 2, (100, 100, 100), 3)
        cv2.putText(placeholder, 'Connecting...', (480, 420), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (80, 80, 80), 2)
        ret, buffer = cv2.imencode('.jpg', placeholder, [cv2.IMWRITE_JPEG_QUALITY, 60])
        if ret:
            offline_placeholder = (b'--frame\r\n'
                                   b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
    return offline_placeholder

@app.route('/stream/<camera_id>')
@login_required
def video_stream(camera_id):
    """Live video stream endpoint with timeout"""
    
    # Check if camera is connected/has frames first
    # We try to wait briefly for a frame if one isn't immediately available
    frame = camera_manager.get_frame(camera_id)
    if frame is None:
        # Wait up to 2 seconds for a frame (helps during startup)
        for _ in range(20):
            time.sleep(0.1)
            frame = camera_manager.get_frame(camera_id)
            if frame is not None:
                break
    
    # If still no frame, return error so frontend handles it
    if frame is None:
        return Response("Camera offline or not ready", status=503)

    def generate():
        no_frame_count = 0
        
        while True:
            frame = camera_manager.get_frame(camera_id)
            if frame is not None:
                no_frame_count = 0
                # Use slightly lower JPEG quality for live stream to save bandwidth/CPU
                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                if ret:
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
            else:
                no_frame_count += 1
                # If no frames for 5 seconds, close stream
                if no_frame_count >= 125: # 125 * 0.04s = 5s
                    break
            
            time.sleep(0.04)  # Cap at ~25 fps to reduce CPU load
    
    return Response(generate(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/cameras/<camera_id>/status')
@login_required
def get_camera_status(camera_id):
    """Get the connection status of a camera"""
    status = camera_manager.get_connection_status(camera_id)
    is_connected = camera_manager.is_connected(camera_id)
    is_streaming = camera_manager.is_streaming(camera_id)
    
    return jsonify({
        'camera_id': camera_id,
        'status': status,
        'connected': is_connected,
        'streaming': is_streaming
    })

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    # logger.debug('Client connected') 
    emit('connection_response', {'status': 'connected'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    pass

@socketio.on('request_frame')
def handle_frame_request(data):
    """Handle frame request for specific camera"""
    camera_id = data.get('camera_id')
    frame = camera_manager.get_frame(camera_id)
    
    if frame is not None:
        ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ret:
            emit('frame_data', {
                'camera_id': camera_id,
                'frame': buffer.tobytes().hex()
            })

def auto_start_cameras():
    """Automatically start streaming and recording for all cameras on server startup
    Uses staggered startup to reduce initial CPU/network load"""
    logger.info("Auto-starting cameras...")
    
    cameras = db_manager.get_cameras()
    
    if not cameras:
        logger.info("No cameras configured. Waiting for camera to be added.")
        return
    
    logger.info(f"Found {len(cameras)} camera(s) to start")
    
    for i, camera in enumerate(cameras):
        camera_id = camera['id']
        camera_name = camera['name']
        rtsp_url = camera['rtsp_url']
        
        logger.info(f"Processing camera {i+1}/{len(cameras)}: {camera_name} ({camera_id})")
        
        # Start streaming (in background thread, won't block)
        try:
            if not camera_manager.is_streaming(camera_id):
                success = camera_manager.start_stream(camera_id, rtsp_url)
                if success:
                    db_manager.update_camera_status(camera_id, streaming=True)
                    logger.info(f"✓ Started streaming for {camera_name}")
                else:
                    logger.warning(f"Failed to auto-start stream for {camera_name}")
            else:
                logger.info(f"Already streaming: {camera_name}")
        except Exception as e:
            logger.error(f"Error starting stream for {camera_name}: {e}")
        
        # Start recording (in background thread, won't block)
        try:
            success = recording_manager.start_recording(camera_id, rtsp_url)
            if success:
                db_manager.update_camera_status(camera_id, recording=True)
                logger.info(f"✓ Started recording for {camera_name}")
            else:
                logger.warning(f"Failed to auto-start recording for {camera_name}")
        except Exception as e:
            logger.error(f"Error starting recording for {camera_name}: {e}")
        
        # Staggered startup - wait a bit between cameras to reduce initial load
        # This helps when cameras are offline to avoid overwhelming the system
        if i < len(cameras) - 1:
            time.sleep(2)  # 2 second delay between camera startups
    
    logger.info(f"Auto-start complete: {len(cameras)} camera(s) processed")

if __name__ == '__main__':
    logger.info("=" * 60)
    logger.info("NVR System Starting...")
    logger.info("=" * 60)
    logger.info(f"Recordings Path: {RECORDINGS_PATH.absolute()}")
    logger.info(f"Exports Path: {EXPORTS_PATH.absolute()}")
    
    # Start auto-startup of cameras in a separate thread to not block server start
    threading.Thread(target=auto_start_cameras, daemon=True).start()
    
    # Start failsafe monitoring system
    logger.info("Starting Failsafe Monitor...")
    failsafe_monitor.start()
    logger.info("✓ Failsafe Monitor is active")
    
    # Start SocketIO server
    print("Starting NVR System...")
    print("Access the web interface at: http://localhost:5000")
    print("Or from network: http://192.168.0.197:5000")
    print("Press Ctrl+C to stop")
    print()
    
    socketio.run(app, host='0.0.0.0', port=5000, debug=False)


