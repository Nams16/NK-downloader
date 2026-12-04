from app.core.config import Settings


def test_cors_origins_from_comma_separated_env(monkeypatch):
    monkeypatch.setenv("NKD_CORS_ORIGINS", "http://a.test, http://b.test")
    monkeypatch.setenv("NKD_LOG_LEVEL", "debug")
    settings = Settings(_env_file=None)
    assert settings.cors_origins == ["http://a.test", "http://b.test"]
    assert settings.log_level == "DEBUG"


def test_cors_origins_from_json_env(monkeypatch):
    monkeypatch.setenv("NKD_CORS_ORIGINS", '["http://a.test"]')
    assert Settings(_env_file=None).cors_origins == ["http://a.test"]


def test_max_filesize_bytes():
    assert Settings(_env_file=None, max_filesize_mb=2).max_filesize_bytes == 2 * 1024 * 1024
