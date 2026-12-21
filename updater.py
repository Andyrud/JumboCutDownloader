from localization import tr_text
import os
import sys
import json
import zipfile
import urllib.request
import subprocess
from PyQt6.QtCore import QThread, pyqtSignal

class UpdateYtDlpWorker(QThread):
    progress_signal = pyqtSignal(int, str)      # percent, status
    finished_signal = pyqtSignal(bool, str)     # success, message

    def run(self):
        try:
            self.progress_signal.emit(10, tr_text('Checking for yt-dlp updates…'))
            is_frozen = getattr(sys, 'frozen', False)

            if is_frozen:
                # CRITICAL: In a frozen PyInstaller app, sys.executable is JumboCutDownloader.exe.
                # Never execute sys.executable as a command line interpreter, as it spawns a new window!
                # Instead, download the official yt-dlp wheel from PyPI and unpack directly into _internal.
                app_dir = os.path.dirname(sys.executable)
                target_parent = os.path.join(app_dir, "_internal")
                if not os.path.isdir(target_parent):
                    target_parent = app_dir

                self.progress_signal.emit(20, tr_text('Checking the version on PyPI…'))
                req = urllib.request.Request(
                    "https://pypi.org/pypi/yt-dlp/json",
                    headers={"User-Agent": "Mozilla/5.0"}
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    pypi_data = json.loads(resp.read().decode('utf-8'))
                
                version = pypi_data.get("info", {}).get("version", "latest")
                whl_url = None
                for u in pypi_data.get("urls", []):
                    fn = u.get("filename", "")
                    if fn.endswith("-py2.py3-none-any.whl") or fn.endswith(".whl"):
                        whl_url = u.get("url")
                        break
                
                if not whl_url:
                    whl_url = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.tar.gz"

                self.progress_signal.emit(35, tr_text('Downloading yt-dlp {0}…', version))
                temp_whl = os.path.join(app_dir, "ytdlp_update.zip")

                def hook(count, block_size, total_size):
                    if total_size > 0:
                        pct = int(35 + (count * block_size / total_size) * 45)
                        pct = min(80, pct)
                        self.progress_signal.emit(pct, tr_text('Downloading yt-dlp {0}: {1}%', version, pct))

                urllib.request.urlretrieve(whl_url, temp_whl, reporthook=hook)

                self.progress_signal.emit(85, tr_text('Installing yt-dlp modules…'))
                with zipfile.ZipFile(temp_whl, 'r') as zf:
                    for member in zf.namelist():
                        if member.startswith("yt_dlp/") or member.startswith("yt_dlp\\"):
                            zf.extract(member, target_parent)

                try:
                    os.remove(temp_whl)
                except Exception:
                    pass

                self.progress_signal.emit(100, tr_text('yt-dlp {0} is ready.', version))
                self.finished_signal.emit(True, tr_text('Updated yt-dlp to {0}.', version))
            else:
                # Development mode: pip upgrade with python interpreter
                py_exe = sys.executable
                self.progress_signal.emit(35, tr_text('Downloading yt-dlp via pip…'))
                cmd = [py_exe, "-m", "pip", "install", "--upgrade", "yt-dlp"]
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                self.progress_signal.emit(70, tr_text('Installing package…'))
                stdout, stderr = proc.communicate()
                
                if proc.returncode == 0:
                    self.progress_signal.emit(100, tr_text('yt-dlp updated.'))
                    self.finished_signal.emit(True, tr_text('Updated yt-dlp to the latest version.'))
                else:
                    self.finished_signal.emit(False, tr_text('yt-dlp update failed: {0}', stderr[-200:] if stderr else tr_text('Failed')))
        except Exception as e:
            self.finished_signal.emit(False, tr_text('Could not update yt-dlp: {0}', e))


class UpdateDenoWorker(QThread):
    progress_signal = pyqtSignal(int, str)      # percent, status
    finished_signal = pyqtSignal(bool, str)     # success, message

    def run(self):
        try:
            self.progress_signal.emit(10, tr_text('Connecting to GitHub…'))
            url = "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip"
            if getattr(sys, 'frozen', False):
                # When frozen in PyInstaller onedir, binaries like deno.exe live strictly inside _internal
                target_dir = os.path.join(os.path.dirname(sys.executable), "_internal")
                if not os.path.isdir(target_dir):
                    target_dir = os.path.dirname(sys.executable)

                # Clean up duplicate deno.exe in the root executable folder if present
                root_deno = os.path.join(os.path.dirname(sys.executable), "deno.exe")
                if os.path.exists(root_deno) and os.path.abspath(root_deno) != os.path.abspath(os.path.join(target_dir, "deno.exe")):
                    try:
                        os.remove(root_deno)
                    except Exception:
                        pass
            else:
                target_dir = os.path.dirname(os.path.abspath(__file__))

            temp_zip = os.path.join(target_dir, "deno_update.zip")
            dest_deno = os.path.join(target_dir, "deno.exe")

            def hook(count, block_size, total_size):
                if total_size > 0:
                    pct = int(10 + (count * block_size / total_size) * 75)
                    pct = min(85, pct)
                    self.progress_signal.emit(pct, tr_text('Downloading Deno: {0}%', pct))

            urllib.request.urlretrieve(url, temp_zip, reporthook=hook)
            self.progress_signal.emit(90, tr_text('Extracting Deno to _internal…'))

            with zipfile.ZipFile(temp_zip, 'r') as zf:
                zf.extract("deno.exe", target_dir)

            try:
                os.remove(temp_zip)
            except Exception:
                pass

            self.progress_signal.emit(100, tr_text('Deno updated.'))
            self.finished_signal.emit(True, tr_text('Installed the latest Deno release in _internal.'))
        except Exception as e:
            self.finished_signal.emit(False, tr_text('Deno update failed: {0}', e))
