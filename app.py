import os
import subprocess
from flask import Flask, render_template, request, Response, redirect, Blueprint

app = Flask(__name__)

# Configurable variables
APP_NAME = os.environ.get('APP_NAME', 'bip4u')
LOG_DIR = os.environ.get('LOG_DIR', '/Users/alper/Projects/qlastic/.test')  # Default to current working directory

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
    return render_template('stream.html', filename=filename, app_name=APP_NAME)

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
            cmd = ['zgrep']
        else:
            cmd = ['grep']
        
        if case_insensitive:
            cmd.append('-i')
        
        if before > 0:
            cmd.extend(['-B', str(before)])
        if after > 0:
            cmd.extend(['-A', str(after)])
        
        cmd.extend([pattern, filepath])
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        output = result.stdout
        
        if max_results:
            # Limit the number of match groups, preserving full context
            groups = output.split('\n--\n')
            limited_groups = groups[:int(max_results)]
            output = '\n--\n'.join(limited_groups)
        
        return render_template('grep.html', results=output, filename=filename, pattern=pattern, app_name=APP_NAME)
    
    return render_template('grep_form.html', filename=filename, app_name=APP_NAME)

if __name__ == '__main__':
    app.register_blueprint(bp)
    port = int(os.environ.get('PORT', 8080))  # Set default port to 8080, or use PORT env var
    app.run(host='0.0.0.0', port=port, debug=True)
