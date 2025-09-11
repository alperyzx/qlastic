# Qlastic Log Viewer

A modern, responsive web-based log viewer built with Flask that can discover, display, stream, and search through log files across an entire directory structure.

## Features

- 🔍 **Advanced Grep Search** - Search through log files with context lines
- 📁 **Recursive Directory Discovery** - Automatically finds all `.log` and `.gz` files in subdirectories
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
   ./run.sh setup
   ```

2. **Run the application**:
   ```bash
   # Recommended: Run with Gunicorn (production-like development)
   ./run.sh gunicorn

   # Alternative: Run with Flask (traditional development)
   ./run.sh flask
   ```

3. **Access the application**:
   - Open your browser to: `http://127.0.0.1:8080`
   - The app will automatically discover log files in the configured directory

### Configuration

Edit `config.ini` to customize:
```ini
[app]
PORT = 8080
APP_DIR = needed to locate venv

APP_NAME_1 = your_app_name_1
LOG_DIR_1 = /path/to/your/app1/log/directory

APP_NAME_2 = your_app_name_2
LOG_DIR_2 = /path/to/your/app2/log/directory

```

## Development Commands

The `run.sh` script provides convenient commands:

```bash
./run.sh setup       # Initial setup (venv + dependencies)
./run.sh gunicorn    # Run with Gunicorn (recommended)
./run.sh flask       # Run with Flask (traditional)
./run.sh install     # Update dependencies
./run.sh help        # Show all available commands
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

1. Use `./run.sh gunicorn` for development
2. Test on both macOS and Linux environments
3. Follow the existing code style and patterns
