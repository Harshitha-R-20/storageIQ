"""Rebuild StorageIQ's checked-in research snapshot without an external service."""

import argparse
import os
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from collectors.ahrefs import import_ahrefs
from collectors.retail import import_csv
from collectors.retail_intake import review_intake
from collectors.trends_batch import import_batch
from database.init_db import ROOT, database_path, validate_database

CAPTURE_DATE = date(2026, 12, 11)
RAW = ROOT / "data" / "raw"


def provision_if_missing(path):
    """Build privately, then publish atomically. Never replace a deployed database."""
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="storageiq-bootstrap-", dir=path.parent) as scratch:
        stage = Path(scratch) / "researched.sqlite3"
        import_batch(stage, sorted((RAW / "trends").glob("*.csv")), CAPTURE_DATE)
        import_ahrefs(stage, RAW / "ahrefs" / "StorageIQ_Ahrefs_Keywords.csv", CAPTURE_DATE)
        for suffix, has_prices in (("", True), ("-wd", False), ("-croma", True)):
            files = {"catalog": RAW / f"catalog{suffix}-{CAPTURE_DATE}.csv"}
            if has_prices:
                files["retail"] = RAW / f"retail{suffix}-{CAPTURE_DATE}.csv"
            import_csv(stage, files)
        import_csv(stage, {"catalog": RAW / f"catalog-reliance-{CAPTURE_DATE}.csv"})
        review = review_intake(stage, RAW / f"retail-reliance-{CAPTURE_DATE}.csv", apply=True)
        if not review["applied"]:
            raise ValueError("Bundled Reliance evidence failed review")
        validate_database(stage)
        try:
            os.link(stage, path)
        except FileExistsError:
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=database_path())
    args = parser.parse_args()
    created = provision_if_missing(args.db)
    validate_database(args.db)
    print("Rebuilt bundled evidence" if created else "Existing database retained")


if __name__ == "__main__":
    main()
