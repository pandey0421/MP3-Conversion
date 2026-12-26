#!/usr/bin/env python3
"""
setup_env.py - Cross-platform environment setup script for yt2mp3.
Checks FFmpeg, creates a Python virtual environment, installs dependencies,
and generates pinned requirements.txt.
"""

import sys
import os
import platform
import subprocess
import shutil
import urllib.request
import zipfile
import io

WORKSPACE_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_DIR = os.path.join(WORKSPACE_DIR, "venv")
BIN_DIR = os.path.join(WORKSPACE_DIR, "bin")

def get_os_name():
    system = platform.system().lower()
    if "darwin" in system:
        return "macos"
    elif "linux" in system:
        return "linux"
    elif "windows" in system:
        return "windows"
    return system

def is_ffmpeg_installed():
    # Check system PATH or local bin folder
    if shutil.which("ffmpeg"):
        return True
    if os.path.exists(os.path.join(BIN_DIR, "ffmpeg.exe")) or os.path.exists(os.path.join(BIN_DIR, "ffmpeg")):
        return True
    venv_scripts = os.path.join(VENV_DIR, "Scripts" if os.name == "nt" else "bin")
    if os.path.exists(os.path.join(venv_scripts, "ffmpeg.exe")) or os.path.exists(os.path.join(venv_scripts, "ffmpeg")):
        return True
    return False

def install_or_guide_ffmpeg():
    os_name = get_os_name()
    print(f"[*] Detected Operating System: {platform.system()} ({os_name})")
    
    if is_ffmpeg_installed():
        print("[+] FFmpeg is already installed and available.")
        return True

    print("[!] FFmpeg not found on PATH. Attempting automatic setup/installation...")

    if os_name == "macos":
        print("[*] Trying Homebrew to install ffmpeg...")
        if shutil.which("brew"):
            res = subprocess.run(["brew", "install", "ffmpeg"])
            return res.returncode == 0
        else:
            print("[!] Homebrew is not installed. Please install FFmpeg manually using:")
            print("    brew install ffmpeg")
            print("    Or download from https://evermeet.cx/ffmpeg/")
            return False

    elif os_name == "linux":
        print("[*] Trying apt to install ffmpeg (Debian/Ubuntu)...")
        if shutil.which("apt"):
            res = subprocess.run(["sudo", "apt", "update", "&&", "sudo", "apt", "install", "-y", "ffmpeg"], shell=True)
            return res.returncode == 0
        elif shutil.which("pacman"):
            res = subprocess.run(["sudo", "pacman", "-S", "--noconfirm", "ffmpeg"])
            return res.returncode == 0
        elif shutil.which("dnf"):
            res = subprocess.run(["sudo", "dnf", "install", "-y", "ffmpeg"])
            return res.returncode == 0
        else:
            print("[!] Package manager not recognized. Please install FFmpeg manually:")
            print("    sudo apt install ffmpeg")
            return False

    elif os_name == "windows":
        # First check Chocolatey
        if shutil.which("choco"):
            print("[*] Found Chocolatey! Installing FFmpeg via choco...")
            res = subprocess.run(["choco", "install", "ffmpeg", "-y"])
            if res.returncode == 0:
                return True

        # Check Winget
        if shutil.which("winget"):
            print("[*] Found winget! Attempting installation via winget...")
            res = subprocess.run(["winget", "install", "Gyan.FFmpeg", "--accept-source-agreements", "--accept-package-agreements"])
            if res.returncode == 0:
                return True

        # Fallback to direct portable binary download into ./bin
        print("[*] Downloading portable FFmpeg release for Windows...")
        try:
            os.makedirs(BIN_DIR, exist_ok=True)
            url = "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = resp.read()
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for member in z.namelist():
                    if member.endswith("ffmpeg.exe") or member.endswith("ffprobe.exe"):
                        filename = os.path.basename(member)
                        target_path = os.path.join(BIN_DIR, filename)
                        with z.open(member) as source, open(target_path, "wb") as target:
                            shutil.copyfileobj(source, target)
                        print(f"[+] Downloaded and extracted {filename} to {target_path}")
            return True
        except Exception as e:
            print(f"[!] Automatic download failed: {e}")
            print("[!] Please install FFmpeg manually:")
            print("    1. Download from https://www.gyan.dev/ffmpeg/builds/ (ffmpeg-release-essentials.zip)")
            print("    2. Extract and add the bin folder to your system PATH, or copy ffmpeg.exe to ./bin/")
            return False

    return False

def create_virtual_environment():
    if not os.path.exists(VENV_DIR):
        print(f"[*] Creating virtual environment in {VENV_DIR}...")
        subprocess.check_call([sys.executable, "-m", "venv", VENV_DIR])
        print("[+] Virtual environment created successfully.")
    else:
        print(f"[+] Virtual environment already exists at {VENV_DIR}.")

    # Get venv python and pip paths
    if os.name == "nt":
        venv_python = os.path.join(VENV_DIR, "Scripts", "python.exe")
        venv_pip = os.path.join(VENV_DIR, "Scripts", "pip.exe")
    else:
        venv_python = os.path.join(VENV_DIR, "bin", "python")
        venv_pip = os.path.join(VENV_DIR, "bin", "pip")

    return venv_python, venv_pip

def install_dependencies(venv_pip, venv_python):
    print("[*] Installing latest yt-dlp inside virtual environment...")
    subprocess.check_call([venv_python, "-m", "pip", "install", "--upgrade", "yt-dlp", "flask"])
    print("[+] yt-dlp and dependencies installed.")

    # Pin installed yt-dlp version to requirements.txt
    result = subprocess.check_output([venv_python, "-c", "import importlib.metadata; print(f'yt-dlp=={importlib.metadata.version(\"yt-dlp\")}\\nflask=={importlib.metadata.version(\"flask\")}')"], text=True)
    req_file = os.path.join(WORKSPACE_DIR, "requirements.txt")
    with open(req_file, "w", encoding="utf-8") as f:
        f.write(result.strip() + "\n")
    print(f"[+] Generated {req_file} with pinned dependencies:\n{result.strip()}")

def main():
    print("=" * 60)
    print("       yt2mp3 - Environment Setup & Diagnostic       ")
    print("=" * 60)
    
    install_or_guide_ffmpeg()
    venv_python, venv_pip = create_virtual_environment()
    install_dependencies(venv_pip, venv_python)

    # If portable ffmpeg exists in ./bin, copy to venv Scripts/bin for automatic detection
    venv_bin_dir = os.path.join(VENV_DIR, "Scripts" if os.name == "nt" else "bin")
    if os.path.exists(BIN_DIR):
        for item in os.listdir(BIN_DIR):
            src = os.path.join(BIN_DIR, item)
            dst = os.path.join(venv_bin_dir, item)
            if os.path.isfile(src):
                shutil.copy2(src, dst)

    print("\n" + "=" * 60)
    print("[SUCCESS] Setup complete! You can now use yt2mp3:")
    if os.name == "nt":
        print("  CLI:     .\\venv\\Scripts\\python yt2mp3.py <youtube_url>")
        print("  Web UI:  .\\venv\\Scripts\\python app.py")
    else:
        print("  CLI:     ./venv/bin/python yt2mp3.py <youtube_url>")
        print("  Web UI:  ./venv/bin/python app.py")
    print("=" * 60)

if __name__ == "__main__":
    main()
