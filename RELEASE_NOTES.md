# YT-DL Easy Py v1.3.0

This update fixes manual stream selection for audio and video downloads.

### What's changed

- **Audio only (option 5):** displays available audio-only streams and requires the user to select a format ID.
- **Extract audio to MP3 (option 6):** lets the user choose the exact language/track first, then converts that selected stream to MP3.
- **Video only (option 7):** displays available video-only streams and requires a format ID selection.
- **Structured format lists:** uses yt-dlp JSON metadata to build aligned audio and video tables, avoiding fragile parsing of terminal-formatted output.
- **Improved stream details:** shows language, original/default designation, codec, resolution, FPS, bitrate, and estimated size where available.
- **Separate video/audio selection (option 2):** now uses the structured stream lists and retains best-available defaults.

Manual stream IDs are available for individual videos. Playlist and URL-list downloads select a suitable stream automatically for each item because available format IDs may differ between entries.

See `README.md` for usage details and `CHANGELOG.md` for the full change history.
