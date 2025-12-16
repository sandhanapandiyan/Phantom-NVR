#!/bin/bash

# NVR System Installation Script for Raspberry Pi
# This script installs all necessary dependencies

echo "======================================"
echo "NVR System - Installation Script"
echo "======================================"
echo ""

# Update system
echo "Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install FFmpeg
echo "Installing FFmpeg..."
sudo apt install -y ffmpeg

# Install Python dependencies
echo "Installing Python development tools..."
sudo apt install -y python3-pip python3-dev

# Install OpenCV dependencies
echo "Installing OpenCV dependencies..."
sudo apt install -y libatlas-base-dev libjasper-dev libqtgui4 libqt4-test libhdf5-dev libhdf5-serial-dev

# Install additional libraries
echo "Installing additional libraries..."
sudo apt install -y libharfbuzz0b libwebp6 libtiff5 libjasper1 libilmbase23 libopenexr23 libgstreamer1.0-0 libavcodec58 libavformat58 libswscale5

# Install Python packages
echo "Installing Python packages..."
pip3 install -r requirements.txt

echo ""
echo "======================================"
echo "Installation Complete!"
echo "======================================"
echo ""
echo "To start the NVR system, run:"
echo "  python3 app.py"
echo ""
echo "Access the web interface at:"
echo "  http://localhost:5000"
echo ""
