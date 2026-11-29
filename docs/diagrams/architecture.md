# Architecture

Two service containers, one static UI, and two databases. The browser loads the static site (`ui/`) and calls Intel and Book directly. Both services allow the UI origin through `CORS_ORIGINS`. POST routes need the `X-Admin-Token` header when `ADMIN_TOKEN` is set. `/health` stays open and checks the service's own database.

Intel owns markets, price snapshots, news and estimates. Book owns paper bets, settlement and scoring. Book never reads Intel's database. It calls Intel over HTTP (`GET /estimates`, `GET /resolutions`) through `intel_client.py`, forwarding `X-Request-ID`. It keeps the last good answer in its own `intel_cache` table, so `GET /scorecard` can return a stale copy when Intel is down. Book's POST pipeline routes return 503 when Intel is down.

Polymarket, TheNewsAPI and Jev are optional. With default settings Intel uses fixtures and the stub decider.

```mermaid
flowchart TD
    browser[Browser]
    ui["Static UI (ui/)"]
    intel["Intel service: markets, news, estimates, resolutions"]
    book["Book service: auto-bet, settle, portfolio, scorecard"]
    client["intel_client.py"]
    inteldb[("Intel database")]
    bookdb[("Book database: bets, intel_cache")]
    polymarket[Polymarket]
    thenews[TheNewsAPI]
    jev[Jev]

    browser --> ui
    ui -->|"POST /markets, /news, /estimates"| intel
    ui -->|"POST /pipeline, GET /portfolio, /scorecard"| book
    book --> client
    client -->|"GET /estimates, /resolutions"| intel
    intel --> inteldb
    book --> bookdb
    intel -.-> polymarket
    intel -.-> thenews
    intel -.-> jev
```
