from localization import tr_text
import os
import tempfile
import shutil

CACHE_FOLDER = os.path.join(tempfile.gettempdir(), "JCD_Temp_Cache")

def get_cache_dir() -> str:
    os.makedirs(CACHE_FOLDER, exist_ok=True)
    return CACHE_FOLDER

def clear_temp_cache():
    """
    Cleans up all cached video files in the temporary directory.
    Called on app startup, shutdown, and when loading a new video.
    """
    if os.path.exists(CACHE_FOLDER):
        try:
            for item in os.listdir(CACHE_FOLDER):
                item_path = os.path.join(CACHE_FOLDER, item)
                try:
                    if os.path.isfile(item_path) or os.path.islink(item_path):
                        os.unlink(item_path)
                    elif os.path.isdir(item_path):
                        shutil.rmtree(item_path, ignore_errors=True)
                except Exception:
                    pass
        except Exception:
            pass

def get_cache_size_bytes() -> int:
    total = 0
    if os.path.exists(CACHE_FOLDER):
        for root, dirs, files in os.walk(CACHE_FOLDER):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    total += os.path.getsize(fp)
                except Exception:
                    pass
    return total

def format_bytes(b: int) -> str:
    if b <= 0:
        return tr_text('0 MB')
    elif b < 1024 * 1024:
        return tr_text('{0:.1f} KB', b / 1024)
    elif b < 1024 * 1024 * 1024:
        return tr_text('{0:.1f} MB', b / (1024 * 1024))
    else:
        return tr_text('{0:.2f} GB', b / (1024 * 1024 * 1024))

def get_cache_size_str() -> str:
    return format_bytes(get_cache_size_bytes())

def get_cache_file_count() -> int:
    count = 0
    if os.path.exists(CACHE_FOLDER):
        for root, dirs, files in os.walk(CACHE_FOLDER):
            count += len(files)
    return count
