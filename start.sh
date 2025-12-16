#!/bin/bash

# NVR System Startup Script

echo "Starting NVR System..."
echo "Access the web interface at: http://localhost:5000"
echo "Or from network: http://$(hostname -I | awk '{print $1}'):5000"
echo "Press Ctrl+C to stop"
echo ""

cd "$(dirname "$0")"

# Activate virtual environment
source venv/bin/activate

# Run the application
python app.py

