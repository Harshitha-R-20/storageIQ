import sqlite3
from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError
from streamlit.testing.v1 import AppTest

from database.init_db import initialize_database, make_engine, validate_database


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.sqlite3"
    initialize_database(path)
    return path


@pytest.fixture
def connection(db):
    engine = make_engine(db)
    try:
        with engine.begin() as connection:
            yield connection
    finally:
        engine.dispose()


def add_evidence(connection):
    connection.exec_driver_sql("INSERT INTO sources VALUES (1, 'Test source', 'https://example.invalid')")
    connection.exec_driver_sql(
        "INSERT INTO evidence VALUES (1, 1, 'https://example.invalid/test', '2026-01-02', "
        "'2026-01-01', '2026-01-01', 'Synthetic constraint test', 'ACTUAL')"
    )


def test_initialization_is_idempotent(db):
    with sqlite3.connect(db) as connection:
        add = "INSERT INTO sources VALUES (1, 'Test source', 'https://example.invalid')"
        connection.execute(add)
    initialize_database(db)
    validate_database(db)
    with sqlite3.connect(db) as connection:
        assert connection.execute("SELECT count(*) FROM sources").fetchone() == (1,)


def test_fresh_database_has_no_observations(db):
    with sqlite3.connect(db) as connection:
        for table in ("evidence", "products", "retail_observations", "reviews", "market_estimates"):
            assert connection.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)


def test_validate_missing_database_does_not_create_it(tmp_path):
    path = tmp_path / "missing.sqlite3"
    with pytest.raises(ValueError, match="does not exist"):
        validate_database(path)
    assert not path.exists()


@pytest.mark.parametrize("version", [0, 99])
def test_refuses_unknown_databases(tmp_path, version):
    path = tmp_path / "other.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE existing (id INTEGER)")
        connection.execute(f"PRAGMA user_version = {version}")
    with pytest.raises(ValueError):
        initialize_database(path)
    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (version,)
        assert connection.execute("SELECT name FROM sqlite_schema").fetchall() == [("existing",)]


@pytest.mark.parametrize("start,end,classification", [
    ("2026-02-30", "2026-03-01", "ASSUMPTION"),
    ("2026-02-03", "2026-02-01", "ASSUMPTION"),
    ("2026-02-01", "2026-02-01", "ACTUAL"),
    ("2026-02-01", "2026-02-01", "OTHER"),
])
def test_rejects_invalid_provenance(connection, start, end, classification):
    with pytest.raises(IntegrityError):
        connection.exec_driver_sql(
            "INSERT INTO evidence (period_start, period_end, methodology, classification) "
            "VALUES (?, ?, 'Test method', ?)", (start, end, classification)
        )


def test_rejects_orphaned_records_and_untyped_prices(connection):
    with pytest.raises(IntegrityError):
        connection.exec_driver_sql("INSERT INTO brands VALUES (1, 'Test', 99)")
    add_evidence(connection)
    connection.exec_driver_sql("INSERT INTO brands VALUES (1, 'Test brand', 1)")
    connection.exec_driver_sql("INSERT INTO products (id, brand_id, sku, model, capacity_gb, interface, read_mbps, write_mbps, evidence_id) VALUES (1, 1, 'x1', 'Test SSD', 1000, NULL, NULL, NULL, 1)")
    connection.exec_driver_sql("INSERT INTO retailers VALUES (1, 'Test retailer')")
    for price, basis in [(100.25, "EXCLUSIVE"), (100, "INVALID")]:
        with pytest.raises(IntegrityError):
            connection.exec_driver_sql(
                "INSERT INTO retail_observations (id, product_id, retailer_id, seller, price_paise, gst_basis, availability, evidence_id) VALUES (1, 1, 1, '', ?, ?, 'IN_STOCK', 1)", (price, basis)
            )
    connection.exec_driver_sql(
        "INSERT INTO retail_observations (id, product_id, retailer_id, seller, price_paise, gst_basis, availability, evidence_id) VALUES (1, 1, 1, '', 100, 'UNKNOWN', 'IN_STOCK', 1)"
    )


def test_geographical_view_and_index_bounds(connection):
    add_evidence(connection)
    connection.exec_driver_sql("INSERT INTO geographies VALUES (1, 'IN', 'India', 'COUNTRY', NULL)")
    connection.exec_driver_sql("INSERT INTO keywords VALUES (1, 'test ssd', 'en-IN')")
    connection.exec_driver_sql("INSERT INTO search_series VALUES (1, 1, 'INTEREST_INDEX', 'Test request')")
    for metric, value in [("INTEREST_INDEX", 101), ("SEARCH_COUNT", 1)]:
        with pytest.raises(IntegrityError):
            connection.exec_driver_sql(
                "INSERT INTO search_demand VALUES (1, ?, 1, 1, '2026-01-01', '2026-01-01', ?)", (metric, value)
            )
    connection.exec_driver_sql(
        "INSERT INTO search_demand VALUES (1, 'INTEREST_INDEX', 1, 1, '2026-01-01', '2026-01-01', 75)"
    )
    assert connection.exec_driver_sql("SELECT code, value FROM geographical_demand").one() == ("IN", 75)


def test_streamlit_status_page(db, monkeypatch):
    monkeypatch.setenv("STORAGEIQ_DB_PATH", str(db))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
    assert not app.exception
    assert not app.success
    app.button(key="nav_Sources & Data Quality").click().run()
    assert not app.exception
    assert app.success[0].value == "Database schema validated."
    monkeypatch.setenv("STORAGEIQ_DB_PATH", str(db.with_name("missing.sqlite3")))
    app.run()
    assert not app.exception
    assert "Database unavailable" in app.error[0].value
