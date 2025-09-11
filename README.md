# Qlastic Log Viewer

A modern, responsive web-based log viewer built with Flask that can discover, display, stream, and search through log files across an entire directory structure.

## Features

- 🔍 **Advanced Grep Search** - Search through log files with context lines
- 📁 **Recursive Directory Discovery** - Automatically finds all `.log` and `.log.gz` files in subdirectories
- 📺 **Real-time Streaming** - Live tailing of log files
- 🌙 **Dark Mode Support** - Modern UI with light/dark theme toggle
- 📱 **Responsive Design** - Works on desktop and mobile devices
- 🗜️ **Compressed File Support** - Handles both regular and gzipped log files
- 🎨 **Syntax Highlighting** - Color-coded file types and search results

## Quick Start

### Development Setup

1. **Clone and setup**:
   ```bash
   git clone <your-repo-url>
   cd qlastic
   ./run_dev.sh setup
   ```

2. **Run the application**:
   ```bash
   # Recommended: Run with Gunicorn (production-like development)
   ./run_dev.sh gunicorn

   # Alternative: Run with Flask (traditional development)
   ./run_dev.sh flask
   ```

3. **Access the application**:
   - Open your browser to: `http://127.0.0.1:8080`
   - The app will automatically discover log files in the configured directory

### Configuration

Edit `config.ini` to customize:
```ini
[app]
APP_NAME = your_app_name
APP_DIR = needed to locate venv
LOG_DIR = /path/to/your/log/directory
PORT = 8080
```

## Development Commands

The `run_dev.sh` script provides convenient commands:

```bash
./run_dev.sh setup       # Initial setup (venv + dependencies)
./run_dev.sh gunicorn    # Run with Gunicorn (recommended)
./run_dev.sh flask       # Run with Flask (traditional)
./run_dev.sh install     # Update dependencies
./run_dev.sh help        # Show all available commands
```

## Production Deployment

For production deployment on RHEL Linux, see [RHEL_DEPLOYMENT.md](RHEL_DEPLOYMENT.md).

## Requirements

- Python 3.8+
- Flask 2.3+
- Gunicorn 21.2+
- System tools: `grep`, `gunzip`, `tail`

## Architecture

- **Backend**: Flask web framework with Gunicorn WSGI server
- **Frontend**: HTML5, CSS3, JavaScript with responsive design
- **File Processing**: Python subprocess for shell commands
- **Real-time Features**: Server-Sent Events (SSE) for streaming

## Cross-Platform Compatibility

- ✅ **macOS**: Full support (development)
- ✅ **Linux (RHEL)**: Full support (production)
- Uses `gunzip -c` for reliable cross-platform gzip handling

## Contributing

1. Use `./run_dev.sh gunicorn` for development
2. Test on both macOS and Linux environments
3. Follow the existing code style and patterns
