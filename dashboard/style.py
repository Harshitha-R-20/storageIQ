"""Shared visual components for the Streamlit dashboard."""

from html import escape

import pandas as pd
import streamlit as st


def install_styles():
    st.html("""
    <style>
    :root {
        --si-ink: #25243B;
        --si-muted: #625F77;
        --si-violet: #6250BB;
        --si-line: #DED5EF;
        --si-shadow: 0 10px 30px rgba(67, 48, 112, .08);
        --si-gradient: linear-gradient(110deg, #D4EAF7 0%, #E5DDF4 54%, #F1D7EB 100%);
    }
    [data-testid="stMain"] {
        background: radial-gradient(ellipse at 6% 0%, #90C9E83D 0%, transparent 37rem),
                    radial-gradient(ellipse at 96% 3%, #B4A3E54F 0%, transparent 37rem), #F2F1FA;
    }
    [data-testid="stHeader"] {
        background-color: #F2F1FAE6;
        backdrop-filter: blur(16px);
        border-bottom: 1px solid #E5DDF4;
    }
    .stMainBlockContainer { max-width: 1360px; padding: 4.6rem clamp(1rem, 4vw, 3.5rem) 3.5rem; }
    [data-testid="stMain"] [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
    [data-testid="stMain"] [data-testid="stColumn"] { min-width: min(100%, 12rem); }
    [data-testid="stSidebar"] {
        background: linear-gradient(160deg, #F0EBFA 0%, #E5DDF4 58%, #F7EAF6 100%);
        border-right: 1px solid #D8CFEC;
    }
    [data-testid="stSidebar"] button { text-align: left; justify-content: flex-start; }
    [data-testid="stSidebar"] button[kind="primary"] {
        background: linear-gradient(108deg, #5844AD, #6250BB 56%, #8B427D);
        color: #FFFFFF;
        border-color: transparent;
        box-shadow: 0 6px 15px #6250BB30;
    }
    [data-testid="stSidebar"] button[kind="secondary"] {
        background: #FFFFFF6B;
        border-color: #DBD0EC;
    }
    .si-brand { display: flex; align-items: center; gap: .65rem; padding: .2rem 0 .35rem; }
    .si-mark {
        display: grid; place-items: center; width: 2.1rem; height: 2.1rem;
        border-radius: .65rem; background: linear-gradient(140deg, #6250BB, #AC549B);
        color: white; font-size: .7rem; font-weight: 750; box-shadow: 0 5px 14px #6250BB35;
    }
    .si-brand strong { color: var(--si-ink); font-size: 1.28rem; letter-spacing: -.045em; }
    .si-header {
        position: relative; box-sizing: border-box; margin-bottom: .5rem;
        padding: clamp(1rem, 2.7vw, 1.65rem);
        border: 1px solid #FFFFFF; border-radius: 1.2rem;
        background: #FFFFFFB8; box-shadow: var(--si-shadow);
        backdrop-filter: blur(14px);
    }
    .si-header--featured {
        padding: clamp(1.35rem, 3.5vw, 2.35rem); background: var(--si-gradient);
    }
    .si-header h1 {
        color: var(--si-ink); font-size: clamp(1.75rem, 4.5vw, 2.8rem);
        line-height: 1.22; letter-spacing: -.045em; font-weight: 750;
        margin: 0 0 .5rem; padding: 0; overflow-wrap: anywhere;
    }
    .si-header p { color: var(--si-muted); margin: 0; line-height: 1.55; }
    .si-grid {
        display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: .85rem; margin: .2rem 0 .9rem;
    }
    .si-card {
        position: relative; overflow: hidden; padding: .95rem 1rem;
        border: 1px solid #FFFFFF; border-radius: 1rem;
        background: linear-gradient(140deg, #FFFFFFF5, #FFFFFF96);
        box-shadow: var(--si-shadow); backdrop-filter: blur(16px);
        transition: box-shadow 160ms ease, transform 160ms ease;
    }
    .si-card::before {
        content: ""; position: absolute; inset: 0 0 auto; height: 3px;
        background: linear-gradient(90deg, #90C9E8, #B4A3E5, #AC549B);
    }
    .si-card span { color: var(--si-muted); display: block; font-size: .76rem; line-height: 1.4; }
    .si-card strong {
        display: block; margin-top: .4rem; color: var(--si-ink);
        font-size: clamp(.95rem, 2vw, 1.24rem); line-height: 1.28; letter-spacing: -.025em;
        overflow-wrap: anywhere; font-variant-numeric: tabular-nums;
    }
    [data-testid="stPlotlyChart"], [data-testid="stDataFrame"], [data-testid="stExpander"] > details {
        background: #FFFFFF; border: 1px solid var(--si-line); border-radius: 1rem; box-shadow: var(--si-shadow);
        min-width: 0;
    }
    [data-testid="stPlotlyChart"] { padding: .35rem .45rem; }
    [data-testid="stDataFrame"] { overflow: hidden; }
    [data-testid="stExpander"] > details > summary { background-color: #F8F5FC; border-radius: 1rem; }
    [data-testid="stTextInput"] [data-baseweb="input"],
    [data-testid="stNumberInput"] [data-baseweb="input"],
    [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    [data-testid="stMultiSelect"] [data-baseweb="select"] > div {
        background: #FFFFFF; border-radius: .8rem;
    }
    [data-testid="stSlider"] [role="slider"] { box-shadow: 0 0 0 3px #E5DDF4; }
    button, [role="button"] { transition: background-color 160ms ease, box-shadow 160ms ease; }
    button:focus-visible, [role="button"]:focus-visible {
        outline: 2px solid var(--si-violet); outline-offset: 2px;
    }
    @media (hover: hover) {
        .si-card:hover { transform: translateY(-2px); box-shadow: 0 13px 28px #6250BB22; }
        [data-testid="stSidebar"] button[kind="secondary"]:hover { background: #FFFFFF; }
    }
    @media (max-width: 1020px) { .si-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
    @media (max-width: 680px) {
        .stMainBlockContainer { padding: 4rem 1rem 2.5rem; }
        .si-header { border-radius: 1rem; }
        .si-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .6rem; }
        .si-card { padding: .72rem .8rem; }
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            flex: 1 1 100%; width: 100%;
        }
    }
    @media (prefers-reduced-motion: reduce) {
        .si-card, button, [role="button"] { transition: none; }
        .si-card:hover { transform: none; }
    }
    </style>
    """)


def sidebar_brand():
    st.html('<div class="si-brand"><span class="si-mark" aria-hidden="true">SI</span><strong>StorageIQ</strong></div>')


def page_heading(title, description, *, featured=False):
    classes = "si-header si-header--featured" if featured else "si-header"
    st.html(f'<header class="{classes}"><h1>{escape(title)}</h1><p>{escape(description)}</p></header>')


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
    styled = frame.style.apply(
        lambda column: ["background-color: #F8F5FC" if index % 2 else "" for index in range(len(column))]
    )
    st.dataframe(styled, hide_index=hide_index, column_config=columns | (column_config or {}))
