"""Review the consolidated Indian portable SSD CSV before importing any rows."""

import argparse
import json
import re
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from collectors.retail import RETAIL, price_paise, read_csv, retail_row, whole
from collectors.trends import log_run
from database.init_db import database_path, make_engine, validate_database

FIELDS = RETAIL + ("product_category", "capacity_gb")
SOURCES = {
    "Amazon India": ("amazon.in", r"/(?:[^/]+/)*(?:dp|gp/product)/[A-Z0-9]{10}(?:/|$)"),
    "Flipkart": ("flipkart.com", r"/[^/]+/p/[^/]+/?$"),
    "Croma": ("croma.com", r"/[^/]+/p/\d+/?$"),
    "Reliance Digital": ("reliancedigital.in", r"/(?:product/[^/]+|[^/]+/p/[^/]+)/?$"),
    "Vedant Computers": ("vedantcomputers.com", r"/[^/]+/?$"),
}
DIRECT = {"Croma", "Reliance Digital", "Vedant Computers"}
ALIASES = {name.casefold(): name for name in SOURCES} | {"amazon": "Amazon India"}
METHODOLOGY = "Reviewed consolidated Indian retailer PDP capture of listed INR price and availability."


def check_row(connection, row):
    publisher = ALIASES.get(row["publisher"].casefold())
    if publisher is None:
        raise ValueError("Retailer is outside the supported cohort")
    if row["product_category"].casefold() != "portable_external_ssd":
        raise ValueError("Only verified complete portable external SSDs qualify")
    url = urlsplit(row["source_url"])
    domain, path = SOURCES[publisher]
    if (url.scheme != "https" or url.netloc.lower() not in {domain, f"www.{domain}"}
            or not re.fullmatch(path, url.path, flags=re.I)):
        raise ValueError("Expected a supported HTTPS retailer product page")
    captured = date.fromisoformat(row["collected_on"])
    if captured > date.today() or captured.isoformat() != row["collected_on"]:
        raise ValueError("Use a past or current collection date in YYYY-MM-DD")
    if not row["seller"] and publisher not in DIRECT:
        raise ValueError("Marketplace seller is required for reliable deduplication")
    gst = row["gst_basis"].upper()
    stock = row["availability"].upper()
    if gst not in {"INCLUSIVE", "EXCLUSIVE", "UNKNOWN"} or stock not in {"IN_STOCK", "OUT_OF_STOCK", "UNKNOWN"}:
        raise ValueError("Invalid GST basis or stock status")
    capacity = whole(row["capacity_gb"], required=True)
    signature = (price_paise(row["price_inr"]), gst, stock, whole(row["warranty_months"]))
    product = connection.exec_driver_sql(
        """SELECT p.id, b.name, p.sku, p.model, p.capacity_gb
           FROM products p JOIN brands b ON b.id=p.brand_id WHERE b.name=? AND p.sku=?""",
        (row["brand"], row["sku"]),
    ).first()
    if product is None:
        raise ValueError("Exact manufacturer SKU missing from catalog; review and import specification first")
    if product.capacity_gb != capacity or re.search(
        r"\b(?:enclosure|adapter|internal|hdd|hard disk|flash drive|pen drive|accessor(?:y|ies))\b", product.model, re.I
    ):
        raise ValueError("Catalog capacity or product category disagrees with the capture")
    seller = " ".join(row["seller"].split()) or publisher
    matching = connection.exec_driver_sql(
        """SELECT o.seller, o.price_paise, o.gst_basis, o.availability, o.warranty_months
           FROM retail_observations o JOIN retailers r ON r.id=o.retailer_id
           JOIN evidence e ON e.id=o.evidence_id
           WHERE o.product_id=? AND r.name=? AND e.collected_on=?""",
        (product.id, publisher, row["collected_on"]),
    ).all()
    seller_key = seller.casefold()
    previous = {
        tuple(record[1:]) for record in matching
        if " ".join(record.seller.split()).casefold() in {"", seller_key}
    }
    if previous:
        if previous == {signature}:
            return "duplicate"
        raise ValueError("Same-day offer conflicts with existing price, tax, stock or warranty; review evidence")
    retail_row(connection, dict(row, publisher=publisher, brand=product.name, sku=product.sku,
                                seller=seller, gst_basis=gst, availability=stock),
               methodology=METHODOLOGY)
    return "accepted"


def review_intake(path, file, *, apply=False):
    validate_database(path)
    rows = list(read_csv(file, FIELDS))
    if not rows:
        raise ValueError("No candidate observations supplied")
    engine = make_engine(path)
    started = datetime.now(timezone.utc).isoformat()
    report = []
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            for number, row in enumerate(rows, start=2):
                try:
                    with connection.begin_nested():
                        status = check_row(connection, row)
                    report.append({"row": number, "status": status})
                except ValueError as error:
                    report.append({"row": number, "status": "rejected", "reason": str(error)})
            counts = Counter(result["status"] for result in report)
            applied = apply and not counts["rejected"]
            if applied:
                log_run(connection, "consolidated retail", started, "SUCCESS", counts["accepted"], file.name)
                connection.commit()
            else:
                connection.rollback()
                if apply:
                    log_run(connection, "consolidated retail", started, "FAILED", 0,
                            f"Validation rejected {counts['rejected']} row(s)")
                    connection.commit()
    finally:
        engine.dispose()
    return {"candidates": len(rows), "accepted": counts["accepted"], "duplicates": counts["duplicate"],
            "rejected": counts["rejected"], "applied": bool(applied),
            "inserted": counts["accepted"] if applied else 0, "rows": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--db", type=Path, default=database_path())
    parser.add_argument("--apply", action="store_true", help="Commit only if every candidate passes or duplicates")
    args = parser.parse_args()
    try:
        result = review_intake(args.db, args.file, apply=args.apply)
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))
    if result["rejected"]:
        parser.exit(2)


if __name__ == "__main__":
    main()
