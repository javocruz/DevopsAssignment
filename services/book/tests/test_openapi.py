import json
from pathlib import Path

OPENAPI = Path(__file__).resolve().parents[1] / "openapi.yaml"


def test_openapi_file_matches_the_app(book_client):
    # Regenerate with: python scripts/export_openapi.py
    assert json.loads(OPENAPI.read_text()) == book_client.app.openapi()


def test_503_is_documented_where_intel_can_fail():
    paths = json.loads(OPENAPI.read_text())["paths"]
    for path, method in (("/pipeline/auto-bet", "post"), ("/pipeline/settle", "post"), ("/scorecard", "get")):
        assert "503" in paths[path][method]["responses"]
    assert "503" not in paths["/portfolio"]["get"]["responses"]
