import os
import subprocess
from PyQt6.QtCore import QThread, pyqtSignal
from ffmpeg_helper import get_ffmpeg_path

def sec_to_timecode(seconds: float) -> str:
    total_ms = int(round(seconds * 1000))
    ms = total_ms % 1000
    total_s = total_ms // 1000
    s = total_s % 60
    total_m = total_s // 60
    m = total_m % 60
    h = total_m // 60
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def clip_extension(ext):
    return ".mp3" if ext.lower() == ".mp3" else ".mp4"


def clip_command(ffmpeg, source, output, start, end, no_audio):
    if not 0 <= start < end:
        raise ValueError("Проверьте границы фрагмента IN и OUT.")
    # Accurate input seek discards frames before IN when encoding.
    cmd = [ffmpeg, "-y", "-ss", sec_to_timecode(start), "-i", source,
           "-t", sec_to_timecode(end - start)]
    if output.lower().endswith(".mp3"):
        return cmd + ["-vn", "-c:a", "libmp3lame", "-b:a", "320k", output]
    cmd += ["-map", "0:V:0", "-c:v", "libx264", "-preset", "fast",
            "-crf", "18", "-pix_fmt", "yuv420p",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2"]
    if no_audio:
        cmd += ["-an"]
    else:
        cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "192k"]
    return cmd + [output]


class TrimWorker(QThread):
    log_signal = pyqtSignal(str, str)
    finished_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)

    def __init__(self, input_file: str, output_file: str, start_sec: float, end_sec: float, no_audio: bool = False):
        super().__init__()
        self.input_file = input_file
        self.output_file = output_file
        self.start_sec = max(0.0, start_sec)
        self.end_sec = end_sec
        self.no_audio = no_audio

    def run(self):
        try:
            ffmpeg_bin = get_ffmpeg_path()
            start_tc = sec_to_timecode(self.start_sec)
            end_tc = sec_to_timecode(self.end_sec)
            duration = self.end_sec - self.start_sec

            audio_mode_str = " (БЕЗ АУДИО)" if self.no_audio else ""
            self.log_signal.emit(
                f"[FFmpeg] Нарезка фрагмента{audio_mode_str}: {start_tc} ➜ {end_tc} (длина: {duration:.2f} сек)...", 
                "info"
            )

            cmd = clip_command(ffmpeg_bin, self.input_file, self.output_file,
                               self.start_sec, self.end_sec, self.no_audio)

            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                errors="ignore",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )

            stdout, stderr = process.communicate()

            if process.returncode != 0:
                self.log_signal.emit(f"[FFmpeg Ошибка]: {stderr[-500:] if stderr else 'Неизвестная ошибка'}", "error")
                self.error_signal.emit("Ошибка обработки в FFmpeg.")
                return

            if os.path.exists(self.output_file):
                file_size_mb = os.path.getsize(self.output_file) / (1024 * 1024)
                self.log_signal.emit(
                    f"[FFmpeg Успех] Фрагмент сохранен: {os.path.basename(self.output_file)} ({file_size_mb:.2f} MB)", 
                    "success"
                )
                self.finished_signal.emit(self.output_file)
            else:
                self.error_signal.emit("Файл клипа не найден после нарезки.")

        except Exception as e:
            self.log_signal.emit(f"[Исключение нарезки]: {str(e)}", "error")
            self.error_signal.emit(str(e))
