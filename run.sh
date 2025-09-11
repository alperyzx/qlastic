#!/bin/bash

# Qlastic Development Runner Script
# This script provides easy commands to run the application in development mode

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

# Check if virtual environment exists
check_venv() {
    if [ ! -d ".venv" ]; then
        print_warning "Virtual environment not found. Creating one..."
        python3 -m venv .venv
        print_success "Virtual environment created"
    fi

    # Activate virtual environment
    source .venv/bin/activate
    print_info "Virtual environment activated"
}

# Install dependencies
install_deps() {
    print_info "Installing dependencies..."
    pip install -r requirements.txt
    print_success "Dependencies installed"
}

# Run with Gunicorn (development mode)
run_gunicorn() {
    # Get port from config.ini
    port=$(grep 'PORT' config.ini | cut -d'=' -f2 | tr -d ' ')
    # Get local IP address
    local_ip=$(ifconfig | grep "inet " | grep -v 127.0.0.1 | head -1 | awk '{print $2}')
    print_info "Starting application with Gunicorn (development mode)..."
    print_info "Application will be available at: http://0.0.0.0:$port (accessible from network)"
    print_info "Network access: http://$local_ip:$port"
    print_info "Local access: http://localhost:$port"
    print_info "Press Ctrl+C to stop"

    # Run with auto-reload for development
    gunicorn --config gunicorn.conf.py --reload app:app
}


# Show help
show_help() {
    echo "Qlastic Development Runner"
    echo ""
    echo "Usage: $0 [command]"
    echo ""
    echo "Commands:"
    echo "  gunicorn    Run with Gunicorn (recommended for development)"
    echo "  install     Install/update dependencies"
    echo "  setup       Setup virtual environment and install dependencies"
    echo "  help        Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 gunicorn    # Run with Gunicorn"
    echo "  $0 setup       # Initial setup"
}

# Main script logic
case "${1:-help}" in
    "gunicorn")
        check_venv
        run_gunicorn
        ;;
    "install")
        check_venv
        install_deps
        ;;
    "setup")
        check_venv
        install_deps
        print_success "Setup complete! Run '$0 gunicorn' to start the application"
        ;;
    "help"|*)
        show_help
        ;;
esac
