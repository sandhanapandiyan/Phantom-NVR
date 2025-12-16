import json
import sqlite3
from pathlib import Path
from database import DatabaseManager, DB_PATH
from datetime import datetime

def migrate():
    print("Starting migration to SQLite...")
    
    # Initialize DB (creates tables)
    db = DatabaseManager()
    
    # 1. Migrate Cameras
    cameras_file = Path('config/cameras.json')
    if cameras_file.exists():
        print(f"Migrating cameras from {cameras_file}...")
        try:
            with open(cameras_file, 'r') as f:
                cameras = json.load(f)
                
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            
            for cam in cameras:
                # Check if exists
                c.execute('SELECT 1 FROM cameras WHERE id = ?', (cam['id'],))
                if not c.fetchone():
                    c.execute('''
                        INSERT INTO cameras (id, name, rtsp_url, type, recording, streaming, added_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        cam['id'], 
                        cam['name'], 
                        cam['rtsp_url'], 
                        cam.get('type', 'rtsp'),
                        cam.get('recording', False),
                        cam.get('streaming', False),
                        cam.get('added_at', datetime.now().isoformat())
                    ))
                    print(f"  Migrated camera: {cam['name']}")
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Error migrating cameras: {e}")

    # 2. Migrate Settings
    settings_file = Path('config/settings.json')
    if settings_file.exists():
        print(f"Migrating settings from {settings_file}...")
        try:
            with open(settings_file, 'r') as f:
                settings = json.load(f)
            
            db.update_settings(settings)
            print("  Settings migrated.")
        except Exception as e:
            print(f"Error migrating settings: {e}")

    # 3. Migrate Recordings Metadata (Optional but good)
    # Scanning all .json files in recordings folders is slow but accurate
    recordings_root = Path('recordings')
    if recordings_root.exists():
        print("Migrating recordings metadata (this might take a while)...")
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        count = 0
        for cam_dir in recordings_root.iterdir():
            if cam_dir.is_dir():
                camera_id = cam_dir.name
                
                # Check if camera exists in DB (orphan check)
                c.execute('SELECT 1 FROM cameras WHERE id = ?', (camera_id,))
                if not c.fetchone():
                    print(f"  Skipping orphan recordings for {camera_id}")
                    continue
                    
                for json_file in cam_dir.glob('*.json'):
                    try:
                        with open(json_file, 'r') as f:
                            meta = json.load(f)
                        
                        # Check exist
                        c.execute('SELECT 1 FROM recordings WHERE filename = ?', (meta['filename'],))
                        if not c.fetchone():
                            c.execute('''
                                INSERT INTO recordings (camera_id, filename, timestamp, start_time, duration, size)
                                VALUES (?, ?, ?, ?, ?, ?)
                            ''', (
                                camera_id,
                                meta['filename'],
                                meta['timestamp'],
                                meta['start_time'],
                                meta.get('duration', 600), # Default 10 min if missing
                                meta.get('size', 0)
                            ))
                            count += 1
                    except Exception as e:
                        print(f"  Warning: Failed to migrate {json_file}: {e}")
        
        conn.commit()
        conn.close()
        print(f"  Migrated {count} recording entries.")

    print("Migration complete.")

if __name__ == "__main__":
    migrate()
