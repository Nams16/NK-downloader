import pytest

from app.schemas import FormatOption
from app.services.format_builder import MP3_OPTION_ID, build_options, selector_for_option

from .conftest import INSTAGRAM_CAROUSEL, YOUTUBE_INFO


def ids(options):
    return [o.id for o in options]


def test_with_ffmpeg_offers_merged_resolutions_and_audio():
    options = build_options(YOUTUBE_INFO["formats"], ffmpeg_available=True)
    assert ids(options) == ["v:137", "v:136", "p:18", MP3_OPTION_ID, "a:251", "a:140"]
    best = options[0]
    assert best.kind == "video"
    assert best.quality == "1080p"
    assert best.ext == "mp4"
    # merged size = video + best (m4a) audio
    assert best.filesize == 80_000_000 + 3_400_000


def test_without_ffmpeg_only_progressive_and_native_audio():
    options = build_options(YOUTUBE_INFO["formats"], ffmpeg_available=False)
    assert ids(options) == ["p:18", "a:251", "a:140"]


def test_drm_and_storyboards_are_excluded():
    options = build_options(YOUTUBE_INFO["formats"], ffmpeg_available=True)
    assert all("drm1" not in o.id and "sb0" not in o.id for o in options)


def test_max_filesize_filters_large_options():
    options = build_options(YOUTUBE_INFO["formats"], ffmpeg_available=True, max_filesize=50_000_000)
    assert "v:137" not in ids(options)
    assert "v:136" in ids(options)


def test_instagram_progressive_without_codec_info():
    fmts = INSTAGRAM_CAROUSEL["entries"][0]["formats"]
    options = build_options(fmts, ffmpeg_available=False)
    assert len(options) == 1
    assert options[0].id == "p:1"
    assert options[0].quality == "1350p"


def test_unsafe_format_ids_are_ignored():
    fmts = [{"format_id": "18+bestaudio", "ext": "mp4", "vcodec": "avc1", "acodec": "mp4a", "height": 360}]
    assert build_options(fmts, ffmpeg_available=True) == []


def test_high_fps_label():
    fmts = [{"format_id": "299", "ext": "mp4", "vcodec": "avc1", "acodec": "mp4a", "height": 1080, "fps": 60}]
    assert build_options(fmts, ffmpeg_available=False)[0].quality == "1080p60"


def _opt(option_id, ext="mp4", kind="video"):
    return FormatOption(id=option_id, kind=kind, label="x", ext=ext, quality="x")


def test_selectors():
    assert selector_for_option(_opt("p:18")).selector == "18"
    assert selector_for_option(_opt("a:140", "m4a", "audio")).selector == "140"
    merged = selector_for_option(_opt("v:137"))
    assert merged.merge is True
    assert merged.selector == "137+bestaudio[ext=m4a]/137+bestaudio"
    assert selector_for_option(_opt("v:248", "mkv")).selector == "248+bestaudio"
    mp3 = selector_for_option(_opt(MP3_OPTION_ID, "mp3", "audio"))
    assert mp3.extract_mp3 is True


@pytest.mark.parametrize("bad", ["x:18", "p:18/best", "v:", "nonsense"])
def test_selector_rejects_unknown_ids(bad):
    with pytest.raises(ValueError):
        selector_for_option(_opt(bad))
