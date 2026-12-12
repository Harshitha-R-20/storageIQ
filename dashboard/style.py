"""Shared visual components for the Streamlit dashboard."""

from html import escape

import pandas as pd
import streamlit as st


def install_styles():
    st.html("""
    <style>
    .stMainBlockContainer {
        max-width: 1360px;
        padding: 4.5rem clamp(1rem, 4vw, 3.25rem) 3.5rem;
    }
    [data-testid="stMain"] [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
    [data-testid="stMain"] [data-testid="stColumn"] { min-width: min(100%, 12rem); }
    [data-testid="stMain"] [data-testid="stPlotlyChart"] { min-width: 0; }
    [data-testid="stSidebar"] { border-right: 1px solid #26354D; }
    [data-testid="stSidebar"] button { justify-content: flex-start; text-align: left; }
    .si-header { margin-bottom: 1.6rem; }
    .si-header h1 { font-size: clamp(1.75rem, 4vw, 2.65rem); line-height: 1.25;
                    margin: .2rem 0 .45rem; padding: 0; overflow-wrap: anywhere; }
    .si-header p { color: #B2C1D6; margin: 0; line-height: 1.5; }
    .si-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 195px), 1fr));
               gap: .7rem; margin: .55rem 0 1.15rem; }
    .si-card { background: #172235; border: 1px solid #293B55; border-radius: .75rem; padding: .8rem 1rem; }
    .si-card span { color: #B2C1D6; font-size: .78rem; line-height: 1.35; display: block; overflow-wrap: anywhere; }
    .si-card strong { color: #EBF2FC; font-size: 1.15rem; line-height: 1.3; display: block;
                      margin-top: .35rem; overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
    @media (max-width: 680px) {
        .stMainBlockContainer { padding: 4rem 1rem 2.5rem; }
        .si-header { margin-bottom: 1rem; }
        .si-grid { grid-template-columns: repeat(auto-fit, minmax(min(100%, 9.5rem), 1fr)); }
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            flex: 1 1 100%; width: 100%;
        }
    }
    </style>
    """)


def page_heading(title, description):
    st.html(f'<header class="si-header"><h1>{escape(title)}</h1><p>{escape(description)}</p></header>')


def kpis(values):
    cards = [
        f'<div class="si-card"><span>{escape(str(label))}</span><strong>{escape(str(value))}</strong></div>'
        for label, value in values
    ]
    st.html(f'<div class="si-grid">{"".join(cards)}</div>')


def csv_download(label, frame, filename):
    """Export a filtered analytical table while neutralizing spreadsheet formulas."""
    safe = frame.copy()
    for column in safe.select_dtypes(include=["object", "string"]).columns:
        safe[column] = safe[column].map(
            lambda value: "'" + value if isinstance(value, str)
            and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")) else value
        )
    st.download_button(label, safe.to_csv(index=False), file_name=filename, mime="text/csv",
                       on_click="ignore")


def business_table(frame, *, hide_index=True, column_config=None):
    if not isinstance(frame, pd.DataFrame):
        frame = pd.DataFrame(frame)
    labels = {
        "sku": "Manufacturer SKU", "distinct_skus": "Distinct SKUs", "catalog_skus": "Catalog SKUs",
        "capacity_gb": "Capacity (GB)", "read_mbps": "Rated read (MB/s)", "write_mbps": "Rated write (MB/s)",
        "price_inr": "Listed price (INR)", "inr_per_gb": "Listed INR/GB",
        "gst_basis": "GST basis", "roi": "Return on investment",
        "source_url": "Source URL", "homepage_url": "Publisher website", "collected_on": "Collection date",
        "offer_warranty_months": "Listed warranty (months)", "product_warranty_months": "Product warranty (months)",
        "warranty_months": "Warranty (months)", "price_paise": "Price (paise)",
        "median_inr_per_gb": "Median INR/GB", "median_price_inr": "Median price (INR)",
        "min_price_inr": "Lowest price (INR)", "max_price_inr": "Highest price (INR)",
    }
    shares = {
        "assortment_share": "Catalog assortment share", "retail_listing_share": "Observed listing share",
        "in_stock_rate": "In-stock share of known listings", "Five-year cash ROI": "Five-year cash ROI",
        "Five-year ROI": "Five-year ROI",
    }
    columns = {}
    for field in frame.columns:
        if field in shares:
            columns[field] = st.column_config.NumberColumn(shares[field], format="percent")
        elif field in labels or "_" in field or field.islower():
            columns[field] = labels.get(field, field.replace("_", " ").capitalize())
    st.dataframe(frame, hide_index=hide_index, column_config=columns | (column_config or {}))
