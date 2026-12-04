import asyncio

import pytest
from yt_dlp.utils import DownloadError

from app.core.errors import (
    AccessRestrictedError,
    ContentUnavailableError,
    ExtractionError,
    FileTooLargeError,
    InvalidFormatError,
    UnsupportedContentError,
)
from app.services.media_service import MediaService, map_ytdlp_error
from app.services.url_validator import parse_media_url

from .conftest import INSTAGRAM_CAROUSEL, YOUTUBE_INFO, FakeYDL, make_factory, write_file_hook

YT = parse_media_url("https://youtu.be/dQw4w9WgXcQ")
IG = parse_media_url("https://www.instagram.com/p/Cabc123/")


@pytest.mark.parametrize(
    "message, error",
    [
        ("ERROR: [youtube] x: Private video. Sign in if you've been granted access", AccessRestrictedError),
        ("ERROR: [youtube] x: Sign in to confirm your age", AccessRestrictedError),
        (
            "ERROR: [Instagram] x: Requested content is not available, rate-limit reached or login required",
            AccessRestrictedError,
        ),
        ("ERROR: [youtube] x: Video unavailable", ContentUnavailableError),
        ("ERROR: [youtube] x: This video is DRM protected", AccessRestrictedError),
        ("ERROR: [Instagram] x: There is no video in this post", UnsupportedContentError),
        ("ERROR: Requested format is not available", InvalidFormatError),
        ("ERROR: something odd happened", ExtractionError),
    ],
)
def test_error_mapping(message, error):
    assert isinstance(map_ytdlp_error(DownloadError(message)), error)


def run(coro):
    return asyncio.run(coro)


def test_get_info_youtube(settings):
    service = MediaService(settings, ydl_factory=make_factory(YOUTUBE_INFO), ffmpeg_available=True)
    info = run(service.get_info(YT))
    assert info.platform == "youtube"
    assert info.title == "Sample video"
    assert info.duration == 212
    assert not info.is_carousel
    assert len(info.items) == 1
    params = FakeYDL.calls[0]
    assert params["noplaylist"] is True
    assert params["cookiefile"] is None
    assert params["usenetrc"] is False


def test_get_info_instagram_carousel(settings):
    service = MediaService(settings, ydl_factory=make_factory(INSTAGRAM_CAROUSEL), ffmpeg_available=False)
    info = run(service.get_info(IG))
    assert info.is_carousel
    assert [i.index for i in info.items] == [0, 1]
    assert FakeYDL.calls[0]["noplaylist"] is False


def test_live_streams_are_rejected(settings):
    service = MediaService(settings, ydl_factory=make_factory({**YOUTUBE_INFO, "is_live": True}))
    with pytest.raises(UnsupportedContentError):
        run(service.get_info(YT))


def test_no_usable_formats(settings):
    service = MediaService(settings, ydl_factory=make_factory({**YOUTUBE_INFO, "formats": []}))
    with pytest.raises(UnsupportedContentError):
        run(service.get_info(YT))


def test_extraction_errors_are_mapped(settings):
    service = MediaService(settings, ydl_factory=make_factory(DownloadError("Private video")))
    with pytest.raises(AccessRestrictedError):
        run(service.get_info(YT))


def test_metadata_is_cached(settings):
    cfg = settings.model_copy(update={"metadata_cache_ttl_seconds": 60})
    service = MediaService(cfg, ydl_factory=make_factory(YOUTUBE_INFO), ffmpeg_available=True)
    run(service.get_info(YT))
    run(service.get_info(YT))
    assert len(FakeYDL.calls) == 1


def test_download_uses_validated_selector(settings):
    service = MediaService(
        settings, ydl_factory=make_factory(YOUTUBE_INFO, write_file_hook()), ffmpeg_available=True
    )
    result = run(service.download(YT, 0, "v:137"))
    try:
        assert result.path.read_bytes() == b"video-bytes"
        assert result.filename.endswith(".mp4")
        params = FakeYDL.calls[-1]
        assert params["format"] == "137+bestaudio[ext=m4a]/137+bestaudio"
        assert params["merge_output_format"] == "mp4/mkv"
        assert params["cookiefile"] is None
    finally:
        result.cleanup()
    assert not result.workdir.exists()


def test_download_mp3_adds_postprocessor(settings):
    service = MediaService(
        settings, ydl_factory=make_factory(YOUTUBE_INFO, write_file_hook("a.mp3")), ffmpeg_available=True
    )
    result = run(service.download(YT, 0, "a:mp3"))
    result.cleanup()
    assert FakeYDL.calls[-1]["postprocessors"][0]["preferredcodec"] == "mp3"


def test_download_carousel_item(settings):
    service = MediaService(
        settings,
        ydl_factory=make_factory(INSTAGRAM_CAROUSEL, write_file_hook("b.mp4")),
        ffmpeg_available=False,
    )
    result = run(service.download(IG, 1, "p:2"))
    result.cleanup()
    assert FakeYDL.calls[-1]["playlist_items"] == "2"


@pytest.mark.parametrize("item, option", [(0, "p:999"), (0, "18"), (5, "p:18"), (0, "v:137+251")])
def test_download_rejects_unknown_options(settings, item, option):
    service = MediaService(settings, ydl_factory=make_factory(YOUTUBE_INFO), ffmpeg_available=True)
    with pytest.raises(InvalidFormatError):
        run(service.download(YT, item, option))


def test_download_without_output_means_too_large(settings):
    service = MediaService(settings, ydl_factory=make_factory(YOUTUBE_INFO), ffmpeg_available=True)
    with pytest.raises(FileTooLargeError):
        run(service.download(YT, 0, "p:18"))
    downloads = settings.download_dir
    assert not any(downloads.iterdir())
