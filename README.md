# NVR System - Professional Network Video Recorder

A comprehensive NVR (Network Video Recorder) system built with Python Flask, optimized for Raspberry Pi 3B+. Supports RTSP and ONVIF IP cameras with live streaming, continuous recording, timeline-based playback, and video export capabilities.

## 🌟 Features

### Core Functionality
- ✅ **RTSP & ONVIF Support** - Connect to any IP camera with RTSP/ONVIF protocol
- ✅ **Live Streaming** - Real-time video streaming with audio support
- ✅ **Continuous Recording** - Automatic recording with segment rotation (10-minute segments)
- ✅ **Timeline Playback** - Interactive timeline interface for browsing recordings
- ✅ **Video Export** - Export specific time ranges as MP4 files
- ✅ **Multi-Camera Support** - Monitor and record from multiple cameras simultaneously
- ✅ **Audio Recording** - Full audio and video recording support

### User Interface
- 🎨 **Desktop-Style UI** - Professional interface optimized for Android TV
- 🌙 **Dark Theme** - Modern dark theme with glassmorphism effects
- 📱 **Responsive Design** - Works on desktop, tablet, and TV displays
- ⚡ **Real-time Updates** - Live camera feeds with minimal latency
- 🎯 **Intuitive Controls** - Easy-to-use interface for all features

### Performance
- 🚀 **Raspberry Pi Optimized** - Efficient resource usage for Pi 3B+
- 💾 **Automatic Cleanup** - Old recordings automatically deleted (7-day retention)
- 🔄 **Segment Rotation** - Prevents large file sizes with 10-minute segments
- 📊 **System Monitoring** - Real-time status of storage and active cameras

## 📋 Requirements

### Hardware
- Raspberry Pi 3B+ (or better)
- Minimum 16GB SD card (64GB+ recommended for recordings)
- Network connection
- IP cameras with RTSP/ONVIF support

### Software
- Python 3.7+
- FFmpeg (for video processing)
- OpenCV (for video handling)

## 🚀 Installation

### 1. Install System Dependencies

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install FFmpeg
sudo apt install -y ffmpeg

# Install Python dependencies
sudo apt install -y python3-pip python3-dev

# Install OpenCV dependencies
sudo apt install -y libatlas-base-dev libjasper-dev libqtgui4 libqt4-test
```

### 2. Clone or Download Project

```bash
cd ~/Documents
# Project should be in 'nvr design' folder
```

### 3. Install Python Packages

```bash
cd "nvr design"
pip3 install -r requirements.txt
```

### 4. Run the Application

```bash
python3 app.py
```

The application will start on `http://0.0.0.0:5000`

Access it from:
- Local: `http://localhost:5000`
- Network: `http://[raspberry-pi-ip]:5000`

## 📖 Usage Guide

### Adding a Camera

1. Click **"Add Camera"** button
2. Enter camera details:
   - **Name**: Friendly name (e.g., "Front Door")
   - **Type**: RTSP or ONVIF
   - **RTSP URL**: Full RTSP URL with credentials
     - Format: `rtsp://username:password@ip:port/stream`
     - Example: `rtsp://admin:password123@192.168.1.100:554/stream1`
3. Click **"Add Camera"**

### Live Streaming

1. Navigate to **"Live View"**
2. Click **"Start Stream"** on any camera
3. Live video will appear in the camera card
4. Click **"Stop Stream"** to stop

### Recording

1. Click **"Start Recording"** on any camera
2. Recording indicator will appear (red dot)
3. Videos are saved in 10-minute segments
4. Click **"Stop Recording"** to stop

### Playback

1. Navigate to **"Playback"**
2. Select a camera from dropdown
3. Choose a date
4. Timeline will show all recordings for that day
5. Click on any timeline segment to play
6. Use video controls to play/pause/seek

### Exporting Videos

1. In **Playback** view, select camera and date
2. Click **"Export Selection"**
3. Choose start and end times
4. Click **"Export"**
5. Download from **"Exports"** section

## 🔧 Configuration

### Camera URLs

Different cameras use different RTSP URL formats:

**Generic Format:**
```
rtsp://username:password@ip:port/path
```

**Common Examples:**

- **Hikvision**: `rtsp://admin:password@192.168.1.100:554/Streaming/Channels/101`
- **Dahua**: `rtsp://admin:password@192.168.1.100:554/cam/realmonitor?channel=1&subtype=0`
- **Amcrest**: `rtsp://admin:password@192.168.1.100:554/cam/realmonitor?channel=1&subtype=1`
- **Reolink**: `rtsp://admin:password@192.168.1.100:554/h264Preview_01_main`
- **Generic**: `rtsp://admin:password@192.168.1.100:554/stream1`

### Storage Configuration

Recordings are stored in `./recordings/[camera_id]/`

Default settings:
- **Segment Duration**: 10 minutes
- **Retention Period**: 7 days
- **Format**: MP4 (H.264 video, AAC audio)

To change retention period, edit `recording_manager.py`:
```python
self._cleanup_old_recordings(camera_dir, days=7)  # Change 7 to desired days
```

### Performance Tuning for Raspberry Pi

For better performance on Raspberry Pi 3B+:

1. **Limit concurrent cameras**: 2-4 cameras recommended
2. **Use lower resolution streams**: 720p instead of 1080p
3. **Disable unnecessary services**: Free up system resources
4. **Use wired network**: More stable than WiFi
5. **Overclock (optional)**: Improve processing power

## 📁 Project Structure

```
nvr design/
├── app.py                      # Main Flask application
├── camera_manager.py           # Camera streaming logic
├── recording_manager.py        # Recording and storage management
├── playback_manager.py         # Playback and export functionality
├── requirements.txt            # Python dependencies
├── config/
│   └── cameras.json           # Camera configurations (auto-generated)
├── recordings/                # Recorded videos (auto-generated)
│   └── [camera_id]/
│       ├── YYYYMMDD_HHMMSS.mp4
│       └── YYYYMMDD_HHMMSS.json
├── exports/                   # Exported videos (auto-generated)
├── templates/
│   └── index.html            # Main HTML template
└── static/
    ├── css/
    │   └── style.css         # Styles
    └── js/
        └── app.js            # Frontend JavaScript
```

## 🛠️ Troubleshooting

### Camera Won't Connect

1. **Check RTSP URL**: Verify credentials and IP address
2. **Test with VLC**: Open RTSP URL in VLC Media Player
3. **Check network**: Ensure camera is on same network
4. **Firewall**: Check if port 554 is accessible

### Recording Not Working

1. **Check FFmpeg**: Run `ffmpeg -version` to verify installation
2. **Check permissions**: Ensure write access to recordings folder
3. **Check storage**: Ensure sufficient disk space
4. **Check logs**: Look for error messages in terminal

### Poor Performance

1. **Reduce camera count**: Limit to 2-4 cameras on Pi 3B+
2. **Lower resolution**: Use 720p instead of 1080p
3. **Close other apps**: Free up system resources
4. **Check CPU usage**: Run `top` to monitor

### Stream Lag

1. **Use wired connection**: More stable than WiFi
2. **Reduce buffer**: Already optimized in code
3. **Check network bandwidth**: Ensure sufficient bandwidth
4. **Use substream**: Many cameras offer lower-quality substreams

## 🔐 Security Recommendations

1. **Change default credentials**: Update camera passwords
2. **Use strong passwords**: For both cameras and NVR
3. **Network isolation**: Put cameras on separate VLAN
4. **HTTPS**: Use reverse proxy (nginx) with SSL
5. **Firewall**: Restrict access to trusted IPs
6. **Regular updates**: Keep system and packages updated

## 🚀 Running as Service

To run NVR system automatically on boot:

1. Create systemd service file:

```bash
sudo nano /etc/systemd/system/nvr.service
```

2. Add content:

```ini
[Unit]
Description=NVR System
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/sandhanapandiyan/Documents/nvr design
ExecStart=/usr/bin/python3 /home/sandhanapandiyan/Documents/nvr design/app.py
Restart=always

[Install]
WantedBy=multi-user.target
```

3. Enable and start:

```bash
sudo systemctl enable nvr.service
sudo systemctl start nvr.service
```

## 📊 System Requirements

### Minimum
- Raspberry Pi 3B+
- 1GB RAM
- 16GB storage
- 2 cameras @ 720p

### Recommended
- Raspberry Pi 4 (4GB)
- 64GB+ storage
- 4 cameras @ 1080p
- Wired network connection

## 🎯 Future Enhancements

Potential features for future versions:
- Motion detection
- Email/push notifications
- Mobile app
- Cloud backup
- AI object detection
- PTZ camera control
- Multi-user support
- HTTPS support

## 📝 License

This project is provided as-is for personal and educational use.

## 🤝 Support

For issues or questions:
1. Check troubleshooting section
2. Verify camera compatibility
3. Test RTSP URL with VLC
4. Check system logs

## 🙏 Credits

Built with:
- Flask - Web framework
- OpenCV - Video processing
- FFmpeg - Media handling
- Socket.IO - Real-time communication

---

**Made with ❤️ for home security and surveillance**
