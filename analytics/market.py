"""Read-only production coverage and observed-offer calculations."""

import pandas as pd

from database.init_db import REQUIRED_TABLES, make_engine

PRICE_QUERY = """
SELECT o.id, b.name AS brand, p.id AS product_id, p.model, p.sku, p.capacity_gb,
       p.read_mbps, p.write_mbps, p.warranty_months AS product_warranty_months,
       o.warranty_months AS offer_warranty_months, r.name AS retailer, o.seller, o.price_paise,
       o.gst_basis, o.availability, e.source_url, e.collected_on, e.period_start,
       e.period_end, e.methodology, e.classification
FROM retail_observations o
JOIN products p ON p.id = o.product_id
JOIN brands b ON b.id = p.brand_id
JOIN retailers r ON r.id = o.retailer_id
JOIN evidence e ON e.id = o.evidence_id
"""


def load_market(path):
    engine = make_engine(path)
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA query_only = ON")
            connection.exec_driver_sql("BEGIN")
            tables = {name: pd.read_sql_query(f'SELECT * FROM "{name}"', connection)
                      for name in sorted(REQUIRED_TABLES)}
            prices = pd.read_sql_query(PRICE_QUERY, connection)
    finally:
        engine.dispose()
    products = tables["products"].merge(
        tables["brands"][["id", "name"]].rename(columns={"id": "brand_id", "name": "brand"}),
        on="brand_id",
    ).merge(tables["evidence"], left_on="evidence_id", right_on="id", suffixes=("", "_evidence"))
    return tables, products, prices


def filter_catalog(products, prices, brands, capacities):
    products = products[products["brand"].isin(brands) & products["capacity_gb"].isin(capacities)]
    prices = prices[prices["product_id"].isin(products["id"])]
    return products, prices


def latest_offers(prices):
    """Return latest observation per SKU/retailer/seller with conflicts left unavailable."""
    keys = ["product_id", "retailer", "seller"]
    latest = prices[prices["collected_on"].eq(prices.groupby(keys)["collected_on"].transform("max"))]
    distinct = latest.drop_duplicates(keys + ["price_paise", "availability", "gst_basis"])
    return distinct[~distinct.duplicated(keys, keep=False)]


def observed_prices(prices, gst_basis):
    selected = prices[prices["gst_basis"].eq(gst_basis) & prices["classification"].eq("ACTUAL")].copy()
    selected["price_inr"] = pd.to_numeric(selected["price_paise"]) / 100
    selected["inr_per_gb"] = selected["price_inr"] / pd.to_numeric(selected["capacity_gb"])
    return selected


def overview(products, prices, gst_basis):
    observed = observed_prices(prices, gst_basis)
    latest = latest_offers(prices[prices["classification"].eq("ACTUAL")])
    return {
        "brands": products["brand"].nunique(), "skus": products["id"].nunique(),
        "retailers": prices["retailer"].nunique(), "retail_rows": len(prices),
        "median": observed["price_inr"].median(), "mean": observed["price_inr"].mean(),
        "median_per_gb": observed["inr_per_gb"].median(),
        "in_stock": latest.loc[latest["availability"].eq("IN_STOCK"), "product_id"].nunique(),
        "stock_coverage": latest["product_id"].nunique(),
        "first": prices["collected_on"].min(), "last": prices["collected_on"].max(),
    }


def competitor_summary(products, prices):
    groups = products.groupby("brand")["id"].nunique().rename("catalog_skus").to_frame()
    groups["assortment_share"] = groups["catalog_skus"] / groups["catalog_skus"].sum()
    actual = prices[prices["classification"].eq("ACTUAL")]
    latest = latest_offers(actual)
    groups["retailers"] = actual.groupby("brand")["retailer"].nunique()
    groups["observed_listings"] = actual.drop_duplicates(
        ["product_id", "retailer", "seller"]
    ).groupby("brand").size()
    known = latest[latest["availability"].isin(["IN_STOCK", "OUT_OF_STOCK"])]
    groups["known_latest_listings"] = known.groupby("brand").size()
    groups["in_stock_rate"] = known["availability"].eq("IN_STOCK").groupby(known["brand"]).mean()
    counts = ["retailers", "observed_listings", "known_latest_listings"]
    groups[counts] = groups[counts].fillna(0).astype(int)
    total_listings = groups["observed_listings"].sum()
    groups["retail_listing_share"] = groups["observed_listings"] / total_listings if total_listings else float("nan")
    return groups.reset_index()


def price_review(observed):
    """IQR flags are screening candidates within a capacity and speed cohort."""
    grouped = observed.groupby(["capacity_gb", "read_mbps", "write_mbps"])["price_inr"]
    lower = grouped.transform("quantile", q=0.25)
    upper = grouped.transform("quantile", q=0.75)
    spread = upper - lower
    flagged = (grouped.transform("size").ge(4) & spread.gt(0)
               & (observed["price_inr"].lt(lower - 1.5 * spread)
                  | observed["price_inr"].gt(upper + 1.5 * spread)))
    return observed[flagged | observed["price_inr"].le(0)]


def audit_tables(tables):
    evidence = tables["evidence"]
    classified = evidence["classification"].value_counts()
    facts = {
        name: rows for name, rows in tables.items()
        if "evidence_id" in rows and name not in {"search_series", "trends_region_series"}
    }
    for fact_name, series_name in (("search_demand", "search_series"), ("trends_queries", "search_series"),
                                   ("trends_region_shares", "trends_region_series")):
        facts[fact_name] = tables[fact_name].merge(
            tables[series_name][["id", "evidence_id"]], left_on="series_id", right_on="id"
        )
    links = [rows["evidence_id"] for rows in facts.values() if len(rows)]
    attributions = pd.concat(links, ignore_index=True) if links else pd.Series(dtype="int64")
    return {
        "rows": {name: len(rows) for name, rows in tables.items()},
        "missing": {name: (rows.isna() | rows.eq("")).sum().to_dict() for name, rows in tables.items()},
        "valid_url_evidence": int(evidence["source_url"].str.fullmatch(
            r"https?://[^/\s]+(?:/\S*)?", na=False).sum()),
        "classifications": classified.to_dict(),
        "linked_fact_classifications": pd.concat([
            attributions.map(evidence.set_index("id")["classification"]),
            tables["ahrefs_keyword_observations"]["classification"],
        ]).value_counts().to_dict(),
        "exact_duplicate_rows": {
            name: int(rows.drop(columns="id", errors="ignore").duplicated().sum())
            for name, rows in tables.items()
        },
    }


def product_scope_flags(products):
    """Flag explicit out-of-scope descriptions for review without changing the catalog."""
    labels = products["model"].fillna("") + " " + products["sku"].fillna("")
    return labels.str.contains(
        r"\b(?:internal SSD|HDD|hard disk drive|pen drive|USB flash drive|SSD enclosure|"
        r"empty enclosure|M\.2 NVMe internal)\b", case=False, regex=True,
    )


def price_positioning(observed):
    """Use within-cohort quartiles; sparse cohorts stay unclassified."""
    cohort = ["capacity_gb", "read_mbps", "write_mbps"]
    result = observed.copy()
    prices = result.groupby(cohort)["price_inr"]
    low = prices.transform("quantile", q=0.25)
    high = prices.transform("quantile", q=0.75)
    comparable = prices.transform("size").ge(4) & low.lt(high)
    result["segment"] = "Insufficient comparable prices"
    result.loc[comparable, "segment"] = "Mid-range"
    result.loc[comparable & result["price_inr"].le(low), "segment"] = "Budget"
    result.loc[comparable & result["price_inr"].ge(high), "segment"] = "Premium"
    return result


def retailer_benchmark(observed):
    """Summarize comparable listed offers by retailer, capacity and exact rated speeds."""
    tiers = observed["read_mbps"].notna() & observed["write_mbps"].notna()
    rows = observed.assign(performance_tier="Unspecified")
    rows.loc[tiers, "performance_tier"] = rows.loc[tiers].apply(
        lambda row: f"{row['read_mbps']:g} / {row['write_mbps']:g} MB/s", axis=1
    )
    return rows.groupby(["capacity_gb", "performance_tier", "retailer", "gst_basis"], as_index=False).agg(
        offers=("id", "size"), distinct_skus=("product_id", "nunique"),
        median_price_inr=("price_inr", "median"),
        min_price_inr=("price_inr", "min"), max_price_inr=("price_inr", "max"),
        median_inr_per_gb=("inr_per_gb", "median"),
    )
