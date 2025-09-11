# Gunicorn configuration for Qlastic - Optimized for 50 users
import multiprocessing
import os
import configparser

# Read configuration from config.ini
app_config = configparser.ConfigParser()
config_path = os.path.join(os.path.dirname(__file__), 'config.ini')

try:
    app_config.read(config_path)
    # Get values from config.ini
    port = app_config.get('app', 'PORT', fallback='8080')
    app_dir = app_config.get('app', 'APP_DIR', fallback=os.path.dirname(__file__))
except Exception as e:
    print(f"Warning: Could not read config.ini: {e}")
    port = '5000'
    app_dir = os.path.dirname(__file__)

# Server socket
bind = f"0.0.0.0:{port}"
backlog = 2048

# Worker processes - optimized for 50 users
# Use fewer workers to save resources, but enough for concurrent requests
workers = min(4, max(2, multiprocessing.cpu_count() // 2))
worker_class = "sync"
worker_connections = 100  
max_requests = 1000       # Restart worker after 1000 requests to prevent memory leaks
max_requests_jitter = 50
timeout = 30
keepalive = 2

# Logging - optimized for 50 users
loglevel = "info"
accesslog = "-"  # Log to stdout for containerized environments
errorlog = "-"   # Log to stderr for containerized environments

# Process naming
proc_name = "qlastic_prod"  # Changed from dev to prod

# Server mechanics - resource conscious settings
preload_app = False
pidfile = None
user = None
group = None
tmp_upload_dir = None

# Application
wsgi_module = "app:app"
pythonpath = app_dir
