import pymssql
import pytest
from book.db import get_connection
from book.migrate import MIGRATIONS, init_db
from book.repo import list_bets, query


def test_fresh_db_has_book_tables_and_migration_record(tmp_db):
    with get_connection() as conn:
        tables = query(conn, "SELECT name FROM sys.tables").fetchall()
        assert {row["name"] for row in tables} == {
            "bets", "intel_cache", "schema_migrations"
        }
        versions = query(conn, "SELECT version FROM schema_migrations ORDER BY version").fetchall()
        assert versions == [{"version": 1}, {"version": 2}]


def test_second_init_preserves_the_original_migration_record(tmp_db):
    with get_connection() as conn:
        before = query(conn, "SELECT * FROM schema_migrations").fetchall()
    init_db()
    with get_connection() as conn:
        assert query(conn, "SELECT * FROM schema_migrations").fetchall() == before


def test_failed_migration_rolls_back_and_can_be_retried(tmp_db, tmp_path, monkeypatch):
    monkeypatch.setattr("book.migrate.MIGRATIONS", tmp_path)
    migration = tmp_path / "003_test.sql"
    create = "CREATE TABLE migration_probe (id INT PRIMARY KEY);"
    migration.write_text(create + " THROW 50001, 'test failure', 1;")
    with pytest.raises(pymssql.DatabaseError):
        init_db()
    with get_connection() as conn:
        assert query(conn, "SELECT name FROM sys.tables WHERE name='migration_probe'").fetchone() is None
        assert query(conn, "SELECT version FROM schema_migrations WHERE version=3").fetchone() is None
    migration.write_text(create)
    init_db()
    with get_connection() as conn:
        assert query(conn, "SELECT version FROM schema_migrations WHERE version=3").fetchone()


def test_strategy_migration_preserves_existing_bets_and_sets_the_default(
    fresh_database, tmp_path, monkeypatch
):
    migration = "001_init.sql"
    (tmp_path / migration).write_bytes((MIGRATIONS / migration).read_bytes())
    insert_bet = """
        INSERT INTO bets (estimate_id, market_id, decider, context_level, side,
                          entry_price, stake, shares, status, pnl, placed_at, settled_at)
        VALUES (%s, 'fixture-market', 'stub', 'basic', 'YES',
                0.5, 10, 20, 'won', 10, '2026-11-29T12:00:00Z', '2026-11-29T12:01:00Z')
    """
    with fresh_database("book") as url:
        monkeypatch.setenv("DATABASE_URL", url)
        monkeypatch.setattr("book.migrate.MIGRATIONS", tmp_path)
        init_db()
        with get_connection() as conn:
            query(conn, insert_bet, (1,))
            conn.commit()
            before = list_bets(conn)[0]

        monkeypatch.setattr("book.migrate.MIGRATIONS", MIGRATIONS)
        init_db()
        with get_connection() as conn:
            assert list_bets(conn) == [{**before, "strategy": "edge_v1"}]
            query(conn, insert_bet, (2,))
            conn.commit()
            assert [row["strategy"] for row in list_bets(conn)] == ["edge_v1", "edge_v1"]
