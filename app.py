#!/usr/bin/env python3
"""
app.py - Web Server for yt2mp3.
Provides a modern web UI to download and convert YouTube videos to MP3.
"""

import os
import re
import sys
import json
import time
import uuid
import base64
import shutil
import threading
from urllib.parse import parse_qs, urlencode

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
from flask import Flask, render_template, request, jsonify, send_from_directory, Response
import yt_dlp

# Import helper functions from yt2mp3
from yt2mp3 import find_ffmpeg_location, is_valid_youtube_url, format_file_size

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
VERCEL_INLINE_MAX_BYTES = 3 * 1024 * 1024  # Stay safely under Vercel's 4.5 MB response limit

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)


class VercelPathMiddleware:
    """Restores original request path when Vercel rewrites routes to /api/index."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        raw_qs = environ.get("QUERY_STRING", "")
        params = parse_qs(raw_qs, keep_blank_values=True)
        rewritten_path = params.pop("__vercel_path", [None])[0]

        if rewritten_path is not None:
            if not rewritten_path.startswith("/"):
                rewritten_path = "/" + rewritten_path
            environ["PATH_INFO"] = rewritten_path
            environ["QUERY_STRING"] = urlencode(params, doseq=True)
        elif environ.get("PATH_INFO", "") in ("/api/index", "/api/index/"):
            orig = (
                environ.get("HTTP_X_VERCEL_FORWARDED_PATH")
                or environ.get("HTTP_X_ORIGINAL_URL")
                or environ.get("HTTP_X_FORWARDED_URI")
                or "/"
            )
            environ["PATH_INFO"] = orig.split("?", 1)[0] or "/"

        return self.wsgi_app(environ, start_response)


app.wsgi_app = VercelPathMiddleware(app.wsgi_app)
DOWNLOADS_DIR = (
    os.path.join("/tmp", "downloads")
    if IS_VERCEL
    else os.path.join(BASE_DIR, "downloads")
)
os.makedirs(DOWNLOADS_DIR, exist_ok=True)

# In-memory progress tracking
job_progress = {}

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*m")


def strip_ansi(text):
    return ANSI_ESCAPE_RE.sub("", text or "").strip()


def get_ydl_base_opts(ffmpeg_loc=None):
    """Generates standard yt-dlp options with anti-403 client fallbacks and JS runtime support."""
    js_runtime = None
    for rt in ["node", "deno", "bun"]:
        if shutil.which(rt):
            js_runtime = rt
            break

    opts = {
        "quiet": True,
        "no_warnings": True,
        "no_color": True,
        "ffmpeg_location": ffmpeg_loc,
        "noplaylist": True,
    }
    if js_runtime:
        opts["js_runtimes"] = {js_runtime: {}}
        opts["remote_components"] = ["ejs:github"]
    else:
        # Serverless environments without Node/Deno need JS-free clients
        opts["extractor_args"] = {
            "youtube": {
                "player_client": ["android_vr", "android", "ios"],
            }
        }
    return opts

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/info", methods=["POST"])
def get_video_info():
    data = request.get_json() or {}
    url = data.get("url", "").strip()

    if not is_valid_youtube_url(url):
        return jsonify({"error": "Invalid YouTube URL format. Please provide a valid YouTube link."}), 400

    ffmpeg_loc = find_ffmpeg_location()
    ydl_opts = get_ydl_base_opts(ffmpeg_loc)
    ydl_opts["skip_download"] = True

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return jsonify({
                "title": info.get("title", "Unknown Title"),
                "thumbnail": info.get("thumbnail", ""),
                "duration": info.get("duration", 0),
                "duration_string": info.get("duration_string", "N/A"),
                "uploader": info.get("uploader", "Unknown Artist"),
                "view_count": info.get("view_count", 0),
            })
    except Exception as e:
        return jsonify({"error": f"Failed to retrieve video info: {strip_ansi(str(e))}"}), 400

@app.route("/api/convert", methods=["POST"])
def start_conversion():
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    quality = data.get("quality", "192")

    if not is_valid_youtube_url(url):
        return jsonify({"error": "Invalid YouTube URL format."}), 400

    if quality not in ["128", "192", "320"]:
        quality = "192"

    job_id = str(uuid.uuid4())
    job_progress[job_id] = {
        "status": "starting",
        "percent": 0,
        "speed": "0 B/s",
        "eta": "--",
        "title": "",
        "filename": "",
        "download_url": "",
        "filesize": "",
        "error": None,
    }

    if IS_VERCEL:
        # Run synchronously in serverless environments where background threads are frozen
        process_download(job_id, url, quality)
        result = dict(job_progress.get(job_id, {}))
        result["job_id"] = job_id

        if result.get("status") == "error":
            return jsonify({"error": result.get("error") or "Conversion failed."}), 400

        fname = result.get("filename")
        if fname:
            fpath = os.path.join(DOWNLOADS_DIR, fname)
            if os.path.exists(fpath) and os.path.getsize(fpath) <= VERCEL_INLINE_MAX_BYTES:
                with open(fpath, "rb") as f:
                    result["audio_base64"] = base64.b64encode(f.read()).decode("ascii")

        return jsonify(result)

    # Run conversion asynchronously locally
    threading.Thread(target=process_download, args=(job_id, url, quality), daemon=True).start()

    return jsonify({"job_id": job_id})

def process_download(job_id, url, quality):
    ffmpeg_loc = find_ffmpeg_location()
    if not ffmpeg_loc:
        job_progress[job_id]["status"] = "error"
        job_progress[job_id]["error"] = "FFmpeg is not installed or not found on PATH."
        return

    def hook(d):
        status = d.get("status")
        if status == "downloading":
            total_bytes = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            speed = d.get("speed") or 0
            eta = d.get("eta")

            percent = 0
            if total_bytes > 0:
                percent = round((downloaded / total_bytes) * 100, 1)

            job_progress[job_id]["status"] = "downloading"
            job_progress[job_id]["percent"] = percent
            job_progress[job_id]["speed"] = f"{format_file_size(speed)}/s" if speed else "N/A"
            job_progress[job_id]["eta"] = f"{eta}s" if eta is not None else "--"
        elif status == "finished":
            job_progress[job_id]["status"] = "converting"
            job_progress[job_id]["percent"] = 99

    ydl_opts = get_ydl_base_opts(ffmpeg_loc)
    ydl_opts.update({
        "format": "ba/b",
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(quality),
            }
        ],
        "outtmpl": os.path.join(DOWNLOADS_DIR, "%(title)s.%(ext)s"),
        "progress_hooks": [hook],
        "windowsfilenames": True,
    })

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            video_title = info.get("title", "Audio")
            expected_file = ydl.prepare_filename(info)
            base, _ = os.path.splitext(expected_file)
            final_mp3 = f"{base}.mp3"

            # Fallback search if filename transformed
            if not os.path.exists(final_mp3):
                candidates = [
                    os.path.join(DOWNLOADS_DIR, f)
                    for f in os.listdir(DOWNLOADS_DIR)
                    if f.endswith(".mp3")
                ]
                if candidates:
                    final_mp3 = max(candidates, key=os.path.getmtime)

            if os.path.exists(final_mp3):
                fname = os.path.basename(final_mp3)
                fsize = os.path.getsize(final_mp3)
                job_progress[job_id]["status"] = "completed"
                job_progress[job_id]["percent"] = 100
                job_progress[job_id]["title"] = video_title
                job_progress[job_id]["filename"] = fname
                job_progress[job_id]["download_url"] = f"/downloads/{fname}"
                job_progress[job_id]["filesize"] = format_file_size(fsize)
            else:
                job_progress[job_id]["status"] = "error"
                job_progress[job_id]["error"] = "MP3 conversion finished but output file was not found."

    except Exception as e:
        job_progress[job_id]["status"] = "error"
        err = strip_ansi(str(e))
        if "Private video" in err or "Sign in" in err:
            job_progress[job_id]["error"] = "Video is private, restricted, or requires login."
        elif "geographic" in err or "region" in err:
            job_progress[job_id]["error"] = "Video is geo-restricted in your region."
        elif "Video unavailable" in err:
            job_progress[job_id]["error"] = "Video is unavailable or was removed."
        else:
            job_progress[job_id]["error"] = err

@app.route("/api/progress/<job_id>")
def get_progress(job_id):
    info = job_progress.get(job_id)
    if not info:
        return jsonify({"error": "Job not found"}), 404
    return jsonify(info)

@app.route("/api/files")
def list_downloaded_files():
    files = []
    if os.path.exists(DOWNLOADS_DIR):
        for f in os.listdir(DOWNLOADS_DIR):
            if f.endswith(".mp3"):
                path = os.path.join(DOWNLOADS_DIR, f)
                stat = os.stat(path)
                files.append({
                    "name": f,
                    "size": format_file_size(stat.st_size),
                    "modified": stat.st_mtime,
                    "url": f"/downloads/{f}"
                })
    files.sort(key=lambda x: x["modified"], reverse=True)
    return jsonify({"files": files})

@app.route("/downloads/<path:filename>")
def serve_download(filename):
    return send_from_directory(DOWNLOADS_DIR, filename, as_attachment=True)

def get_local_ip():
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    local_ip = get_local_ip()
    print("=" * 60)
    print("       yt2mp3 - Web Server Running       ")
    print("=" * 60)
    print(f"  [PC / Local]:    http://localhost:{port}")
    print(f"  [Mobile / Wi-Fi]: http://{local_ip}:{port}")
    print("=" * 60)
    print("  -> Open the [Mobile / Wi-Fi] link on your phone's browser!")
    print("=" * 60)
    app.run(host="0.0.0.0", port=port, debug=False)
