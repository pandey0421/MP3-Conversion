import sys
import os
import re
import argparse
import shutil
import time

# Ensure UTF-8 output encoding for special unicode characters in titles (Windows charmap fix)
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Comprehensive YouTube URL regex supporting watch, share links (youtu.be?si=...), shorts, live, embed, and music
YOUTUBE_URL_REGEX = re.compile(
    r"^(https?://)?((www|m|music)\.)?(youtube\.com/(watch\?.*?v=|shorts/|live/|embed/)|youtu\.be/)([a-zA-Z0-9_-]{11})([?&].*)?$",
    re.IGNORECASE
)

def find_ffmpeg_location():
    """
    Locates FFmpeg binary on PATH, in local ./bin, in venv, or via imageio-ffmpeg.
    Returns directory or executable path for ffmpeg, or None.
    """
    exe_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"

    # 1. Check system PATH
    ffmpeg_on_path = shutil.which("ffmpeg")
    if ffmpeg_on_path:
        return os.path.dirname(os.path.abspath(ffmpeg_on_path))

    # 2. Check local workspace ./bin
    workspace_dir = os.path.dirname(os.path.abspath(__file__))
    local_bin = os.path.join(workspace_dir, "bin")
    if os.path.exists(os.path.join(local_bin, exe_name)):
        return local_bin

    # 3. Check venv directory
    venv_dir = os.path.join(workspace_dir, "venv", "Scripts" if os.name == "nt" else "bin")
    if os.path.exists(os.path.join(venv_dir, exe_name)):
        return venv_dir

    # 4. Fallback to bundled imageio-ffmpeg binary (e.g., on Vercel/serverless Linux)
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        if ffmpeg_exe and os.path.exists(ffmpeg_exe):
            return ffmpeg_exe
    except Exception:
        pass

    return None

def is_valid_youtube_url(url: str) -> bool:
    """Validates if the provided string is a valid YouTube URL."""
    if not url:
        return False
    return bool(YOUTUBE_URL_REGEX.match(url.strip()))

def format_file_size(size_bytes: int) -> str:
    """Converts file size in bytes to a human-readable string."""
    if not size_bytes or size_bytes <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB"]
    size = float(size_bytes)
    unit_index = 0
    while size >= 1024.0 and unit_index < len(units) - 1:
        size /= 1024.0
        unit_index += 1
    return f"{size:.2f} {units[unit_index]}"

def create_progress_hook(verbose=False):
    """Returns a progress hook callback function for yt-dlp."""
    last_print = {"time": 0}

    def hook(d):
        status = d.get("status")
        if status == "downloading":
            now = time.time()
            if now - last_print["time"] < 0.2 and not verbose:
                return  # Throttle console updates to 5 times per sec
            last_print["time"] = now

            total_bytes = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            speed = d.get("speed") or 0
            eta = d.get("eta")

            percent_str = f"{d.get('_percent_str', '').strip()}"
            if not percent_str and total_bytes > 0:
                percent_str = f"{(downloaded / total_bytes) * 100:.1f}%"

            speed_str = f"{format_file_size(speed)}/s" if speed else "N/A"
            eta_str = f"{eta}s" if eta is not None else "--:--"

            sys.stdout.write(f"\r\033[K[download] {percent_str} of {format_file_size(total_bytes)} at {speed_str} (ETA {eta_str})")
            sys.stdout.flush()

        elif status == "finished":
            sys.stdout.write("\r\033[K[download] 100% Download complete. Converting audio to MP3...\n")
            sys.stdout.flush()

    return hook

def download_youtube_audio(url: str, output_dir: str = "./downloads", quality: str = "192", verbose: bool = False):
    """
    Downloads audio from YouTube URL and converts to MP3 using yt-dlp.
    """
    try:
        import yt_dlp
    except ImportError:
        print("[ERROR] yt-dlp is not installed in the current environment.")
        print("Please activate your virtual environment or run: pip install -r requirements.txt")
        return False, None

    # Verify URL pattern
    cleaned_url = url.strip()
    if not is_valid_youtube_url(cleaned_url):
        print(f"\n[ERROR] Invalid YouTube URL: '{cleaned_url}'")
        print("Accepted formats:")
        print("  - https://www.youtube.com/watch?v=VIDEO_ID")
        print("  - https://youtu.be/VIDEO_ID")
        print("  - https://www.youtube.com/shorts/VIDEO_ID")
        print("  - https://music.youtube.com/watch?v=VIDEO_ID")
        return False, None

    # Ensure output directory exists
    output_dir = os.path.abspath(output_dir)
    os.makedirs(output_dir, exist_ok=True)

    # Check FFmpeg
    ffmpeg_loc = find_ffmpeg_location()
    if not ffmpeg_loc:
        print("\n[ERROR] FFmpeg was not found on your system PATH or local bin folder.")
        print("FFmpeg is required to convert YouTube audio to MP3.")
        print("\nTo fix this:")
        print("  - Windows: Run `python setup_env.py` or install via `choco install ffmpeg` / `winget install Gyan.FFmpeg`")
        print("  - macOS:   Run `brew install ffmpeg`")
        print("  - Linux:   Run `sudo apt install ffmpeg`")
        return False, None

    # Check JS runtime for solving YouTube JS signatures (node / deno / bun)
    js_runtime = None
    for rt in ["node", "deno", "bun"]:
        if shutil.which(rt):
            js_runtime = rt
            break

    # yt-dlp options configured to bypass YouTube 403 Forbidden
    ydl_opts = {
        "format": "ba/b",
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(quality),
            }
        ],
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "progress_hooks": [create_progress_hook(verbose=verbose)],
        "quiet": not verbose,
        "no_warnings": not verbose,
        "ffmpeg_location": ffmpeg_loc,
        "windowsfilenames": True,
        "restrictfilenames": False,
        "noplaylist": True,
    }

    if js_runtime:
        ydl_opts["js_runtimes"] = {js_runtime: {}}
        ydl_opts["remote_components"] = ["ejs:github"]
    else:
        ydl_opts["extractor_args"] = {
            "youtube": {
                "player_client": ["android_vr", "android", "ios"],
            }
        }

    final_filepath = None

    class PostProcessorHook:
        def __init__(self):
            self.saved_filepath = None

        def __call__(self, d):
            if d.get("status") == "finished" and d.get("info_dict", {}).get("_filename"):
                # Track filename
                original = d["info_dict"]["_filename"]
                base, _ = os.path.splitext(original)
                self.saved_filepath = f"{base}.mp3"

    pp_tracker = PostProcessorHook()
    ydl_opts["postprocessor_hooks"] = [pp_tracker]

    print(f"[*] Target URL: {cleaned_url}")
    print(f"[*] Bitrate Quality: {quality} kbps")
    print(f"[*] Output Directory: {output_dir}")
    print("[*] Fetching metadata and starting download...")

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(cleaned_url, download=True)
            video_title = info.get("title", "audio")
            
            # Identify the final .mp3 file path
            expected_mp3 = ydl.prepare_filename(info)
            base, _ = os.path.splitext(expected_mp3)
            final_mp3 = f"{base}.mp3"

            if os.path.exists(final_mp3):
                final_filepath = final_mp3
            elif pp_tracker.saved_filepath and os.path.exists(pp_tracker.saved_filepath):
                final_filepath = pp_tracker.saved_filepath
            else:
                # Search for latest modified mp3 in output directory
                mp3_files = [
                    os.path.join(output_dir, f)
                    for f in os.listdir(output_dir)
                    if f.endswith(".mp3")
                ]
                if mp3_files:
                    final_filepath = max(mp3_files, key=os.path.getmtime)

        if final_filepath and os.path.exists(final_filepath):
            file_size_bytes = os.path.getsize(final_filepath)
            formatted_size = format_file_size(file_size_bytes)
            print("\n" + "=" * 60)
            print("[SUCCESS] Download and MP3 conversion completed!")
            print(f"  Title:     {video_title}")
            print(f"  File Path: {final_filepath}")
            print(f"  File Size: {formatted_size} ({file_size_bytes:,} bytes)")
            print(f"  Bitrate:   {quality} kbps")
            print("=" * 60)
            return True, final_filepath
        else:
            print("\n[ERROR] Download finished but MP3 file could not be located in output directory.")
            return False, None

    except yt_dlp.utils.DownloadError as e:
        err_msg = str(e)
        print("\n" + "!" * 60)
        if "Private video" in err_msg or "Sign in" in err_msg or "login" in err_msg:
            print("[ERROR] Video is private, age-restricted, or requires account authentication.")
        elif "geographic" in err_msg or "country" in err_msg or "not available in your region" in err_msg:
            print("[ERROR] Video is blocked in your geographical region (Geo-restricted content).")
        elif "Video unavailable" in err_msg or "Incomplete YouTube ID" in err_msg or "HTTP Error 404" in err_msg:
            print("[ERROR] Video not found or URL is unreachable. Please check the URL.")
        elif "ffmpeg" in err_msg.lower():
            print("[ERROR] FFmpeg conversion failed. Please ensure FFmpeg is properly installed.")
        else:
            print(f"[ERROR] Download failed: {err_msg}")
        
        if verbose:
            import traceback
            traceback.print_exc()
        print("!" * 60)
        return False, None

    except Exception as e:
        print("\n" + "!" * 60)
        print(f"[ERROR] Unexpected error occurred: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        print("!" * 60)
        return False, None

def parse_arguments():
    parser = argparse.ArgumentParser(
        description="yt2mp3 - Download YouTube videos and convert them directly to MP3 audio.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python yt2mp3.py https://www.youtube.com/watch?v=dQw4w9WgXcQ
  python yt2mp3.py https://youtu.be/dQw4w9WgXcQ --quality 320 -o ./music
  python yt2mp3.py (Interactive prompt mode)
        """
    )
    parser.add_argument(
        "url",
        nargs="?",
        default=None,
        help="YouTube video URL (supports watch, youtu.be, shorts, music links)"
    )
    parser.add_argument(
        "-o", "--output",
        default="./downloads",
        help="Output directory to save converted MP3 files (default: ./downloads)"
    )
    parser.add_argument(
        "-q", "--quality",
        choices=["128", "192", "320"],
        default="192",
        help="Audio quality bitrate in kbps: 128 (Standard), 192 (High, default), 320 (Maximum)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output for debugging"
    )
    return parser.parse_args()

def main():
    args = parse_arguments()
    url = args.url

    # Interactive prompt if URL is not passed via CLI arguments
    if not url:
        print("==================================================")
        print("          yt2mp3 - YouTube to MP3 Audio           ")
        print("==================================================")
        try:
            url = input("Enter YouTube URL: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nOperation cancelled by user.")
            sys.exit(0)

    if not url:
        print("[ERROR] No URL provided. Exiting.")
        sys.exit(1)

    success, _ = download_youtube_audio(
        url=url,
        output_dir=args.output,
        quality=args.quality,
        verbose=args.verbose
    )

    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main()
