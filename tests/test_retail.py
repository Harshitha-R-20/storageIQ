import csv
from collections import OrderedDict

import pytest

from analytics.market import competitor_summary, load_market, overview
from collectors.retail import CATALOG, RETAIL, import_csv
from dashboard.views import launch_comparables


def write(path, columns, rows):
    with path.open("w", newline="") as file:
        csv.writer(file).writerows([columns, *rows])


def test_public_catalog_and_retail_csv_preserve_history_and_gate_anchors(tmp_path):
    db = tmp_path / "test.sqlite3"
    specs = tmp_path / "catalog.csv"
    prices = tmp_path / "retail.csv"
    sku = ("Example Brand", "SKU-1")
    write(specs, CATALOG, [
        (*sku, "Example Manufacturer", "https://example.invalid/drive", "2026-01-01",
         "Portable SSD", 1000, "USB 3.2 Gen 2", 1050, 1000, 36),
    ])
    offer = (*sku, "Shop", "https://example.invalid/offer")
    write(prices, RETAIL, [
        (*offer, "2026-01-01", "Shop", "8000", "INCLUSIVE", "IN_STOCK", 36),
        (*offer, "2026-01-02", "Shop", "9000", "UNKNOWN", "OUT_OF_STOCK", 36),
    ])
    files = OrderedDict(catalog=specs, retail=prices)
    assert import_csv(db, files) == {"catalog": 1, "retail": 2}
    assert import_csv(db, files) == {"catalog": 0, "retail": 0}
    _, catalog, retail = load_market(db)
    assert catalog["warranty_months"].tolist() == [36]
    assert retail["collected_on"].tolist() == ["2026-01-01", "2026-01-02"]
    assert competitor_summary(catalog, retail)["retail_listing_share"].tolist() == [1.0]
    assert overview(catalog, retail, "UNKNOWN")["median_per_gb"] == 9
    assert launch_comparables(retail, 1000, (1050, 1000)).empty

    write(prices, RETAIL, [
        (*offer, "2026-01-03", "Shop", "8100.50", "INCLUSIVE", "IN_STOCK", 36),
        (*offer, "2026-01-04", "Shop", "100.999", "INCLUSIVE", "IN_STOCK", 36),
    ])
    with pytest.raises(ValueError, match="positive listed INR"):
        import_csv(db, {"retail": prices})
    tables, _, retail = load_market(db)
    assert len(retail) == 2
    assert tables["refresh_runs"]["status"].iat[-1] == "FAILED"


def test_consolidated_intake_catches_legacy_duplicates_and_rolls_back(tmp_path):
    from pathlib import Path

    from collectors.retail_intake import FIELDS, review_intake
    from database.bootstrap import provision_if_missing

    db = tmp_path / "research.sqlite3"
    assert provision_if_missing(db)
    assert not provision_if_missing(db)
    assert tuple(next(csv.reader(Path("templates/retail_intake.csv").open()))) == FIELDS
    tables, _, _ = load_market(db)
    assert [len(tables[name]) for name in ("products", "retail_observations", "search_demand",
                                          "trends_region_shares", "trends_queries", "ahrefs_keyword_observations")] == [
        51, 30, 1192, 144, 186, 155,
    ]
    research = Path("data/raw")
    croma = next(csv.reader((research / "retail-croma-2026-12-11.csv").open()))
    assert tuple(croma) == RETAIL
    with (research / "retail-croma-2026-12-11.csv").open() as handle:
        croma = next(csv.DictReader(handle))
    with (research / "retail-2026-12-11.csv").open() as handle:
        vedant = next(csv.DictReader(handle))

    def as_row(mapping, **updates):
        full = dict(mapping, product_category="PORTABLE_EXTERNAL_SSD", capacity_gb="1000")
        full.update(updates)
        return [full[field] for field in FIELDS]

    candidates = tmp_path / "candidates.csv"
    duplicate = as_row(croma, source_url=croma["source_url"] + "?utm_source=test", seller="")
    vedant_duplicate = as_row(vedant, seller="  vedant computers ")
    new = as_row(croma, collected_on="2026-12-10")
    conflict = as_row(croma, price_inr="1")
    excluded = as_row(croma, publisher="MDComputers")
    rejected_category = as_row(croma, product_category="HDD")
    write(candidates, FIELDS, [duplicate, vedant_duplicate, new, conflict, excluded, rejected_category])
    dry = review_intake(db, candidates)
    assert (dry["accepted"], dry["duplicates"], dry["rejected"], dry["needs_evidence"], dry["inserted"]) == (1, 2, 2, 1, 0)
    assert not review_intake(db, candidates, apply=True)["applied"]
    assert len(load_market(db)[0]["retail_observations"]) == 30

    write(candidates, FIELDS, [new, new])
    result = review_intake(db, candidates, apply=True)
    assert result["inserted"] == 1 and result["duplicates"] == 1
    assert review_intake(db, candidates)["duplicates"] == 2


def test_staging_transforms_columns_and_isolates_evidence_gaps(tmp_path):
    from pathlib import Path

    from collectors.retail import read_csv
    from collectors.retail_intake import FIELDS, review_intake
    from database.bootstrap import provision_if_missing

    db = tmp_path / "review.sqlite3"
    provision_if_missing(db)
    row = next(read_csv(Path("data/raw/retail-croma-2026-12-11.csv"), RETAIL))
    base = dict(row, product_category="PORTABLE_EXTERNAL_SSD", capacity_gb="1000")
    assert row["sku"] == "SDSSDE62C-1T00-I25"
    ready = dict(base, collected_on="2026-12-09", gst_basis="", availability="Add to Cart")
    conflict1 = dict(base, collected_on="2026-12-08")
    conflict2 = dict(conflict1, price_inr="10")
    unmatched = dict(base, sku="unverified-sku")
    rejected = dict(base, product_category="HDD")
    candidates = tmp_path / "intake.csv"
    write(candidates, FIELDS, [[candidate[field] for field in FIELDS]
                              for candidate in (ready, conflict1, conflict2, unmatched, rejected, base)])
    reports = tmp_path / "stage"
    result = review_intake(db, candidates, reports=reports, apply_qualified=True)
    assert [result[key] for key in ("inserted", "needs_evidence", "rejected", "duplicates")] == [1, 3, 1, 1]
    verified = list(read_csv(reports / "verified.csv", RETAIL))
    assert len(verified) == 1 and verified[0]["availability"] == verified[0]["gst_basis"] == "UNKNOWN"
    assert "capacity_gb" not in verified[0] and "product_category" not in verified[0]
    review_fields = ("input_row", "reason", *FIELDS)
    assert any(row["sku"] == "unverified-sku" for row in read_csv(reports / "needs_evidence.csv", review_fields))
    assert import_csv(db, {"retail": reports / "verified.csv"}) == {"retail": 0}
    assert len(load_market(db)[0]["retail_observations"]) == 31


def test_master_reconciliation_matches_bundled_verified_offers(tmp_path):
    from pathlib import Path

    from collectors.retail import read_csv
    from collectors.retail_intake import FIELDS, review_intake
    from database.bootstrap import provision_if_missing

    db = tmp_path / "bundled.sqlite3"
    provision_if_missing(db)
    with Path("data/review/storageiq_retail_master.csv").open(encoding="utf-8-sig") as handle:
        original = {row["candidate_id"]: row for row in csv.DictReader(handle)}
    with Path("data/review/retail_master_disposition.csv").open(encoding="utf-8") as handle:
        review = {row["candidate_id"]: row for row in csv.DictReader(handle)}
    assert len(original) == len(review) == 81
    assert all(row["screenshot_price_inr"] == original[key]["price_inr"] for key, row in review.items())
    assert sum(row["status"] == "NEEDS_EVIDENCE" for row in review.values()) == 60
    assert sum(row["status"] == "DUPLICATE" for row in review.values()) == 7
    verified = {row["candidate_id"]: row for row in review.values() if row["status"] == "VERIFIED_PUBLIC_OFFER"}
    source = Path("data/raw/retail-reliance-2026-12-11.csv")
    staged = {(row["sku"], row["price_inr"], row["source_url"]) for row in read_csv(source, FIELDS)}
    assert len(verified) == 14
    assert {(row["exact_sku"], row["verified_price_inr"], row["source_url"]) for row in verified.values()} == staged
    assert review_intake(db, source)["duplicates"] == 14
    tables, _, retail = load_market(db)
    assert len(tables["products"]) == 51
    assert len(retail) == 30
    reliance = retail[retail["retailer"].eq("Reliance Digital")]
    assert len(reliance) == 14
    assert set(reliance["gst_basis"]) == set(reliance["availability"]) == {"UNKNOWN"}
