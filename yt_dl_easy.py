#!/usr/bin/env python3
"""YT-DL Easy Py: cross-platform interactive frontend for yt-dlp."""
from __future__ import annotations
import argparse, json, os, re, shlex, shutil, subprocess, sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

APP, VERSION = "YT-DL Easy Py", "1.4.0"

class UI:
    def __init__(self, color=True):
        self.color = color and sys.stdout.isatty() and "NO_COLOR" not in os.environ
        if self.color and os.name == "nt":
            try:
                import ctypes
                k = ctypes.windll.kernel32; h = k.GetStdHandle(-11); mode = ctypes.c_uint()
                if k.GetConsoleMode(h, ctypes.byref(mode)): k.SetConsoleMode(h, mode.value | 4)
            except Exception: self.color = False
    def p(self, s, c): return f"\033[{c}m{s}\033[0m" if self.color else s
    def banner(self):
        print(self.p("=" * 68, "36")); print(self.p(f"  {APP}  |  v{VERSION}", "1;36")); print(self.p("=" * 68, "36"))
    def info(self,s): print(self.p("[i] ","36")+s)
    def ok(self,s): print(self.p("[+] ","32")+s)
    def warn(self,s): print(self.p("[!] ","33")+s)
    def error(self,s): print(self.p("[x] ","31")+s)

def yes_no(prompt, default=True):
    while True:
        a=input(f"{prompt} {'[Y/n]' if default else '[y/N]'} ").strip().lower()
        if not a: return default
        if a in ("y","yes"): return True
        if a in ("n","no"): return False
        print("Please enter Y or N.")

def choice(prompt, allowed, default=None):
    while True:
        a=input(prompt).strip().lower()
        if not a and default is not None: return default
        if a in allowed: return a
        print("Invalid choice. Available options: "+", ".join(sorted(allowed)))

def playlist_from_url(url):
    p=urlparse(url); q=parse_qs(p.query)
    if q.get("list") and (p.hostname or "").endswith(("youtube.com","youtu.be")):
        return "https://www.youtube.com/playlist?list="+q["list"][0]
    return None

def is_url(s):
    p=urlparse(s); return p.scheme in ("http","https") and bool(p.netloc)

def resolve_exe(name):
    found=shutil.which(name)
    if found: return found
    p=Path(name).expanduser()
    if p.is_file(): return str(p.resolve())
    local=Path(__file__).resolve().parent/name
    return str(local.resolve()) if local.is_file() else None

def run(cmd, capture=False):
    try:
        return subprocess.run(cmd, text=True, encoding="utf-8", errors="replace",
                              stdout=subprocess.PIPE if capture else None,
                              stderr=subprocess.STDOUT if capture else None, check=False)
    except KeyboardInterrupt:
        print("\nInterrupted."); return subprocess.CompletedProcess(cmd,130)
    except OSError as e:
        print(f"Could not start yt-dlp: {e}"); return subprocess.CompletedProcess(cmd,1)

def read_urls(path):
    with path.open(encoding="utf-8-sig") as f:
        return [x.strip() for x in f if x.strip() and not x.lstrip().startswith("#")]

def fetch_video_info(exe, url, ui, format_selector=None, quiet=False):
    """Fetch one video's metadata as JSON, optionally resolving a format selector."""
    command = [exe, "--no-warnings", "--no-playlist"]
    if format_selector:
        command += ["-f", format_selector]
    command += ["--dump-single-json", "--skip-download", url]
    try:
        result = subprocess.run(
            command,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except OSError as exc:
        if not quiet:
            ui.error(f"Could not retrieve format information: {exc}")
        return None
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        if not quiet:
            ui.error("yt-dlp could not retrieve video information.")
            if detail:
                print(detail[-1800:])
        return None
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        if not quiet:
            ui.error(f"Could not parse yt-dlp's JSON format information: {exc}")
            detail = (result.stderr or result.stdout or "").strip()
            if detail:
                print(detail[-1800:])
        return None
    if not isinstance(data, dict):
        if not quiet:
            ui.error("yt-dlp returned an unexpected video information structure.")
        return None
    return data


def _stream_is_missing(codec):
    return codec is None or str(codec).strip().lower() in {"", "none"}


def get_stream_formats(info, stream_type):
    """Return audio-only, video-only, or muxed A/V formats."""
    formats = info.get("formats") or []
    selected = []
    for item in formats:
        if not isinstance(item, dict) or item.get("format_id") is None:
            continue
        has_video = not _stream_is_missing(item.get("vcodec"))
        has_audio = not _stream_is_missing(item.get("acodec"))
        if stream_type == "audio" and has_audio and not has_video:
            selected.append(item)
        elif stream_type == "video" and has_video and not has_audio:
            selected.append(item)
        elif stream_type == "combined" and has_video and has_audio:
            selected.append(item)
    return selected


def _format_size(value):
    if not isinstance(value, (int, float)) or value <= 0:
        return "—"
    amount = float(value)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if amount < 1024 or unit == "GiB":
            return f"{amount:.1f}{unit}"
        amount /= 1024
    return "—"


def _format_rate(value):
    if not isinstance(value, (int, float)) or value <= 0:
        return "—"
    return f"{value:.0f}k"


def _short(value, width):
    value = str(value or "—").replace("\n", " ").replace("\r", " ")
    if len(value) > width:
        return value[:max(1, width - 1)] + "…"
    return value


def _audio_track_tag(fmt):
    evidence = " ".join(str(fmt.get(key) or "") for key in ("format_note", "format", "language"))
    has_original = bool(re.search(r"(?i)\boriginal\b", evidence))
    has_default = bool(re.search(r"(?i)\bdefault\b", evidence))
    if has_original and has_default:
        return "ORIG+DEF"
    if has_original:
        return "ORIGINAL"
    if has_default:
        return "DEFAULT"
    return ""


def _is_original_audio(fmt):
    return bool(_audio_track_tag(fmt))


def _language_label(value):
    """Make common BCP-47 language tags readable; preserve unknown tags verbatim."""
    if not value:
        return "Unknown"
    value = str(value)
    known = {
        "ru": "Russian", "en": "English", "en-us": "English (US)",
        "en-gb": "English (UK)", "en-au": "English (Australia)",
        "uk": "Ukrainian", "de": "German", "fr": "French",
        "es": "Spanish", "it": "Italian", "pt": "Portuguese",
        "pt-br": "Portuguese (Brazil)", "ja": "Japanese",
        "ko": "Korean", "zh": "Chinese", "zh-cn": "Chinese (Simplified)",
        "zh-tw": "Chinese (Traditional)", "pl": "Polish", "tr": "Turkish",
        "nl": "Dutch", "ar": "Arabic", "hi": "Hindi", "und": "Unknown",
    }
    return known.get(value.lower(), value)


def _video_codec_label(codec):
    codec = str(codec or "unknown")
    low = codec.lower()
    if "av01" in low or "av1" in low:
        return "AV1", "1;35"
    if "avc1" in low or "h264" in low or "h.264" in low:
        return "H.264", "1;34"
    if re.search(r"vp0?9", low):
        return "VP9", "1;36"
    return codec, None


def _audio_codec_label(codec):
    codec = str(codec or "unknown")
    low = codec.lower()
    if "mp4a" in low or "aac" in low:
        return "AAC", None
    if "opus" in low:
        return "Opus", None
    if "vorbis" in low:
        return "Vorbis", None
    if "mp3" in low:
        return "MP3", None
    return codec, None


def _safe_filename_token(value, fallback="Unknown"):
    """Turn format metadata into a compact, cross-platform filename component."""
    value = str(value or "").strip()
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", value)
    value = re.sub(r"\s+", "-", value)
    value = re.sub(r"-+", "-", value).strip(" .-_")
    return value or fallback


def _audio_language_name(fmt):
    value = fmt.get("language")
    if value:
        value = _language_label(value)
    else:
        # format_note sometimes includes a spoken-language label, but can also
        # contain unrelated values such as "medium" or "DASH". Do not mistake
        # those values for a language in the filename.
        note = str(fmt.get("format_note") or "")
        candidate = re.split(r"(?i)\b(?:original|default)\b", note, maxsplit=1)[0]
        candidate = candidate.split(",", 1)[0].strip()
        known_names = {
            "russian", "english", "english (us)", "english (uk)",
            "english (australia)", "ukrainian", "german", "french",
            "spanish", "italian", "portuguese", "portuguese (brazil)",
            "japanese", "korean", "chinese", "chinese (simplified)",
            "chinese (traditional)", "polish", "turkish", "dutch", "arabic", "hindi",
        }
        if candidate.lower() in known_names or re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})?", candidate.lower()):
            value = _language_label(candidate)
        else:
            value = "Unknown"
    value = re.sub(r"(?i)\s*(?:original|default)\b.*$", "", str(value)).strip()
    return _safe_filename_token(value)


def audio_filename_suffix(fmt):
    fmt_id = _safe_filename_token(fmt.get("format_id"))
    language = _audio_language_name(fmt)
    codec, _ = _audio_codec_label(fmt.get("acodec"))
    codec = _safe_filename_token(codec)
    return f"-{fmt_id}-{language}-{codec}"


def video_filename_suffix(fmt):
    fmt_id = _safe_filename_token(fmt.get("format_id"))
    height = fmt.get("height")
    if not isinstance(height, (int, float)) or height <= 0:
        resolution = str(fmt.get("resolution") or "")
        match = re.search(r"x(\d+)", resolution)
        height = int(match.group(1)) if match else None
    resolution_tag = f"{int(height)}p" if isinstance(height, (int, float)) and height > 0 else "Unknown-resolution"
    codec, _ = _video_codec_label(fmt.get("vcodec"))
    codec = _safe_filename_token(codec).lower()
    return f"-{fmt_id}-{resolution_tag}-{codec}"


def av_filename_suffix(fmt):
    """Only add the chosen audio language when saving a video+audio file."""
    return "-" + _audio_language_name(fmt)


def _selected_audio_format(info):
    """Find the audio component from yt-dlp's resolved or sorted format metadata."""
    requested = info.get("requested_formats") or []
    # Prefer an audio-only component when yt-dlp resolved a separate A/V pair.
    for fmt in requested:
        if (isinstance(fmt, dict)
                and not _stream_is_missing(fmt.get("acodec"))
                and _stream_is_missing(fmt.get("vcodec"))):
            return fmt
    for fmt in requested:
        if isinstance(fmt, dict) and not _stream_is_missing(fmt.get("acodec")):
            return fmt
    if not _stream_is_missing(info.get("acodec")):
        return info
    # Some yt-dlp versions/extractors omit requested_formats from JSON output.
    # Their formats list is sorted by yt-dlp's preference, best first at the end.
    audio_only = get_stream_formats(info, "audio")
    if audio_only:
        return audio_only[-1]
    muxed = get_stream_formats(info, "combined")
    return muxed[-1] if muxed else None


def _auto_av_filename_suffix(exe, url, selector, ui):
    """Resolve the actual audio language selected by yt-dlp for a single video."""
    selected_info = fetch_video_info(exe, url, ui, format_selector=selector, quiet=True)
    audio_fmt = _selected_audio_format(selected_info) if selected_info else None
    if audio_fmt:
        return av_filename_suffix(audio_fmt)
    # This template fallback is useful for extractors whose simulated JSON does
    # not expose requested_formats even though the download will resolve it.
    return "-%(requested_formats.1.language,language|Unknown)s"


def build_output_template(output_dir, playlist_mode, file_mode, suffix=""):
    if playlist_mode and not file_mode:
        name = "%(playlist_index)03d - %(title)s" + suffix + ".%(ext)s"
        return str(output_dir / "%(playlist_title)s" / name)
    return str(output_dir / ("%(title)s" + suffix + ".%(ext)s"))


def display_stream_formats(formats, stream_type, ui):
    """Print a compact aligned table derived from JSON metadata."""
    if stream_type == "audio":
        print("\nAudio-only formats")
        print(ui.p("ID        EXT    LANGUAGE             TAG        CH  SIZE      RATE    CODEC", "1;36"))
        print("-" * 91)
        for fmt in formats:
            fmt_id = _short(fmt.get("format_id"), 9)
            ext = _short(fmt.get("ext"), 5)
            language = _short(_language_label(fmt.get("language") or fmt.get("format_note")), 20)
            tag = _audio_track_tag(fmt)
            original = bool(tag)
            channels = fmt.get("audio_channels") or "—"
            size = _format_size(fmt.get("filesize") or fmt.get("filesize_approx"))
            rate = _format_rate(fmt.get("abr") or fmt.get("tbr"))
            codec, _ = _audio_codec_label(fmt.get("acodec"))
            line = f"{fmt_id:<9} {ext:<5} {language:<20} {tag:<10} {str(channels):>3} {size:>9} {rate:>7} {_short(codec, 14)}"
            print(ui.p(line, "1;32") if original else line)
        print("\nGreen rows are audio tracks yt-dlp marks as original/default.")
    else:
        print("\nVideo-only formats")
        print(ui.p("ID        EXT    RESOLUTION     FPS  SIZE       RATE    VIDEO CODEC", "1;36"))
        print("-" * 83)
        for fmt in formats:
            fmt_id = _short(fmt.get("format_id"), 9)
            ext = _short(fmt.get("ext"), 5)
            resolution = fmt.get("resolution")
            if not resolution or resolution == "未知":
                width, height = fmt.get("width"), fmt.get("height")
                resolution = f"{width}x{height}" if width and height else "—"
            fps = fmt.get("fps")
            fps_text = f"{fps:g}" if isinstance(fps, (int, float)) else "—"
            size = _format_size(fmt.get("filesize") or fmt.get("filesize_approx"))
            rate = _format_rate(fmt.get("vbr") or fmt.get("tbr"))
            codec, color = _video_codec_label(fmt.get("vcodec"))
            line = f"{fmt_id:<9} {ext:<5} {_short(resolution, 14):<14} {fps_text:>4} {size:>9} {rate:>7} {_short(codec, 18)}"
            print(ui.p(line, color) if color else line)
        print("\nCodec colors: AV1 = magenta, H.264 = blue, VP9 = cyan.")


def ask_stream_id(label, formats, default=None):
    """Require a listed format ID, or return a documented default when allowed."""
    valid_ids = {str(item.get("format_id")) for item in formats}
    while True:
        suffix = f" [{default}]" if default else ""
        value = input(f"{label}{suffix} (or Q to cancel): ").strip()
        if not value and default:
            return default
        if value.lower() in {"q", "quit", "cancel"}:
            return None
        if value in valid_ids:
            return value
        if not value:
            print("A format ID is required. Choose one of the IDs listed above.")
        else:
            print("Unknown format ID. Enter one of the IDs listed above.")


def select_format(exe, url, ui, allow_manual=True):
    print("\nFormat options")
    print("  1) Best available video + audio (automatic; recommended)")
    print("  2) Choose video and audio formats separately")
    print("  3) Best single-file format (no merging)")
    print("  4) Best video + audio, prefer MP4 container")
    print("  5) Audio only (choose an audio stream)")
    print("  6) Extract selected audio stream to MP3")
    print("  7) Video only (choose a video stream)")
    if not allow_manual:
        print("  Note: playlist / URL-list mode uses automatic stream selection per item.")
    c = choice("Select format [1]: ", set("1234567"), "1")

    av_selector = "bv*+ba/b"
    if c == "1":
        suffix = _auto_av_filename_suffix(exe, url, av_selector, ui) if allow_manual else "-%(requested_formats.1.language,language|Unknown)s"
        return ["-f", av_selector], "Best available video + audio", suffix
    if c == "4":
        suffix = _auto_av_filename_suffix(exe, url, av_selector, ui) if allow_manual else "-%(requested_formats.1.language,language|Unknown)s"
        return ["-f", av_selector, "--merge-output-format", "mp4"], "Best video + audio (MP4)", suffix

    if c == "3":
        if not allow_manual:
            # Keep the promise of a pre-merged/single-file download for each item.
            return ["-f", "b"], "Best single-file format", "-%(language|Unknown)s"
        info = fetch_video_info(exe, url, ui)
        if not info:
            return None, None, None
        combined = get_stream_formats(info, "combined")
        if not combined:
            ui.error("No single-file format containing both video and audio is available for this video.")
            ui.info("This option cannot merge separate streams. Choose option 1 or 2 to download both streams, or cancel.")
            if yes_no("Return to the format menu?", default=True):
                return select_format(exe, url, ui, allow_manual=True)
            return None, None, None
        # yt-dlp returns its format list sorted from lower to higher preference;
        # the last matching entry is therefore its best available muxed format.
        best_muxed = combined[-1]
        suffix = av_filename_suffix(best_muxed)
        return ["-f", str(best_muxed.get("format_id"))], "Best single-file format", suffix

    if c not in {"2", "5", "6", "7"}:
        return None, None, None

    if not allow_manual:
        automatic = {
            "2": (["-f", "bv*+ba/b"], "Best video + audio (automatic per item)", "-%(requested_formats.1.language,language|Unknown)s"),
            "5": (["-f", "bestaudio"], "Best audio stream (automatic per item)", "-%(format_id)s-%(language|Unknown)s-%(acodec)s"),
            "6": (["-f", "bestaudio", "-x", "--audio-format", "mp3"], "Best audio to MP3 (automatic per item)", "-%(format_id)s-%(language|Unknown)s-%(acodec)s"),
            "7": (["-f", "bestvideo"], "Best video stream (automatic per item)", "-%(format_id)s-%(height&{}p|Unknown)s-%(vcodec)s"),
        }
        return automatic[c]

    info = fetch_video_info(exe, url, ui)
    if not info:
        return None, None, None

    if c == "2":
        video_formats = get_stream_formats(info, "video")
        audio_formats = get_stream_formats(info, "audio")
        if not video_formats or not audio_formats:
            ui.error("Could not find both video-only and audio-only formats for this video.")
            return None, None, None
        display_stream_formats(video_formats, "video", ui)
        video_id = ask_stream_id("Video format ID", video_formats, default="bestvideo")
        if video_id is None:
            ui.info("Format selection cancelled.")
            return None, None, None
        display_stream_formats(audio_formats, "audio", ui)
        audio_id = ask_stream_id("Audio format ID", audio_formats, default="bestaudio")
        if audio_id is None:
            ui.info("Format selection cancelled.")
            return None, None, None
        audio_fmt = next((item for item in audio_formats if str(item.get("format_id")) == audio_id), None)
        if audio_fmt is None and audio_id == "bestaudio" and audio_formats:
            audio_fmt = audio_formats[-1]
        suffix = av_filename_suffix(audio_fmt or {})
        return ["-f", f"{video_id}+{audio_id}"], f"Video {video_id} + audio {audio_id}", suffix

    stream_type = "audio" if c in {"5", "6"} else "video"
    formats = get_stream_formats(info, stream_type)
    if not formats:
        ui.error(f"No {stream_type}-only formats were found for this video.")
        ui.info("Try updating yt-dlp. You can also inspect the available formats with: yt-dlp -F URL")
        return None, None, None
    display_stream_formats(formats, stream_type, ui)
    selected_id = ask_stream_id("Audio format ID" if stream_type == "audio" else "Video format ID", formats)
    if selected_id is None:
        ui.info("Format selection cancelled.")
        return None, None, None
    selected_fmt = next((item for item in formats if str(item.get("format_id")) == selected_id), None)

    if c == "5":
        return ["-f", selected_id], f"Audio only (format {selected_id})", audio_filename_suffix(selected_fmt or {})
    if c == "6":
        return ["-f", selected_id, "-x", "--audio-format", "mp3"], f"Audio to MP3 (format {selected_id})", audio_filename_suffix(selected_fmt or {})
    return ["-f", selected_id], f"Video only (format {selected_id})", video_filename_suffix(selected_fmt or {})


def run_session(a, ui):
    exe=resolve_exe(a.exe)
    if not exe:
        ui.error(f"yt-dlp not found: {a.exe}"); print("Install: python -m pip install -U yt-dlp"); return 2
    if a.desktop:
        desktop=Path.home()/"Desktop"
        if not desktop.exists() and os.name=="nt": desktop=Path(os.environ.get("USERPROFILE",str(Path.home())))/"Desktop"
        out=desktop/"Outputs"
    else:
        out=Path(a.output).expanduser(); out=out if out.is_absolute() else Path.cwd()/out
    out.mkdir(parents=True,exist_ok=True)
    ffmpeg=a.ffmpeg_location or shutil.which("ffmpeg")
    if not ffmpeg: ui.warn("FFmpeg not detected. Install it to merge separate streams or convert audio.")
    if a.debug:
        print(f"Python: {sys.version.split()[0]} | Platform: {sys.platform}\nyt-dlp: {exe}\nOutput: {out}\nFFmpeg: {ffmpeg or 'not detected'}")
    raw=input("\nEnter a video/playlist URL or a text file containing URLs: ").strip().strip('"')
    if not raw: ui.error("No input provided."); return 1
    source=Path(raw).expanduser(); file_mode=source.is_file()
    if file_mode:
        try: urls=read_urls(source)
        except (OSError,UnicodeError) as e: ui.error(f"Cannot read URL file: {e}"); return 1
        if not urls: ui.error("The URL file is empty."); return 1
        if any(not is_url(u) for u in urls): ui.error("The URL file contains a non-HTTP(S) entry."); return 1
        ui.info(f"Loaded {len(urls)} URL(s).")
    else:
        if not is_url(raw): ui.error("Enter a valid HTTP(S) URL or an existing text file."); return 1
        urls=[raw]
    playlist_mode=file_mode
    if not file_mode:
        pl=playlist_from_url(urls[0]); q=parse_qs(urlparse(urls[0]).query)
        if pl and q.get("v"):
            print("\nThis link contains both a video and a playlist.")
            if choice("Download [V]ideo only or [P]laylist? [V]: ",{"v","p"},"v")=="p": urls=[pl]; playlist_mode=True
        elif pl: playlist_mode=True
    if file_mode: playlist_mode=True
    if len(urls)>1: playlist_mode=True
    single_video=len(urls)==1 and not playlist_mode
    if single_video:
        fmt,label,filename_suffix=select_format(exe, urls[0], ui, allow_manual=True)
    else:
        print("\nPlaylist / URL-list mode: the chosen format rule applies to every item.")
        if yes_no("Customize the format?",default=True):
            fmt,label,filename_suffix=select_format(exe, urls[0], ui, allow_manual=False)
        else:
            fmt,label,filename_suffix=["-f","bv*+ba/b"],"Best quality","-%(requested_formats.1.language,language|Unknown)s"
    if not fmt or not label:
        ui.info("Download cancelled before starting.")
        return 0
    count=f"{len(urls)} URL(s)" if file_mode or len(urls)>1 else "the selected video/playlist"
    if not yes_no(f"Start downloading {count} using '{label}'?",True): ui.info("Cancelled."); return 0
    cmd=[exe,"--no-mtime","--embed-metadata"]
    if ffmpeg: cmd += ["--ffmpeg-location",ffmpeg]
    if playlist_mode: cmd += ["--yes-playlist"]
    elif playlist_from_url(urls[0]): cmd += ["--no-playlist"]
    template = build_output_template(out, playlist_mode, file_mode, filename_suffix)
    cmd += ["-o", template] + fmt
    if a.options:
        try: cmd += shlex.split(a.options,posix=(os.name!="nt"))
        except ValueError as e: ui.error(f"Cannot parse --options: {e}"); return 1
    if a.debug: print("\nCommand arguments:\n"+"\n".join(f"  [{i}] {x}" for i,x in enumerate(cmd)))
    print(); ui.info("Downloading. Press Ctrl+C to stop.")
    failed=0
    for i,url in enumerate(urls,1):
        if len(urls)>1: print(f"\n--- URL {i}/{len(urls)} ---")
        result=run(cmd+[url])
        if result.returncode==0: ui.ok("Completed successfully.")
        else: failed+=1; ui.error(f"yt-dlp exited with code {result.returncode}.")
    if failed: ui.warn(f"{failed} of {len(urls)} input(s) failed."); return 1
    ui.ok("All downloads completed."); return 0


def main():
    ap=argparse.ArgumentParser(description="Interactive cross-platform yt-dlp frontend.",formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    ap.add_argument("--exe",default="yt-dlp",help="yt-dlp executable name or path")
    ap.add_argument("--output",default="Outputs",help="Output directory")
    ap.add_argument("--desktop",action="store_true",help="Use Desktop/Outputs")
    ap.add_argument("--ffmpeg-location",help="FFmpeg executable or directory")
    ap.add_argument("--options",default="",help="Additional yt-dlp arguments, quoted as one string")
    ap.add_argument("--no-color",action="store_true",help="Disable terminal colors")
    ap.add_argument("--debug",action="store_true",help="Show diagnostic details")
    ap.add_argument("--version",action="version",version=f"%(prog)s {VERSION}")
    a=ap.parse_args()
    ui=UI(not a.no_color)
    ui.banner()
    while True:
        run_session(a, ui)
        print()
        if not yes_no("Start another download?", default=False):
            ui.info("Goodbye.")
            break
        print("\n" + ui.p("=" * 68, "36") + "\n")
    return 0

if __name__=="__main__":
    try: raise SystemExit(main())
    except KeyboardInterrupt: print("\nCancelled."); raise SystemExit(130)
