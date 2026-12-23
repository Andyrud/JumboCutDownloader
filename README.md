![Jumbo Cut Downloader for Windows](docs/banner.svg)

<p align="center">
  <a href="https://github.com/Andyrud/JumboCutDownloader/releases/download/v1.6.2/JumboCutDownloader-1.6.2-Setup.exe"><img src="docs/download.svg" width="320" alt="Download for Windows"></a><br>
  <strong>v1.6.2 · Windows x64 · English and Russian</strong><br>
  <a href="https://github.com/Andyrud/JumboCutDownloader/releases">All releases</a> ·
  <a href="CHANGELOG.md">What's new</a> ·
  <a href="https://github.com/Andyrud/JumboCutDownloader/issues/new/choose">Report an issue</a>
</p>

**Jumbo Cut Downloader** lets you preview a video from a link, mark the moments you want and save each clip as a separate file. Stream a single excerpt or cache a video to pick several clips and export them together.

![Jumbo Cut Downloader with three clips and a selection from 13 to 21 seconds](docs/window.png)

## Install

[Download the Windows installer](https://github.com/Andyrud/JumboCutDownloader/releases/download/v1.6.2/JumboCutDownloader-1.6.2-Setup.exe) and choose English or Russian. Setup downloads yt-dlp, EJS, Deno and FFmpeg from PyPI and GitHub and verifies their SHA-256 checksums. You need an internet connection. Python is included.

The app starts in the language you selected during setup. Use the language menu in the top bar to switch. If a link, video or export is active, the change takes effect the next time you open the app.

## Update JCD

Open **JCD → Check for updates** in the top bar. The installed app also checks GitHub for a stable release at startup. Turn off **Check on startup** in the same menu to use manual checks only.

Choose **Later** to keep working. **Update now** downloads the Windows installer and verifies its size and SHA-256 against the GitHub release. Save your clips first. JCD closes for installation and reopens when setup succeeds. The existing installation folder, language preference and settings are retained.

**Coming from v1.5 or earlier?** Run the v1.6.2 installer once to enable in-app updates.

## Save a clip

1. Copy a video link and click **Paste**.
2. Choose **Stream** for direct playback or **Cache** for repeated seeking and batch export.
3. Press **I** at the start and **O** at the end. Select a marker and use **←** or **→** to move it one frame at a time.
4. Click **Download clip**. To save video without sound, check **No audio** first.

![Zoomed timeline with IN and OUT markers](docs/timeline.png)

**For multiple clips**, press **A** after marking each range. Select a clip in the list to adjust its boundaries. Once the full video is cached or downloaded, check the clips you want and click **Export checked clips**.

When cutting from a cached or downloaded video, the app re-encodes each clip as MP4 (H.264). This lets the clip start between keyframes. Re-encoding takes longer than copying the original stream.

<details>
<summary><strong>Keyboard shortcuts</strong></summary>

| Key | Action |
| --- | --- |
| Space | Play or pause |
| I / O | Mark the start or end |
| A | Add a clip |
| ← / → | Move the active marker by one frame |
| Shift + ← / → | Move by one second |
| Ctrl + Shift + ← / → | Move by ten seconds |

</details>

## Feedback

[Report a bug or suggest a feature](https://github.com/Andyrud/JumboCutDownloader/issues/new/choose). Remove private links, local paths and sign-in details before sharing logs.

## Source code

[Build for Windows](docs/BUILD.md) · [Changelog](CHANGELOG.md) · [GNU GPL v3.0](LICENSE)

Use this app only for videos you have permission to download and edit.
