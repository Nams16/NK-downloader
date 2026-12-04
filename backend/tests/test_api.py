from yt_dlp.utils import DownloadError

from .conftest import INSTAGRAM_CAROUSEL, write_file_hook

YT_URL = "https://youtu.be/dQw4w9WgXcQ"


def test_health(make_client):
    response = make_client(ffmpeg=False).get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["ffmpeg_available"] is False
    assert body["data"]["supported_platforms"] == ["youtube", "instagram"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "x-request-id" in response.headers


def test_info_success(make_client):
    response = make_client().post("/api/v1/info", json={"url": YT_URL})
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True and body["error"] is None
    data = body["data"]
    assert data["platform"] == "youtube"
    assert data["url"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert data["items"][0]["options"][0]["id"] == "v:137"


def test_info_instagram_carousel(make_client):
    response = make_client(INSTAGRAM_CAROUSEL).post(
        "/api/v1/info", json={"url": "https://www.instagram.com/p/Cabc123/"}
    )
    assert response.status_code == 200
    assert response.json()["data"]["is_carousel"] is True


def test_info_invalid_url(make_client):
    response = make_client().post("/api/v1/info", json={"url": "https://example.com/video"})
    assert response.status_code == 422
    body = response.json()
    assert body == {
        "success": False,
        "data": None,
        "error": {
            "code": "UNSUPPORTED_PLATFORM",
            "message": "Only Instagram and YouTube links are supported.",
            "details": None,
        },
    }


def test_info_missing_body(make_client):
    response = make_client().post("/api/v1/info", json={})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_info_private_media(make_client):
    client = make_client(DownloadError("ERROR: Private video"))
    response = client.post("/api/v1/info", json={"url": YT_URL})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ACCESS_RESTRICTED"


def test_rate_limiting(make_client):
    client = make_client(rate_limit_requests=2)
    for _ in range(2):
        assert client.post("/api/v1/info", json={"url": YT_URL}).status_code == 200
    response = client.post("/api/v1/info", json={"url": YT_URL})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"
    assert int(response.headers["retry-after"]) >= 1


def test_rate_limit_uses_proxy_appended_address(make_client):
    client = make_client(rate_limit_requests=1, trust_proxy_headers=True)

    def post(forwarded: str):
        return client.post("/api/v1/info", json={"url": YT_URL}, headers={"X-Forwarded-For": forwarded})

    first = post("1.1.1.1, 9.9.9.9")
    assert first.status_code == 200
    # Spoofing the leading entry must not yield a fresh rate-limit bucket.
    spoofed = post("2.2.2.2, 9.9.9.9")
    assert spoofed.status_code == 429
    other = post("8.8.8.8")
    assert other.status_code == 200


def test_download_streams_file_and_cleans_up(make_client, settings):
    client = make_client(download_hook=write_file_hook())
    response = client.get("/api/v1/download", params={"url": YT_URL, "option": "p:18"})
    assert response.status_code == 200
    assert response.content == b"video-bytes"
    assert "attachment" in response.headers["content-disposition"]
    assert "Sample%20video" in response.headers["content-disposition"]
    assert not any(settings.download_dir.iterdir())


def test_download_invalid_option(make_client):
    response = make_client().get("/api/v1/download", params={"url": YT_URL, "option": "bestvideo"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_FORMAT"


def test_download_requires_params(make_client):
    response = make_client().get("/api/v1/download", params={"url": YT_URL})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_thumbnail_rejects_foreign_hosts(make_client):
    response = make_client().get("/api/v1/thumbnail", params={"url": "https://evil.com/a.jpg"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_URL"


def test_unknown_route_uses_envelope(make_client):
    response = make_client().get("/api/v1/nope")
    assert response.status_code == 404
    assert response.json()["success"] is False


def test_cors_headers(make_client):
    response = make_client().get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
