from localization import tr_text
import os
import re
import sys
from PyQt6.QtCore import QThread, pyqtSignal
import yt_dlp
from ffmpeg_helper import get_ffmpeg_path

class YtDlpLogger:
    def __init__(self, log_signal):
        self.log_signal = log_signal

    def debug(self, msg):
        if msg.startswith("[debug]"):
            return
        self.log_signal.emit(msg, "info")

    def info(self, msg):
        self.log_signal.emit(msg, "info")

    def warning(self, msg):
        if "could not copy" in msg.lower() or "database is locked" in msg.lower() or "could not decrypt" in msg.lower():
            self.log_signal.emit(tr_text('[Cookies] Browser cookies are locked. Close the browser or select Firefox or cookies.txt.'), "warning")
            return
        self.log_signal.emit(tr_text('Warning: {0}', msg), "warning")

    def error(self, msg):
        if "could not decrypt" in msg.lower() or "database is locked" in msg.lower():
            self.log_signal.emit(tr_text('[Cookies] Cookie database locked. Close the browser or select Firefox or cookies.txt.'), "error")
            return
        self.log_signal.emit(tr_text('Error: {0}', msg), "error")


def get_base_ydl_opts(cookies_source: str, log_signal=None) -> dict:
    ffmpeg_bin = get_ffmpeg_path()
    ffmpeg_dir = os.path.dirname(ffmpeg_bin) if ffmpeg_bin else None

    # Ensure local dir is in PATH for Deno and FFmpeg
    local_dir = os.path.dirname(os.path.abspath(__file__))
    if local_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = f"{local_dir};{os.environ.get('PATH', '')}"

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
    }
    if log_signal:
        ydl_opts["logger"] = YtDlpLogger(log_signal)

    if ffmpeg_dir and os.path.isdir(ffmpeg_dir):
        ydl_opts["ffmpeg_location"] = ffmpeg_dir

    if cookies_source and cookies_source != "none":
        if os.path.isfile(cookies_source):
            ydl_opts["cookiefile"] = cookies_source
            if log_signal:
                log_signal.emit(tr_text('[Cookies] File: {0}', os.path.basename(cookies_source)), "info")
        else:
            ydl_opts["cookiesfrombrowser"] = (cookies_source, None, None, None)
            if log_signal:
                log_signal.emit(tr_text('[Cookies] Loading {0} session', cookies_source.capitalize()), "info")

    return ydl_opts


class StreamInfoWorker(QThread):
    """
    Extracts direct online stream URL for instant playback without downloading to disk.
    """
    stream_ready = pyqtSignal(str, dict)  # stream_url, meta_dict
    log_signal = pyqtSignal(str, str)
    error_signal = pyqtSignal(str)

    def __init__(self, url: str, cookies_source: str = "firefox"):
        super().__init__()
        self.url = url.strip()
        self.cookies_source = cookies_source

    def run(self):
        try:
            self.log_signal.emit(tr_text('[Stream] Finding a video stream…'), "info")
            ydl_opts = get_base_ydl_opts(self.cookies_source, self.log_signal)
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
                
                # Find best playable stream for QMediaPlayer (preferably with both video and audio)
                formats = info.get("formats", [])
                stream_url = ""

                # 1. Search for progressive format with both audio and video
                playable = [
                    f for f in formats 
                    if f.get("vcodec") != "none" and f.get("acodec") != "none" and f.get("url")
                ]
                if playable:
                    # Prefer highest resolution available among progressive (e.g. 720p or best)
                    playable.sort(key=lambda x: (x.get("height") or 0, x.get("tbr") or 0), reverse=True)
                    stream_url = playable[0]["url"]
                    self.log_signal.emit(tr_text('[Stream] Selected {0} stream', playable[0].get('resolution', 'HD')), "success")
                elif "url" in info:
                    stream_url = info["url"]
                elif formats:
                    # Fallback to last format with URL
                    stream_url = formats[-1].get("url", "")

                if not stream_url:
                    self.error_signal.emit(tr_text('Could not find a video stream for playback.'))
                    return

                meta = {
                    "title": info.get("title", tr_text('Video stream')),
                    "duration": float(info.get("duration") or 0.0),
                    "fps": float(info.get("fps") or 30.0),
                    "id": info.get("id", ""),
                    "webpage_url": info.get("webpage_url", self.url),
                }

                self.log_signal.emit(tr_text('[Stream] Ready for playback'), "success")
                self.stream_ready.emit(stream_url, meta)

        except Exception as e:
            err = str(e)
            self.log_signal.emit(tr_text('[Stream] Error: {0}', err), "error")
            self.error_signal.emit(err)


class DownloadWorker(QThread):
    """
    Downloads either FULL video or ONLY the selective section (--download-sections).
    """
    progress_signal = pyqtSignal(float, str, str)  # percent, speed, eta
    log_signal = pyqtSignal(str, str)              # text, level
    finished_signal = pyqtSignal(str)              # downloaded file path
    error_signal = pyqtSignal(str)

    def __init__(self, url: str, quality: str, output_folder: str, 
                 cookies_source: str = "firefox", 
                 section_start: float = None, section_end: float = None,
                 no_audio: bool = False):
        super().__init__()
        self.url = url.strip()
        self.quality = quality
        self.output_folder = output_folder
        self.cookies_source = cookies_source
        self.section_start = section_start
        self.section_end = section_end
        self.no_audio = no_audio
        self.is_cancelled = False
        self.downloaded_path = ""

    def run(self):
        try:
            is_clip = (self.section_start is not None and self.section_end is not None and self.section_end > self.section_start)
            
            if is_clip:
                dur = self.section_end - self.section_start
                audio_note = tr_text(' (NO AUDIO)') if (self.no_audio and self.quality != "mp3") else ""
                self.log_signal.emit(
                    tr_text('[yt-dlp] Downloading only the selected clip{0} ({1:.2f} s)…', audio_note, dur),
                    "info"
                )
            else:
                audio_note = tr_text(' (NO AUDIO)') if (self.no_audio and self.quality != "mp3") else ""
                self.log_signal.emit(tr_text('[yt-dlp] Downloading full video{0}: {1}', audio_note, self.url), "info")

            ydl_opts = get_base_ydl_opts(self.cookies_source, self.log_signal)

            # Format selection
            if self.no_audio and self.quality != "mp3":
                self.log_signal.emit(tr_text('[yt-dlp] Downloading video without audio.'), "info")
                if self.quality == "best":
                    fmt = "bestvideo/best"
                elif self.quality == "1080":
                    fmt = "bestvideo[height<=1080]/best[height<=1080]"
                elif self.quality == "720":
                    fmt = "bestvideo[height<=720]/best[height<=720]"
                elif self.quality == "480":
                    fmt = "bestvideo[height<=480]/best[height<=480]"
                else:
                    fmt = "bestvideo/best"
                postprocessors = []
            elif self.quality == "best":
                fmt = "bestvideo+bestaudio/best"
                postprocessors = []
            elif self.quality == "1080":
                fmt = "bestvideo[height<=1080]+bestaudio/best[height<=1080]"
                postprocessors = []
            elif self.quality == "720":
                fmt = "bestvideo[height<=720]+bestaudio/best[height<=720]"
                postprocessors = []
            elif self.quality == "480":
                fmt = "bestvideo[height<=480]+bestaudio/best[height<=480]"
                postprocessors = []
            elif self.quality == "mp3":
                fmt = "bestaudio/best"
                postprocessors = [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "320",
                }]
            else:
                fmt = "bestvideo+bestaudio/best"
                postprocessors = []

            if is_clip:
                outtmpl = os.path.join(
                    self.output_folder, 
                    f"%(title).60s_clip_{int(self.section_start)}s_{int(self.section_end)}s [%(id)s].%(ext)s"
                )
                # Smart selective range download: yt-dlp fetches only bytes for this time interval!
                def range_func(info_dict, ydl):
                    return [{
                        "start_time": self.section_start,
                        "end_time": self.section_end
                    }]
                ydl_opts["download_ranges"] = range_func
                ydl_opts["force_keyframes_at_cuts"] = True
            else:
                outtmpl = os.path.join(self.output_folder, "%(title).80s [%(id)s].%(ext)s")

            ydl_opts["format"] = fmt
            ydl_opts["outtmpl"] = outtmpl
            ydl_opts["progress_hooks"] = [self._progress_hook]
            ydl_opts["postprocessors"] = postprocessors
            ydl_opts["merge_output_format"] = "mp4" if self.quality != "mp3" else None

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=True)
                
                if "requested_downloads" in info and info["requested_downloads"]:
                    self.downloaded_path = info["requested_downloads"][0]["filepath"]
                else:
                    self.downloaded_path = ydl.prepare_filename(info)
                    if self.quality == "mp3":
                        base, _ = os.path.splitext(self.downloaded_path)
                        self.downloaded_path = f"{base}.mp3"
                    elif not os.path.exists(self.downloaded_path):
                        base, _ = os.path.splitext(self.downloaded_path)
                        mp4_candidate = f"{base}.mp4"
                        if os.path.exists(mp4_candidate):
                            self.downloaded_path = mp4_candidate

            # If no_audio was requested, ensure audio track is completely stripped
            if self.no_audio and self.quality != "mp3" and os.path.exists(self.downloaded_path):
                try:
                    ffmpeg_bin = get_ffmpeg_path()
                    temp_muted = self.downloaded_path + ".muted.mp4"
                    cmd = [ffmpeg_bin, "-y", "-i", self.downloaded_path, "-c:v", "copy", "-an", temp_muted]
                    res = subprocess.run(
                        cmd, 
                        stdout=subprocess.DEVNULL, 
                        stderr=subprocess.DEVNULL, 
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                    )
                    if res.returncode == 0 and os.path.exists(temp_muted) and os.path.getsize(temp_muted) > 0:
                        os.replace(temp_muted, self.downloaded_path)
                except Exception:
                    pass

            if os.path.exists(self.downloaded_path):
                size_mb = os.path.getsize(self.downloaded_path) / (1024 * 1024)
                if is_clip:
                    self.log_signal.emit(
                        tr_text('[Done] Clip downloaded: {0} ({1:.2f} MB)', os.path.basename(self.downloaded_path), size_mb),
                        "success"
                    )
                else:
                    self.log_signal.emit(
                        tr_text('[Done] Video downloaded: {0} ({1:.2f} MB)', os.path.basename(self.downloaded_path), size_mb),
                        "success"
                    )
                self.progress_signal.emit(100.0, "0.0 MB/s", tr_text('Done'))
                self.finished_signal.emit(self.downloaded_path)
            else:
                self.error_signal.emit(tr_text('The downloaded file could not be found.'))

        except Exception as e:
            err = str(e)
            if "Sign in to confirm you're not a bot" in err:
                msg = (
                    tr_text('YouTube requested verification.\n\nSelect Firefox in the top bar or specify a cookies.txt file.')
                )
            elif "DPAPI" in err:
                msg = tr_text('The browser blocked cookie access via DPAPI. Select Firefox or a cookies.txt file.')
            else:
                msg = err

            self.log_signal.emit(tr_text('Download failed: {0}', msg), "error")
            self.error_signal.emit(msg)

    def _progress_hook(self, d):
        if self.is_cancelled:
            raise Exception(tr_text('Download cancelled.'))

        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            speed = d.get("speed") or 0
            eta = d.get("eta") or 0

            percent = 0.0
            if total > 0:
                percent = round((downloaded / total) * 100, 1)

            speed_mb = (speed / (1024 * 1024)) if speed else 0.0
            speed_text = f"{speed_mb:.1f} MB/s"
            
            if eta:
                mins, secs = divmod(int(eta), 60)
                eta_text = f"{mins:02d}:{secs:02d}"
            else:
                eta_text = "--:--"

            self.progress_signal.emit(percent, speed_text, eta_text)
        elif status == "finished":
            self.log_signal.emit(tr_text('Finishing clip…'), "info")
