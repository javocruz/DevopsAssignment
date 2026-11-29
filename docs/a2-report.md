# Edgebook Assignment 2 report draft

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

**Azure evidence pending.** On the `001` deployment, use the fixture pipeline to create and settle bets. Capture the deployment SHA and run the queries below against the Book database. Save the output in ID order.

```sql
SELECT id, estimate_id, market_id, status, pnl, settled_at
FROM dbo.bets
WHERE settled_at IS NOT NULL
ORDER BY id;

SELECT version, applied_at
FROM dbo.schema_migrations
ORDER BY version;
```

After `002` deploys, run the same queries and include `strategy` in the first query. Compare the original IDs and values, confirm `edge_v1` on the existing rows, and attach the startup log that shows `002` applied. Record the before and after CD links beside the outputs.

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

**Pipeline evidence pending.** Add a successful CD run on `main` and a genuine failed run with the cause and the fix. Add the live site URL and the final tracked CI run.

## Local checks and partial failure

Both images built with Docker Compose, both `/health` endpoints responded successfully, and the static UI returned HTTP 200. The local SQL Server test run passed 56 Intel tests at 92.72% coverage and 34 Book tests at 93.37%. Use the CI results from the tagged commit for the final submission.

After syncing the fixture markets, generating estimates, placing and settling paper bets, and warming the scorecard, `docker compose stop intel` produced these results on Book:

| Request | Observed response |
|---|---|
| `GET /portfolio` | `200` with the existing bets |
| `GET /scorecard` | `200` with the saved result and `stale: true` |
| `POST /pipeline/auto-bet` | `503` |

These outcomes follow the data each request needs. The portfolio can read Book's own rows. A saved scorecard stays useful when the UI marks its age. Auto-bet requires current estimates from Intel. [Book routes](../services/book/book/routes.py) · [Local setup](../README.md#quick-start)

## AI disclosure

The project log records AI assistance with implementation, testing, documentation and the CI workflow. Add the disclosure statement required by the syllabus before submitting the report. [AI usage log](../AI_USAGE.md)
