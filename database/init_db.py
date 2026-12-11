"""Initialize or validate the StorageIQ Phase 1 database."""

import argparse
import os
from pathlib import Path

from sqlalchemy import URL, create_engine, event

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = 4
V1_TABLES = frozenset({
    "sources", "evidence", "brands", "products", "retailers", "retail_observations",
    "keywords", "geographies", "search_series", "search_demand", "reviews",
    "market_estimates", "suppliers", "supplier_offerings", "financial_scenarios",
    "financial_assumptions",
})
MIGRATIONS = {
    2: frozenset({"refresh_runs", "trends_queries"}),
    3: frozenset({"trends_region_series", "trends_region_shares", "ahrefs_keyword_observations"}),
    4: frozenset(),
}
REQUIRED_TABLES = V1_TABLES.union(*MIGRATIONS.values())


def database_path() -> Path:
    configured = Path(os.environ.get("STORAGEIQ_DB_PATH", "data/storageiq.sqlite3"))
    return (ROOT / configured).resolve()


def make_engine(path: Path):
    engine = create_engine(URL.create("sqlite", database=str(path)))

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys = ON")

    return engine


def validate_database(path: Path) -> None:
    if not path.is_file():
        raise ValueError(f"Database does not exist: {path}")
    engine = make_engine(path)
    try:
        with engine.connect() as connection:
            version = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
            if version != SCHEMA_VERSION:
                raise ValueError(f"Expected schema version {SCHEMA_VERSION}, found {version}")
            objects = set(connection.exec_driver_sql(
                "SELECT type, name FROM sqlite_schema WHERE type IN ('table', 'view')"
            ).tuples())
            missing = REQUIRED_TABLES - {name for kind, name in objects if kind == "table"}
            for table in ("products", "retail_observations"):
                columns = {row.name for row in connection.exec_driver_sql(f"PRAGMA table_info({table})")}
                if "warranty_months" not in columns:
                    raise ValueError("Warranty columns are missing from the v4 schema")
            if missing or ("view", "geographical_demand") not in objects:
                raise ValueError("StorageIQ schema is incomplete")
            if connection.exec_driver_sql("PRAGMA quick_check").scalars().all() != ["ok"]:
                raise ValueError("SQLite integrity check failed")
            if connection.exec_driver_sql("PRAGMA foreign_key_check").first():
                raise ValueError("Database contains invalid foreign keys")
    finally:
        engine.dispose()


def initialize_database(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = make_engine(path)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            version = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
            if version == 0:
                if connection.exec_driver_sql(
                    "SELECT 1 FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' LIMIT 1"
                ).first():
                    raise ValueError("Refusing to initialize a nonempty unversioned database")
                for statement in SCHEMA_PATH.read_text(encoding="utf-8").split(";"):
                    if statement.strip():
                        connection.exec_driver_sql(statement)
                version = 1
            for target, added_tables in MIGRATIONS.items():
                if version != target - 1:
                    continue
                existing = set(connection.exec_driver_sql(
                    "SELECT name FROM sqlite_schema WHERE type = 'table'"
                ).scalars())
                prerequisites = V1_TABLES.union(*(tables for revision, tables in MIGRATIONS.items() if revision < target))
                if prerequisites - existing or added_tables & existing:
                    raise ValueError(f"StorageIQ v{version} schema is incompatible with migration")
                migration = SCHEMA_PATH.with_name(f"v{target}.sql").read_text(encoding="utf-8")
                for statement in migration.split(";"):
                    if statement.strip():
                        connection.exec_driver_sql(statement)
                connection.exec_driver_sql(f"PRAGMA user_version = {target}")
                version = target
    finally:
        engine.dispose()
    validate_database(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=database_path())
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    command = validate_database if args.validate else initialize_database
    try:
        command(args.db)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print(f"StorageIQ schema v{SCHEMA_VERSION} validated at {args.db}")


if __name__ == "__main__":
    main()
