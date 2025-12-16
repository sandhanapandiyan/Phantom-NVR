# Quick Start Guide - NVR System

## 🚀 Get Started in 3 Steps

### Step 1: Install Dependencies

Run the installation script:

```bash
cd "/home/sandhanapandiyan/Documents/nvr design"
./install.sh
```

Or install manually:

```bash
# Install system packages
sudo apt update
sudo apt install -y ffmpeg python3-pip

# Install Python packages
pip3 install -r requirements.txt
```

### Step 2: Start the NVR System

```bash
./start.sh
```

Or run directly:

```bash
python3 app.py
```

### Step 3: Access the Web Interface

Open your browser and go to:
- **Local**: http://localhost:5000
- **Network**: http://[your-pi-ip]:5000

## 📹 Add Your First Camera

1. Click **"Add Camera"** button
2. Fill in the details:
   - **Name**: Front Door
   - **Type**: RTSP
   - **RTSP URL**: `rtsp://username:password@192.168.1.100:554/stream1`
3. Click **"Add Camera"**
4. Click **"Start Stream"** to view live
5. Click **"Start Recording"** to record

## 🎯 Common RTSP URL Formats

Replace with your camera's IP, username, and password:

### Hikvision
```
rtsp://admin:password@192.168.1.100:554/Streaming/Channels/101
```

### Dahua / Amcrest
```
rtsp://admin:password@192.168.1.100:554/cam/realmonitor?channel=1&subtype=0
```

### Reolink
```
rtsp://admin:password@192.168.1.100:554/h264Preview_01_main
```

### Generic
```
rtsp://admin:password@192.168.1.100:554/stream1
```

## 🔍 Testing Your RTSP URL

Before adding to NVR, test with VLC:

1. Open VLC Media Player
2. Media → Open Network Stream
3. Paste your RTSP URL
4. Click Play

If it works in VLC, it will work in the NVR!

## 📱 Features Overview

### Live View
- View all cameras in real-time
- Start/stop streaming
- Start/stop recording
- Monitor recording status

### Playback
- Select camera and date
- Interactive timeline showing all recordings
- Click timeline segments to play
- Full video player controls

### Export
- Select time range
- Export as MP4 file
- Download to your device

## ⚙️ Tips for Best Performance

1. **Use wired network** - More stable than WiFi
2. **Limit to 2-4 cameras** on Raspberry Pi 3B+
3. **Use 720p streams** instead of 1080p
4. **Check storage regularly** - Recordings auto-delete after 7 days

## 🛠️ Troubleshooting

### Camera won't connect?
- Verify RTSP URL in VLC first
- Check camera IP address
- Verify username/password
- Ensure camera is on same network

### No video showing?
- Check if stream is started
- Look for error messages in terminal
- Verify FFmpeg is installed: `ffmpeg -version`

### Recording not working?
- Check disk space: `df -h`
- Verify FFmpeg installation
- Check terminal for errors

## 📊 System Status

The sidebar shows:
- **Storage**: Current storage status
- **Active Cameras**: Number of streaming/recording cameras

## 🔐 Security Tips

1. Change default camera passwords
2. Use strong passwords
3. Keep cameras on isolated network
4. Don't expose NVR to internet without VPN

## 📞 Need Help?

Check the full README.md for:
- Detailed installation guide
- Advanced configuration
- Performance tuning
- Running as a service

---

**Enjoy your professional NVR system! 🎉**
