# Changelog

## [1.6.2](https://github.com/Andyrud/JumboCutDownloader/releases/tag/v1.6.2)

- Show preview frames while dragging the playhead or IN/OUT markers in cached and downloaded videos. Resume playback on release only if it was playing before the drag.
- Install matching versions of yt-dlp (2026.12.12) and EJS (0.9.0) for YouTube.

## [1.6.1](https://github.com/Andyrud/JumboCutDownloader/releases/tag/v1.6.1)

- Desktop and Start menu shortcuts now use a dedicated versioned icon to avoid stale artwork after upgrades.

## [1.6](https://github.com/Andyrud/JumboCutDownloader/releases/tag/v1.6)

- Check for stable GitHub releases at startup or from the JCD menu.
- Confirm before downloading. Cancel downloads or defer installation while working.
- Verify installer size and SHA-256, install in place and reopen JCD after setup.

## [1.5](https://github.com/Andyrud/JumboCutDownloader/releases/tag/v1.5)

- Choose English or Russian in setup and in the app. The installer sets the initial language.
- Switch languages from the top bar. During a session the app saves your choice for the next launch so you can finish your work.
- Updated the app, installer and project artwork with a separate silver J and blue download arrow.

## [1.4](https://github.com/Andyrud/JumboCutDownloader/releases/tag/v1.4)

- Improved text contrast in dropdown menus.
- Fixed extra footage before the IN marker in single and batch exports from cached or downloaded videos. These clips are re-encoded as MP4 (H.264).
- Added a Windows installer that downloads yt-dlp, EJS, Deno and FFmpeg and verifies their checksums.

## 1.3

- Stream playback and temporary caching.
- IN and OUT markers, frame stepping and timeline zoom.
- Batch export of selected clips.
