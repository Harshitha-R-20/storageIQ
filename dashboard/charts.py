"""Pastel chart defaults shared by every StorageIQ visualization."""

import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# Darker accents retain separation on pale plotting surfaces.
SERIES = ["#357CA2", "#6250BB", "#AC549B", "#826126", "#267970", "#9C456B"]
BRAND_COLORS = dict(zip(("HP", "Kingston", "Samsung", "SanDisk", "WD"), SERIES, strict=False))
SCENARIO_COLORS = {"Conservative": SERIES[2], "Base": SERIES[1], "Optimistic": SERIES[0]}
HEATMAP_COLORS = ["#F2F1FA", "#CDE7F5", "#90C9E8", "#B4A3E5", "#6250BB"]
PASTEL_TEMPLATE = "storageiq_pastel"

pio.templates[PASTEL_TEMPLATE] = go.layout.Template(layout={
    "paper_bgcolor": "#FFFFFF",
    "plot_bgcolor": "#FFFFFF",
    "font": {"family": "Inter, sans-serif", "size": 12, "color": "#25243B"},
    "colorway": SERIES,
    "colorscale": {"sequential": HEATMAP_COLORS, "sequentialminus": HEATMAP_COLORS[::-1]},
    "title": {"x": 0.02, "font": {"size": 17, "color": "#25243B"}},
    "xaxis": {"gridcolor": "#E9E2F3", "zerolinecolor": "#D8CFEC", "automargin": True},
    "yaxis": {"gridcolor": "#E9E2F3", "zerolinecolor": "#D8CFEC", "automargin": True},
    "legend": {"font": {"size": 11}, "orientation": "h", "y": -0.22, "x": 0, "title": {"text": ""}},
    "margin": {"l": 26, "r": 25, "t": 56, "b": 43, "autoexpand": True},
    "hoverlabel": {"bgcolor": "#FFFFFF", "bordercolor": "#B4A3E5", "font": {"color": "#25243B"}},
})
px.defaults.template = PASTEL_TEMPLATE


def plotly_chart(figure, **kwargs):
    st.plotly_chart(figure, theme=None, config={"displaylogo": False, "responsive": True}, **kwargs)
