"""Shared visual components for the Streamlit dashboard."""

from html import escape

import streamlit as st


def install_styles():
    st.html("""
    <style>
    .block-container { max-width: 1440px; padding: 2rem 3.25rem 4rem; }
    [data-testid="stSidebar"] { border-right: 1px solid #26354D; }
    [data-testid="stSidebar"] button { justify-content: flex-start; text-align: left; }
    .si-header { margin-bottom: 1.6rem; }
    .si-header h1 { font-size: clamp(1.85rem, 4vw, 2.65rem); line-height: 1.12; margin: .2rem 0 .45rem; }
    .si-header p { color: #B2C1D6; margin: 0; line-height: 1.5; }
    .si-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 195px), 1fr));
               gap: .7rem; margin: .55rem 0 1.15rem; }
    .si-card { background: #172235; border: 1px solid #293B55; border-radius: .75rem; padding: .8rem 1rem; }
    .si-card span { color: #B2C1D6; font-size: .78rem; line-height: 1.35; display: block; overflow-wrap: anywhere; }
    .si-card strong { color: #EBF2FC; font-size: 1.15rem; line-height: 1.3; display: block;
                      margin-top: .35rem; overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
    @media (max-width: 680px) { .block-container { padding: 1.25rem 1rem 2.75rem; } }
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
