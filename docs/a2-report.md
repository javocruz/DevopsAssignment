# Edgebook Assignment 2 report

DevOps · IE University

Edgebook compares a prediction-market forecaster with market prices and tracks paper bets. Assignment 2 moves Intel and Book into separate services and databases, serves the dashboard as a static site, and deploys the two services through GitHub Actions.

## Architecture before and after the split

```mermaid
flowchart LR
    browser[Browser] --> app[FastAPI monolith]
    subgraph process[Single Python process]
        app --> intel[Intel]
        app --> book[Book]
        app --> templates[Jinja dashboard]
    end
    intel --> db[(SQLite)]
    book --> db
```

In Assignment 1, a single FastAPI process rendered the dashboard and ran both domains. Intel and Book shared one SQLite file. The split in Assignment 2 keeps the boundary from ADR 2. Intel owns markets, price snapshots, news, estimates and resolutions. Book owns bets, settlement, the portfolio and the scorecard. [Architecture decisions](../ADR.md)

```mermaid
flowchart LR
    browser[Browser] --> ui[Static dashboard]
    browser -->|Intel API| intel[Intel]
    browser -->|Book API| book[Book]
    book -->|GET /estimates and GET /resolutions| intel
    intel --> idb[(Intel SQL database)]
    book --> bdb[(Book SQL database)]
```

Book fetches current estimates before placing bets and current resolutions before settling them. Each service uses its own SQL login. Each `/health` endpoint checks its own database and returns the running Git commit SHA. [Architecture and API calls](diagrams/architecture.md)

## Databases and migration evidence

Intel's database holds `markets`, `price_snapshots`, `news_items`, `estimates` and `schema_migrations`. Book's holds `bets`, `intel_cache` and `schema_migrations`. A Book bet stores Intel's estimate ID as a plain value. The unique constraint on that value prevents more than one bet per estimate. Each migration runner locks its database while applying a version and records the version in `schema_migrations` in the same transaction. [Intel and Book database diagrams](diagrams/db-schema.md)

I ran the fixture pipeline against the Azure `001` deployment, settled four bets, and captured the rows through Book's `/portfolio` endpoint. After `002` deployed, I compared the same bet IDs field by field. The estimate IDs, market IDs, results, P&L, and settlement timestamps all matched. All four rows gained `strategy = edge_v1`. The default also applies to new bets.

| Bet ID | Estimate ID | Market ID | Result before and after | P&L before and after | Strategy after |
|---|---|---|---|---:|---|
| 1 | 2 | 1706788 | Won | 29.66 | `edge_v1` |
| 2 | 4 | 253591 | Won | 6.96 | `edge_v1` |
| 3 | 9 | 253642 | Lost | -10.00 | `edge_v1` |
| 4 | 15 | 529278 | Lost | -12.50 | `edge_v1` |

Book's Azure console recorded the migration at `2026-11-29 22:36:49 UTC`.

```text
INFO:book.migrate:Applied 002_add_bet_strategy.sql
```

[Rows before](evidence/azure-001-bets.json) · [Rows after](evidence/azure-002-bets.json) · [Azure startup log](evidence/azure-002-startup.log)

## Deployment pipeline

The diagram shows the Azure deployment defined by the repository. Azure Storage assigned the [dashboard endpoint](https://jcruzieu2024ui.z28.web.core.windows.net/). GitHub Actions publishes the dashboard after both APIs report the deployed commit SHA.

```mermaid
flowchart LR
    main[GitHub main] --> ci[GitHub Actions CI]
    ci -->|All checks pass| cd[GitHub Actions release]
    cd -->|SHA-tagged images| ghcr[GitHub Container Registry]
    cd -->|Azure OIDC| apps["Container Apps: jcruz-ieu2024-intel and jcruz-ieu2024-book"]
    ghcr -->|Pull images| apps
    apps --> sql["Azure SQL: jcruz-ieu2024-intel-db and jcruz-ieu2024-book-db"]
    cd -->|Health checks pass, then publish UI| storage["Static website: jcruzieu2024ui"]
```

CI lints and builds each service, validates the system and OpenAPI documents, and tests each service against SQL Server with a 70% coverage gate. CD reuses CI for the same commit before publishing either image. The release checks both health endpoints for that SHA before uploading the dashboard and its API configuration. [CI workflow](../.github/workflows/ci.yml) · [CD workflow](../.github/workflows/cd.yml) · [Deployment script](../scripts/deploy-azure.sh)

The two `main` deployments succeeded. CI on `85f319f` passed 56 Intel tests at 92.72% coverage and 35 Book tests at 93.37%. Both live APIs reported the deployed SHA and a healthy database. The available CD history contains no failed run. During initial setup, Azure rejected SQL administrator authentication. Temporary Entra administrator access let the deployment team create and verify the two encrypted service logins, after which that grant and the temporary firewall rules were removed.

[Deployment before migration 002](https://github.com/javocruz/DevopsAssignment/actions/runs/46317440734) · [Deployment with migration 002 and CI results](https://github.com/javocruz/DevopsAssignment/actions/runs/46318480970)

## Local checks and partial failure

Both images built with Docker Compose, both `/health` endpoints responded successfully, and the static UI returned HTTP 200. The Book migration regression used a local SQL Server with a settled bet on `001`. The test checked that `002` preserved the existing row and assigned the default to a new row.

After syncing the fixture markets, generating estimates, placing and settling paper bets, and warming the scorecard, `docker compose stop intel` produced these results on Book:

| Request | Observed response |
|---|---|
| `GET /portfolio` | `200` with the existing bets |
| `GET /scorecard` | `200` with the saved result and `stale: true` |
| `POST /pipeline/auto-bet` | `503` |

These outcomes follow the data each request needs. The portfolio can read Book's own rows. A saved scorecard stays useful when the UI marks its age. Auto-bet requires current estimates from Intel. [Book routes](../services/book/book/routes.py) · [Local setup](../README.md#quick-start)

## AI disclosure

I used Cursor, Claude Code, and Codex for implementation, testing, documentation, CI, and Azure setup. The project log identifies the AI-assisted tasks, what changed, and the disposition of each suggestion. The student-authored explanations describe how the code and infrastructure work. [AI usage log](../AI_USAGE.md)
