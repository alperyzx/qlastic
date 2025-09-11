import os
import subprocess
import configparser
import re
from flask import Flask, render_template, request, Response, redirect, Blueprint, jsonify
from markupsafe import Markup

# Load configuration
config = configparser.ConfigParser()
config.read('config.ini')

# Configurable variables - read from config.ini, with environment variable overrides
APP_DIR = os.environ.get('APP_DIR', config.get('app', 'APP_DIR', fallback='/Users/alper/Projects/qlastic'))
PORT = int(os.environ.get('PORT', config.get('app', 'PORT', fallback='5000')))

# Application configurations
apps = []
for i in range(1, 10):  # Support up to 9 apps
    try:
        app_name = config.get('app', f'APP_NAME_{i}')
        log_dir = config.get('app', f'LOG_DIR_{i}')
        apps.append({
            'name': app_name,
            'log_dir': log_dir
        })
    except (configparser.NoOptionError, configparser.NoSectionError):
        break

# If no numbered apps found, fall back to single app configuration
if not apps:
    try:
        app_name = config.get('app', 'APP_NAME')
        log_dir = config.get('app', 'LOG_DIR')
        apps.append({
            'name': app_name,
            'log_dir': log_dir
        })
    except (configparser.NoOptionError, configparser.NoSectionError):
        # Default fallback
        apps.append({
            'name': 'fallback',
            'log_dir': '/tmp'
        })

app = Flask(__name__)

# Function to create a blueprint for each application
def create_app_blueprint(app_config):
    app_name = app_config['name']
    log_dir = app_config['log_dir']
    
    bp = Blueprint(app_name, __name__, url_prefix=f'/{app_name}')
    
    # Function to highlight matching patterns in grep results
    def highlight_matches(text, pattern, case_insensitive=False):
        if not pattern or not text:
            return text

        # Escape HTML characters first
        text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

        # Prepare regex flags
        flags = re.MULTILINE
        if case_insensitive:
            flags |= re.IGNORECASE

        try:
            # First, color filenames (everything before the first colon on each line)
            text = re.sub(
                r'^([^:\n]+:)',
                r'<span class="filename">\1</span>',
                text,
                flags=re.MULTILINE
            )

            # Create regex pattern - escape special regex characters but keep word boundaries
            # This handles common grep patterns including regex special characters
            regex_pattern = re.escape(pattern)

            # Replace matches with highlighted version
            highlighted = re.sub(
                f'({regex_pattern})',
                r'<span class="highlight">\1</span>',
                text,
                flags=flags
            )

            return Markup(highlighted)
        except re.error:
            # If regex fails, return original text
            return Markup(text)
    
    @bp.route('/')
    @bp.route('')
    def index():
        if not os.path.exists(log_dir):
            return f"Log directory {log_dir} does not exist. Please check the path."
        
        # Recursively find all log files in log_dir and subdirectories
        files = []
        for root, dirs, filenames in os.walk(log_dir):
            for filename in filenames:
                if filename.endswith('.log') or filename.endswith('.gz'):
                    # Get relative path from log_dir
                    rel_path = os.path.relpath(os.path.join(root, filename), log_dir)
                    files.append(rel_path)
        
        return render_template('index.html', files=files, app_name=app_name)
    
    @bp.route('/stream/<path:filename>')
    def stream(filename):
        filepath = os.path.join(log_dir, filename)
        if not os.path.exists(filepath):
            return f"File {filename} not found.", 404
        
        def generate():
            import time
            start_time = time.time()
            
            if filename.endswith('.gz'):
                # For archived logs, just output the content (no real-time)
                # Use gunzip -c for archived logs (works on both macOS and Linux)
                cmd = ['gunzip', '-c', filepath]
            else:
                # For current logs, tail -f for real-time
                cmd = ['tail', '-f', filepath]
            
            with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
                for line in proc.stdout:
                    # Check if 15 seconds have passed
                    if time.time() - start_time > 15:
                        yield "data: [STREAM TIMEOUT: 15 seconds reached]\n\n"
                        break
                    yield f"data: {line.strip()}\n\n"
        
        return Response(generate(), mimetype='text/event-stream')
    
    @bp.route('/view/<path:filename>')
    def view(filename):
        filepath = os.path.join(log_dir, filename)
        if not os.path.exists(filepath):
            return f"File {filename} not found.", 404
        
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        
        if is_ajax:
            html = render_template('stream_partial.html', filename=filename, app_name=app_name)
            return jsonify({'html': html})
        else:
            return render_template('stream.html', filename=filename, app_name=app_name)
    
    @bp.route('/grep_selected', methods=['POST'])
    def grep_selected():
        if not os.path.exists(log_dir):
            return f"Log directory {log_dir} does not exist. Please check the path."
        
        pattern = request.form['pattern']
        max_results = request.form.get('max_results')
        before = int(request.form.get('before', 0))
        after = int(request.form.get('after', 0))
        case_insensitive = request.form.get('case_insensitive')
        reverse_search = request.form.get('reverse_search')
        selected_files = request.form.getlist('files')
        
        if not selected_files:
            return "No files selected.", 400
        
        # Get all log files recursively
        all_files = []
        for root, dirs, filenames in os.walk(log_dir):
            for filename in filenames:
                if filename.endswith('.log') or filename.endswith('.gz'):
                    rel_path = os.path.relpath(os.path.join(root, filename), log_dir)
                    all_files.append(rel_path)
        
        # Convert selected file names to full paths
        selected_file_paths = []
        for selected_file in selected_files:
            if selected_file in all_files:  # Check if the relative path exists in our list
                full_path = os.path.join(log_dir, selected_file)
                selected_file_paths.append(full_path)
        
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
                # For .gz files, process each file individually to preserve filenames
                all_results = []
                for gz_file in files:
                    if before > 0 or after > 0:
                        # Special handling for context lines to preserve filenames
                        # First, find line numbers of matching lines
                        grep_cmd = ['grep', '-n']  # -n for line numbers
                        if case_insensitive:
                            grep_cmd.append('-i')
                        if max_results:
                            grep_cmd.extend(['--max-count', str(max_results)])
                        grep_cmd.append(pattern)
                        
                        # Build command chain for reverse search
                        if reverse_search:
                            # gunzip -c | tac | grep
                            zcat_cmd = ['gunzip', '-c', gz_file]
                            tac_cmd = ['tac']
                            zcat_proc = subprocess.Popen(zcat_cmd, stdout=subprocess.PIPE, text=True)
                            tac_proc = subprocess.Popen(tac_cmd, stdin=zcat_proc.stdout, stdout=subprocess.PIPE, text=True)
                            result = subprocess.run(grep_cmd, stdin=tac_proc.stdout, capture_output=True, text=True)
                            zcat_proc.stdout.close()
                            tac_proc.stdout.close()
                        else:
                            # Use gunzip -c for .gz files
                            zcat_cmd = ['gunzip', '-c', gz_file]
                            zcat_proc = subprocess.Popen(zcat_cmd, stdout=subprocess.PIPE, text=True)
                            result = subprocess.run(grep_cmd, stdin=zcat_proc.stdout, capture_output=True, text=True)
                            zcat_proc.stdout.close()
                        
                        if result.stdout:
                            # Extract line numbers
                            line_numbers = []
                            for line in result.stdout.strip().split('\n'):
                                if line.strip():
                                    try:
                                        line_num = int(line.split(':')[0])
                                        line_numbers.append(line_num)
                                    except (ValueError, IndexError):
                                        continue
                            
                            if line_numbers:
                                # Get total line count
                                line_count_cmd = ['gunzip', '-c', gz_file]
                                wc_proc = subprocess.Popen(line_count_cmd, stdout=subprocess.PIPE, text=True)
                                wc_result = subprocess.run(['wc', '-l'], stdin=wc_proc.stdout, capture_output=True, text=True)
                                wc_proc.stdout.close()
                                
                                try:
                                    total_lines = int(wc_result.stdout.strip())
                                except ValueError:
                                    total_lines = 0
                                
                                # Extract context lines for each match
                                context_lines = []
                                for line_num in line_numbers:
                                    start_line = max(1, line_num - before)
                                    end_line = min(total_lines, line_num + after)
                                    
                                    # Use sed to extract the range
                                    sed_cmd = ['gunzip', '-c', gz_file]
                                    sed_proc = subprocess.Popen(sed_cmd, stdout=subprocess.PIPE, text=True)
                                    sed_result = subprocess.run(['sed', '-n', f'{start_line},{end_line}p'], 
                                                              stdin=sed_proc.stdout, capture_output=True, text=True)
                                    sed_proc.stdout.close()
                                    
                                    if sed_result.stdout:
                                        lines = sed_result.stdout.strip().split('\n')
                                        current_line_idx = line_num - start_line
                                        
                                        for i, line_content in enumerate(lines):
                                            actual_line_num = start_line + i
                                            if i == current_line_idx:
                                                # This is the matching line
                                                context_lines.append(f'{gz_file}:{actual_line_num}:{line_content}')
                                            elif before > 0 and i < current_line_idx:
                                                # This is a before line
                                                context_lines.append(f'{gz_file}:{actual_line_num}:{line_content}')
                                            elif after > 0 and i > current_line_idx:
                                                # This is an after line
                                                context_lines.append(f'{gz_file}:{actual_line_num}:{line_content}')
                                
                                if context_lines:
                                    all_results.append('\n'.join(context_lines))
                    else:
                        # No context needed, use regular grep
                        grep_cmd = ['grep', '-H']
                        if case_insensitive:
                            grep_cmd.append('-i')
                        if max_results:
                            grep_cmd.extend(['--max-count', str(max_results)])
                        grep_cmd.append(pattern)
                        
                        # Build command chain for reverse search
                        if reverse_search:
                            # For gzipped files with reverse search, use a temporary script
                            import tempfile
                            import os
                            
                            with tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False) as temp_script:
                                temp_script.write(f'#!/bin/bash\ngunzip -c "{gz_file}" | tac | grep -H "$@" /dev/stdin | sed "s|/dev/stdin:|{gz_file}:|g" | sed "s|/dev/stdin-|{gz_file}-|g"\n')
                                temp_script_path = temp_script.name
                            
                            os.chmod(temp_script_path, 0o755)
                            
                            grep_cmd = [temp_script_path]
                            if case_insensitive:
                                grep_cmd.append('-i')
                            if before > 0:
                                grep_cmd.extend(['-B', str(before)])
                            if after > 0:
                                grep_cmd.extend(['-A', str(after)])
                            if max_results:
                                grep_cmd.extend(['--max-count', str(max_results)])
                            grep_cmd.append(pattern)
                            
                            result = subprocess.run(grep_cmd, capture_output=True, text=True)
                            
                            # Clean up temp script
                            os.unlink(temp_script_path)
                        else:
                            # Use gunzip -c for .gz files (works on both macOS and Linux)
                            zcat_cmd = ['gunzip', '-c', gz_file]
                            zcat_proc = subprocess.Popen(zcat_cmd, stdout=subprocess.PIPE, text=True)
                            result = subprocess.run(grep_cmd, stdin=zcat_proc.stdout, capture_output=True, text=True)
                            zcat_proc.stdout.close()
                        
                        # Replace (standard input) with actual filename
                        if result.stdout:
                            # Get just the filename without path for cleaner output
                            filename_only = os.path.basename(gz_file)
                            # Replace (standard input) with the actual filename
                            modified_output = result.stdout.replace('(standard input):', f'{gz_file}:')
                            # Normalize filename prefixes: replace filename- with filename: for consistency
                            modified_output = re.sub(rf'{re.escape(gz_file)}-([^-:]*)', rf'{gz_file}:\1', modified_output)
                            all_results.append(modified_output)
                
                return '\n'.join(all_results)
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
                
                if reverse_search:
                    # For reverse search: use tac and replace filename
                    import tempfile
                    import os
                    
                    # Create a temporary script to handle the reverse search
                    with tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False) as temp_script:
                        temp_script.write(f'#!/bin/bash\n')
                        for file_path in files:
                            temp_script.write(f'tac "{file_path}" | grep -H "$@" /dev/stdin | sed "s|/dev/stdin:|{file_path}:|g" | sed "s|/dev/stdin-|{file_path}-|g"\n')
                        temp_script_path = temp_script.name
                    
                    os.chmod(temp_script_path, 0o755)
                    
                    cmd = [temp_script_path]
                    if case_insensitive:
                        cmd.append('-i')
                    if before > 0:
                        cmd.extend(['-B', str(before)])
                    if after > 0:
                        cmd.extend(['-A', str(after)])
                    if max_results:
                        cmd.extend(['--max-count', str(max_results)])
                    cmd.append(pattern)
                    
                    result = subprocess.run(cmd, capture_output=True, text=True)
                    
                    # Clean up temp script
                    os.unlink(temp_script_path)
                else:
                    cmd.extend(files)
                    result = subprocess.run(cmd, capture_output=True, text=True)
                
                # Normalize filename prefixes: replace filename- with filename: for consistency
                output = result.stdout
                for file_path in files:
                    output = re.sub(rf'{re.escape(file_path)}-([^-:]*)', rf'{file_path}:\1', output)
                return output
        
        # Run for .log files
        output += run_grep(log_files, is_gz=False)
        
        # Run for .gz files
        output += run_grep(gz_files, is_gz=True)
        
        # Simplify filenames: remove log_dir prefix
        if output:
            output = re.sub(rf'{re.escape(log_dir)}/?', '', output)
        
        # Apply highlighting to the results
        highlighted_output = highlight_matches(output, pattern, case_insensitive=bool(case_insensitive))
        
        # Check if no results found
        if not highlighted_output or highlighted_output.strip() == "":
            highlighted_output = f'<div style="color: var(--text-color); padding: 20px; text-align: center; background-color: var(--highlight-bg); border: 1px solid var(--border-color); border-radius: 4px; margin: 20px 0;">No results found for pattern: <strong>"{pattern}"</strong><br>Please try a different search term or check your selected files.</div>'
        
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        
        if is_ajax:
            html = render_template('grep_results_partial.html', results=highlighted_output, pattern=pattern, selected_files=selected_files, app_name=app_name)
            return jsonify({'html': html})
        else:
            return render_template('grep_selected.html', results=highlighted_output, pattern=pattern, selected_files=selected_files, app_name=app_name)
    
    @bp.route('/grep_all', methods=['GET', 'POST'])
    def grep_all():
        if not os.path.exists(log_dir):
            return f"Log directory {log_dir} does not exist. Please check the path."
        
        if request.method == 'POST':
            pattern = request.form['pattern']
            max_results = request.form.get('max_results')
            before = int(request.form.get('before', 0))
            after = int(request.form.get('after', 0))
            case_insensitive = request.form.get('case_insensitive')
            reverse_search = request.form.get('reverse_search')
            
            # Get all log files recursively
            all_files = []
            for root, dirs, filenames in os.walk(log_dir):
                for filename in filenames:
                    if filename.endswith('.log') or filename.endswith('.gz'):
                        rel_path = os.path.relpath(os.path.join(root, filename), log_dir)
                        all_files.append(os.path.join(log_dir, rel_path))
            
            if not all_files:
                return f"No log files found in {log_dir}.", 404
            
            # Separate .log and .gz files
            log_files = [f for f in all_files if not f.endswith('.gz')]
            gz_files = [f for f in all_files if f.endswith('.gz')]
            
            output = ""
            
            # Function to run grep
            def run_grep(files, is_gz=False):
                if not files:
                    return ""
                if is_gz:
                    # For .gz files, process each file individually to preserve filenames
                    all_results = []
                    for gz_file in files:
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
                        
                        # Build command chain for reverse search
                        if reverse_search:
                            # For gzipped files with reverse search, use a temporary script
                            import tempfile
                            import os
                            
                            with tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False) as temp_script:
                                temp_script.write(f'#!/bin/bash\ngunzip -c "{gz_file}" | tac | grep -H "$@" /dev/stdin | sed "s|/dev/stdin:|{gz_file}:|g" | sed "s|/dev/stdin-|{gz_file}-|g"\n')
                                temp_script_path = temp_script.name
                            
                            os.chmod(temp_script_path, 0o755)
                            
                            grep_cmd = [temp_script_path]
                            if case_insensitive:
                                grep_cmd.append('-i')
                            if before > 0:
                                grep_cmd.extend(['-B', str(before)])
                            if after > 0:
                                grep_cmd.extend(['-A', str(after)])
                            if max_results:
                                grep_cmd.extend(['--max-count', str(max_results)])
                            grep_cmd.append(pattern)
                            
                            result = subprocess.run(grep_cmd, capture_output=True, text=True)
                            
                            # Clean up temp script
                            os.unlink(temp_script_path)
                        else:
                            # Use gunzip -c for .gz files (works on both macOS and Linux)
                            zcat_cmd = ['gunzip', '-c', gz_file]
                            zcat_proc = subprocess.Popen(zcat_cmd, stdout=subprocess.PIPE, text=True)
                            result = subprocess.run(grep_cmd, stdin=zcat_proc.stdout, capture_output=True, text=True)
                            zcat_proc.stdout.close()
                        
                        # Replace (standard input) with actual filename
                        if result.stdout:
                            # Get just the filename without path for cleaner output
                            filename_only = os.path.basename(gz_file)
                            # Replace (standard input) with the actual filename
                            modified_output = result.stdout.replace('(standard input):', f'{gz_file}:')
                            # Normalize filename prefixes: replace filename- with filename: for consistency
                            modified_output = re.sub(rf'{re.escape(gz_file)}-([^-:]*)', rf'{gz_file}:\1', modified_output)
                            all_results.append(modified_output)
                    
                    return '\n'.join(all_results)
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
                    
                    if reverse_search:
                        # For reverse search: use tac and replace filename
                        import tempfile
                        import os
                        
                        # Create a temporary script to handle the reverse search
                        with tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False) as temp_script:
                            temp_script.write(f'#!/bin/bash\n')
                            for file_path in files:
                                temp_script.write(f'tac "{file_path}" | grep -H "$@" /dev/stdin | sed "s|/dev/stdin:|{file_path}:|g" | sed "s|/dev/stdin-|{file_path}-|g"\n')
                            temp_script_path = temp_script.name
                        
                        os.chmod(temp_script_path, 0o755)
                        
                        cmd = [temp_script_path]
                        if case_insensitive:
                            cmd.append('-i')
                        if before > 0:
                            cmd.extend(['-B', str(before)])
                        if after > 0:
                            cmd.extend(['-A', str(after)])
                        if max_results:
                            cmd.extend(['--max-count', str(max_results)])
                        cmd.append(pattern)
                        
                        result = subprocess.run(cmd, capture_output=True, text=True)
                        
                        # Clean up temp script
                        os.unlink(temp_script_path)
                    else:
                        cmd.extend(files)
                        result = subprocess.run(cmd, capture_output=True, text=True)
                    
                    # Normalize filename prefixes: replace filename- with filename: for consistency
                    output = result.stdout
                    for file_path in files:
                        output = re.sub(rf'{re.escape(file_path)}-([^-:]*)', rf'{file_path}:\1', output)
                    return output
            
            # Run for .log files
            output += run_grep(log_files, is_gz=False)
            
            # Run for .gz files
            output += run_grep(gz_files, is_gz=True)
            
            # Simplify filenames: remove log_dir prefix
            if output:
                output = re.sub(rf'{re.escape(log_dir)}/?', '', output)
            
            # Apply highlighting to the results
            highlighted_output = highlight_matches(output, pattern, case_insensitive=bool(case_insensitive))
            
            # Check if no results found
            if not highlighted_output or highlighted_output.strip() == "":
                highlighted_output = f'<div style="color: var(--text-color); padding: 20px; text-align: center; background-color: var(--highlight-bg); border: 1px solid var(--border-color); border-radius: 4px; margin: 20px 0;">No results found for pattern: <strong>"{pattern}"</strong><br>Please try a different search term or check your log files.</div>'
            
            return render_template('grep_all.html', results=highlighted_output, pattern=pattern, app_name=app_name)
        
        return render_template('grep_all_form.html', app_name=app_name)
    
    @bp.route('/grep/<path:filename>', methods=['GET', 'POST'])
    def grep(filename):
        filepath = os.path.join(log_dir, filename)
        if not os.path.exists(filepath):
            return f"File {filename} not found.", 404
        
        if request.method == 'POST':
            pattern = request.form['pattern']
            max_results = request.form.get('max_results')
            before = int(request.form.get('before', 0))
            after = int(request.form.get('after', 0))
            
            case_insensitive = request.form.get('case_insensitive')
            reverse_search = request.form.get('reverse_search')
            
            cmd = []
            if filename.endswith('.gz'):
                # Use gunzip -c for .gz files (works on both macOS and Linux)
                zcat_cmd = ['gunzip', '-c', filepath]
                grep_cmd = ['grep', '-H']  # Add -H to show filename
                if case_insensitive:
                    grep_cmd.append('-i')
                if before > 0:
                    grep_cmd.extend(['-B', str(before)])
                if after > 0:
                    grep_cmd.extend(['-A', str(after)])
                if max_results:
                    grep_cmd.extend(['--max-count', str(max_results)])
                grep_cmd.append(pattern)
                
                # Build command chain for reverse search
                if reverse_search:
                    # For gzipped files with reverse search, use a temporary script
                    import tempfile
                    import os
                    
                    with tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False) as temp_script:
                        temp_script.write(f'#!/bin/bash\ngunzip -c "{filepath}" | tac | grep -H "$@" /dev/stdin | sed "s|/dev/stdin:|{filepath}:|g" | sed "s|/dev/stdin-|{filepath}-|g"\n')
                        temp_script_path = temp_script.name
                    
                    os.chmod(temp_script_path, 0o755)
                    
                    grep_cmd = [temp_script_path]
                    if case_insensitive:
                        grep_cmd.append('-i')
                    if before > 0:
                        grep_cmd.extend(['-B', str(before)])
                    if after > 0:
                        grep_cmd.extend(['-A', str(after)])
                    if max_results:
                        grep_cmd.extend(['--max-count', str(max_results)])
                    grep_cmd.append(pattern)
                    
                    result = subprocess.run(grep_cmd, capture_output=True, text=True)
                    
                    # Clean up temp script
                    os.unlink(temp_script_path)
                else:
                    zcat_proc = subprocess.Popen(zcat_cmd, stdout=subprocess.PIPE, text=True)
                    result = subprocess.run(grep_cmd, stdin=zcat_proc.stdout, capture_output=True, text=True)
                    zcat_proc.stdout.close()
                
                output = result.stdout
                
                # Replace (standard input) with actual filename for gzipped files
                if output:
                    output = output.replace('(standard input):', f'{filepath}:')
                    # Normalize filename prefixes: replace filename- with filename: for consistency
                    output = re.sub(rf'{re.escape(filepath)}-([^-:]*)', rf'{filepath}:\1', output)
            else:
                cmd = ['grep', '-H']  # Add -H to show filename for regular files too
                if case_insensitive:
                    cmd.append('-i')
                if before > 0:
                    cmd.extend(['-B', str(before)])
                if after > 0:
                    cmd.extend(['-A', str(after)])
                if max_results:
                    cmd.extend(['--max-count', str(max_results)])
                cmd.extend([pattern, filepath])
                
                if reverse_search:
                    # For reverse search: tac file | grep -H pattern
                    import tempfile
                    import os
                    
                    # Create a temporary script to handle the reverse search
                    with tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False) as temp_script:
                        temp_script.write(f'#!/bin/bash\ntac "{filepath}" | grep -H "$@" /dev/stdin | sed "s|/dev/stdin:|{filepath}:|g" | sed "s|/dev/stdin-|{filepath}-|g"\n')
                        temp_script_path = temp_script.name
                    
                    os.chmod(temp_script_path, 0o755)
                    
                    cmd = [temp_script_path]
                    if case_insensitive:
                        cmd.append('-i')
                    if before > 0:
                        cmd.extend(['-B', str(before)])
                    if after > 0:
                        cmd.extend(['-A', str(after)])
                    if max_results:
                        cmd.extend(['--max-count', str(max_results)])
                    cmd.append(pattern)
                    
                    result = subprocess.run(cmd, capture_output=True, text=True)
                    
                    # Clean up temp script
                    os.unlink(temp_script_path)
                else:
                    result = subprocess.run(cmd, capture_output=True, text=True)
                
                output = result.stdout
                # Normalize filename prefixes: replace filename- with filename: for consistency
                output = re.sub(rf'{re.escape(filepath)}-([^-:]*)', rf'{filepath}:\1', output)
            
            # Simplify filename: remove log_dir prefix
            if output:
                output = re.sub(rf'{re.escape(log_dir)}/?', '', output)
            
            # Apply highlighting to the results
            highlighted_output = highlight_matches(output, pattern, case_insensitive=bool(case_insensitive))
            
            # Check if no results found
            if not highlighted_output or highlighted_output.strip() == "":
                highlighted_output = f'<div style="color: var(--text-color); padding: 20px; text-align: center; background-color: var(--highlight-bg); border: 1px solid var(--border-color); border-radius: 4px; margin: 20px 0;">No results found for pattern: <strong>"{pattern}"</strong><br>Please try a different search term or check the file contents.</div>'
            
            return render_template('grep.html', results=highlighted_output, filename=filename, pattern=pattern, app_name=app_name)
        
        return render_template('grep_form.html', filename=filename, app_name=app_name)
    
    return bp

# Create and register blueprints for each application
for app_config in apps:
    blueprint = create_app_blueprint(app_config)
    app.register_blueprint(blueprint)

@app.route('/')
def redirect_to_first_app():
    if apps:
        return redirect(f'/{apps[0]["name"]}/')
    else:
        return "No applications configured.", 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=PORT, debug=True)
