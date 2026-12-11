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
