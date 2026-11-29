# Database schema

Each service owns its own SQL Server database. The diagrams show the tables defined by the numbered migrations and the `schema_migrations` table created by each runner. Book stores `estimate_id` and `market_id` as plain values across the service boundary.

## Intel database

`price_snapshots` is unique on `(market_id, captured_at)`. `news_items` is unique on `(market_id, url_hash)`, where `url_hash` is a persisted SHA-256 of `url` so long URLs fit the key. `estimates` is unique on `(market_id, snapshot_id, decider, context_level)`.

```mermaid
erDiagram
    markets ||--o{ price_snapshots : has
    markets ||--o{ news_items : has
    markets ||--o{ estimates : has
    price_snapshots ||--o{ estimates : "priced at"
    markets {
        NVARCHAR id PK
        NVARCHAR question
        NVARCHAR rules
        NVARCHAR category
        NVARCHAR end_date
        NVARCHAR news_query
        NVARCHAR analyst_notes
        NVARCHAR source
        NVARCHAR status
        INT outcome
    }
    price_snapshots {
        INT id PK
        NVARCHAR market_id FK
        FLOAT yes_price
        NVARCHAR captured_at
    }
    news_items {
        INT id PK
        NVARCHAR market_id FK
        NVARCHAR title
        NVARCHAR description
        NVARCHAR source
        NVARCHAR url
        BINARY url_hash "computed, persisted"
        NVARCHAR published_at
        NVARCHAR fetched_at
    }
    estimates {
        INT id PK
        NVARCHAR market_id FK
        INT snapshot_id FK
        NVARCHAR decider
        NVARCHAR context_level
        FLOAT jev_prob
        FLOAT info_score
        FLOAT confidence
        NVARCHAR category
        NVARCHAR state_json
        NVARCHAR created_at
    }
    schema_migrations {
        INT version PK
        DATETIME2 applied_at
    }
```

## Book database

`bets.estimate_id` is unique, so one estimate makes at most one bet. `intel_cache` stores the last computed scorecard for each decider and context so Book can serve it during an Intel outage.

Migration `002_add_bet_strategy.sql` gives every existing bet `strategy = 'edge_v1'`. New rows get the same default.

```mermaid
erDiagram
    bets {
        INT id PK
        INT estimate_id "unique, no FK"
        NVARCHAR market_id "no FK"
        NVARCHAR decider
        NVARCHAR context_level
        NVARCHAR side
        FLOAT entry_price
        FLOAT stake
        FLOAT shares
        NVARCHAR status
        FLOAT pnl
        NVARCHAR placed_at
        NVARCHAR settled_at
        NVARCHAR strategy "default edge_v1"
    }
    intel_cache {
        NVARCHAR key PK
        NVARCHAR payload
        NVARCHAR fetched_at
    }
    schema_migrations {
        INT version PK
        DATETIME2 applied_at
    }
```
