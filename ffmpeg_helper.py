import os
import re
import shutil
import subprocess
import sys

def get_ffmpeg_path() -> str:
    # 1. Check in same directory as this module (or _internal)
    local_dir = os.path.dirname(os.path.abspath(__file__))
    local_ffmpeg = os.path.join(local_dir, "ffmpeg.exe")
    if os.path.exists(local_ffmpeg):
        return local_ffmpeg

    # 2. Check in root application directory if frozen
    if getattr(sys, 'frozen', False):
        app_dir = os.path.dirname(sys.executable)
        app_ffmpeg = os.path.join(app_dir, "ffmpeg.exe")
        if os.path.exists(app_ffmpeg):
            return app_ffmpeg
        int_ffmpeg = os.path.join(app_dir, "_internal", "ffmpeg.exe")
        if os.path.exists(int_ffmpeg):
            return int_ffmpeg

    # 3. Check system PATH
    sys_ffmpeg = shutil.which("ffmpeg")
    if sys_ffmpeg:
        return sys_ffmpeg

    return "ffmpeg"


def get_video_fps(file_path: str) -> float:
    """
    Parses video FPS via ffmpeg -i.
    """
    ffmpeg_bin = get_ffmpeg_path()
    try:
        cmd = [ffmpeg_bin, "-i", file_path]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="ignore")
        # Search for pattern like "29.97 fps" or "60 fps" or "59.94 fps"
        match = re.search(r"(\d+(?:\.\d+)?)\s*fps", res.stderr)
        if match:
            return float(match.group(1))
        # Search for tbr: "30 tbr"
        match_tbr = re.search(r"(\d+(?:\.\d+)?)\s*tbr", res.stderr)
        if match_tbr:
            return float(match_tbr.group(1))
    except Exception:
        pass
    return 30.0  # Safe standard default
