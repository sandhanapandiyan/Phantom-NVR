#!/bin/bash
# NVR System - Service Management Script
# Run with: ./install_service.sh install|start|stop|status|logs

set -e

SERVICE_FILE="nvr.service"
SERVICE_NAME="nvr"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

setup_environment() {
    echo "Setting up Python environment..."
    
    # Check if venv exists
    if [ ! -d "$SCRIPT_DIR/venv" ]; then
        print_warning "Virtual environment not found. Creating..."
        python3 -m venv "$SCRIPT_DIR/venv"
        print_status "Created virtual environment"
    else
        print_status "Virtual environment already exists"
    fi
    
    # Install dependencies
    if [ -f "$SCRIPT_DIR/requirements.txt" ]; then
        echo "Installing dependencies..."
        "$SCRIPT_DIR/venv/bin/pip" install --upgrade pip
        "$SCRIPT_DIR/venv/bin/pip" install -r "$SCRIPT_DIR/requirements.txt"
        print_status "Dependencies installed"
    else
        print_warning "requirements.txt not found. Skipping dependency install."
    fi
}

install_service() {
    setup_environment
    
    echo "Installing NVR System as a service..."
    
    # Copy service file to systemd
    sudo cp "$SCRIPT_DIR/$SERVICE_FILE" /etc/systemd/system/$SERVICE_NAME.service
    print_status "Service file copied to /etc/systemd/system/"
    
    # Reload systemd
    sudo systemctl daemon-reload
    print_status "Systemd daemon reloaded"
    
    # Enable service to start on boot
    sudo systemctl enable $SERVICE_NAME
    print_status "Service enabled for auto-start on boot"
    
    # Start the service
    sudo systemctl start $SERVICE_NAME
    print_status "Service started"
    
    echo ""
    echo "NVR System is now installed and running!"
    echo "Access the web interface at: http://localhost:5000"
    echo ""
    echo "Useful commands:"
    echo "  ./install_service.sh status  - Check service status"
    echo "  ./install_service.sh logs    - View live logs"
    echo "  ./install_service.sh stop    - Stop the service"
    echo "  ./install_service.sh start   - Start the service"
}

uninstall_service() {
    echo "Uninstalling NVR System service..."
    
    # Stop the service
    sudo systemctl stop $SERVICE_NAME || true
    print_status "Service stopped"
    
    # Disable the service
    sudo systemctl disable $SERVICE_NAME || true
    print_status "Service disabled"
    
    # Remove service file
    sudo rm -f /etc/systemd/system/$SERVICE_NAME.service
    print_status "Service file removed"
    
    # Reload systemd
    sudo systemctl daemon-reload
    print_status "Systemd daemon reloaded"
    
    echo ""
    echo "NVR System service has been uninstalled."
}

start_service() {
    sudo systemctl start $SERVICE_NAME
    print_status "NVR System started"
    sudo systemctl status $SERVICE_NAME --no-pager
}

stop_service() {
    sudo systemctl stop $SERVICE_NAME
    print_status "NVR System stopped"
}

restart_service() {
    sudo systemctl restart $SERVICE_NAME
    print_status "NVR System restarted"
    sudo systemctl status $SERVICE_NAME --no-pager
}

status_service() {
    sudo systemctl status $SERVICE_NAME --no-pager
}

show_logs() {
    echo "Showing live logs (Press Ctrl+C to exit)..."
    sudo journalctl -u $SERVICE_NAME -f
}

# Main
case "$1" in
    install)
        install_service
        ;;
    uninstall)
        uninstall_service
        ;;
    start)
        start_service
        ;;
    stop)
        stop_service
        ;;
    restart)
        restart_service
        ;;
    status)
        status_service
        ;;
    logs)
        show_logs
        ;;
    *)
        echo "NVR System - Service Management"
        echo ""
        echo "Usage: $0 {install|uninstall|start|stop|restart|status|logs}"
        echo ""
        echo "Commands:"
        echo "  install   - Install NVR as a system service (auto-starts on boot)"
        echo "  uninstall - Uninstall the system service"
        echo "  start     - Start the NVR service"
        echo "  stop      - Stop the NVR service"
        echo "  restart   - Restart the NVR service"
        echo "  status    - Show service status"
        echo "  logs      - Show live logs"
        exit 1
        ;;
esac
