"""StorageIQ production and planning views."""

import json


import pandas as pd
import streamlit as st

from analytics.market import (
    audit_tables, competitor_summary, filter_catalog, latest_offers, observed_prices,
    overview, price_positioning, price_review, retailer_benchmark,
)
from analytics.demand import aggregate_interest, seasonality
from collectors.ahrefs import METHODOLOGY as AHREFS_METHODOLOGY
from collectors.trends import KEYWORD_GROUPS, trends_link
from dashboard.style import csv_download, kpis
from database.init_db import ROOT
from finance.launch import LaunchInputs, evaluate, scenario_comparison, sensitivity
from forecasting.scenarios import market_projection

UNAVAILABLE = "Unavailable"
BRAND_COLORS = {"HP": "#67AFFF", "Kingston": "#FC9C75", "Samsung": "#61D8BF",
                "SanDisk": "#D3A6FF", "WD": "#F5CA74"}
SCENARIO_COLORS = {"Conservative": "#FC9C75", "Base": "#67AFFF", "Optimistic": "#61D8BF"}


def rupees(value):
    return UNAVAILABLE if pd.isna(value) else f"₹{value:,.2f}"


def provenance(rows):
    columns = ["source_url", "collected_on", "period_start", "period_end", "methodology", "classification"]
    with st.expander("Sources, reporting periods and methodology"):
        if rows.empty:
            st.write("Source evidence unavailable for this selection.")
        else:
            st.dataframe(rows[columns].drop_duplicates(), hide_index=True)


def executive(products, prices, tables, basis):
    values = overview(products, prices, basis)
    availability = (f"{values['in_stock']} / {values['stock_coverage']} SKUs"
                    if values["stock_coverage"] else UNAVAILABLE)
    dates = UNAVAILABLE
    if values["retail_rows"]:
        dates = pd.Timestamp(values["first"]).strftime("%d %b %Y")
        if values["first"] != values["last"]:
            dates += f" to {pd.Timestamp(values['last']):%d %b %Y}"
    trends_count = sum(len(tables[name]) for name in ("search_demand", "trends_region_shares", "trends_queries"))
    successful = tables["refresh_runs"].query("status == 'SUCCESS' and rows_added > 0")
    kpis([
        ("Unique brands", values["brands"]), ("Unique SKUs", values["skus"]),
        ("Retailers tracked", values["retailers"]), ("Median observed retail price", rupees(values["median"])),
        ("Average observed retail price", rupees(values["mean"])),
        ("Median observed price / GB", rupees(values["median_per_gb"])),
        ("In-stock availability", availability), ("Retail observations", values["retail_rows"]),
        ("Retail collection coverage", dates),
        ("Google Trends proxy rows", trends_count),
        ("Ahrefs keyword estimates", len(tables["ahrefs_keyword_observations"])),
        ("Last refresh (UTC)", pd.Timestamp(successful["finished_at"].max()).strftime("%d %b %Y, %H:%M") if len(successful) else UNAVAILABLE),
    ])
    st.caption(f"Catalog and retail coverage are observed records. Price calculations use ACTUAL rows with {basis.lower()} GST basis. Availability uses latest dated listings per seller, retailer and SKU. Conflicting latest records are excluded.")
    st.subheader("Decision brief")
    if values["retail_rows"] and not values["in_stock"]:
        st.info("Validate purchasable offers before setting a launch price. The latest sampled listings contain no confirmed in-stock product.")
    if values["retailers"] < 3:
        st.write("Collect current offers from three independent retailers for the same SKU and GST basis before benchmarking a launch.")
    st.write("National revenue, units sold, sales-weighted ASP and sales market share are unavailable. These measures require India-specific category revenue or sales evidence.")
    provenance(pd.concat([products, prices], ignore_index=True))


def competitors(products, prices, basis):
    import plotly.express as px

    if products.empty:
        st.info("Catalog coverage is unavailable. Load verified portable external SSD product records.")
        return
    st.caption("Assortment share counts catalog SKUs. Retail listing share counts distinct observed SKU, retailer and seller combinations. Both are coverage proxies. Sales market share remains unavailable.")
    benchmark = competitor_summary(products, prices)
    st.dataframe(benchmark, hide_index=True)
    csv_download("Download benchmark CSV", benchmark, "storageiq-brand-benchmark.csv")
    assortment = products.groupby(["brand", "capacity_gb"], as_index=False).size()
    assortment["Capacity"] = assortment["capacity_gb"].map(lambda size: f"{size:,} GB")
    st.plotly_chart(px.bar(assortment, x="brand", y="size", color="Capacity",
                           labels={"brand": "Brand", "size": "Observed SKUs"},
                           title="Catalog assortment by brand and capacity"))
    observed = observed_prices(prices, basis)
    if observed.empty:
        st.info("Comparable retail prices are unavailable for the selected GST basis. Choose the relevant basis in the sidebar.")
    elif basis == "UNKNOWN":
        st.warning("GST treatment is unverified for these offers. Use the values as listed-price evidence only.")
    if len(observed):
        retailers = sorted(observed["retailer"].unique())
        included = st.multiselect("Benchmark retailers", retailers, default=retailers)
        observed = observed[observed["retailer"].isin(included)].copy()
        st.caption(f"{len(observed):,} listed-price observations across {observed['retailer'].nunique()} selected "
                   "retailers. This is a small, single-day release sample. Stock and GST coverage limit comparisons.")
    if len(observed):
        observed["capacity"] = observed["capacity_gb"].map(lambda size: f"{size:,} GB")
        capacity_order = [f"{size:,} GB" for size in sorted(observed["capacity_gb"].unique())]
        st.plotly_chart(px.box(observed, x="capacity", y="price_inr", color="brand", points="all",
                              category_orders={"capacity": capacity_order}, color_discrete_map=BRAND_COLORS,
                              hover_data=["sku", "retailer", "availability"],
                              labels={"price_inr": "Listed price (INR)", "capacity": "Capacity"}))
        historical = retailer_benchmark(observed)
        st.subheader("Retailer benchmark by capacity and rated speed")
        st.caption("Performance tier uses the exact rated read / write pair. Unspecified tiers retain rows with missing speeds. "
                   "Each row reports the sample size and median price per GB on the selected GST basis.")
        st.dataframe(historical, hide_index=True, column_config={
            "median_inr_per_gb": st.column_config.NumberColumn("Median INR/GB", format="%.2f"),
            "median_price_inr": st.column_config.NumberColumn("Median price (INR)", format="%.2f"),
        })
        csv_download("Download retailer benchmark CSV", historical, "storageiq-retailer-benchmark.csv")
        with_speed = observed.melt(id_vars=["sku", "brand", "capacity", "price_inr"],
                                   value_vars=["read_mbps", "write_mbps"], var_name="Speed measure",
                                   value_name="Advertised MB/s").dropna(subset=["Advertised MB/s"])
        if not with_speed.empty:
            st.plotly_chart(px.scatter(with_speed, x="Advertised MB/s", y="price_inr", color="brand",
                                      facet_col="Speed measure", render_mode="svg", color_discrete_map=BRAND_COLORS,
                                      hover_data=["sku", "capacity"]))
        selected_prices = prices[prices["classification"].eq("ACTUAL") & prices["retailer"].isin(included)]
        current = observed_prices(latest_offers(selected_prices), basis)
        current = current[current["availability"].eq("IN_STOCK")]
        if len(current):
            st.caption("Latest known in-stock offers, ordered by price within each SKU. Verify listing freshness before purchase.")
            st.dataframe(current.sort_values(["product_id", "price_inr"]), hide_index=True)
        positions = price_positioning(current)
        if len(positions):
            st.caption("Budget and premium tiers use the lower and upper quartiles within comparable in-stock capacity and speed cohorts.")
            st.dataframe(positions[["brand", "sku", "retailer", "price_inr", "segment"]], hide_index=True)
        flagged = price_review(observed)
        st.write(f"{len(flagged)} price observations flagged for manual review within comparable cohorts.")
        if len(flagged):
            st.dataframe(flagged, hide_index=True)
    warranties = observed.dropna(subset=["product_warranty_months"])
    if len(warranties):
        st.plotly_chart(px.scatter(warranties, x="product_warranty_months", y="price_inr", color="brand",
                                   render_mode="svg", hover_data=["sku", "availability"],
                                   labels={"product_warranty_months": "Listed product warranty months",
                                           "price_inr": "Listed INR"}))
    else:
        st.caption("Warranty comparison requires verified warranty terms linked to each SKU.")
    provenance(pd.concat([products, prices], ignore_index=True))
    st.subheader("Product comparison")
    st.dataframe(products[["brand", "model", "sku", "capacity_gb", "interface", "read_mbps", "write_mbps", "warranty_months"]],
                 hide_index=True)


def pricing_tracker(prices, basis):
    import plotly.express as px

    observed = observed_prices(prices, basis)
    if observed.empty:
        st.info("No dated retail offers match these filters. Choose the recorded GST basis in the sidebar.")
        return
    if basis == "UNKNOWN":
        st.warning("GST basis is unverified. These prices describe the original listings.")
    start = pd.Timestamp(observed["collected_on"].min()).date()
    end = pd.Timestamp(observed["collected_on"].max()).date()
    if start < end:
        dates = st.date_input("Collection dates", (start, end), min_value=start, max_value=end)
        if len(dates) != 2:
            return
        observed = observed[observed["collected_on"].between(*(day.isoformat() for day in dates))].copy()
    retailers = sorted(observed["retailer"].unique())
    chosen = st.multiselect("Retailers", retailers, default=retailers)
    observed = observed[observed["retailer"].isin(chosen)].copy()
    if observed.empty:
        st.info("No offers match the selected retailer and date filters.")
        return
    observed["capacity"] = observed["capacity_gb"].map(lambda size: f"{size:,} GB")
    st.subheader("Price per GB")
    st.plotly_chart(px.box(observed, x="capacity", y="inr_per_gb", color="brand",
                          labels={"inr_per_gb": "Listed INR per GB", "capacity": "Capacity"}))
    st.subheader("Retail price tracker")
    options = sorted(observed["sku"].unique())
    sku = st.selectbox("Exact SKU", options)
    history = observed[observed["sku"].eq(sku)].sort_values("collected_on")
    if history["collected_on"].nunique() == 1:
        st.plotly_chart(px.scatter(history, x="retailer", y="price_inr", color="availability", render_mode="svg",
                                    hover_data=["seller", "collected_on", "gst_basis", "inr_per_gb"],
                                    labels={"price_inr": "Listed INR", "retailer": "Retailer"}))
    else:
        history = history.assign(listing=history["retailer"] + " · " + history["seller"])
        st.plotly_chart(px.line(history, x="collected_on", y="price_inr", color="listing", markers=True,
                                render_mode="svg", hover_data=["availability", "gst_basis"],
                                labels={"price_inr": "Listed INR", "collected_on": "Collection date"}))
    st.dataframe(history[["retailer", "seller", "collected_on", "price_inr", "inr_per_gb", "availability",
                          "gst_basis", "offer_warranty_months", "source_url"]], hide_index=True)
    st.caption("Historical observations include out-of-stock offers. A date with no observation is a gap.")
    csv_download("Download selected SKU CSV", history, "storageiq-selected-sku-prices.csv")
    csv_download("Download all filtered offers CSV", observed, "storageiq-listing-prices.csv")
    provenance(observed)


def joined_demand(rows, tables):
    return rows.merge(tables["keywords"][["id", "term"]], left_on="keyword_id", right_on="id").merge(
        tables["geographies"], left_on="geography_id", right_on="id", suffixes=("", "_geo")
    )


def timeline(frame):
    import plotly.express as px

    terms = sorted(frame["term"].unique())
    chosen = st.multiselect("Timeline keywords", terms, default=terms)
    frequency = st.radio("Time aggregation", ["Weekly", "Monthly", "Yearly"], horizontal=True)
    interval = {"Weekly": "W-SAT", "Monthly": "M", "Yearly": "Y"}[frequency]
    series = frame[frame["term"].isin(chosen)]
    if series.empty or not series["value"].notna().any():
        st.info("No index readings for the selected keywords.")
        return
    start = pd.Timestamp(series["interval_start"].min()).year
    end = pd.Timestamp(series["interval_end"].max()).year
    if start < end:
        first, last = st.slider("Reporting years", start, end, (start, end))
        series = series.copy()
        series["interval_start"] = series["interval_start"].clip(lower=f"{first}-01-01")
        series["interval_end"] = series["interval_end"].clip(upper=f"{last}-12-31")
        series = series[series["interval_start"].le(series["interval_end"])]
    aggregated = aggregate_interest(series, interval)
    if aggregated.empty:
        st.info("No measured index values fall within the selected reporting years.")
        return
    st.plotly_chart(px.line(aggregated, x="period", y="interest", color="term", markers=True, render_mode="svg",
                            range_y=[0, 100], hover_data=["observed_days"]), key="trends_timeline")
    st.caption("PROXY · Day-weighted averages of the original relative index within each period. Partial periods remain partial. Missing or censored cells are excluded.")
    st.subheader("Seasonal demand")
    seasonal = seasonality(aggregate_interest(series, "M"))
    seasonal = seasonal[seasonal["covered_years"].ge(2)]
    if len(seasonal):
        st.plotly_chart(px.line(seasonal, x="month", y="interest", color="term", markers=True, render_mode="svg",
                                range_y=[0, 100], hover_data=["covered_years"]), key="trends_seasonal")
        st.caption("Calendar-month averages require at least two month-year values, each covering at least 80% of days.")
    else:
        st.info("Seasonality needs at least two substantially covered years for the same month.")
    st.subheader("Capacity-wise search interest")
    capacity = aggregated[aggregated["term"].str.contains(r"\b\d+\s*(?:tb|gb)\b", case=False)]
    if len(capacity):
        st.plotly_chart(px.line(capacity, x="period", y="interest", color="term", markers=True, render_mode="svg",
                                range_y=[0, 100], hover_data=["observed_days"]), key="trends_capacity")
    else:
        st.info("Select a capacity keyword from the same comparison export.")


def regional(frame, share=False):
    import plotly.express as px

    selected_terms = st.multiselect(
        "State comparison keywords" if share else "Geographic index keywords",
        sorted(frame["term"].unique()), default=sorted(frame["term"].unique()),
        key="trends_share_terms" if share else "trends_index_terms",
    )
    subset = frame[frame["term"].isin(selected_terms)]
    chart = subset.pivot(index="name", columns="term", values="value")
    if chart.empty or not chart.notna().any().any():
        st.info("Geographical readings are unavailable for this selection.")
        return
    label = "Share within comparison (%)" if share else "Relative interest (0–100)"
    st.plotly_chart(px.imshow(chart, aspect="auto", zmin=0, zmax=100,
                              height=max(450, 24 * len(chart)), labels={"color": label}),
                    key="trends_share_map" if share else "trends_index_map")
    st.caption("PROXY · Each state percentage is a share within the comparison basket." if share else
               "PROXY · The geography scores are normalized within the selected export.")
    st.dataframe(subset[["term", "name", "value"]], hide_index=True)


def ahrefs_panel(rows):
    import plotly.express as px

    st.subheader("Ahrefs keyword search-volume thresholds")
    st.caption("ESTIMATE · Geographic scope and reporting period are unverified. Thresholds are vendor labels, with no exact volumes or national totals. Charts count keyword observations.")
    if rows.empty:
        st.info("Import an authorized Ahrefs keyword CSV to view threshold coverage.")
        return
    order = [">1000", ">100", "<100"]
    selected = st.multiselect("Reported thresholds", order, default=order)
    term = st.text_input("Filter Ahrefs keywords")
    subset = rows[rows["threshold"].isin(selected) & rows["keyword"].str.contains(term, case=False, regex=False)]
    if subset.empty:
        st.info("No Ahrefs observations match these filters.")
        return
    counts = subset.groupby("threshold").size().rename("Keyword observations").reset_index()
    st.plotly_chart(px.bar(counts, x="threshold", y="Keyword observations",
                           category_orders={"threshold": order}), key="ahrefs_thresholds")
    capacities = subset.assign(capacity=subset["capacity"].replace("", "Unspecified").str.split("; ")).explode("capacity")
    counts = capacities.groupby(["capacity", "threshold"]).size().rename("Tagged observations").reset_index()
    st.plotly_chart(px.bar(counts, x="capacity", y="Tagged observations", color="threshold",
                           category_orders={"threshold": order}), key="ahrefs_capacity")
    st.caption("A query can carry more than one capacity tag.")
    st.dataframe(subset[["keyword", "threshold", "difficulty", "seed_keywords", "capacity", "brand", "model",
                         "purchase_intent", "use_case", "updated_as_reported", "country_as_reported",
                         "geographic_scope", "source_url", "collected_on", "classification"]], hide_index=True)
    csv_download("Download filtered keyword CSV", subset.drop(columns="fingerprint"), "storageiq-keyword-thresholds.csv")
    st.caption(AHREFS_METHODOLOGY)


def demand(tables):
    series = tables["search_series"].merge(
        tables["evidence"], left_on="evidence_id", right_on="id", suffixes=("", "_evidence")
    )
    rows = joined_demand(tables["search_demand"], tables)
    related = tables["trends_queries"]
    st.caption("Google Trends measures relative interest and related-query behavior. The exports contain no absolute search volumes or unique searcher counts.")
    longitudinal = rows[(rows["metric"] == "INTEREST_INDEX") & rows["series_id"].isin(
        rows.groupby("series_id")["interval_start"].nunique().loc[lambda counts: counts > 1].index
    )]
    st.subheader("Demand timeline")
    if len(longitudinal):
        series_id = st.selectbox("Timeline export", sorted(longitudinal["series_id"].unique()),
                                 format_func=lambda value: series_label(series, value))
        frame = longitudinal[longitudinal["series_id"].eq(series_id)]
        selected_geo = st.selectbox("Timeline geography", sorted(frame["name"].unique()))
        timeline(frame[frame["name"].eq(selected_geo)])
        provenance(series[series["id"].eq(series_id)])
    else:
        st.info("Demand timeline unavailable. Import an India interest-over-time CSV.")

    st.subheader("Top and rising keywords")
    if len(related):
        related_id = st.selectbox("Related-query export", sorted(related["series_id"].unique()),
                                  format_func=lambda value: series_label(series, value))
        queries = related[related["series_id"].eq(related_id)]
        kind = st.radio("Query ranking", ["TOP", "RISING"], horizontal=True)
        st.dataframe(queries[queries["kind"].eq(kind)][["related_term", "value", "qualifier"]], hide_index=True)
        st.caption("PROXY · Top values are normalized scores. Rising values report percentage change or Google's Breakout label.")
        provenance(series[series["id"].eq(related_id)])
    else:
        st.info("Related keywords unavailable. Import a Google Trends related-query CSV.")

    with st.expander("Get Google Trends CSV exports"):
        for group in KEYWORD_GROUPS:
            st.markdown(f"[India Google Trends export · {', '.join(group)}]({trends_link(group)})")
        st.write("Open a query, then use Download CSV on the timeline, region, or related-query card. Choose City in Google's geography menu when available. See README for import commands.")
    ahrefs_panel(tables["ahrefs_keyword_observations"])


def geography(tables):
    rows = joined_demand(tables["search_demand"], tables)
    series = tables["search_series"].merge(
        tables["evidence"], left_on="evidence_id", right_on="id", suffixes=("", "_evidence")
    )
    comparisons = joined_demand(tables["trends_region_shares"], tables)
    comparison_evidence = tables["trends_region_series"].merge(
        tables["evidence"], left_on="evidence_id", right_on="id", suffixes=("", "_evidence"))
    st.subheader("State and city interest")
    geography = rows[(rows["level"].isin(["STATE_UT", "CITY"])) & rows["metric"].eq("INTEREST_INDEX")]
    if len(geography):
        region_id = st.selectbox("Geographic index export", sorted(geography["series_id"].unique()),
                                 format_func=lambda value: series_label(series, value))
        region_rows = geography[geography["series_id"].eq(region_id)]
        regional(region_rows)
        provenance(series[series["id"].eq(region_id)])
        state_options = region_rows.loc[region_rows["level"].eq("STATE_UT"), ["name", "geography_id"]].drop_duplicates()
        if len(state_options):
            state_id = st.selectbox("State for city drill-down", state_options["geography_id"].tolist(),
                                    format_func=lambda value: state_options.set_index("geography_id").loc[value, "name"])
            city_rows = geography[geography["level"].eq("CITY") & geography["parent_id"].eq(state_id)]
            if len(city_rows):
                view_id = st.selectbox("City export", sorted(city_rows["series_id"].unique()))
                st.dataframe(city_rows[city_rows["series_id"].eq(view_id)][["term", "name", "value"]],
                             hide_index=True)
                provenance(series[series["id"].eq(view_id)])
            else:
                st.info("City interest unavailable for this state. Import a separate city export if Google provides one.")
    else:
        st.info("State and city interest unavailable. Import geographic exports.")
    if len(comparisons):
        share_id = st.selectbox("State comparison export", sorted(comparisons["series_id"].unique()),
                                format_func=lambda value: series_label(comparison_evidence, value))
        regional(comparisons[comparisons["series_id"].eq(share_id)], share=True)
        provenance(comparison_evidence[comparison_evidence["id"].eq(share_id)])

def series_label(series, value):
    row = series.loc[series["id"].eq(value)].iloc[0]
    settings = json.loads(row["settings"])
    return f"{', '.join(settings.get('keywords', []))} · {row['period_start']} to {row['period_end']} · #{value}"


def market_sizing(tables):
    evidence = tables["market_estimates"].merge(tables["evidence"], left_on="evidence_id", right_on="id")
    if len(evidence):
        evidence = evidence.merge(tables["geographies"][["id", "name"]], left_on="geography_id", right_on="id")
        evidence["reported_value"] = evidence["value"].where(
            evidence["metric"].eq("UNITS"), evidence["value"] / 100
        )
        st.dataframe(evidence[["name", "segment", "metric", "reported_value", "gst_basis", "classification"]]
                     .replace({"REVENUE_INR_PAISE": "REVENUE_INR"}), hide_index=True)
        provenance(evidence)
    else:
        st.info("Verified historical India portable external SSD market size is unavailable in this database.")
    st.caption("ASSUMPTION inputs. Annual TAM units = eligible buyers × annual purchase probability × units per buyer. SAM applies a reachable fraction and SOM applies an attainable share of SAM. Revenue uses the entered GST-exclusive price.")
    with st.expander("Editable market assumptions", expanded=True):
        left, middle, right = st.columns(3)
        buyers = left.number_input("Eligible India buyers in 2027", min_value=0, value=0)
        purchase = middle.number_input("Annual purchase probability (%)", 0.0, 100.0, 0.0) / 100
        units = right.number_input("Units per purchasing buyer", min_value=1.0, value=1.0)
        price = left.number_input("Market scenario price ex GST (INR)", min_value=0.0, value=0.0)
        reachable = middle.number_input("Share of TAM reachable (%)", 0.0, 100.0, 0.0) / 100
        capture = right.number_input("Share of SAM attainable (%)", 0.0, 100.0, 0.0) / 100
    projections = []
    for label, default in (("Conservative", -5.0), ("Base", 0.0), ("Optimistic", 5.0)):
        growth = st.number_input(f"{label} annual growth assumption (%)", -100.0, 100.0, default) / 100
        if buyers and purchase:
            rows = market_projection(buyers, purchase, units, price, reachable, capture, growth)
            projections.extend({**row, "Scenario": label} for row in rows)
    if not projections:
        st.info("Enter buyer and purchase assumptions to calculate scenario ranges.")
        return
    import plotly.express as px

    forecast = pd.DataFrame(projections)
    st.plotly_chart(px.line(forecast, x="Year", y="SOM units", color="Scenario", markers=True,
                            render_mode="svg", color_discrete_map=SCENARIO_COLORS,
                            title="Attainable units under each planning scenario"))
    st.caption("FORECAST from assumptions. Projections do not establish historical sales or revenue.")
    base = forecast.loc[forecast["Scenario"].eq("Base")].iloc[0]
    kpis([(f"2027 base {scope}", f"{base[f'{scope} units']:,.1f} units") for scope in ("TAM", "SAM", "SOM")])
    st.dataframe(forecast, hide_index=True)
    csv_download("Download TAM/SAM/SOM CSV", forecast, "storageiq-scenario-market-sizing.csv")


def procurement(tables):
    suppliers = tables["suppliers"]
    offerings = tables["supplier_offerings"]
    kpis([("Verified supplier references", len(suppliers)), ("Documented offerings", len(offerings)),
          ("Recorded unit prices", int(offerings["unit_price_paise"].notna().sum()))])
    if suppliers.empty:
        st.info("Verified supplier references are unavailable. Request written offers from authorized distributors before modelling landed cost.")
    else:
        st.dataframe(suppliers[["name", "country_code", "website_url"]], hide_index=True)
        provenance(suppliers.merge(tables["evidence"], left_on="evidence_id", right_on="id"))
    if len(offerings):
        rows = offerings.merge(suppliers[["id", "name"]], left_on="supplier_id", right_on="id")
        rows["unit_price_inr"] = pd.to_numeric(rows["unit_price_paise"]) / 100
        st.dataframe(rows[["name", "description", "minimum_order_quantity", "unit_price_inr", "gst_basis"]],
                     hide_index=True)
        provenance(rows.merge(tables["evidence"], left_on="evidence_id", right_on="id"))
    st.subheader("Quote requirements")
    st.write("Record SKU, MOQ, price, currency, tax basis, lead time, warranty handling, and quote expiry. Validate applicable duties and product registrations before committing inventory.")


def launch_comparables(prices, capacity, tier):
    capacity_prices = prices[prices["capacity_gb"].eq(capacity)]
    latest = latest_offers(capacity_prices[capacity_prices["classification"].eq("ACTUAL")])
    comparable = observed_prices(latest[latest["availability"].eq("IN_STOCK")], "INCLUSIVE")
    if tier is None:
        comparable = comparable.iloc[0:0]
    else:
        comparable = comparable[comparable["read_mbps"].eq(tier[0]) & comparable["write_mbps"].eq(tier[1])]
    return comparable


def launch(prices):
    for key, value in st.session_state.get("saved_launch_fields", {}).items():
        if key not in st.session_state:
            st.session_state[key] = value
    st.caption("ASSUMPTION scenario. Enter tax, duty and cost assumptions from verified quotes or references when available. Selling price includes GST. Procurement, fees and operating costs exclude recoverable GST.")
    capacity = st.selectbox("Planning capacity", [500, 1000, 2000, 4000],
                            format_func=lambda x: f"{x:,} GB", key="launch_capacity")
    capacity_prices = prices[prices["capacity_gb"].eq(capacity)]
    speed_options = sorted(capacity_prices[["read_mbps", "write_mbps"]].dropna().drop_duplicates()
                           .itertuples(index=False, name=None))
    if st.session_state.get("launch_tier") not in [None, *speed_options]:
        st.session_state.pop("launch_tier", None)
    tier = st.selectbox("Comparable rated speed (read/write MB/s)", [None, *speed_options], key="launch_tier",
                        format_func=lambda x: "Select a comparable tier" if x is None else f"{x[0]:g} / {x[1]:g}")
    comparable = launch_comparables(prices, capacity, tier)
    indicative = comparable["price_inr"].median()
    st.write(f"Median latest in-stock comparable offer: {rupees(indicative)}")
    if pd.isna(indicative):
        st.caption("An evidence-based price anchor needs a current in-stock offer with known inclusive GST for the selected capacity and speed.")
    provenance(comparable)
    if st.button("Reset scenario"):
        for key in list(st.session_state):
            if key.startswith("launch_") and key not in {"launch_capacity", "launch_tier"}:
                del st.session_state[key]
    if st.button("Load comparable median", disabled=pd.isna(indicative)):
        st.session_state["launch_price"] = float(indicative)

    def amount(label, key):
        return st.number_input(label, min_value=0.0, value=0.0, key=f"launch_{key}")

    def rate(label, key, minimum=0.0):
        return st.number_input(label, minimum, 100.0, 0.0, key=f"launch_{key}") / 100

    inputs = LaunchInputs(
        amount("Selling price incl. GST (INR)", "price"), rate("GST (%)", "gst"),
        amount("Procurement per unit (INR)", "procurement"), rate("Effective import duty (%)", "duty"),
        rate("Marketplace / channel fee on net sales (%)", "channel"), amount("Logistics per unit (INR)", "logistics"),
        amount("Marketing per unit (INR)", "marketing"), rate("Warranty reserve on net sales (%)", "warranty"),
        amount("Monthly fixed operating expenses (INR)", "fixed"),
        st.number_input("Monthly unit sales assumption", min_value=0, value=0, key="launch_units"),
        amount("Months of inventory cover", "inventory"), amount("Months of receivables", "receivables"),
        amount("One-time launch cost (INR)", "startup"), rate("Annual volume growth (%)", "growth", -100.0),
    )
    st.session_state["saved_launch_fields"] = {
        key: value for key, value in st.session_state.items() if key.startswith("launch_")
    }
    if not (inputs.selling_price and inputs.procurement and inputs.monthly_units):
        st.info("Enter selling price, procurement and unit volume assumptions to evaluate the launch.")
        st.session_state["saved_launch_result"] = (None, capacity, tier)
        return
    result = evaluate(inputs)
    margin = lambda value: f"{rupees(value)} ({value / result['net_price']:.1%})"
    kpis([
        ("Net selling price / unit", rupees(result["net_price"])),
        ("Landed COGS / unit", rupees(result["landed"])),
        ("Gross margin / unit", margin(result["gross"])),
        ("Contribution / unit", margin(result["contribution"])),
        ("Monthly operating profit", rupees(result["operating_monthly"])),
        ("Break-even units / month", result["break_even"] if result["break_even"] is not None else "Unreachable"),
        ("Inventory units", result["inventory"]), ("Working capital", rupees(result["working_capital"])),
        ("Five-year cash ROI", f"{result['roi']:.1%}" if result["roi"] is not None else UNAVAILABLE),
        ("Payback", f"{result['payback_months']:.1f} months" if result["payback_months"] is not None else ("No initial investment" if not result["initial"] else "Outside horizon")),
    ])
    st.caption("FORECAST from assumptions. Pre-income-tax, unlevered cash flow. Working capital covers inventory and receivables and remains invested at the end of the horizon.")
    import plotly.express as px

    st.subheader("Scenario comparison")
    with st.expander("Scenario assumptions"):
        st.caption("Relative to your base inputs. Selling price and volume move together; procurement moves in the opposite direction.")
        swing = st.slider("Price, procurement and volume variation (%)", 0, 50, 10) / 100
    comparisons, cash_flows = scenario_comparison(inputs, swing)
    st.plotly_chart(px.line(pd.DataFrame(cash_flows), x="Year", y="Cumulative INR", color="Scenario",
                            markers=True, render_mode="svg", color_discrete_map=SCENARIO_COLORS,
                            title="Five-year cumulative cash flow"))
    st.dataframe(comparisons, hide_index=True)
    csv_download("Download scenario cash flows CSV", pd.DataFrame(cash_flows), "storageiq-scenario-cash-flows.csv")
    with st.expander("Base case annual cash flow"):
        st.dataframe(result["years"], hide_index=True)
    with st.expander("Unit economics and sensitivity"):
        unit_costs = pd.DataFrame([
            ("Net selling price", result["net_price"]), ("Landed COGS", result["landed"]),
            ("Marketplace / channel fee", result["channel_cost"]), ("Warranty reserve", result["warranty_cost"]),
            ("Logistics", inputs.logistics), ("Marketing", inputs.marketing),
            ("Contribution after variable costs", result["contribution"]),
        ], columns=["Item", "INR per unit"])
        st.dataframe(unit_costs, hide_index=True)
        st.caption("Sensitivity varies one assumption at a time by ±10%.")
        stress = pd.DataFrame(sensitivity(inputs))
        st.dataframe(stress, hide_index=True)
        csv_download("Download sensitivity CSV", stress, "storageiq-launch-sensitivity.csv")
    st.session_state["saved_launch_result"] = ((inputs, result), capacity, tier)


def strategy(scenario, comparable, capacity, prices=None):
    if prices is not None and len(prices):
        observed = prices[prices["classification"].eq("ACTUAL")]
        coverage = observed.groupby("capacity_gb")["product_id"].nunique().sort_index()
        if len(coverage):
            priority = int(coverage.idxmax())
            st.write(f"Benchmark {priority:,} GB first. It has the most SKUs with recorded retail prices "
                     f"under the current filters ({coverage.loc[priority]}). Validate current stock before pricing.")

    st.caption("Customer and channel hypotheses require primary research. Test creator and mobile-work use cases, evaluate marketplace and specialist channels, and request documented quotes from authorized distributors.")
    if scenario is None:
        st.info("Recommendation: run a validation pilot before committing inventory. Enter launch assumptions to test the financial conditions.")
        st.write("Investment evidence required: comparable in-stock GST-inclusive prices from independent retailers, "
                 "written supplier quotations with landed costs and warranty terms, and a paid demand test with "
                 "conversion, returns, and customer acquisition cost.")
        return
    inputs, result = scenario
    if result["contribution"] <= 0 or result["operating_monthly"] < 0:
        st.warning("No-go under the current assumptions. Positive contribution and nonnegative monthly operating profit are required.")
    elif comparable["retailer"].nunique() < 3 or result["payback_months"] is None or result["payback_months"] > 36:
        st.info("Pilot recommended. A conditional go requires comparable offers from at least three independent retailers and modelled payback within 36 months.")
    elif inputs.selling_price > comparable["price_inr"].median():
        st.info("Pilot recommended. The price exceeds the median comparable listing. Validate willingness to pay before scaling.")
    else:
        st.success("Conditional go. Contribution is positive, monthly operating profit is nonnegative, payback is within 36 months, and planned price is at or below the comparable median. Verify quotes, compliance and demand before committing.")
    if len(comparable):
        st.write(f"{capacity:,} GB comparable observed offer range: "
                 f"{rupees(comparable['price_inr'].min())}–{rupees(comparable['price_inr'].max())}.")
    provenance(comparable)
    st.caption("Before investing, verify supplier quotes, compliance, cash needs and repeatable paid demand. "
               "The release listings describe observed offers and provide no qualified launch-price anchor.")


def quality(tables, excluded):
    st.success("Database schema validated.")
    audit = audit_tables(tables)
    counts = audit["rows"]
    kpis([("Catalog SKUs", counts["products"]), ("Retail offers", counts["retail_observations"]),
          ("Google Trends rows", counts["search_demand"] + counts["trends_queries"] + counts["trends_region_shares"]),
          ("Ahrefs threshold rows", counts["ahrefs_keyword_observations"])])
    master = ROOT / "data" / "review" / "retail_master_disposition.csv"
    if master.is_file():
        reconciliation = pd.read_csv(master, keep_default_na=False)
        st.subheader("Retail candidate reconciliation")
        st.caption("Review status for the 81 submitted transcriptions. Screenshot prices remain staging evidence.")
        totals = reconciliation["status"].value_counts().rename_axis("Review status").reset_index(name="Candidates")
        st.dataframe(totals, hide_index=True)
        status = st.selectbox("Review status", ["All", *sorted(reconciliation["status"].unique())])
        selected = reconciliation if status == "All" else reconciliation[reconciliation["status"].eq(status)]
        csv_download("Download candidate reconciliation CSV", selected, "retail-master-reconciliation.csv")
    st.subheader("Source registry")
    st.dataframe(tables["sources"][["name", "homepage_url"]], hide_index=True)
    st.subheader("Validation and coverage")
    classification = pd.DataFrame(list(audit["linked_fact_classifications"].items()),
                                  columns=["Classification", "Rows with evidence"])
    st.dataframe(classification, hide_index=True)
    missing = pd.DataFrame(
        [(table, field, count) for table, fields in audit["missing"].items() for field, count in fields.items()
         if count and table in {"products", "retail_observations", "search_demand", "trends_region_shares",
                                "trends_queries", "ahrefs_keyword_observations"}],
        columns=["Dataset", "Field", "Missing or censored rows"],
    )
    with st.expander("Missing values and detailed checks"):
        st.dataframe(missing, hide_index=True)
        st.json(audit, expanded=False)
    csv_download("Download missing-value audit CSV", missing, "storageiq-missing-values.csv")
    st.caption("URL count checks syntax. The audit retains historical price observations and flags exact repeated payloads without changing production data.")
    if len(excluded):
        st.dataframe(excluded[["brand", "model", "sku", "source_url"]], hide_index=True)
    runs = tables["refresh_runs"]
    if len(runs):
        st.dataframe(runs.sort_values("started_at", ascending=False), hide_index=True)
