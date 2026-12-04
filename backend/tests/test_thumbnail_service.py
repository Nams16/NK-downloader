import pytest

from app.core.errors import InvalidUrlError
from app.services.thumbnail_service import validate_thumbnail_url


@pytest.mark.parametrize(
    "url",
    [
        "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg",
        "https://scontent-lhr8-1.cdninstagram.com/v/t51/abc.jpg?stp=1",
        "https://instagram.flhr1-1.fna.fbcdn.net/v/abc.jpg",
    ],
)
def test_allowed_thumbnail_hosts(url):
    assert validate_thumbnail_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "http://i.ytimg.com/vi/x.jpg",
        "https://evil.com/x.jpg",
        "https://ytimg.com.evil.com/x.jpg",
        "https://notytimg.com/x.jpg",
        "https://user@i.ytimg.com/x.jpg",
        "https://i.ytimg.com:8443/x.jpg",
        "https://169.254.169.254/latest/meta-data",
        "file:///etc/passwd",
    ],
)
def test_rejected_thumbnail_hosts(url):
    with pytest.raises(InvalidUrlError):
        validate_thumbnail_url(url)
