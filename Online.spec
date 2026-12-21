# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import yt_dlp
from PyInstaller.utils.hooks import collect_all

datas = [("ru.json", "."), ('downloader.py', '.'), ('trimmer.py', '.'), ('batch_trimmer.py', '.'), ('updater.py', '.'), ('timeline_slider.py', '.'), ('ffmpeg_helper.py', '.'), ('icon_helper.py', '.'), ('cache_helper.py', '.'), ('jcd_icon.png', '.'), ('jcd_icon.ico', '.')]
binaries = []
hiddenimports = []
tmp_ret = collect_all('yt_dlp')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[str(Path(yt_dlp.__file__).parent / '__pyinstaller')],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['imageio_ffmpeg'],
    noarchive=False,
    optimize=0,
)
# Analyze the complete graph to keep stdlib and optional imports for the external wheel.
def bundled(entry):
    name = entry[0].lower().replace("-", "_")
    return not name.startswith(("yt_dlp", "deno.exe", "ffmpeg.exe"))

a.pure = list(filter(bundled, a.pure))
a.datas = list(filter(bundled, a.datas))
a.binaries = list(filter(bundled, a.binaries))
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='JumboCutDownloader',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['jcd_icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='JumboCutDownloader',
)
