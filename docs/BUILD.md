# Build for Windows x64

Use Python 3.13 x64. Run these PowerShell commands from the repository root.

## Development

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
~~~

For local playback and downloads, add [FFmpeg](https://ffmpeg.org/download.html) and [Deno](https://github.com/denoland/deno/releases) to PATH or place ffmpeg.exe and deno.exe next to main.py. The installer uses FFmpeg 7.1 and Deno 2.9.8.

~~~powershell
.\.venv\Scripts\python.exe main.py
~~~

The app uses the system language when no preference has been saved. English is the fallback. The installer writes its selection to _internal/language.txt. When running from source, the preference lives alongside main.py.

English strings are the keys in ru.json. Keep numbered placeholders and formatting options consistent across both languages.

## Online installer

Install [Inno Setup](https://jrsoftware.org/isinfo.php) 6.7.3 with Russian language support and add the folder containing ISCC.exe to PATH. Local copies of ffmpeg.exe and deno.exe are optional for building the installer.

~~~powershell
.\.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm Online.spec
ISCC.exe Setup.iss
~~~

The distributable is **dist/JumboCutDownloader-1.6.2-Setup.exe**. The intermediate executable in dist/JumboCutDownloader needs the external packages provided by setup.

Online.spec analyzes yt-dlp imports and excludes yt-dlp and EJS from the bundle. Setup.iss downloads the packages during installation and checks SHA-256 hashes. Update the URLs, checksums and requirements.txt together when changing versions.

## Smoke test

1. Install in a separate folder. Check that the selected language carries over into the app. Test the language menu and dropdown contrast.
2. Cache a 25 fps test video at least 22 seconds long.
3. Export seconds 13 through 21 as a single clip and as part of a batch. Both should contain 200 frames and last 8 seconds.
4. Repeat with audio disabled and verify that the output has no audio track.

Keep configuration, cookies, logs and build output out of commits.

## Release checklist

Run **python -m unittest discover**. Keep VERSION in app_update.py, AppVersion and OutputBaseFilename in Setup.iss, and the download links in README.md in sync. Tag releases as vX.Y or vX.Y.Z. Upload JumboCutDownloader-X.Y-Setup.exe (matching the full tag without the v) to a draft release. Verify the SHA-256 digest and publish as the latest stable release.

When the logo changes, increment the artwork version in ShortcutIcon in Setup.iss so Windows loads a fresh icon for installed shortcuts.
