"""Review the consolidated Indian portable SSD CSV before importing any rows."""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from collectors.retail import RETAIL, price_paise, read_csv, recorded_offer_signatures, retail_row, whole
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


class NeedsEvidence(ValueError):
    """The candidate needs a verifiable field or catalog match."""


def normalize_row(connection, row):
    if not row["publisher"]:
        raise NeedsEvidence("Retailer is missing")
    publisher = ALIASES.get(row["publisher"].casefold())
    if publisher is None:
        raise ValueError("Retailer is outside the supported cohort")
    category = row["product_category"].casefold()
    if category in {"", "unknown", "unverified"}:
        raise NeedsEvidence("Verify the product category")
    if category != "portable_external_ssd":
        raise ValueError("Only verified complete portable external SSDs qualify")
    required = ("brand", "sku", "capacity_gb", "source_url", "price_inr", "collected_on")
    missing = [field for field in required if not row[field]]
    if missing:
        raise NeedsEvidence(f"Missing evidence fields: {', '.join(missing)}")
    url = urlsplit(row["source_url"])
    domain, path = SOURCES[publisher]
    if (url.scheme != "https" or url.netloc.lower() not in {domain, f"www.{domain}"}
            or not re.fullmatch(path, url.path, flags=re.I)):
        raise NeedsEvidence("Expected a supported HTTPS retailer product page")
    try:
        captured = date.fromisoformat(row["collected_on"])
        capacity = whole(row["capacity_gb"], required=True)
        price = price_paise(row["price_inr"])
        whole(row["warranty_months"])
    except ValueError as error:
        raise NeedsEvidence("Correct the evidence date, price, capacity or warranty format") from error
    if captured > date.today() or captured.isoformat() != row["collected_on"]:
        raise NeedsEvidence("Use a past or current collection date in YYYY-MM-DD")
    if not row["seller"] and publisher not in DIRECT:
        raise NeedsEvidence("Marketplace seller is required for reliable deduplication")
    gst = row["gst_basis"].upper() or "UNKNOWN"
    stock = row["availability"].upper() or "UNKNOWN"
    if stock.replace("_", " ") == "ADD TO CART":
        stock = "UNKNOWN"
    if gst not in {"INCLUSIVE", "EXCLUSIVE", "UNKNOWN"} or stock not in {"IN_STOCK", "OUT_OF_STOCK", "UNKNOWN"}:
        raise NeedsEvidence("Use a supported GST basis and stock status or UNKNOWN")
    product = connection.exec_driver_sql(
        """SELECT p.id, b.name, p.sku, p.model, p.capacity_gb
           FROM products p JOIN brands b ON b.id=p.brand_id WHERE b.name=? AND p.sku=?""",
        (row["brand"], row["sku"]),
    ).first()
    if product is None:
        raise NeedsEvidence("Exact manufacturer SKU missing from catalog; review and import specification first")
    if re.search(r"\b(?:enclosure|adapter|internal|hdd|hard disk|flash drive|pen drive|accessor(?:y|ies))\b",
                 product.model, re.I):
        raise ValueError("Catalog identifies an excluded product category")
    if product.capacity_gb != capacity:
        raise NeedsEvidence("Catalog capacity disagrees with the capture")
    seller = " ".join(row["seller"].split()) or publisher
    updates = dict(publisher=publisher, brand=product.name, sku=product.sku, seller=seller,
                   gst_basis=gst, availability=stock, price_inr=f"{price // 100}.{price % 100:02d}")
    normalized = {field: updates.get(field, row[field]) for field in RETAIL}
    return product.id, normalized


def signature(row):
    return (price_paise(row["price_inr"]), row["gst_basis"], row["availability"], whole(row["warranty_months"]))


def review_intake(path, file, *, apply=False, apply_qualified=False, reports=None):
    validate_database(path)
    rows = list(read_csv(file, FIELDS))
    if not rows:
        raise ValueError("No candidate observations supplied")
    if reports is not None:
        reports.mkdir(parents=True, exist_ok=False)
    engine = make_engine(path)
    started = datetime.now(timezone.utc).isoformat()
    outcomes, verified = {}, {}
    groups = defaultdict(list)
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            for number, row in enumerate(rows, start=2):
                try:
                    product_id, normalized = normalize_row(connection, row)
                    key = (product_id, normalized["publisher"], normalized["seller"].casefold(),
                           normalized["collected_on"])
                    groups[key].append((number, normalized))
                except ValueError as error:
                    status = "needs_evidence" if isinstance(error, NeedsEvidence) else "rejected"
                    outcomes[number] = {"status": status, "reason": str(error)}
            for (product_id, *_), candidates in groups.items():
                first_number, first = candidates[0]
                previous = recorded_offer_signatures(connection, product_id, first)
                signatures = {signature(row) for _, row in candidates}
                conflict = {"status": "needs_evidence",
                            "reason": "Conflicting facts for the same SKU, retailer, seller and date"}
                duplicate = {"status": "duplicate", "reason": "Matching offer already recorded or staged"}
                if previous:
                    for number, row in candidates:
                        outcomes[number] = duplicate if previous == {signature(row)} else conflict
                elif len(signatures) > 1:
                    outcomes.update((number, conflict) for number, _ in candidates)
                else:
                    verified[first_number] = first
                    outcomes[first_number] = {"status": "accepted"}
                    outcomes.update((number, duplicate) for number, _ in candidates[1:])
            counts = Counter(row["status"] for row in outcomes.values())
            applied = apply_qualified or (apply and not counts["rejected"] and not counts["needs_evidence"])
            if reports is not None:
                write_reports(reports, rows, outcomes, verified)
            if applied:
                for row in verified.values():
                    retail_row(connection, row, methodology=METHODOLOGY)
                log_run(connection, "consolidated retail", started, "SUCCESS", counts["accepted"], file.name)
                connection.commit()
            else:
                connection.rollback()
                if apply:
                    log_run(connection, "consolidated retail", started, "FAILED", 0,
                            f"{counts['rejected'] + counts['needs_evidence']} candidate rows require review")
                    connection.commit()
    finally:
        engine.dispose()
    return {"candidates": len(rows), "accepted": counts["accepted"], "duplicates": counts["duplicate"],
            "rejected": counts["rejected"], "needs_evidence": counts["needs_evidence"], "applied": bool(applied),
            "inserted": counts["accepted"] if applied else 0,
            "rows": [dict(row=number, **value) for number, value in sorted(outcomes.items())]}


def write_reports(directory, rows, outcomes, verified):
    with (directory / "verified.csv").open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RETAIL)
        writer.writeheader()
        writer.writerows(verified[number] for number in sorted(verified))
    for status in ("rejected", "needs_evidence", "duplicate"):
        with (directory / f"{status}.csv").open("x", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=("input_row", "reason", *FIELDS))
            writer.writeheader()
            for number, outcome in sorted(outcomes.items()):
                if outcome["status"] == status:
                    writer.writerow(dict(rows[number - 2], input_row=number, reason=outcome["reason"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--db", type=Path, default=database_path())
    parser.add_argument("--reports", type=Path, help="New directory for the four staging CSV reports")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Commit only if every candidate passes or duplicates")
    mode.add_argument("--apply-qualified", action="store_true", help="Commit qualified rows and retain exceptions in reports")
    args = parser.parse_args()
    if args.apply_qualified and not args.reports:
        parser.error("--apply-qualified requires --reports")
    try:
        result = review_intake(args.db, args.file, apply=args.apply, apply_qualified=args.apply_qualified,
                               reports=args.reports)
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))
    if not result["applied"] and (result["rejected"] or result["needs_evidence"]):
        parser.exit(2)


if __name__ == "__main__":
    main()
