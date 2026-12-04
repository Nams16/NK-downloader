import pytest

from app.core.errors import InvalidUrlError, UnsupportedContentError, UnsupportedPlatformError
from app.services.url_validator import Platform, parse_media_url

CANONICAL_YT = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "url, content_type",
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "video"),
        ("https://youtube.com/watch?v=dQw4w9WgXcQ&list=PL123&t=42s", "video"),
        ("http://m.youtube.com/watch?feature=share&v=dQw4w9WgXcQ", "video"),
        ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", "video"),
        ("https://youtu.be/dQw4w9WgXcQ?si=abc", "video"),
        ("youtu.be/dQw4w9WgXcQ", "video"),
        ("  https://www.youtube.com/shorts/dQw4w9WgXcQ  ", "short"),
        ("https://www.youtube.com/embed/dQw4w9WgXcQ", "video"),
        ("https://www.youtube.com/live/dQw4w9WgXcQ", "video"),
        ("https://WWW.YOUTUBE.COM./watch?v=dQw4w9WgXcQ", "video"),
    ],
)
def test_youtube_urls_are_normalised(url, content_type):
    parsed = parse_media_url(url)
    assert parsed.platform is Platform.YOUTUBE
    assert parsed.media_id == "dQw4w9WgXcQ"
    assert parsed.content_type == content_type
    assert parsed.canonical_url == CANONICAL_YT


@pytest.mark.parametrize(
    "url, content_type, canonical",
    [
        ("https://www.instagram.com/p/C1a2B3c4D5e/", "post", "https://www.instagram.com/p/C1a2B3c4D5e/"),
        (
            "https://instagram.com/p/C1a2B3c4D5e?img_index=2",
            "post",
            "https://www.instagram.com/p/C1a2B3c4D5e/",
        ),
        (
            "https://www.instagram.com/reel/C1a2B3c4D5e/?igsh=xyz",
            "reel",
            "https://www.instagram.com/reel/C1a2B3c4D5e/",
        ),
        (
            "https://www.instagram.com/reels/C1a2B3c4D5e/",
            "reel",
            "https://www.instagram.com/reel/C1a2B3c4D5e/",
        ),
        ("https://www.instagram.com/tv/C1a2B3c4D5e/", "reel", "https://www.instagram.com/reel/C1a2B3c4D5e/"),
        (
            "https://www.instagram.com/some.user/p/C1a2B3c4D5e/",
            "post",
            "https://www.instagram.com/p/C1a2B3c4D5e/",
        ),
    ],
)
def test_instagram_urls_are_normalised(url, content_type, canonical):
    parsed = parse_media_url(url)
    assert parsed.platform is Platform.INSTAGRAM
    assert parsed.media_id == "C1a2B3c4D5e"
    assert parsed.content_type == content_type
    assert parsed.canonical_url == canonical


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/watch",
        "https://youtu.be/",
        "ftp://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "javascript:alert(1)",
        "https://" + "user:secret" + "@www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com:8080/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com:notaport/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ\nhttps://evil.com",
        "https://www.youtube.com/wat ch?v=dQw4w9WgXcQ",
        "https://www.instagram.com/p/a/",
        "https://www.youtube.com/watch?v=" + "a" * 3000,
    ],
)
def test_invalid_urls_are_rejected(url):
    with pytest.raises(InvalidUrlError):
        parse_media_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/watch?v=dQw4w9WgXcQ",
        "https://youtube.com.evil.com/watch?v=dQw4w9WgXcQ",
        "https://evilyoutube.com/watch?v=dQw4w9WgXcQ",
        "https://127.0.0.1/watch?v=dQw4w9WgXcQ",
        "https://www.tiktok.com/@user/video/123",
    ],
)
def test_unsupported_platforms(url):
    with pytest.raises(UnsupportedPlatformError):
        parse_media_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/playlist?list=PL123",
        "https://www.youtube.com/@somechannel",
        "https://www.youtube.com/",
        "https://www.instagram.com/someuser/",
        "https://www.instagram.com/stories/someuser/123456/",
        "https://www.instagram.com/",
    ],
)
def test_unsupported_content(url):
    with pytest.raises(UnsupportedContentError):
        parse_media_url(url)


def test_non_string_input_is_rejected():
    with pytest.raises(InvalidUrlError):
        parse_media_url(None)  # type: ignore[arg-type]
