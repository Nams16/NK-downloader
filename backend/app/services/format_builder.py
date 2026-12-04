"""Turn raw yt-dlp format lists into a small, user friendly set of download options.

This module is intentionally pure (no I/O) so that it is easy to unit test.
Every option has an opaque ``id`` that maps to a safe yt-dlp format selector via
:func:`selector_for_option`; arbitrary selectors supplied by clients are never used.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.schemas import FormatOption

_SAFE_FORMAT_ID = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_SKIP_PROTOCOLS = {"mhtml", "f4m", "rtmp", "rtmpe", "rtsp", "mms"}

MP3_OPTION_ID = "a:mp3"


@dataclass(frozen=True)
class DownloadPlan:
    """How to download one option with yt-dlp."""

    selector: str
    extract_mp3: bool = False
    merge: bool = False
    params: dict[str, Any] = field(default_factory=dict)


def _has_video(fmt: dict[str, Any]) -> bool:
    vcodec = fmt.get("vcodec")
    if vcodec == "none":
        return False
    if vcodec:
        return True
    # Unknown codec info: decide from dimensions (common for Instagram progressive MP4s).
    return bool(fmt.get("height") or fmt.get("width"))


def _has_audio(fmt: dict[str, Any]) -> bool:
    acodec = fmt.get("acodec")
    if acodec == "none":
        return False
    if acodec:
        return True
    # Unknown: progressive formats generally include audio; audio-only formats have no video.
    return fmt.get("vcodec") != "none" or not _has_video(fmt)


def _is_usable(fmt: dict[str, Any]) -> bool:
    format_id = str(fmt.get("format_id") or "")
    if not _SAFE_FORMAT_ID.match(format_id):
        return False
    if fmt.get("has_drm"):
        return False
    if fmt.get("protocol") in _SKIP_PROTOCOLS or fmt.get("ext") == "mhtml":
        return False
    note = str(fmt.get("format_note") or "").lower()
    if "storyboard" in note:
        return False
    return _has_video(fmt) or _has_audio(fmt)


def _size(fmt: dict[str, Any]) -> tuple[int | None, bool]:
    if fmt.get("filesize"):
        return int(fmt["filesize"]), False
    if fmt.get("filesize_approx"):
        return int(fmt["filesize_approx"]), True
    return None, False


def _bitrate(fmt: dict[str, Any], key: str) -> float:
    value = fmt.get(key) or fmt.get("tbr") or 0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _video_rank(fmt: dict[str, Any]) -> tuple:
    # Prefer MP4/H.264 for compatibility, then HTTPS over HLS, then higher fps/bitrate.
    vcodec = str(fmt.get("vcodec") or "")
    return (
        fmt.get("ext") == "mp4",
        vcodec.startswith(("avc1", "h264")),
        str(fmt.get("protocol") or "https").startswith("http") and "m3u8" not in str(fmt.get("protocol")),
        float(fmt.get("fps") or 0),
        _bitrate(fmt, "vbr"),
    )


def _quality_label(height: int | None, fps: float | None) -> str:
    if not height:
        return "Original"
    label = f"{height}p"
    if fps and fps > 30:
        label += f"{int(round(fps))}"
    return label


def _best_audio(formats: list[dict[str, Any]]) -> dict[str, Any] | None:
    audio = [f for f in formats if not _has_video(f) and _has_audio(f)]
    if not audio:
        return None
    return max(audio, key=lambda f: (f.get("ext") == "m4a", _bitrate(f, "abr")))


def build_options(
    formats: list[dict[str, Any]] | None,
    *,
    ffmpeg_available: bool,
    max_filesize: int | None = None,
) -> list[FormatOption]:
    """Build a de-duplicated list of options (best per resolution, then audio)."""
    usable = [f for f in (formats or []) if _is_usable(f)]
    best_audio = _best_audio(usable)
    audio_size, audio_size_approx = _size(best_audio) if best_audio else (None, False)

    # --- Video options: one per resolution -------------------------------------------------
    progressive = [f for f in usable if _has_video(f) and _has_audio(f)]
    video_only = [f for f in usable if _has_video(f) and not _has_audio(f)]

    by_height: dict[int, FormatOption] = {}
    ranks: dict[int, tuple] = {}

    def consider(fmt: dict[str, Any], option_id: str, merged: bool) -> None:
        height = int(fmt.get("height") or 0)
        size, approx = _size(fmt)
        if merged and size is not None:
            if audio_size is None:
                size = None
            else:
                size += audio_size
                approx = approx or audio_size_approx
        if max_filesize and size and size > max_filesize:
            return
        rank = (not merged, *_video_rank(fmt))  # progressive beats merged at equal height
        if height in ranks and ranks[height] >= rank:
            return
        fps = fmt.get("fps")
        ext = str(fmt.get("ext") or "mp4")
        if merged:
            ext = "mp4" if ext == "mp4" else "mkv"
        ranks[height] = rank
        by_height[height] = FormatOption(
            id=option_id,
            kind="video",
            label=f"{_quality_label(height or None, fps)} · {ext.upper()}",
            ext=ext,
            quality=_quality_label(height or None, fps),
            height=height or None,
            fps=float(fps) if fps else None,
            bitrate_kbps=_bitrate(fmt, "tbr") or None,
            filesize=size,
            filesize_approximate=approx,
            has_audio=True,
            note=None if not merged else "Video merged with best audio",
        )

    for fmt in progressive:
        consider(fmt, f"p:{fmt['format_id']}", merged=False)
    if ffmpeg_available and best_audio is not None:
        for fmt in video_only:
            consider(fmt, f"v:{fmt['format_id']}", merged=True)

    video_options = [by_height[h] for h in sorted(by_height, reverse=True)]

    # --- Audio options: best per container ----------------------------------------------
    audio_by_ext: dict[str, dict[str, Any]] = {}
    for fmt in usable:
        if _has_video(fmt) or not _has_audio(fmt):
            continue
        ext = str(fmt.get("ext") or "audio")
        current = audio_by_ext.get(ext)
        if current is None or _bitrate(fmt, "abr") > _bitrate(current, "abr"):
            audio_by_ext[ext] = fmt

    audio_options: list[FormatOption] = []
    if ffmpeg_available and audio_by_ext:
        audio_options.append(
            FormatOption(
                id=MP3_OPTION_ID,
                kind="audio",
                label="Audio · MP3",
                ext="mp3",
                quality="192 kbps",
                bitrate_kbps=192.0,
                has_audio=True,
                note="Converted from the best available audio",
            )
        )
    for ext, fmt in sorted(audio_by_ext.items(), key=lambda kv: -_bitrate(kv[1], "abr")):
        size, approx = _size(fmt)
        if max_filesize and size and size > max_filesize:
            continue
        abr = _bitrate(fmt, "abr")
        quality = f"{int(round(abr))} kbps" if abr else "Audio"
        audio_options.append(
            FormatOption(
                id=f"a:{fmt['format_id']}",
                kind="audio",
                label=f"Audio · {ext.upper()}",
                ext=ext,
                quality=quality,
                bitrate_kbps=abr or None,
                filesize=size,
                filesize_approximate=approx,
                has_audio=True,
            )
        )

    return video_options + audio_options


def selector_for_option(option: FormatOption) -> DownloadPlan:
    """Translate a validated option into a yt-dlp download plan."""
    prefix, _, format_id = option.id.partition(":")
    if option.id == MP3_OPTION_ID:
        return DownloadPlan(selector="bestaudio/best", extract_mp3=True)
    if not _SAFE_FORMAT_ID.match(format_id):
        raise ValueError(f"Unsafe format id: {format_id!r}")
    if prefix in {"p", "a"}:
        return DownloadPlan(selector=format_id)
    if prefix == "v":
        if option.ext == "mp4":
            selector = f"{format_id}+bestaudio[ext=m4a]/{format_id}+bestaudio"
        else:
            selector = f"{format_id}+bestaudio"
        return DownloadPlan(selector=selector, merge=True)
    raise ValueError(f"Unknown option id: {option.id!r}")
