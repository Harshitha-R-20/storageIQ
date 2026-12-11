import json
from datetime import date
from types import SimpleNamespace
from urllib.parse import urlencode

import pandas as pd
import pytest

from analytics.market import filter_catalog, latest_offers, load_market, overview, price_review
from collectors.trends import import_trends
from database.init_db import initialize_database, make_engine
from finance.launch import LaunchInputs, evaluate, sensitivity
from forecasting.scenarios import market_projection


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.sqlite3"
    initialize_database(path)
    return path


def test_trends_formats_deduplicate_and_preserve_scale(db, tmp_path):
    csv_file = tmp_path / "trends.csv"
    crosswalk = tmp_path / "geo.json"
    crosswalk.write_text(json.dumps({"Karnataka": "IN-KA", "Bengaluru": "IN-KA-BLR"}))
    args = SimpleNamespace(
        kind="time", keyword=["portable SSD"], frequency="month", geography="IN",
        crosswalk=crosswalk, start=date(2022, 1, 1), end=date(2022, 2, 28),
        collected=date(2022, 3, 1),
    )

    def run(kind, contents, geography="IN"):
        args.kind = kind
        args.geography = geography
        args.url = "https://trends.google.com/trends/explore?" + urlencode({
            "q": "portable SSD", "date": f"{args.start} {args.end}", "geo": geography,
        })
        csv_file.write_text(contents)
        return import_trends(db, csv_file, args)

    monthly = "Category: All categories\n\nMonth,portable SSD: (India)\n2022-01,65\n2022-02,<1\n"
    assert run("time", monthly) == 2
    assert run("time", monthly) == 0
    assert run("state", "Region,portable SSD: (India)\nKarnataka,100\n") == 1
    assert run("city", "City,portable SSD: (Karnataka)\nBengaluru,80\n", "IN-KA") == 1
    assert run("related", "TOP\nssd drive,100\n\nRISING\nusb ssd,Breakout\nfast ssd,+250%\n") == 3
    with pytest.raises(ValueError):
        run("state", "Region,portable SSD: (India)\nKarnataka,95\nUnmapped,15\n")
    tables, _, _ = load_market(db)
    assert tables["search_demand"]["value"].isna().sum() == 1
    assert tables["search_demand"]["value"].max() == 100
    assert set(tables["evidence"]["classification"]) == {"PROXY"}
    assert set(tables["trends_queries"]["qualifier"]) == {"EXACT", "BREAKOUT"}
    assert tables["refresh_runs"]["status"].tolist() == ["SUCCESS"] * 5 + ["FAILED"]
    assert len(tables["search_series"]) == 4
    assert tables["geographies"].set_index("code").loc["IN-KA-BLR", "parent_id"] == (
        tables["geographies"].set_index("code").loc["IN-KA", "id"]
    )


def test_filtered_overview_preserves_history_and_compares_same_tax_basis():
    products = pd.DataFrame({"id": [1, 2], "brand": ["A", "B"], "capacity_gb": [1000, 2000]})
    prices = pd.DataFrame([
        (1, "Shop", "", 1000, 400000, "INCLUSIVE", "IN_STOCK", "ACTUAL", "2026-01-01"),
        (1, "Shop", "", 1000, 600000, "INCLUSIVE", "OUT_OF_STOCK", "ACTUAL", "2026-02-01"),
        (1, "Shop 2", "", 1000, 500000, "EXCLUSIVE", "IN_STOCK", "ACTUAL", "2026-02-01"),
        (2, "Shop", "", 2000, 900000, "INCLUSIVE", "IN_STOCK", "ACTUAL", "2026-02-01"),
    ], columns=["product_id", "retailer", "seller", "capacity_gb", "price_paise", "gst_basis",
                "availability", "classification", "collected_on"])
    products, prices = filter_catalog(products, prices, ["A"], [1000])
    result = overview(products, prices, "INCLUSIVE")
    assert result["skus"] == 1 and result["retailers"] == 2 and result["retail_rows"] == 3
    assert result["median"] == 5000 and result["mean"] == 5000 and result["median_per_gb"] == 5
    assert latest_offers(prices).query("retailer == 'Shop'")["availability"].iat[0] == "OUT_OF_STOCK"
    assert result["in_stock"] == 1
    conflicting = pd.concat([prices, prices.iloc[[1]].assign(price_paise=999000)])
    assert set(latest_offers(conflicting)["retailer"]) == {"Shop 2"}


def test_price_outlier_is_flagged_without_dropping_observations():
    frame = pd.DataFrame({"capacity_gb": [1000] * 5, "read_mbps": [1000] * 5,
                          "write_mbps": [900] * 5, "price_inr": [4000, 4200, 4300, 4500, 19000]})
    assert price_review(frame)["price_inr"].tolist() == [19000]
    assert len(frame) == 5


def test_market_scenario():
    rows = market_projection(1000, 0.1, 2, 2000, 0.5, 0.1, 0.1)
    assert [row["Year"] for row in rows] == list(range(2027, 2032))
    assert rows[0]["TAM units"] == 200
    assert rows[0]["SAM units"] == 100
    assert rows[0]["SOM INR ex GST"] == 20000
    assert rows[-1]["SOM units"] == pytest.approx(14.641)


def test_finance_waterfall_break_even_cash_and_sensitivity():
    inputs = LaunchInputs(1180, .18, 400, .10, .10, 60, 40, .02, 3400, 20, 1, .5, 7600, 0)
    result = evaluate(inputs)
    assert result["net_price"] == pytest.approx(1000)
    assert result["landed"] == pytest.approx(440)
    assert result["gross"] == pytest.approx(560)
    assert result["contribution"] == pytest.approx(340)
    assert result["operating_monthly"] == pytest.approx(3400)
    assert result["break_even"] == 10
    assert result["inventory"] == 20
    assert result["working_capital"] == pytest.approx(18800)
    assert result["initial"] == pytest.approx(26400)
    assert result["payback_months"] == pytest.approx(26400 / 3400)
    assert result["roi"] == pytest.approx((5 * 12 * 3400 - 26400) / 26400)
    assert len(sensitivity(inputs)) == 6
    loss = evaluate(LaunchInputs(118, .18, 400, .10, .1, 50, 20, .01, 1000, 20, 1, 0, 0, 0))
    assert loss["break_even"] is None and loss["payback_months"] is None


def test_migration_preserves_existing_v1_rows(db):
    engine = make_engine(db)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE products DROP COLUMN warranty_months")
            connection.exec_driver_sql("ALTER TABLE retail_observations DROP COLUMN warranty_months")
            connection.exec_driver_sql("DROP TABLE trends_region_shares")
            connection.exec_driver_sql("DROP TABLE trends_region_series")
            connection.exec_driver_sql("DROP TABLE ahrefs_keyword_observations")
            connection.exec_driver_sql("DROP TABLE trends_queries")
            connection.exec_driver_sql("DROP TABLE refresh_runs")
            connection.exec_driver_sql("PRAGMA user_version = 1")
            connection.exec_driver_sql("INSERT INTO sources VALUES (1, 'Test', 'https://example.invalid')")
        initialize_database(db)
        assert load_market(db)[0]["sources"]["name"].tolist() == ["Test"]
    finally:
        engine.dispose()


def test_ahrefs_retains_thresholds_provenance_and_tags(db, tmp_path, monkeypatch):
    import csv

    from streamlit.testing.v1 import AppTest

    from collectors.ahrefs import FIELDS, SOURCE, URL, import_ahrefs

    file = tmp_path / "ahrefs.csv"
    rows = [
        ("Samsung T7 Shield 1TB price", "portable ssd; samsung", ">1000",
         "Easy", "6 days", "India (not visible in screenshots)", SOURCE, URL),
        ("2TB Xbox portable SSD review", "portable ssd 2tb", "<100",
         "", "", "", SOURCE, URL),
    ]

    def write(items):
        with file.open("w", newline="") as handle:
            csv.writer(handle).writerows([FIELDS, *items])

    write(rows)
    assert import_ahrefs(db, file, date(2026, 1, 4)) == 2
    write(list(reversed(rows)))
    assert import_ahrefs(db, file, date(2026, 1, 5)) == 0
    write([(*rows[0][:2], "1001", *rows[0][3:])])
    with pytest.raises(ValueError, match="Invalid Ahrefs"):
        import_ahrefs(db, file, date(2026, 1, 5))
    tables, _, _ = load_market(db)
    observed = tables["ahrefs_keyword_observations"]
    assert set(observed["threshold"]) == {">1000", "<100"}
    assert set(observed["classification"]) == {"ESTIMATE"}
    assert set(observed["geographic_scope"]) == {"UNVERIFIED"}
    assert observed.loc[0, "capacity"] == "1 TB"
    assert observed.loc[0, "seed_keywords"] == "portable ssd; samsung"
    assert observed.loc[0, "model"] == "T7 Shield"
    assert observed.loc[0, "difficulty"] == "Easy"
    assert observed.loc[1, "use_case"] == "Gaming"
    assert tables["search_demand"].empty
    assert tables["refresh_runs"]["status"].tolist() == ["SUCCESS", "SUCCESS", "FAILED"]

    monkeypatch.setenv("STORAGEIQ_DB_PATH", str(db))
    app = AppTest.from_file("app.py").run()
    assert not app.exception
    assert not app.get("plotly_chart")
    app.button(key="nav_Search & Customer Demand").click().run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 2
    threshold = next(filter(lambda widget: widget.label == "Reported thresholds", app.multiselect))
    threshold.set_value([">1000"]).run()
    filtered = [element.value for element in app.dataframe if "threshold" in element.value.columns]
    assert len(filtered) == 1
    assert filtered[0]["threshold"].tolist() == [">1000"]
    next(filter(lambda widget: widget.label == "Reported thresholds", app.multiselect)).set_value([]).run()
    assert not app.get("plotly_chart")


def test_relative_interest_rollups_preserve_missing_and_partial_windows():
    from analytics.demand import aggregate_interest, seasonality

    frame = pd.DataFrame([
        ("portable ssd", "2025-12-28", "2026-01-03", 10),
        ("portable ssd", "2026-01-04", "2026-01-10", None),
        ("portable ssd", "2026-01-11", "2026-01-17", 30),
    ], columns=["term", "interval_start", "interval_end", "value"])
    weekly = aggregate_interest(frame, "W-SAT")
    assert weekly["interest"].tolist() == [10, 30]
    monthly = aggregate_interest(frame, "M")
    assert monthly["observed_days"].tolist() == [4, 10]
    assert monthly["interest"].tolist() == [10, 24]
    annual = aggregate_interest(frame, "Y")
    assert annual["interest"].tolist() == [10, 24]
    assert seasonality(monthly).empty


def test_trends_companion_batch_deduplicates_and_separates_state_shares(db, tmp_path):
    from collectors.trends_batch import import_batch

    regional = tmp_path / "region.csv"
    related = tmp_path / "related.csv"
    copy = tmp_path / "copy.csv"
    timeline = tmp_path / "timeline.csv"
    regional.write_text(
        "Category: All categories\n\n"
        "Region,portable ssd: (09/12/2021 - 09/12/2026),external ssd: (09/12/2021 - 09/12/2026)\n"
        "Delhi,25%,75%\nKarnataka,,100%\n"
    )
    related.write_text(
        'Category: All categories\n"portable ssd: (09/12/2021 - 09/12/2026, India)"\n'
        '\nTOP\nssd drive,100\n\nRISING\nfast ssd,Breakout\n'
    )
    copy.write_bytes(related.read_bytes())
    timeline.write_text("Category: All categories\n\nWeek,portable ssd: (India)\n2021-12-05,9\n2021-12-12,11\n")
    files = [regional, related, copy, timeline]
    results, duplicates = import_batch(db, files, date(2026, 12, 11))
    assert duplicates == 1 and sum(results.values()) == 8
    assert sum(import_batch(db, files, date(2026, 12, 11))[0].values()) == 0
    tables, _, _ = load_market(db)
    assert tables["trends_region_shares"]["value"].isna().sum() == 1
    assert tables["search_demand"]["interval_start"].iat[0] == "2021-12-09"
    assert set(tables["trends_queries"]["kind"]) == {"TOP", "RISING"}


def test_financial_scenarios_reuse_base_and_order_profit():
    from finance.launch import scenario_comparison

    inputs = LaunchInputs(1180, .18, 400, .10, .10, 60, 40, .02, 3400, 20, 1, .5, 7600, 0)
    summary, cash_flows = scenario_comparison(inputs, 0.10)
    assert [row["Scenario"] for row in summary] == ["Conservative", "Base", "Optimistic"]
    assert [row["Monthly units"] for row in summary] == [18, 20, 22]
    profits = [row["Monthly operating profit (INR)"] for row in summary]
    assert profits == sorted(profits)
    assert profits[1] == pytest.approx(evaluate(inputs)["operating_monthly"])
    assert len(cash_flows) == 15
