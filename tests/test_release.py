from dataclasses import replace

import pytest
from streamlit.testing.v1 import AppTest

from analytics.market import load_market, observed_prices, retailer_benchmark
from database.bootstrap import provision_if_missing
from finance.launch import LaunchInputs, evaluate


def test_release_benchmark_reconciles_and_preserves_unknown_tiers(tmp_path):
    db = tmp_path / "release.sqlite3"
    assert provision_if_missing(db)
    tables, products, retail = load_market(db)
    assert len(products) == 51 and products["brand"].nunique() == 5
    assert retail.groupby("retailer").size().to_dict() == {
        "Croma": 7, "Reliance Digital": 14, "Vedant Computers": 9,
    }
    benchmark = retailer_benchmark(observed_prices(retail, "UNKNOWN"))
    assert benchmark["offers"].sum() == 30
    assert benchmark["gst_basis"].unique().tolist() == ["UNKNOWN"]
    assert "Unspecified" in set(benchmark["performance_tier"])
    assert len(tables["ahrefs_keyword_observations"]) == 155
    assert sum(len(tables[name]) for name in ("search_demand", "trends_region_shares", "trends_queries")) == 1522


def test_release_unit_costs_and_payback_without_initial_investment():
    inputs = LaunchInputs(1180, .18, 400, .1, .1, 60, 40, .02, 3400, 20, 1, .5, 7600, 0)
    result = evaluate(inputs)
    assert result["channel_cost"] == pytest.approx(100)
    assert result["warranty_cost"] == pytest.approx(20)
    assert result["gross"] == pytest.approx(560)
    assert result["contribution"] == pytest.approx(340)
    without_investment = replace(inputs, inventory_months=0, receivable_months=0, startup_cost=0)
    assert evaluate(without_investment)["payback_months"] is None


def test_release_navigation_filters_and_scenarios(tmp_path, monkeypatch):
    db = tmp_path / "release.sqlite3"
    assert provision_if_missing(db)
    monkeypatch.setenv("STORAGEIQ_DB_PATH", str(db))
    app = AppTest.from_file("app.py").run()
    assert not app.exception
    sections = [
        "Search & Customer Demand", "Geographic Demand Intelligence", "Competitor Intelligence",
        "Product Pricing Tracker", "Market Size & Forecasting", "Launch Economics",
        "Go-to-Market Strategy", "Sources & Data Quality",
    ]
    for section in sections:
        app.button(key=f"nav_{section}").click().run()
        assert not app.exception and not app.error, section

    def number(label, value):
        next(widget for widget in app.number_input if widget.label == label).set_value(value)

    app.button(key="nav_Market Size & Forecasting").click().run()
    number("Eligible India buyers in 2027", 1000)
    number("Annual purchase probability (%)", 10.0)
    number("Share of TAM reachable (%)", 25.0)
    number("Share of SAM attainable (%)", 10.0)
    app.run()
    assert not app.exception and app.get("plotly_chart") and app.get("download_button")

    app.button(key="nav_Competitor Intelligence").click().run()
    selection = next(widget for widget in app.multiselect if widget.label == "Benchmark retailers")
    selection.set_value(["Reliance Digital"]).run()
    cohort = next(table.value for table in app.dataframe if "median_inr_per_gb" in table.value.columns)
    assert cohort["offers"].sum() == 14
    assert cohort["retailer"].unique().tolist() == ["Reliance Digital"]

    app.button(key="nav_Launch Economics").click().run()
    assert next(widget for widget in app.button if widget.label == "Load comparable median").disabled
    app.number_input(key="launch_price").set_value(5500)
    app.number_input(key="launch_procurement").set_value(3000)
    app.number_input(key="launch_units").set_value(15).run()
    assert not app.exception and app.get("plotly_chart")
    app.button(key="nav_Go-to-Market Strategy").click().run()
    assert any("Pilot recommended" in item.value for item in app.info)


def test_illustrative_cases_are_editable_and_leave_evidence_intact(tmp_path, monkeypatch):
    from hashlib import sha256

    db = tmp_path / "illustrative.sqlite3"
    assert provision_if_missing(db)
    original = sha256(db.read_bytes()).digest()
    monkeypatch.setenv("STORAGEIQ_DB_PATH", str(db))
    app = AppTest.from_file("app.py").run()
    app.button(key="nav_Market Size & Forecasting").click().run()
    app.button(key="load_market_example").click().run()
    assert not app.exception
    assert app.number_input(key="market_buyers").value == 10_000
    assert any("Hypothetical" in warning.value for warning in app.warning)
    app.number_input(key="market_growth_Optimistic").set_value(20.0).run()
    market = next(table.value for table in app.dataframe if "SOM units" in table.value)
    assert market.query("Scenario == 'Optimistic' and Year == 2031")["SOM units"].item() == pytest.approx(59.71968)

    app.button(key="nav_Launch Economics").click().run()
    app.button(key="load_launch_example").click().run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 2
    assert next(button for button in app.button if button.label == "Load comparable median").disabled
    app.number_input(key="launch_Conservative_volume").set_value(-50).run()
    results = next(table.value for table in app.dataframe if "Monthly units" in table.value)
    assert results.query("Scenario == 'Conservative'")["Monthly units"].item() == 60
    app.button(key="nav_Go-to-Market Strategy").click().run()
    assert any("hypothetical" in warning.value for warning in app.warning)
    app.button(key="nav_Launch Economics").click().run()
    assert app.number_input(key="launch_Conservative_volume").value == -50
    next(button for button in app.button if button.label == "Reset scenario").click().run()
    assert not app.exception and not app.get("plotly_chart")
    assert sha256(db.read_bytes()).digest() == original
