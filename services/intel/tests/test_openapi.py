import json
from pathlib import Path

OPENAPI = Path(__file__).resolve().parents[1] / "openapi.yaml"


def test_openapi_file_matches_the_app(client):
    # Regenerate with: python scripts/export_openapi.py
    assert json.loads(OPENAPI.read_text()) == client.app.openapi()


def test_routes_book_calls_exist_in_the_contract():
    paths = json.loads(OPENAPI.read_text())["paths"]
    for path in ("/estimates", "/resolutions", "/estimates/{estimate_id}"):
        assert "get" in paths[path]
