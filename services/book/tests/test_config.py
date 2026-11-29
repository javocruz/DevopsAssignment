import pytest
from book.config import get_settings

BOOK_VARS = [
    "PORT", "DATABASE_URL", "LOG_LEVEL", "ADMIN_TOKEN", "INTEL_URL", "INTEL_TIMEOUT_S",
    "EDGE_THRESHOLD", "MIN_CONFIDENCE", "MIN_INFO", "BASE_STAKE", "MAX_STAKE",
]


# A shell may have real values exported, so every test starts from a clean slate.
@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in BOOK_VARS:
        monkeypatch.delenv(name, raising=False)


def test_defaults_with_empty_env():
    settings = get_settings()
    assert settings.port == 8000
    assert settings.edge_threshold == 0.08
    assert settings.intel_timeout_s == 10
    assert settings.admin_token == ""


def test_bad_edge_threshold_raises(monkeypatch):
    monkeypatch.setenv("EDGE_THRESHOLD", "abc")
    with pytest.raises(ValueError, match="EDGE_THRESHOLD"):
        get_settings()


def test_zero_edge_threshold_raises(monkeypatch):
    monkeypatch.setenv("EDGE_THRESHOLD", "0")
    with pytest.raises(ValueError, match="EDGE_THRESHOLD"):
        get_settings()


def test_negative_stake_raises(monkeypatch):
    monkeypatch.setenv("BASE_STAKE", "-1")
    with pytest.raises(ValueError, match="BASE_STAKE"):
        get_settings()
