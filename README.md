# yt2mp3 🎵

A fast, reliable, and high-quality local Python tool & web application that downloads audio from YouTube videos and converts it directly to MP3 using **yt-dlp** and **FFmpeg**.

---

## 🌟 Features

- **High-Quality Audio Extraction**: Supports customizable bitrates: `128 kbps` (Standard), `192 kbps` (High Quality, default), and `320 kbps` (Maximum Audiophile).
- **Comprehensive URL Support**: Works with standard YouTube video links (`youtube.com/watch?v=...`), short links (`youtu.be/...`), YouTube Shorts (`youtube.com/shorts/...`), and YouTube Music.
- **Real-Time Progress**: Live percentage, download speed, and ETA indicators.
- **Dual Interfaces**:
  - **CLI Tool** (`yt2mp3.py`): Command-line with flag support and interactive prompt mode.
  - **Modern Web App** (`app.py`): Sleek dark glassmorphic web UI with live audio player preview and download manager.
- **Robust Error Handling**: Clean, actionable error messages for geo-restricted, private, age-restricted, or invalid videos without raw tracebacks.
- **Cross-Platform Auto-Setup**: Automatic environment configuration and portable FFmpeg detection.

---

## 🛠️ Requirements & Environment Setup

### Quick Automated Setup (Recommended)

Run the included cross-platform setup script. It will detect your OS, verify/install FFmpeg, create a Python virtual environment in `./venv`, install `yt-dlp` and dependencies, and generate a pinned `requirements.txt`:

```bash
# Windows
python setup_env.py

# macOS / Linux
python3 setup_env.py
```

---

### Manual Setup

#### 1. Install FFmpeg
Make sure FFmpeg is installed and accessible on your system PATH:

- **macOS** (via Homebrew):
  ```bash
  brew install ffmpeg
  ```
- **Ubuntu / Debian**:
  ```bash
  sudo apt update && sudo apt install ffmpeg
  ```
- **Windows** (via Chocolatey or Winget):
  ```powershell
  choco install ffmpeg -y
  # or
  winget install Gyan.FFmpeg
  ```
  *(Or download static binaries from [gyan.dev/ffmpeg/builds](https://www.gyan.dev/ffmpeg/builds/) and place `ffmpeg.exe` and `ffprobe.exe` into `./bin`)*

#### 2. Create Virtual Environment & Install Dependencies

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# Windows (Command Prompt):
.\venv\Scripts\activate.bat
# macOS / Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## 💻 CLI Usage (`yt2mp3.py`)

### 1. Basic Conversion (Default 192 kbps, saves to `./downloads`)
```bash
python yt2mp3.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

### 2. Interactive Mode (Prompt for URL)
Run without arguments to be prompted interactively:
```bash
python yt2mp3.py
```

### 3. Custom Audio Quality Bitrate (`128`, `192`, `320`)
```bash
python yt2mp3.py "https://youtu.be/VIDEO_ID" --quality 320
```

### 4. Custom Output Directory (`-o` / `--output`)
```bash
python yt2mp3.py "https://www.youtube.com/watch?v=VIDEO_ID" -o ./my_music
```

### 5. Verbose / Debug Output (`-v` / `--verbose`)
```bash
python yt2mp3.py "https://www.youtube.com/watch?v=VIDEO_ID" -v
```

### CLI Command Options Summary

| Argument | Flag | Default | Description |
| :--- | :--- | :--- | :--- |
| `url` | Positional | `None` | YouTube video, shorts, or music URL (prompts if omitted) |
| `--quality`, `-q` | Optional | `192` | Bitrate in kbps: `128`, `192`, or `320` |
| `--output`, `-o` | Optional | `./downloads` | Directory path where MP3 files are saved |
| `--verbose`, `-v` | Optional | `False` | Show detailed raw engine logs for debugging |

---

## 🌐 Web Interface (`app.py`)

Launch the web app for a visual interface:

```bash
# Windows
.\venv\Scripts\python app.py

# macOS / Linux
./venv/bin/python app.py
```

Open your browser and navigate to:
```
http://127.0.0.1:5000
```

### Web App Features:
- **Instant Video Metadata Preview**: Shows video thumbnail, channel, duration, and title as soon as a link is entered.
- **Bitrate Selector**: Toggle between 128 kbps, 192 kbps, and 320 kbps.
- **Live Animated Progress**: Real-time progress bar, transfer speed, and conversion phases.
- **In-Browser Audio Player**: Listen to your converted MP3 immediately before or after downloading.
- **Downloads Library**: Browse and download previously converted MP3 files stored in `./downloads`.

---

## 📱 Mobile Phone Access

### Option A: Open from Mobile via Local Wi-Fi (Recommended)
1. Connect your phone to the same Wi-Fi network as your computer.
2. Start the web server on your PC:
   ```bash
   python app.py
   ```
3. Look for the `[Mobile / Wi-Fi]` URL in the console (e.g. `http://192.168.1.50:5000`).
4. Open that URL in your phone's browser (Safari / Chrome) to convert, play, and download MP3s directly to your mobile device!

---

### Option B: Run 100% Standalone on Android (Termux)
You can run the entire Python + FFmpeg converter natively on Android without a computer:
1. Install **[Termux](https://f-droid.org/en/packages/com.termux/)** from F-Droid.
2. Open Termux and install dependencies:
   ```bash
   pkg update && pkg install python ffmpeg nodejs git -y
   ```
3. Copy or clone this folder into Termux, then install Python requirements:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the tool:
   ```bash
   # CLI:
   python yt2mp3.py "https://www.youtube.com/watch?v=..."

   # Web UI (opens at http://localhost:5000 on phone):
   python app.py
   ```

---

## ⚠️ Legal & Copyright Disclaimer

> **Important**: This tool is designed strictly for personal use on content for which you own the rights or have obtained explicit permission to download (e.g., your own video uploads, public domain audio, or content published under Creative Commons licenses). Downloading copyrighted media without authorization from the copyright holder is a violation of YouTube's Terms of Service and applicable intellectual property laws.
