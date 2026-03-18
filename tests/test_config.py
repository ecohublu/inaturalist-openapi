from inaturalist_uploader.config import Settings


def test_settings_loads_from_env(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///tmp.db")
    monkeypatch.setenv("INATURALIST_ACCESS_TOKEN", "token-123")
    monkeypatch.setenv("DEFAULT_PROJECT_ID", "77")

    settings = Settings()

    assert settings.database_url == "sqlite:///tmp.db"
    assert settings.inaturalist_access_token == "token-123"
    assert settings.default_project_id == 77
