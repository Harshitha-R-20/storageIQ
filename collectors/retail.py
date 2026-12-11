"""Import manually verified public catalog facts and dated Indian retail offers."""

import argparse
import csv
import re
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

from collectors.trends import log_run
from database.init_db import database_path, initialize_database, make_engine

COMMON = ("brand", "sku", "publisher", "source_url", "collected_on")
CATALOG = COMMON + ("model", "capacity_gb", "interface", "read_mbps", "write_mbps", "warranty_months")
RETAIL = COMMON + ("seller", "price_inr", "gst_basis", "availability", "warranty_months")
CATALOG_METHOD = "Manually reviewed public portable SSD specification or variant and linked exact manufacturer model number."
RETAIL_METHOD = "Manually reviewed public Indian retailer PDP. Listed INR price and shown stock at collection. Unknown GST basis remains unknown."


def read_csv(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != fields:
            raise ValueError(f"Unexpected header for {path.name}. Expected {','.join(fields)}")
        for number, row in enumerate(reader, start=2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed CSV row {number}")
            yield {key: value.strip() for key, value in row.items()}


def whole(value, *, required=False):
    if not value and not required:
        return None
    if not re.fullmatch(r"[1-9][0-9]{0,7}", value):
        raise ValueError("Capacity, specification and warranty numbers must be positive integers")
    return int(value)


def price_paise(value):
    try:
        amount = Decimal(value)
        if not amount.is_finite() or not 0 < amount <= 10_000_000 or amount * 100 != int(amount * 100):
            raise ValueError("Expected a positive listed INR price with at most two decimals")
        return int(amount * 100)
    except InvalidOperation as error:
        raise ValueError("Invalid listed INR price") from error


def evidence(connection, row, methodology):
    address = urlsplit(row["source_url"])
    if address.scheme != "https" or not address.hostname or address.username or address.password or not address.path.strip("/"):
        raise ValueError("Expected a public HTTPS product URL")
    collected = date.fromisoformat(row["collected_on"])
    if collected > date.today() or not row["publisher"] or not row["brand"] or not row["sku"]:
        raise ValueError("Missing identity or invalid collection date")
    connection.exec_driver_sql("INSERT OR IGNORE INTO sources (name,homepage_url) VALUES (?,?)",
                               (row["publisher"], f"https://{address.netloc}"))
    source = connection.exec_driver_sql("SELECT id FROM sources WHERE name=?", (row["publisher"],)).scalar_one()
    fields = (source, row["source_url"], str(collected), str(collected), str(collected), methodology)
    existing = connection.exec_driver_sql(
        """SELECT id FROM evidence WHERE source_id=? AND source_url=? AND collected_on=?
           AND period_start=? AND period_end=? AND methodology=? AND classification='ACTUAL'""", fields
    ).first()
    if existing:
        return existing.id
    return connection.exec_driver_sql(
        """INSERT INTO evidence (source_id,source_url,collected_on,period_start,period_end,methodology,classification)
           VALUES (?,?,?,?,?,?,'ACTUAL')""", fields
    ).lastrowid


def catalog_row(connection, row):
    if not row["model"] or re.search(
        r"\b(?:ssd enclosure|internal ssd|flash drive|pen drive|hard disk drive|hdd)\b",
        row["model"], re.IGNORECASE,
    ):
        raise ValueError("Catalog is limited to complete external portable SSDs")
    fields = (row["model"], whole(row["capacity_gb"], required=True), row["interface"] or None,
              whole(row["read_mbps"]), whole(row["write_mbps"]), whole(row["warranty_months"]))
    connection.exec_driver_sql("INSERT OR IGNORE INTO brands (name,evidence_id) VALUES (?,?)",
                               (row["brand"], evidence(connection, row, CATALOG_METHOD)))
    brand = connection.exec_driver_sql("SELECT id FROM brands WHERE name=?", (row["brand"],)).scalar_one()
    existing = connection.exec_driver_sql(
        "SELECT model,capacity_gb,interface,read_mbps,write_mbps,warranty_months FROM products WHERE brand_id=? AND sku=?",
        (brand, row["sku"]),
    ).first()
    if existing:
        if tuple(existing) != fields:
            raise ValueError(f"Conflicting catalog specification for {row['brand']} {row['sku']}")
        return 0
    connection.exec_driver_sql(
        """INSERT INTO products (brand_id,sku,model,capacity_gb,interface,read_mbps,write_mbps,warranty_months,evidence_id)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (brand, row["sku"], *fields, evidence(connection, row, CATALOG_METHOD)),
    )
    return 1


def recorded_offer_signatures(connection, product_id, row):
    matching = connection.exec_driver_sql(
        """SELECT o.seller, o.price_paise, o.gst_basis, o.availability, o.warranty_months
           FROM retail_observations o JOIN retailers r ON r.id=o.retailer_id
           JOIN evidence e ON e.id=o.evidence_id
           WHERE o.product_id=? AND r.name=? AND e.collected_on=?""",
        (product_id, row["publisher"], row["collected_on"]),
    ).all()
    seller = " ".join(row["seller"].split()).casefold()
    return {
        tuple(record[1:]) for record in matching
        if " ".join(record.seller.split()).casefold() in {"", seller}
    }


def retail_row(connection, row, *, methodology=None):
    product = connection.exec_driver_sql(
        "SELECT p.id FROM products p JOIN brands b ON p.brand_id=b.id WHERE b.name=? AND p.sku=?",
        (row["brand"], row["sku"]),
    ).first()
    if not product:
        raise ValueError(f"Unknown exact SKU {row['brand']} {row['sku']}")
    if row["gst_basis"] not in {"INCLUSIVE", "EXCLUSIVE", "UNKNOWN"}:
        raise ValueError("Invalid GST basis")
    if row["availability"] not in {"IN_STOCK", "OUT_OF_STOCK", "UNKNOWN"}:
        raise ValueError("Invalid availability")
    fields = (price_paise(row["price_inr"]), row["gst_basis"], row["availability"], whole(row["warranty_months"]))
    existing = recorded_offer_signatures(connection, product.id, row)
    if existing:
        if existing != {fields}:
            raise ValueError("Conflicting same-day observation. Review the source before importing.")
        return 0
    connection.exec_driver_sql("INSERT OR IGNORE INTO retailers (name) VALUES (?)", (row["publisher"],))
    retailer = connection.exec_driver_sql("SELECT id FROM retailers WHERE name=?", (row["publisher"],)).scalar_one()
    if methodology is None and row["publisher"] == "Croma":
        methodology = ("Manually reviewed public Croma PDP server-rendered listed selling-price field. "
                       "INR. No delivery PIN used. Stock and GST basis unverified.")
    keys = (product.id, retailer, row["seller"], evidence(connection, row, methodology or RETAIL_METHOD))
    connection.exec_driver_sql(
        """INSERT INTO retail_observations
           (product_id,retailer_id,seller,evidence_id,price_paise,gst_basis,availability,warranty_months)
           VALUES (?,?,?,?,?,?,?,?)""", keys + fields
    )
    return 1


def import_csv(path, files):
    initialize_database(path)
    engine = make_engine(path)
    started = datetime.now(timezone.utc).isoformat()
    counts = {}
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            for kind, file in files.items():
                fields, insert = (CATALOG, catalog_row) if kind == "catalog" else (RETAIL, retail_row)
                counts[kind] = sum(insert(connection, row) for row in read_csv(file, fields))
                log_run(connection, kind, started, "SUCCESS", counts[kind], file.name)
    except Exception as error:
        with engine.begin() as connection:
            log_run(connection, "catalog/retail", started, "FAILED", 0, type(error).__name__)
        raise
    finally:
        engine.dispose()
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--retail", type=Path)
    parser.add_argument("--db", type=Path, default=database_path())
    args = parser.parse_args()
    files = {name: getattr(args, name) for name in ("catalog", "retail") if getattr(args, name)}
    if not files:
        parser.error("provide --catalog, --retail, or both")
    print(import_csv(args.db, files))


if __name__ == "__main__":
    main()
