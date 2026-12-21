from localization import tr_text
import os
import subprocess
from PyQt6.QtCore import QThread, pyqtSignal
from ffmpeg_helper import get_ffmpeg_path
from trimmer import clip_command, clip_extension

class BatchTrimWorker(QThread):
    log_signal = pyqtSignal(str, str)
    progress_signal = pyqtSignal(int, int)    # current_index, total_count
    finished_signal = pyqtSignal(list)        # list of output file paths
    error_signal = pyqtSignal(str)

    def __init__(self, source_file: str, cuts: list, download_folder: str, no_audio: bool = False):
        """
        cuts: list of (cut_index, start_sec, end_sec)
        """
        super().__init__()
        self.source_file = source_file
        self.cuts = cuts
        self.download_folder = download_folder
        self.no_audio = no_audio
        self.is_cancelled = False

    def run(self):
        try:
            ffmpeg_bin = get_ffmpeg_path()
            base, ext = os.path.splitext(os.path.basename(self.source_file))
            audio_tag = "_no_audio" if self.no_audio else ""
            total = len(self.cuts)
            saved_files = []

            self.log_signal.emit(tr_text('[Batch] Exporting {0} clips…', total), "info")

            for idx, (cut_num, s_sec, e_sec) in enumerate(self.cuts):
                if self.is_cancelled:
                    self.log_signal.emit(tr_text('[Batch] Cancelled by user.'), "warning")
                    break

                self.progress_signal.emit(idx + 1, total)

                dur = e_sec - s_sec

                out_filename = f"{base}_cut_{cut_num:02d}_{int(s_sec)}s_{int(e_sec)}s{audio_tag}{clip_extension(ext)}"
                out_path = os.path.join(self.download_folder, out_filename)

                # Ensure unique filename
                if os.path.exists(out_path):
                    stem, oext = os.path.splitext(out_filename)
                    cnt = 1
                    while os.path.exists(os.path.join(self.download_folder, f"{stem}_{cnt}{oext}")):
                        cnt += 1
                    out_path = os.path.join(self.download_folder, f"{stem}_{cnt}{oext}")

                cmd = clip_command(ffmpeg_bin, self.source_file, out_path,
                                   s_sec, e_sec, self.no_audio)

                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True, errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                _, stderr = proc.communicate()

                if proc.returncode == 0 and os.path.exists(out_path):
                    mb = os.path.getsize(out_path) / (1024 * 1024)
                    saved_files.append(out_path)
                    self.log_signal.emit(
                        tr_text('[Clip #{0}] Saved {1} ({2:.2f} s, {3:.2f} MB)', cut_num, os.path.basename(out_path), dur, mb),
                        "success"
                    )
                else:
                    self.log_signal.emit(
                        tr_text('[Clip #{0}] Error: {1}', cut_num, stderr[-200:] if stderr else tr_text('FFmpeg failed')),
                        "error"
                    )

            self.finished_signal.emit(saved_files)

        except Exception as e:
            self.log_signal.emit(tr_text('[Batch] Export failed: {0}', e), "error")
            self.error_signal.emit(str(e))
