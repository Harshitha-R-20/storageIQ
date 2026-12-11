"""StorageIQ production analytics and explicitly labelled planning scenarios."""

import os

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from analytics.market import filter_catalog, load_market, product_scope_flags
from dashboard.style import install_styles, page_heading
from dashboard.views import (
    competitors, demand, executive, geography, launch, launch_comparables, market_sizing,
    pricing_tracker, procurement, quality, strategy,
)
from database.bootstrap import provision_if_missing
from database.init_db import database_path, validate_database

PAGES = {
    "Executive Overview": "Indian portable SSD evidence and the current launch decision.",
    "Search & Customer Demand": "Search behavior from Google Trends and Ahrefs keyword estimates.",
    "Geographic Demand Intelligence": "Compare relative search interest across states and cities where available.",
    "Competitor Intelligence": "Benchmark brand assortment, rated performance and observed retail visibility.",
    "Product Pricing Tracker": "Follow dated listing prices and price per GB for exact manufacturer SKUs.",
    "Market Size & Forecasting": "Review sourced market evidence and model addressable demand under explicit assumptions.",
    "Supplier & Procurement Analysis": "Review supplier references, product offerings and verified quote coverage.",
    "Launch Economics": "Model costs, contribution, break-even and five-year cash flow.",
    "Go-to-Market Strategy": "Evaluate a launch decision against comparable prices and financial scenarios.",
    "Sources & Data Quality": "Review data provenance, coverage, refresh history and integrity.",
}

st.set_page_config(page_title="StorageIQ", layout="wide")
install_styles()
st.sidebar.title("StorageIQ")
st.sidebar.caption("India · Portable SSD market intelligence")
page = st.session_state.get("dashboard_page", "Executive Overview")
secondary_pages = {
    "Search & Customer Demand": "Geographic Demand Intelligence",
    "Competitor Intelligence": "Product Pricing Tracker",
    "Go-to-Market Strategy": "Supplier & Procurement Analysis",
}


def nav_button(container, name):
    if container.button(name, key=f"nav_{name}", width="stretch",
                        type="primary" if name == page else "secondary"):
        st.session_state["dashboard_page"] = name
        st.rerun()


for name in PAGES:
    if name in secondary_pages.values():
        continue
    nav_button(st.sidebar, name)
    if name in secondary_pages and page in {name, secondary_pages[name]}:
        nav_button(st.sidebar, secondary_pages[name])

page_heading(page, PAGES[page])
try:
    path = database_path()
    if "STORAGEIQ_DB_PATH" not in os.environ:
        provision_if_missing(path)
    validate_database(path)
    tables, products, prices = load_market(path)
except (OSError, ValueError, SQLAlchemyError):
    st.error("Database unavailable or invalid. Run `python -m database.init_db` and reload.")
    st.stop()

scope_flags = product_scope_flags(products)
if scope_flags.any():
    st.warning(f"{scope_flags.sum()} explicitly out-of-scope catalog records excluded from analytics. Review Sources & Data Quality.")
excluded = products[scope_flags]
products = products[~scope_flags]
brands = sorted(products["brand"].unique())
capacities = sorted(products["capacity_gb"].unique())
with st.sidebar.expander("Catalog & price filters"):
    selected_brands = st.multiselect("Brands", brands, default=brands)
    selected_capacities = st.multiselect("Capacities (GB)", capacities, default=capacities)
    tax_bases = ["INCLUSIVE", "EXCLUSIVE", "UNKNOWN"]
    available_bases = set(prices["gst_basis"])
    default_basis = next((index for index, option in enumerate(tax_bases) if option in available_bases), 0)
    basis = st.selectbox("Retail price GST basis", tax_bases, index=default_basis)
products, prices = filter_catalog(products, prices, selected_brands, selected_capacities)

if page == "Executive Overview":
    executive(products, prices, tables, basis)
elif page == "Search & Customer Demand":
    demand(tables)
elif page == "Geographic Demand Intelligence":
    geography(tables)
elif page == "Competitor Intelligence":
    competitors(products, prices, basis)
elif page == "Product Pricing Tracker":
    pricing_tracker(prices, basis)
elif page == "Market Size & Forecasting":
    market_sizing(tables)
elif page == "Supplier & Procurement Analysis":
    procurement(tables)
elif page == "Launch Economics":
    launch(prices)
elif page == "Go-to-Market Strategy":
    scenario, capacity, tier = st.session_state.get("saved_launch_result", (None, 500, None))
    strategy(scenario, launch_comparables(prices, capacity, tier), capacity, prices)
elif page == "Sources & Data Quality":
    quality(tables, excluded)
