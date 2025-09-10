#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check if virtual environment is activated
is_venv_activated() {
    if [[ "$VIRTUAL_ENV" != "" ]]; then
        return 0
    else
        return 1
    fi
}

# Function to find the highest Python version available
find_python_version() {
    # Try Python versions from highest to lowest
    for version in 12 11 10 9 8; do
        if command -v "python3.${version}" &> /dev/null; then
            echo "python3.${version}"
            return 0
        fi
    done

    # Fallback to python3 if no specific version found
    if command -v python3 &> /dev/null; then
        echo "python3"
        return 0
    fi

    print_error "No Python 3 installation found!"
    exit 1
}

# Function to check if requirements are installed
check_requirements() {
    local python_cmd=$1
    print_status "Checking if requirements are installed..."

    # Read requirements.txt and check each package
    local missing_packages=()

    while IFS='=' read -r package version; do
        # Skip empty lines and comments
        [[ -z "$package" || "$package" =~ ^[[:space:]]*# ]] && continue

        # Extract package name (remove version specifiers and comments)
        package_name=$(echo "$package" | sed 's/[>=<].*//' | tr -d '[:space:]')

        # Skip if package name is empty
        [[ -z "$package_name" ]] && continue

        # Check if package can be imported
        if ! $python_cmd -c "import $package_name" 2>/dev/null; then
            missing_packages+=("$package_name")
        fi
    done < requirements.txt

    if [[ ${#missing_packages[@]} -eq 0 ]]; then
        print_status "All requirements are already installed."
        return 0
    else
        print_warning "Missing packages: ${missing_packages[*]}"
        print_warning "Installing requirements from requirements.txt..."
        return 1
    fi
}

# Main script
print_status "Starting Qlastic application..."

# Check if virtual environment is activated
if is_venv_activated; then
    print_status "Virtual environment is already activated: $VIRTUAL_ENV"
else
    print_warning "Virtual environment not activated."

    # Check if .venv directory exists
    if [[ ! -d ".venv" ]]; then
        print_warning ".venv directory not found. Creating virtual environment..."
        python3 -m venv .venv
        if [[ $? -ne 0 ]]; then
            print_error "Failed to create virtual environment!"
            exit 1
        fi
        print_status "Virtual environment created successfully."
    fi

    # Activate virtual environment
    print_status "Activating virtual environment..."
    source .venv/bin/activate
    if [[ $? -ne 0 ]]; then
        print_error "Failed to activate virtual environment!"
        exit 1
    fi
    print_status "Virtual environment activated: $VIRTUAL_ENV"
fi

# Find the highest Python version available
PYTHON_CMD=$(find_python_version)
print_status "Using Python: $($PYTHON_CMD --version)"

# Check if requirements.txt exists
if [[ ! -f "requirements.txt" ]]; then
    print_error "requirements.txt not found!"
    exit 1
fi

# Check and install requirements if needed
if ! check_requirements "$PYTHON_CMD"; then
    print_status "Installing requirements from requirements.txt..."
    pip install -r requirements.txt
    if [[ $? -ne 0 ]]; then
        print_error "Failed to install requirements!"
        exit 1
    fi
    print_status "Requirements installed successfully."
fi

# Check if config.ini exists
if [[ ! -f "config.ini" ]]; then
    if [[ -f "config.ini.example" ]]; then
        print_warning "config.ini not found. Copying from config.ini.example..."
        cp config.ini.example config.ini
        print_status "config.ini created. You may want to edit it for your configuration."
    else
        print_error "Neither config.ini nor config.ini.example found!"
        exit 1
    fi
fi

# Run the application
print_status "Starting the Flask application..."
print_status "Application will be available at: http://localhost:$(grep 'PORT' config.ini | cut -d'=' -f2 | tr -d ' ')"

# Run the app
$PYTHON_CMD app.py

print_status "Application stopped."
