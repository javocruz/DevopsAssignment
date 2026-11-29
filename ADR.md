# Architecture Decision Records

Entries 1 to 5 are Assignment 1 and stay as written. Entries 6 to 10 are Assignment 2, added on the day each decision is made.

## [1]. Backend framework
Date: 2026-09-28
Status: Decided
Context: Edgebook is one Python process with SQLite and JSON routes. It needs a web framework, and the database connection cannot be shared across requests.
Decision: I chose FastAPI. It checks request data and serves /docs on its own, and Depends fits get_db: one SQLite connection per request, opened and closed for me.
Alternatives considered: Django. It pushes an ORM, and this project uses plain sqlite3 on purpose. It is also a lot of framework for one small app.
Consequences: Routes can use Depends(get_db), and /docs is free. The cost is that I have to be able to explain a FastAPI dependency, and routes stay plain def rather than async.

## [2]. Intel / Book domain split
Date: 2026-09-29
Status: Decided
Context: The assignment wants two feature domains that could each become a service, and exactly one SQLite file.
Decision: I split the app into two packages, intel and book, that only share the Estimate and Resolution records in contracts.py. News goes inside intel because it is just extra context for an estimate.
Alternatives considered: One package for everything: simpler now, but I could not split intel and book into two services later without rewriting both. Two database files already: the assignment wants one SQLite path, so that waits until A2. News as a third domain: it is only context for estimates, so it would add work without adding a real feature.
Consequences: Everything stays in one SQLite file for now, but no foreign key crosses the seam, so each domain can get its own database in A2. The cost is that pipeline.py has to do the glue work between them.

## [3]. SQLite schema
Date: 2026-10-01
Status: Decided
Context: An estimate is judged against the Yes price at that moment. A market gets new prices later. One price column on the market row would be replaced, and the edge would no longer match what Jev was asked.
Decision: I put yes_price on price_snapshots, together with captured_at, instead of on markets. estimates.snapshot_id points at that row, so the edge uses the price from estimate time.
Alternatives considered: A yes_price column on markets. That is one less table, but the next sync overwrites the price Jev was compared with, so the edge is no longer honest. No foreign keys on bets, PRAGMA user_version, and state_json are also in the schema. This ADR is only about where the price lives.
Consequences: list_estimate_records joins price_snapshots to read market_price. That price is the one from the estimate, not a later sync. The cost is an extra table and that join. A market can keep every price it has had.

## [4]. Testing approach
Date: 2026-10-02
Status: Decided
Context: The grade asks for pytest on the core logic and at least 70% coverage. The quiz asks which parts were tested heavily and which were left thin.
Decision: I test the math and the parsers hard: compute_edge, should_bet, size_stake, settle_bet, brier_score, calibration_buckets, parse_jev_response, and filter_news_before. Jev, Polymarket, and TheNewsAPI are tested only with httpx.MockTransport and saved samples. Routes are tested only enough to show the pipeline connects.
Alternatives considered: Testing every route and error branch equally. That lifts the coverage number, but the formulas are what I have to explain, and a live API call in a test needs a key and fails offline.
Consequences: The coverage command and the number live in the README. app.py startup and some error branches stay thin on purpose.

## [5]. What I chose not to build
Date: 2026-10-04
Status: Decided
Context: The assignment leaves out real orders, user accounts, and a scheduler. On the 35 fixture markets the market Brier was 0.136 and Jev's was about 0.210. Five paper bets lost 50.04. I still wanted the desk to be something I could trust with money later.
Decision: I keep paper bets only. There is one optional ADMIN_TOKEN instead of accounts. Nothing runs on a timer. Real orders wait until a new batch of markets beats the market on Brier.
Alternatives considered: Lowering EDGE_THRESHOLD, MIN_CONFIDENCE, or MIN_INFO to place more bets on these same 35 markets. That would bet the forecasts should_bet already skipped, after I had seen the outcomes. Adding another information source. News barely moved Jev, and a new feed is another dependency and another look-ahead risk. Accounts and a scheduler. Neither one changes jev_prob. They only add login and a clock.
Consequences: place_bets still writes paper rows, and settle_bet still scores them. The cost is that the app does not trade, does not know who the user is, and does not run unless someone presses the button.

## [6]. Intel / Book services
Date: 2026-11-17
Status: Decided
Context: Assignment 2 says to split the monolith along the seam from ADR 2. Each domain needs its own process, container, and database. At least one flow the user can see has to cross that seam on the server, not only in the browser.
Decision: The ADR 2 seam held, so I kept it. Intel still owns markets, prices, news, and estimates. Book still owns bets, settlement, and the scorecard. Book calls Intel over HTTP for estimates and resolutions. Intel does not call Book. pipeline.py goes away and those routes move into Book.
Alternatives considered: Letting the page call both services and compute the scorecard in the browser. That would move brier_score out of Book, and the assignment wants the cross on the server. Moving the seam to some other cut. ADR 2 already matches the two domains, so a new cut would be a rewrite without a new boundary.
Consequences: Book can still show the portfolio from its own bets table when Intel is down. The scorecard shows the last saved result as stale if one exists, or returns 503 if the cache is empty. Auto-bet and settle return 503 because they need current data from Intel. Book has to handle the HTTP calls and keep its own copy of the scorecard.

## [7]. Data per service and migrations
Date: 2026-11-20
Status: Decided
Context: Assignment 2 wants Intel and Book to each have their own database. The SQLite schema moved into two `001_init.sql` files. Intel's file creates markets, price snapshots, news and estimates, and Book's file creates bets and the scorecard cache. Each runner records the files it applied in `schema_migrations`.
Decision: I decided to give Intel and Book their own database. Book does not reach into Intel's tables, and there is no foreign key between them. When the schema has to change I add a new numbered SQL file, and I don't go back and edit one that already ran. I went with pymssql because the encrypted connection to Azure SQL already worked.
Alternatives considered: I didn't use Alembic. It writes the migrations for you, but then the SQL is harder to read, and the numbered files are short enough on their own. I also didn't use pyodbc with encrypt=yes. That needs an ODBC driver in the image, and pymssql already connected, so it would be extra for no reason.
Consequences: Book stores `bets.estimate_id` as a plain ID and places bets from estimates it just fetched from Intel over HTTP. The `intel_cache` table holds a saved scorecard. If a migration is wrong I write a new file to fix it. If I need the data back, that is an Azure point-in-time restore.

## [8]. Serverless on Azure
Date: 2026-11-29
Status: Decided
Context: Assignment 2 wants both services deployed on Azure with no always-on compute. The container apps scale to zero and the SQL databases pause, so the first request after a quiet period is slow.
Decision: I decided to run Intel and Book on the Azure Container Apps Consumption plan with zero to one replica each, keep each database on Azure SQL's serverless free offer, and serve the UI from Azure Storage. The deploy workflow runs an `az` script and pulls SHA-tagged images from GHCR, the free registry for this project.
Alternatives considered: I didn't use Bicep because the `az` script was short enough for two apps and I could follow the deploy steps in one file.
Consequences: The apps stop using compute at zero replicas, the SQL databases can pause, and static hosting costs depend on storage and requests. The first request after idle can be slow, so the UI shows a waking-up banner and the services retry SQL connections with backoff. At 100x traffic I'd measure SQL load, raise the replica cap where needed, and move migrations to one step before rollout. For now the runners take a database lock so concurrent starts apply each migration only once.

## [9]. CI and testing
Date: 2026-11-29
Status: Decided
Context: Assignment 2 wants tests to run in CI before anything deploys. The tests need a real SQL Server, and they must never call Jev, Polymarket, TheNewsAPI or Azure SQL.
Decision: I decided to lint and build each service, validate the system and OpenAPI files, and test Intel and Book separately against a throwaway SQL Server with a 70 percent coverage gate per service. Book uses `httpx.MockTransport` to return sample Intel responses or simulate an outage while testing the real Book routes and database.
Alternatives considered: I didn't use a Compose end-to-end test in CI because starting the whole stack takes longer and a failure is harder to trace. I also considered returning 503 on every scorecard request during an Intel outage, but a saved scorecard is still useful when it is marked `stale: true`.
Consequences: The tests check that auto-bet can place a bet when Intel answers, that auto-bet and settle return 503 when it goes down, and that the scorecard falls back to a saved copy if it has one. CI leaves live Jev, Polymarket, TheNewsAPI and Azure SQL outside the test suite.

## [10]. No public forecaster submissions
Date: 2026-11-29
Status: Decided
Context: Edgebook tests one forecaster, Jev. Letting other people submit forecasters would need accounts, a sandbox to run their code, and abuse limits.
Decision: I decided to keep Jev as the only real forecaster for now and add any new forecaster through a code change.
Alternatives considered: I didn't build a public submission flow because running other people's code would need accounts, a sandbox and abuse limits. That's too much to build for one forecaster.
Consequences: Adding a forecaster means a code change by me. This is worth revisiting when more than one trusted person needs to add forecasters.

<!--
Format (copy for each entry):

## [N]. <Title>
Date: YYYY-MM-DD
Status: Decided
Context: 1-3 sentences, what forced this decision
Decision: 1-2 sentences, what you chose
Alternatives considered: at least one real alternative, and why you rejected it
Consequences: 1-2 sentences, what this costs or enables later

Planned entries:
1. Backend framework (Mon Sep 28)
2. Intel / Book domain split (Tue Sep 29)
3. SQLite schema decision (Thu Oct 1)
5. What I chose not to build (Sun Oct 4)
-->
