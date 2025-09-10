import os
import subprocess
import configparser
from flask import Flask, render_template, request, Response, redirect, Blueprint, jsonify

# Load configuration
config = configparser.ConfigParser()
config.read('config.ini')

# Configurable variables - read from config.ini, with environment variable overrides
APP_NAME = os.environ.get('APP_NAME', config.get('app', 'APP_NAME', fallback='default'))
LOG_DIR = os.environ.get('LOG_DIR', config.get('app', 'LOG_DIR', fallback='/tmp'))
PORT = int(os.environ.get('PORT', config.get('app', 'PORT', fallback='5000')))

app = Flask(__name__)

# Create Blueprint with dynamic prefix
bp = Blueprint('main', __name__, url_prefix=f'/{APP_NAME}')

@app.route('/')
def redirect_to_app():
    return redirect(f'/{APP_NAME}/')

@bp.route('/')
@bp.route('')
def index():
    if not os.path.exists(LOG_DIR):
        return f"Log directory {LOG_DIR} does not exist. Please check the path."
    files = [f for f in os.listdir(LOG_DIR) if f.endswith('.log') or f.endswith('.log.gz')]
    return render_template('index.html', files=files, app_name=APP_NAME)

@bp.route('/stream/<filename>')
def stream(filename):
    filepath = os.path.join(LOG_DIR, filename)
    if not os.path.exists(filepath):
        return f"File {filename} not found.", 404
    
    def generate():
        if filename.endswith('.gz'):
            # For archived logs, just output the content (no real-time)
            cmd = ['zcat', filepath]
        else:
            # For current logs, tail -f for real-time
            cmd = ['tail', '-f', filepath]
        
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
            for line in proc.stdout:
                yield f"data: {line.strip()}\n\n"
    
    return Response(generate(), mimetype='text/event-stream')

@bp.route('/view/<filename>')
def view(filename):
    filepath = os.path.join(LOG_DIR, filename)
    if not os.path.exists(filepath):
        return f"File {filename} not found.", 404
    
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    
    if is_ajax:
        html = render_template('stream_partial.html', filename=filename, app_name=APP_NAME)
        return jsonify({'html': html})
    else:
        return render_template('stream.html', filename=filename, app_name=APP_NAME)

@bp.route('/grep_selected', methods=['POST'])
def grep_selected():
    if not os.path.exists(LOG_DIR):
        return f"Log directory {LOG_DIR} does not exist. Please check the path."
    
    pattern = request.form['pattern']
    max_results = request.form.get('max_results')
    before = int(request.form.get('before', 0))
    after = int(request.form.get('after', 0))
    case_insensitive = request.form.get('case_insensitive')
    selected_files = request.form.getlist('files')
    
    if not selected_files:
        return "No files selected.", 400
    
    # Get all log files
    all_files = [os.path.join(LOG_DIR, f) for f in os.listdir(LOG_DIR) if f.endswith('.log') or f.endswith('.log.gz')]
    selected_file_paths = [os.path.join(LOG_DIR, f) for f in selected_files if os.path.join(LOG_DIR, f) in all_files]
    
    if not selected_file_paths:
        return "Selected files not found.", 404
    
    # Separate .log and .gz files
    log_files = [f for f in selected_file_paths if not f.endswith('.gz')]
    gz_files = [f for f in selected_file_paths if f.endswith('.gz')]
    
    output = ""
    
    # Function to run grep
    def run_grep(files, is_gz=False):
        if not files:
            return ""
        if is_gz:
            # For .gz files, use zcat | grep
            zcat_cmd = ['zcat'] + files
            grep_cmd = ['grep', '-H']
            if case_insensitive:
                grep_cmd.append('-i')
            if before > 0:
                grep_cmd.extend(['-B', str(before)])
            if after > 0:
                grep_cmd.extend(['-A', str(after)])
            if max_results:
                grep_cmd.extend(['--max-count', str(max_results)])
            grep_cmd.append(pattern)
            
            zcat_proc = subprocess.Popen(zcat_cmd, stdout=subprocess.PIPE, text=True)
            result = subprocess.run(grep_cmd, stdin=zcat_proc.stdout, capture_output=True, text=True)
            zcat_proc.stdout.close()
            return result.stdout
        else:
            # For .log files
            cmd = ['grep', '-H']
            if case_insensitive:
                cmd.append('-i')
            if before > 0:
                cmd.extend(['-B', str(before)])
            if after > 0:
                cmd.extend(['-A', str(after)])
            if max_results:
                cmd.extend(['--max-count', str(max_results)])
            cmd.append(pattern)
            cmd.extend(files)
            result = subprocess.run(cmd, capture_output=True, text=True)
            return result.stdout
    
    # Run for .log files
    output += run_grep(log_files, is_gz=False)
    
    # Run for .gz files
    output += run_grep(gz_files, is_gz=True)
    
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    
    if is_ajax:
        html = render_template('grep_results_partial.html', results=output, pattern=pattern, selected_files=selected_files, app_name=APP_NAME)
        return jsonify({'html': html})
    else:
        return render_template('grep_selected.html', results=output, pattern=pattern, selected_files=selected_files, app_name=APP_NAME)

@bp.route('/grep/<filename>', methods=['GET', 'POST'])
def grep(filename):
    filepath = os.path.join(LOG_DIR, filename)
    if not os.path.exists(filepath):
        return f"File {filename} not found.", 404
    
    if request.method == 'POST':
        pattern = request.form['pattern']
        max_results = request.form.get('max_results')
        before = int(request.form.get('before', 0))
        after = int(request.form.get('after', 0))
        
        case_insensitive = request.form.get('case_insensitive')
        
        cmd = []
        if filename.endswith('.gz'):
            # Use zcat | grep for .gz files
            zcat_cmd = ['zcat', filepath]
            grep_cmd = ['grep']
            if case_insensitive:
                grep_cmd.append('-i')
            if before > 0:
                grep_cmd.extend(['-B', str(before)])
            if after > 0:
                grep_cmd.extend(['-A', str(after)])
            if max_results:
                grep_cmd.extend(['--max-count', str(max_results)])
            grep_cmd.append(pattern)
            
            zcat_proc = subprocess.Popen(zcat_cmd, stdout=subprocess.PIPE, text=True)
            result = subprocess.run(grep_cmd, stdin=zcat_proc.stdout, capture_output=True, text=True)
            zcat_proc.stdout.close()
            output = result.stdout
        else:
            cmd = ['grep']
            if case_insensitive:
                cmd.append('-i')
            if before > 0:
                cmd.extend(['-B', str(before)])
            if after > 0:
                cmd.extend(['-A', str(after)])
            if max_results:
                cmd.extend(['--max-count', str(max_results)])
            cmd.extend([pattern, filepath])
            result = subprocess.run(cmd, capture_output=True, text=True)
            output = result.stdout
        
        return render_template('grep.html', results=output, filename=filename, pattern=pattern, app_name=APP_NAME)
    
    return render_template('grep_form.html', filename=filename, app_name=APP_NAME)

if __name__ == '__main__':
    app.register_blueprint(bp)
    app.run(host='0.0.0.0', port=PORT, debug=True)
