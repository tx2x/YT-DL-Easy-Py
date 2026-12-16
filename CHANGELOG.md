# Changelog

All notable changes to YT-DL Easy Py are documented in this file.

## [1.3.0]

### Fixed
- Fixed options 5 (Audio only), 6 (Extract audio to MP3), and 7 (Video only) so they no longer silently download yt-dlp's automatic best stream.
- Ensured audio-only selection lists only formats with an audio stream and no video stream.
- Ensured video-only selection lists only formats with a video stream and no audio stream.

### Added
- Added structured format discovery using yt-dlp's JSON metadata rather than parsing its console table.
- Added dedicated audio-only and video-only format tables with language, codec, bitrate, frame rate, and estimated file size where available.
- Added mandatory format-ID selection for options 5, 6, and 7 in single-video mode.
- Added selected-stream MP3 conversion: option 6 now converts the audio format ID chosen by the user.
- Added cancellation via `Q` while choosing a stream.

### Changed
- Option 2 now uses separate structured video-only and audio-only lists while retaining best-available defaults.
- Playlist and multiple-URL downloads use automatic stream selection per item because format IDs can differ between entries; the limitation is documented in README.

### Notes
- Original/default audio highlighting uses only designations present in yt-dlp's metadata.
- FFmpeg is required for MP3 conversion and for merging separate video/audio streams.


## [1.2.0]

### Fixed
- Fixed format-table alignment by removing all injected prefixes and labels from yt-dlp's format rows.
- Kept codec and original/default audio highlighting using color only, preserving the original columns and format IDs.

### Added
- Added separate manual video and audio format selection. Users enter one video format ID and one audio format ID in separate prompts; YT-DL Easy Py constructs the yt-dlp selection expression.
- Added best-available defaults (`bestvideo*` and `bestaudio`) to the separate stream prompts.

### Changed
- Replaced the combined manual `VIDEO+AUDIO` format entry with a guided two-step selection.
- Updated README documentation and release notes for the revised format workflow.

### Notes
- Original/default audio highlighting is based only on labels present in yt-dlp's own format-list output.
- FFmpeg is still required to merge separate video and audio streams.

## [1.1.0]

### Added
- Highlight audio formats that yt-dlp explicitly identifies as `original` or `default`.
- Distinct visual colors/labels for AV1 (`av01`), H.264 (`avc1`), and VP9 (`vp9`) video formats.
- A post-session prompt to start another download without restarting the application.

### Changed
- The repeat-session prompt defaults to **No**. Press Enter to exit.

### Notes
- Original/default audio highlighting depends on yt-dlp including that designation in its format-list output.
