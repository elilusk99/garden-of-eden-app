#!/usr/bin/env python3
import logging, json, os, subprocess, glob, threading, shutil
from datetime import datetime
from flask import jsonify, request, send_file
from app import create_app
from flask_cors import CORS

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

app = create_app('default')
CORS(app)

SCHEDULE_FILE    = os.path.expanduser('~/.garden_schedule.json')
CRON_MARKER      = '# garden-of-eden'
TIMELAPSE_MARKER = '# garden-timelapse'
TIMELAPSE_DIR    = os.path.expanduser('~/timelapse_frames')
DEFAULT_SCHEDULE = {
    'lights': {'enabled': False, 'onTime': '08:00', 'offTime': '22:00', 'brightness': 70},
    'pump':   {'enabled': False, 'runs': []}
}

# -- Auth ------------------------------------------------------------------
# Set GARDEN_API_KEY in your systemd service or shell environment.
# Requests from localhost (cron jobs) bypass auth automatically.
API_KEY = os.environ.get('GARDEN_API_KEY', '')

@app.before_request
def check_auth():
    if request.method == 'OPTIONS':
        return
    if request.path == '/':
        return
    if request.remote_addr in ('127.0.0.1', '::1'):
        return
    if request.headers.get('X-API-Key') != API_KEY:
        return jsonify({'error': 'Unauthorized'}), 401

# -- App route -------------------------------------------------------------
@app.route('/')
def serve_app():
    return send_file(os.path.join(os.path.dirname(__file__), 'index.html'))

# -- Camera ----------------------------------------------------------------
@app.route('/camera/upper')
def camera_upper():
    path = '/tmp/upper_camera.jpg'
    subprocess.run(['fswebcam', '-d', '/dev/video0', '--no-banner', '-r', '640x480', path], capture_output=True)
    return send_file(path, mimetype='image/jpeg')

@app.route('/camera/timelapse/capture', methods=['POST'])
def timelapse_capture():
    path = '/tmp/upper_camera.jpg'
    subprocess.run(['fswebcam', '-d', '/dev/video0', '--no-banner', '-r', '640x480', path], capture_output=True)
    if os.path.exists(path):
        os.makedirs(TIMELAPSE_DIR, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        shutil.copy(path, f'{TIMELAPSE_DIR}/frame_{ts}.jpg')
    frames = len(glob.glob(f'{TIMELAPSE_DIR}/*.jpg'))
    return jsonify({'ok': True, 'frames': frames})

@app.route('/camera/timelapse/start', methods=['POST'])
def timelapse_start():
    data = request.json or {}
    interval = int(data.get('interval', 15))
    os.makedirs(TIMELAPSE_DIR, exist_ok=True)
    if interval >= 60:
        h = interval // 60
        cron_time = f'0 */{h} * * *' if h > 1 else '0 * * * *'
    else:
        cron_time = f'*/{interval} * * * *'
    cron_line = f'{cron_time} curl -s -X POST http://localhost:5000/camera/timelapse/capture {TIMELAPSE_MARKER}'
    result = subprocess.run(['crontab', '-l'], capture_output=True, text=True)
    existing = [l for l in result.stdout.splitlines() if TIMELAPSE_MARKER not in l and l.strip()]
    subprocess.run(['crontab', '-'], input='\n'.join(existing + [cron_line]) + '\n', text=True)
    return jsonify({'ok': True, 'interval': interval})

@app.route('/camera/timelapse/stop', methods=['POST'])
def timelapse_stop():
    result = subprocess.run(['crontab', '-l'], capture_output=True, text=True)
    existing = [l for l in result.stdout.splitlines() if TIMELAPSE_MARKER not in l and l.strip()]
    subprocess.run(['crontab', '-'], input='\n'.join(existing) + '\n', text=True)
    return jsonify({'ok': True})

@app.route('/camera/timelapse/status', methods=['GET'])
def timelapse_status():
    frames = len(glob.glob(f'{TIMELAPSE_DIR}/*.jpg')) if os.path.exists(TIMELAPSE_DIR) else 0
    result = subprocess.run(['crontab', '-l'], capture_output=True, text=True)
    active = TIMELAPSE_MARKER in result.stdout
    video  = os.path.expanduser('~/timelapse.mp4')
    return jsonify({'active': active, 'frames': frames, 'video_ready': os.path.exists(video)})

@app.route('/camera/timelapse/generate', methods=['POST'])
def timelapse_generate():
    frames = sorted(glob.glob(f'{TIMELAPSE_DIR}/*.jpg'))
    if not frames:
        return jsonify({'error': 'No frames captured yet'}), 400
    def run_ffmpeg():
        list_file = '/tmp/timelapse_list.txt'
        with open(list_file, 'w') as f:
            for frame in frames:
                f.write(f"file '{frame}'\n")
        output = os.path.expanduser('~/timelapse.mp4')
        if os.path.exists(output):
            os.remove(output)
        subprocess.run([
            'ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', list_file,
            '-vf', 'fps=10', '-c:v', 'libx264', '-preset', 'ultrafast',
            '-pix_fmt', 'yuv420p', output
        ], capture_output=True)
    threading.Thread(target=run_ffmpeg, daemon=True).start()
    return jsonify({'ok': True, 'frames': len(frames)})

@app.route('/camera/timelapse/video', methods=['GET'])
def timelapse_video():
    video = os.path.expanduser('~/timelapse.mp4')
    if not os.path.exists(video):
        return jsonify({'error': 'No video ready yet'}), 404
    return send_file(video, mimetype='video/mp4')

@app.route('/camera/timelapse/clear', methods=['POST'])
def timelapse_clear():
    result = subprocess.run(['crontab', '-l'], capture_output=True, text=True)
    existing = [l for l in result.stdout.splitlines() if TIMELAPSE_MARKER not in l and l.strip()]
    subprocess.run(['crontab', '-'], input='\n'.join(existing) + '\n', text=True)
    if os.path.exists(TIMELAPSE_DIR):
        shutil.rmtree(TIMELAPSE_DIR)
    video = os.path.expanduser('~/timelapse.mp4')
    if os.path.exists(video):
        os.remove(video)
    return jsonify({'ok': True})

# -- Schedule --------------------------------------------------------------
@app.route('/schedule', methods=['GET'])
def get_schedule():
    try:
        with open(SCHEDULE_FILE) as f:
            return jsonify(json.load(f))
    except Exception:
        return jsonify(DEFAULT_SCHEDULE)

@app.route('/schedule', methods=['POST'])
def set_schedule():
    data = request.json
    with open(SCHEDULE_FILE, 'w') as f:
        json.dump(data, f, indent=2)
    cron_lines = []
    if data['lights']['enabled']:
        on_h, on_m   = data['lights']['onTime'].split(':')
        off_h, off_m = data['lights']['offTime'].split(':')
        b    = data['lights']['brightness']
        body = '{"value":' + str(b) + '}'
        cron_lines.append(on_m + ' ' + on_h + " * * * curl -s -X POST http://localhost:5000/light/on && curl -s -X POST -H 'Content-Type: application/json' -d '" + body + "' http://localhost:5000/light/brightness " + CRON_MARKER)
        cron_lines.append(off_m + ' ' + off_h + ' * * * curl -s -X POST http://localhost:5000/light/off ' + CRON_MARKER)
    if data['pump']['enabled']:
        for run in data['pump']['runs']:
            h, m  = run['time'].split(':')
            secs  = str(run['duration'] * 60)
            cron_lines.append(m + ' ' + h + ' * * * curl -s -X POST http://localhost:5000/pump/on && sleep ' + secs + ' && curl -s -X POST http://localhost:5000/pump/off ' + CRON_MARKER)
    result = subprocess.run(['crontab', '-l'], capture_output=True, text=True)
    existing = [l for l in result.stdout.splitlines() if CRON_MARKER not in l and l.strip()]
    subprocess.run(['crontab', '-'], input='\n'.join(existing + cron_lines) + '\n', text=True)
    return jsonify({'ok': True})

if __name__ == "__main__":
    app.run(debug=False, host='0.0.0.0', port=5000)
