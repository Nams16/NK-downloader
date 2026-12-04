"""Safe URL validation, platform detection and normalisation.

Only a strict allow-list of hosts and URL shapes is accepted. Every accepted URL is
rebuilt into a canonical form from the extracted media identifier, so user
supplied query strings, fragments, credentials or ports never reach the
media-processing layer (this also prevents SSRF-style abuse).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from urllib.parse import parse_qs, urlsplit

from app.core.errors import InvalidUrlError, UnsupportedContentError, UnsupportedPlatformError


class Platform(str, Enum):
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"


@dataclass(frozen=True)
class ParsedMediaUrl:
    platform: Platform
    media_id: str
    content_type: str  # video | short | post | reel
    canonical_url: str


YOUTUBE_HOSTS = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtube-nocookie.com",
        "www.youtube-nocookie.com",
    }
)
YOUTUBE_SHORT_HOSTS = frozenset({"youtu.be", "www.youtu.be"})
INSTAGRAM_HOSTS = frozenset({"instagram.com", "www.instagram.com", "m.instagram.com"})

_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_IG_CODE = re.compile(r"^[A-Za-z0-9_-]{5,64}$")
_IG_USERNAME = re.compile(r"^[A-Za-z0-9._]{1,30}$")
_CONTROL_CHARS = re.compile(r"[\x00-\x20\x7f]")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")

_IG_KINDS = {"p": "post", "reel": "reel", "reels": "reel", "tv": "reel"}


def parse_media_url(raw_url: str, max_length: int = 2048) -> ParsedMediaUrl:
    """Validate ``raw_url`` and return its canonical representation.

    Raises :class:`InvalidUrlError`, :class:`UnsupportedPlatformError` or
    :class:`UnsupportedContentError` with a user friendly message.
    """
    if not isinstance(raw_url, str):
        raise InvalidUrlError()
    url = raw_url.strip()
    if not url:
        raise InvalidUrlError("Please paste a link to an Instagram or YouTube video.")
    if len(url) > max_length:
        raise InvalidUrlError("The URL is too long.")
    if _CONTROL_CHARS.search(url):
        raise InvalidUrlError("The URL contains invalid characters.")
    if url.startswith("//"):
        url = "https:" + url
    elif not _SCHEME.match(url):
        url = "https://" + url

    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise InvalidUrlError() from exc

    if parts.scheme.lower() not in {"http", "https"}:
        raise InvalidUrlError("Only http(s) links are supported.")
    if parts.username is not None or parts.password is not None:
        raise InvalidUrlError("URLs containing credentials are not allowed.")
    if port not in (None, 80, 443):
        raise InvalidUrlError("URLs with custom ports are not allowed.")

    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        raise InvalidUrlError()

    segments = [s for s in parts.path.split("/") if s]

    if host in YOUTUBE_HOSTS or host in YOUTUBE_SHORT_HOSTS:
        return _parse_youtube(host, segments, parts.query)
    if host in INSTAGRAM_HOSTS:
        return _parse_instagram(segments)
    raise UnsupportedPlatformError()


def _youtube(video_id: str, content_type: str) -> ParsedMediaUrl:
    if not _YT_ID.match(video_id):
        raise InvalidUrlError("This YouTube link does not contain a valid video ID.")
    return ParsedMediaUrl(
        platform=Platform.YOUTUBE,
        media_id=video_id,
        content_type=content_type,
        canonical_url=f"https://www.youtube.com/watch?v={video_id}",
    )


def _parse_youtube(host: str, segments: list[str], query: str) -> ParsedMediaUrl:
    if host in YOUTUBE_SHORT_HOSTS:
        if len(segments) != 1:
            raise InvalidUrlError("This YouTube link does not contain a valid video ID.")
        return _youtube(segments[0], "video")

    params = parse_qs(query)
    if not segments:
        raise UnsupportedContentError("Please paste a link to a specific YouTube video.")
    head = segments[0].lower()
    if head == "watch":
        video_ids = params.get("v")
        if not video_ids:
            raise InvalidUrlError("This YouTube link does not contain a video ID.")
        return _youtube(video_ids[0], "video")
    if head in {"shorts", "embed", "live", "v", "e"} and len(segments) >= 2:
        return _youtube(segments[1], "short" if head == "shorts" else "video")
    if head == "playlist":
        raise UnsupportedContentError("Playlists are not supported. Please paste a single video link.")
    raise UnsupportedContentError(
        "Channels and other YouTube pages are not supported. Please paste a single video link."
    )


def _parse_instagram(segments: list[str]) -> ParsedMediaUrl:
    if segments and segments[0].lower() in {"stories", "s", "highlights"}:
        raise UnsupportedContentError(
            "Instagram stories and highlights require signing in and are not supported."
        )

    kind_segment: str | None = None
    code: str | None = None
    if len(segments) >= 2 and segments[0].lower() in _IG_KINDS:
        kind_segment, code = segments[0].lower(), segments[1]
    elif len(segments) >= 3 and _IG_USERNAME.match(segments[0]) and segments[1].lower() in _IG_KINDS:
        # e.g. https://www.instagram.com/<username>/p/<code>/
        kind_segment, code = segments[1].lower(), segments[2]

    if kind_segment is None or code is None:
        raise UnsupportedContentError(
            "Please paste a link to a public Instagram post, reel or video (profiles are not supported)."
        )
    if not _IG_CODE.match(code):
        raise InvalidUrlError("This Instagram link does not contain a valid post ID.")

    content_type = _IG_KINDS[kind_segment]
    path = "p" if content_type == "post" else "reel"
    return ParsedMediaUrl(
        platform=Platform.INSTAGRAM,
        media_id=code,
        content_type=content_type,
        canonical_url=f"https://www.instagram.com/{path}/{code}/",
    )
