import sqlite3
import json
import threading
from pathlib import Path
from datetime import datetime

# Database path
DB_PATH = Path('data/nvr.db')
DB_PATH.parent.mkdir(exist_ok=True)

class DatabaseManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(DatabaseManager, cls).__new__(cls)
                    cls._instance._init_db()
        return cls._instance

    def _get_connection(self):
        """Get a database connection"""
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Initialize database schema"""
        conn = self._get_connection()
        c = conn.cursor()
        
        # Cameras table
        c.execute('''
            CREATE TABLE IF NOT EXISTS cameras (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                rtsp_url TEXT NOT NULL,
                type TEXT DEFAULT 'rtsp',
                recording BOOLEAN DEFAULT 0,
                streaming BOOLEAN DEFAULT 0,
                added_at TEXT
            )
        ''')
        
        # Settings table (key-value store for simplicity)
        c.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        
        # Recordings table (metadata)
        c.execute('''
            CREATE TABLE IF NOT EXISTS recordings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                camera_id TEXT,
                filename TEXT,
                timestamp TEXT,
                start_time TEXT,
                duration REAL,
                size INTEGER,
                FOREIGN KEY(camera_id) REFERENCES cameras(id)
            )
        ''')

        # Users table
        c.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        ''')
        
        # Index for faster queries
        c.execute('CREATE INDEX IF NOT EXISTS idx_recordings_camera_date ON recordings (camera_id, start_time)')
        
        # Initialize default settings if empty
        c.execute('SELECT count(*) FROM settings')
        if c.fetchone()[0] == 0:
            default_settings = {
                'segment_duration': '60',
                'video_format': 'mp4',
                'retention_days': '7',
                'video_codec': 'copy',
                'audio_codec': 'copy',
                'audio_bitrate': '128k'
            }
            for k, v in default_settings.items():
                c.execute('INSERT INTO settings (key, value) VALUES (?, ?)', (k, v))
        
        # Create default admin user if not exists
        c.execute('SELECT count(*) FROM users')
        if c.fetchone()[0] == 0:
            from werkzeug.security import generate_password_hash
            default_pass = generate_password_hash('admin')
            c.execute('INSERT INTO users (id, username, password) VALUES (?, ?, ?)', 
                     ('1', 'admin', default_pass))
        
        conn.commit()
        conn.close()

    # --- Camera Operations ---
    def get_cameras(self):
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('SELECT * FROM cameras')
        cameras = [dict(row) for row in c.fetchall()]
        
        # Convert boolean fields
        for cam in cameras:
            cam['recording'] = bool(cam['recording'])
            cam['streaming'] = bool(cam['streaming'])
            
        conn.close()
        return cameras

    def add_camera(self, camera):
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('''
            INSERT INTO cameras (id, name, rtsp_url, type, recording, streaming, added_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            camera['id'], 
            camera['name'], 
            camera['rtsp_url'], 
            camera.get('type', 'rtsp'),
            camera.get('recording', False),
            camera.get('streaming', False),
            camera.get('added_at', datetime.now().isoformat())
        ))
        conn.commit()
        conn.close()

    def get_camera(self, camera_id):
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('SELECT * FROM cameras WHERE id = ?', (camera_id,))
        row = c.fetchone()
        conn.close()
        
        if row:
            cam = dict(row)
            cam['recording'] = bool(cam['recording'])
            cam['streaming'] = bool(cam['streaming'])
            return cam
        return None

    def delete_camera(self, camera_id):
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('DELETE FROM cameras WHERE id = ?', (camera_id,))
        # Also clean up recordings metadata
        c.execute('DELETE FROM recordings WHERE camera_id = ?', (camera_id,))
        conn.commit()
        conn.close()

    def update_camera_status(self, camera_id, streaming=None, recording=None):
        conn = self._get_connection()
        c = conn.cursor()
        
        if streaming is not None:
            c.execute('UPDATE cameras SET streaming = ? WHERE id = ?', (streaming, camera_id))
        
        if recording is not None:
            c.execute('UPDATE cameras SET recording = ? WHERE id = ?', (recording, camera_id))
            
        conn.commit()
        conn.close()

    # --- Settings Operations ---
    def get_settings(self):
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('SELECT * FROM settings')
        rows = c.fetchall()
        settings = {}
        for row in rows:
            # Try to convert to int if possible
            try:
                if row['key'] in ['segment_duration', 'retention_days']:
                    settings[row['key']] = int(row['value'])
                else:
                    settings[row['key']] = row['value']
            except:
                settings[row['key']] = row['value']
        conn.close()
        return settings

    def update_settings(self, new_settings):
        conn = self._get_connection()
        c = conn.cursor()
        for k, v in new_settings.items():
            c.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', (k, str(v)))
        conn.commit()
        conn.close()

    # --- Recording Metadata Operations ---
    def add_recording(self, recording_data):
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('''
            INSERT INTO recordings (camera_id, filename, timestamp, start_time, duration, size)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            recording_data['camera_id'],
            recording_data['filename'],
            recording_data['timestamp'],
            recording_data['start_time'],
            recording_data['duration'],
            recording_data['size']
        ))
        conn.commit()
        conn.close()

    def get_recordings(self, camera_id):
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('''
            SELECT * FROM recordings 
            WHERE camera_id = ? 
            ORDER BY start_time DESC
        ''', (camera_id,))
        rows = c.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def get_timeline(self, camera_id, date_str):
        # date_str expected format: 'YYYY-MM-DD'
        conn = self._get_connection()
        c = conn.cursor()
        
        # Like query for the date part of start_time (ISO format YYYY-MM-DDTHH:MM:SS)
        like_pattern = f"{date_str}%"
        
        c.execute('''
            SELECT * FROM recordings 
            WHERE camera_id = ? AND start_time LIKE ?
            ORDER BY start_time ASC
        ''', (camera_id, like_pattern))
        
        rows = c.fetchall()
        conn.close()
        
        segments = [dict(row) for row in rows]
        return {
            'date': date_str,
            'segments': segments
        }

    def delete_old_recordings_metadata(self, camera_id, cutoff_date):
        """Delete metadata older than cutoff date"""
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('DELETE FROM recordings WHERE camera_id = ? AND start_time < ?', (camera_id, cutoff_date.isoformat()))
        conn.commit()
        conn.close()

    def delete_recording_metadata(self, filename):
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('DELETE FROM recordings WHERE filename = ?', (filename,))
        conn.commit()
        conn.close()

    # --- User Operations ---
    def get_user_by_id(self, user_id):
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        row = c.fetchone()
        conn.close()
        return dict(row) if row else None

    def get_user_by_username(self, username):
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('SELECT * FROM users WHERE username = ?', (username,))
        row = c.fetchone()
        conn.close()
        return dict(row) if row else None

