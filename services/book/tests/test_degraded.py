import httpx
import pytest

ESTIMATE = {
    "estimate_id": 1,
    "market_id": "m1",
    "question": "Will it rain?",
    "market_price": 0.4,
    "jev_prob": 0.9,
    "info_score": 1.0,
    "confidence": 1.0,
    "decider": "stub",
    "context_level": "basic",
    "created_at": "2026-11-01T00:00:00Z",
}
RESOLUTION = {"market_id": "m1", "outcome": 1, "resolved_at": "2026-11-02T00:00:00Z"}
DOWN_BODY = {
    "error": "intel_unavailable",
    "detail": "Intel is starting up or down, try again in a minute",
}


class Intel:
    """Stands in for the Intel service. Flip `up` to simulate an outage."""

    def __init__(self, monkeypatch):
        self.up = True
        real_client = httpx.Client

        def handler(request):
            if not self.up:
                raise httpx.ConnectError("intel is down", request=request)
            rows = {"/estimates": [ESTIMATE], "/resolutions": [RESOLUTION]}
            return httpx.Response(200, json=rows[request.url.path])

        # Same client code as production, only the transport is swapped.
        monkeypatch.setattr(
            "book.intel_client.httpx.Client",
            lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
        )


@pytest.fixture
def intel(monkeypatch):
    return Intel(monkeypatch)


def test_auto_bet_places_a_bet_when_intel_answers(book_client, intel):
    response = book_client.post("/pipeline/auto-bet")
    assert response.status_code == 200
    assert response.json()["processed"] == 1
    assert len(book_client.get("/portfolio").json()["bets"]) == 1


def test_auto_bet_and_settle_return_503_when_intel_is_down(book_client, intel):
    intel.up = False
    for path in ("/pipeline/auto-bet", "/pipeline/settle"):
        response = book_client.post(path)
        assert response.status_code == 503
        assert response.json()["detail"] == DOWN_BODY
    assert book_client.get("/portfolio").json()["bets"] == []


def test_portfolio_stays_200_when_intel_is_down(book_client, intel):
    book_client.post("/pipeline/auto-bet")
    intel.up = False
    response = book_client.get("/portfolio")
    assert response.status_code == 200
    assert len(response.json()["bets"]) == 1


def test_scorecard_is_fresh_then_stale_when_intel_goes_down(book_client, intel):
    fresh = book_client.get("/scorecard").json()
    assert fresh["stale"] is False
    assert fresh["count"] == 1

    intel.up = False
    stale = book_client.get("/scorecard")
    assert stale.status_code == 200
    assert stale.json()["stale"] is True
    assert stale.json()["fetched_at"] == fresh["fetched_at"]
    assert stale.json()["count"] == fresh["count"]


def test_scorecard_is_503_when_intel_is_down_and_nothing_is_cached(book_client, intel):
    intel.up = False
    response = book_client.get("/scorecard")
    assert response.status_code == 503
    assert response.json()["detail"] == DOWN_BODY


def test_each_decider_and_context_has_its_own_cache_row(book_client, intel):
    book_client.get("/scorecard?decider=stub&context=basic")
    intel.up = False
    assert book_client.get("/scorecard?decider=stub&context=basic").status_code == 200
    assert book_client.get("/scorecard?decider=jev&context=news").status_code == 503
