from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import html
import inspect
import json
import math
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import quote, urljoin
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf

st.set_page_config(
    page_title="Skylit Stock Intelligence · Quant v3.5",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _supports_width_param(fn) -> bool:
    try:
        return "width" in inspect.signature(fn).parameters
    except Exception:
        return False


_HAS_CHART_WIDTH = _supports_width_param(st.plotly_chart)
_HAS_DF_WIDTH = _supports_width_param(st.dataframe)
_HAS_BTN_WIDTH = _supports_width_param(st.button)


def _render_plotly(fig: go.Figure, config: dict, key: str):
    if _HAS_CHART_WIDTH:
        st.plotly_chart(fig, width="stretch", config=config, key=key)
    else:
        st.plotly_chart(fig, use_container_width=True, config=config, key=key)


def _render_df(df: pd.DataFrame, hide_index: bool = True):
    if df is None or df.empty:
        return
    if _HAS_DF_WIDTH:
        st.dataframe(df, width="stretch", hide_index=hide_index)
    else:
        st.dataframe(df, use_container_width=True, hide_index=hide_index)


def _render_primary_button(label: str, key: str | None = None) -> bool:
    kw = {"type": "primary"}
    if key is not None:
        kw["key"] = key
    if _HAS_BTN_WIDTH:
        kw["width"] = "stretch"
    else:
        kw["use_container_width"] = True
    return st.button(label, **kw)


TOUCH_CHART_CONFIG = {
    "scrollZoom": True,
    "displayModeBar": True,
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
}

UA_MOBILE = (
    "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
)
UA_DESKTOP = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }
.stApp { background: linear-gradient(180deg, #f3f6fb 0%, #eef2f8 100%); color: #0f172a; }
[data-testid="stAppViewContainer"] .main .block-container,
.block-container {
    padding-top: 3.45rem !important;
    padding-bottom: 2rem !important;
}
[data-testid="stHeader"] {
    height: 3.25rem !important;
    background: transparent !important;
}
@media (max-width: 640px) {
  [data-testid="stAppViewContainer"] .main .block-container,
  .block-container {
      padding-top: 3.75rem !important;
  }
}
.top-nav { background: #0f172a; color: #f8fafc; border-radius: 14px; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin-top: 0; margin-bottom: 14px; box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12); }
.brand-title { font-size: 1.15rem; font-weight: 800; letter-spacing: -0.02em; color: #ffffff; }
.live-pill { background: rgba(16, 185, 129, 0.18); color: #34d399; border: 1px solid rgba(52, 211, 153, 0.4); font-size: 0.72rem; font-weight: 700; padding: 3px 9px; border-radius: 999px; }
.quant-nav-pill { background: rgba(99, 102, 241, 0.25); color: #c7d2fe; border: 1px solid rgba(129, 140, 248, 0.5); font-size: 0.72rem; font-weight: 800; padding: 3px 10px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.meta-group { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.meta-pill { background: rgba(255, 255, 255, 0.08); color: #cbd5e1; font-size: 0.78rem; padding: 5px 12px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.nq-pill-pos { background: rgba(239, 68, 68, 0.18); color: #fca5a5; border: 1px solid rgba(248, 113, 113, 0.4); font-size: 0.76rem; font-weight: 700; padding: 5px 11px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.nq-pill-neg { background: rgba(59, 130, 246, 0.18); color: #93c5fd; border: 1px solid rgba(96, 165, 250, 0.4); font-size: 0.76rem; font-weight: 700; padding: 5px 11px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.hero-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 18px; padding: 20px 22px; box-shadow: 0 6px 20px rgba(15, 23, 42, 0.05); height: 100%; }
.tag-chip { display: inline-block; font-size: 0.72rem; font-weight: 600; padding: 3px 8px; border-radius: 6px; background: #eef2ff; color: #4338ca; margin-right: 5px; margin-bottom: 4px; white-space: nowrap; }
.tag-quant { background: #0f172a; color: #e0e7ff; font-family: 'JetBrains Mono', monospace; font-size: 0.7rem; font-weight: 700; white-space: nowrap; }
.tag-gray { background: #f1f5f9; color: #475569; white-space: nowrap; }
.chart-meta-stack { display: flex; flex-direction: column; align-items: flex-end; gap: 4px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 7px 11px; font-size: 0.74rem; font-weight: 600; color: #334155; font-family: 'JetBrains Mono', monospace; line-height: 1.35; }
@media (max-width: 640px) {
  .chart-meta-stack { align-items: flex-start; width: 100%; font-size: 0.7rem; }
}
.tab-banner-title { font-size: 1.05rem; font-weight: 800; color: #0f172a; margin-top: 8px; line-height: 1.4; }
.stock-name { font-size: 1.75rem; font-weight: 800; color: #0f172a; margin: 8px 0 2px 0; letter-spacing: -0.03em; }
.stock-ticker { font-size: 0.9rem; color: #64748b; font-weight: 600; font-family: 'JetBrains Mono', monospace; margin-left: 6px; }
.price-row { display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: nowrap; gap: 10px; margin: 10px 0 4px 0; }
.price-main-group { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; padding-top: 2px; min-width: 0; }
.price-big { font-size: 1.95rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; letter-spacing: -0.03em; line-height: 1.08; white-space: nowrap; }
.ext-price-box { background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 12px; padding: 9px 12px; text-align: right; line-height: 1.32; min-width: 175px; max-width: 58%; flex: 0 0 auto; }
.ext-price-lbl { font-size: 0.72rem; font-weight: 700; color: #475569; letter-spacing: 0.01em; display: flex; align-items: center; justify-content: flex-end; gap: 5px; flex-wrap: wrap; }
.ext-price-val { font-size: 1.02rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; margin-top: 2px; }
.ext-price-sub { font-size: 0.7rem; font-weight: 600; color: #64748b; font-family: 'JetBrains Mono', monospace; margin-top: 2px; word-break: break-word; }
.ext-chg-pos { font-size: 0.74rem; font-weight: 700; color: #dc2626; font-family: 'JetBrains Mono', monospace; margin-left: 4px; }
.ext-chg-neg { font-size: 0.74rem; font-weight: 700; color: #2563eb; font-family: 'JetBrains Mono', monospace; margin-left: 4px; }
.frgn-buy { color: #dc2626 !important; }
.frgn-sell { color: #2563eb !important; }
.closed-badge { display: inline-block; background: #0f172a; color: #ffffff; font-size: 0.64rem; font-weight: 800; padding: 2px 7px; border-radius: 5px; letter-spacing: 0.02em; white-space: nowrap; vertical-align: middle; }
.live-dot-badge { display: inline-block; background: #dcfce7; color: #15803d; border: 1px solid #86efac; font-size: 0.64rem; font-weight: 800; padding: 2px 7px; border-radius: 5px; white-space: nowrap; vertical-align: middle; }
.chg-badge-pos { display: inline-block; background: #fee2e2; color: #dc2626; font-weight: 700; font-size: 0.84rem; padding: 3px 9px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; white-space: nowrap; }
.chg-badge-neg { display: inline-block; background: #dbeafe; color: #2563eb; font-weight: 700; font-size: 0.84rem; padding: 3px 9px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; white-space: nowrap; }

@media (max-width: 640px) {
  .hero-card { padding: 16px 15px; }
  .stock-name { font-size: 1.45rem; }
  .price-big { font-size: 1.55rem; }
  .chg-badge-pos, .chg-badge-neg { font-size: 0.75rem; padding: 3px 8px; }
  .ext-price-box { min-width: 158px; max-width: 55%; padding: 8px 10px; }
  .ext-price-lbl { font-size: 0.66rem; }
  .ext-price-val { font-size: 0.92rem; }
  .ext-price-sub { font-size: 0.64rem; }
}

.mini-score { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 9px 10px; }
.mini-score-top { display: flex; justify-content: space-between; font-size: 0.76rem; font-weight: 700; color: #334155; margin-bottom: 3px; }
.mini-score-sub { font-size: 0.66rem; color: #475569; font-family: 'JetBrains Mono', monospace; margin-bottom: 5px; display: flex; justify-content: space-between; gap: 4px; }
.contrib-pos { color: #15803d; font-weight: 800; }
.contrib-neg { color: #dc2626; font-weight: 800; }
.contrib-neu { color: #64748b; font-weight: 700; }
.mini-bar-bg { height: 5px; background: #e2e8f0; border-radius: 999px; overflow: hidden; }
.mini-bar-fill { height: 100%; background: #4f46e5; border-radius: 999px; }
.score-ring { width: 104px; height: 104px; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center; margin: 0 auto; }
.score-ring-inner { width: 82px; height: 82px; border-radius: 50%; background: #ffffff; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.stance-pill { background: #eef2ff; color: #4338ca; font-weight: 700; font-size: 0.78rem; padding: 5px 12px; border-radius: 999px; display: inline-block; margin-top: 10px; }
.quant-badge-box { background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px 8px; margin-top: 10px; font-size: 0.68rem; color: #334155; font-family: 'JetBrains Mono', monospace; line-height: 1.4; }
.thesis-pos { background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 12px; padding: 12px 14px; margin-bottom: 10px; }
.thesis-neg { background: #fef2f2; border: 1px solid #fecaca; border-radius: 12px; padding: 12px 14px; }
.conservative-box { background: #f8fafc; border: 1px solid #cbd5e1; border-left: 4px solid #334155; border-radius: 12px; padding: 12px 14px; margin-top: 10px; }
.quant-audit-card { background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); color: #f8fafc; border-radius: 16px; padding: 16px 20px; margin-bottom: 14px; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.10); }
.quant-audit-heading-main { font-size: 0.98rem; font-weight: 800; color: #ffffff; line-height: 1.35; }
.quant-audit-heading-sub { font-size: 0.84rem; font-weight: 700; color: #fb923c; margin-top: 2px; font-family: 'JetBrains Mono', monospace; }
.quant-audit-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 10px; margin-top: 12px; }
.quant-audit-item { background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(148, 163, 184, 0.25); border-radius: 10px; padding: 10px 12px; }
.quant-audit-title { font-size: 0.75rem; font-weight: 700; color: #a5b4fc; display: flex; justify-content: space-between; align-items: center; gap: 6px; }
.quant-audit-contrib { font-size: 0.7rem; font-family: 'JetBrains Mono', monospace; color: #e2e8f0; background: rgba(99, 102, 241, 0.25); border: 1px solid rgba(129, 140, 248, 0.35); border-radius: 6px; padding: 3px 7px; margin-top: 5px; display: flex; justify-content: space-between; }
.quant-audit-metric { font-size: 0.86rem; font-weight: 800; color: #ffffff; font-family: 'JetBrains Mono', monospace; margin: 5px 0 4px 0; }
.quant-audit-desc { font-size: 0.74rem; color: #cbd5e1; line-height: 1.42; }

.mid-long-card { background: #ffffff; border: 1px solid #c7d2fe; border-left: 5px solid #4f46e5; border-radius: 16px; padding: 16px 20px; margin-bottom: 14px; box-shadow: 0 4px 16px rgba(79, 70, 229, 0.06); }
.mid-long-header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
.mid-long-badge { background: #eef2ff; color: #3730a3; border: 1px solid #c7d2fe; font-size: 0.72rem; font-weight: 800; padding: 3px 10px; border-radius: 999px; }
.mid-long-tag { background: #0f172a; color: #f8fafc; font-size: 0.72rem; font-weight: 700; padding: 3px 10px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.mid-long-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin-top: 10px; }
.mid-long-box { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px 14px; }
.mid-long-box-title { font-size: 0.78rem; font-weight: 800; color: #1e293b; margin-bottom: 5px; }
.mid-long-box-body { font-size: 0.83rem; color: #334155; line-height: 1.52; }

button[data-baseweb="tab"] { font-weight: 700 !important; font-size: 0.84rem !important; padding: 9px 10px !important; border-radius: 10px !important; }
button[data-baseweb="tab"][aria-selected="true"] { background-color: #4f46e5 !important; color: #ffffff !important; }
.sub-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 16px 20px; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04); margin-bottom: 14px; }
.news-card-pos { background: #f0fdf4; border: 1px solid #86efac; border-left: 5px solid #15803d; border-radius: 16px; padding: 16px 20px; box-shadow: 0 4px 14px rgba(21, 128, 61, 0.06); margin-bottom: 14px; }
.news-card-neg { background: #fef2f2; border: 1px solid #fca5a5; border-left: 5px solid #b91c1c; border-radius: 16px; padding: 16px 20px; box-shadow: 0 4px 14px rgba(185, 28, 28, 0.06); margin-bottom: 14px; }
.news-badge-pos { display: inline-block; background: #dcfce7; color: #166534; border: 1px solid #86efac; font-size: 0.72rem; font-weight: 800; padding: 2px 8px; border-radius: 999px; margin-bottom: 6px; }
.news-badge-neg { display: inline-block; background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; font-size: 0.72rem; font-weight: 800; padding: 2px 8px; border-radius: 999px; margin-bottom: 6px; }

.pick5-card { background: #ffffff; border: 1px solid #cbd5e1; border-left: 5px solid #0f172a; border-radius: 14px; padding: 14px 18px; margin-bottom: 14px; box-shadow: 0 3px 12px rgba(15, 23, 42, 0.04); }
.pick5-title { font-size: 0.96rem; font-weight: 800; color: #0f172a; margin-bottom: 8px; }
.pick5-list { margin: 0; padding-left: 18px; font-size: 0.84rem; color: #1e293b; line-height: 1.55; }
.pick5-list li { margin-bottom: 4px; }
.stat-tile { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 14px 16px; height: 100%; }
.stat-tile-lbl { font-size: 0.76rem; color: #64748b; font-weight: 600; }
.stat-tile-val-sm { font-size: 1.02rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; margin-top: 4px; }
.stat-tile-sub { font-size: 0.78rem; color: #475569; margin-top: 4px; }
.stat-tile-guide { font-size: 0.8rem; color: #334155; background: #ffffff; border-top: 1px dashed #cbd5e1; padding-top: 8px; margin-top: 10px; line-height: 1.5; }

.tech-target-card { border-radius: 12px; padding: 11px 12px; height: 100%; border: 1px solid #e2e8f0; background: #ffffff; }
.tech-card-buy { background: #f0fdf4; border: 1px solid #86efac; border-top: 4px solid #15803d; }
.tech-card-buy .tech-target-lbl { color: #166534; }
.tech-card-buy .tech-target-val { color: #15803d; }
.tech-card-buy .tech-target-sub { color: #14532d; }
.tech-card-sell { background: #eff6ff; border: 1px solid #93c5fd; border-top: 4px solid #1d4ed8; }
.tech-card-sell .tech-target-lbl { color: #1e40af; }
.tech-card-sell .tech-target-val { color: #1d4ed8; }
.tech-card-sell .tech-target-sub { color: #1e3a8a; }
.tech-card-stop { background: #fef2f2; border: 1px solid #fca5a5; border-top: 4px solid #b91c1c; }
.tech-card-stop .tech-target-lbl { color: #991b1b; }
.tech-card-stop .tech-target-val { color: #b91c1c; }
.tech-card-stop .tech-target-sub { color: #7f1d1d; }

.tech-target-lbl { font-size: 0.73rem; font-weight: 800; color: #64748b; }
.tech-target-val { font-size: 1.02rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; margin-top: 4px; }
.tech-target-sub { font-size: 0.72rem; color: #475569; margin-top: 3px; font-weight: 600; }

.news-item-pos { background: #ffffff; border: 1px solid #bbf7d0; border-left: 4px solid #16a34a; border-radius: 10px; padding: 10px 12px; margin-bottom: 9px; line-height: 1.48; transition: border-color 0.15s ease, box-shadow 0.15s ease; }
.news-item-pos:hover { border-color: #15803d; box-shadow: 0 3px 10px rgba(22, 163, 74, 0.10); }
.news-item-neg { background: #ffffff; border: 1px solid #fecaca; border-left: 4px solid #dc2626; border-radius: 10px; padding: 10px 12px; margin-bottom: 9px; line-height: 1.48; transition: border-color 0.15s ease, box-shadow 0.15s ease; }
.news-item-neg:hover { border-color: #b91c1c; box-shadow: 0 3px 10px rgba(220, 38, 38, 0.10); }
.news-item-title { font-size: 0.89rem; font-weight: 700; color: #0f172a; }
.news-link-pos { color: #14532d; text-decoration: none; border-bottom: 1px solid transparent; transition: color 0.15s ease, border-color 0.15s ease; }
.news-link-pos:hover { color: #15803d; border-bottom-color: #15803d; }
.news-link-neg { color: #7f1d1d; text-decoration: none; border-bottom: 1px solid transparent; transition: color 0.15s ease, border-color 0.15s ease; }
.news-link-neg:hover { color: #b91c1c; border-bottom-color: #b91c1c; }
.news-ext-pill { display: inline-block; background: #f1f5f9; color: #334155; border: 1px solid #cbd5e1; font-size: 0.66rem; font-weight: 700; padding: 1px 6px; border-radius: 4px; margin-left: 6px; text-decoration: none; vertical-align: middle; }
.news-ext-pill:hover { background: #e2e8f0; border-color: #94a3b8; }
.news-item-orig { font-size: 0.76rem; color: #64748b; margin-top: 3px; }
.news-verdict-box { background: linear-gradient(135deg, #f8fafc 0%, #eef2ff 100%); border: 1px solid #c7d2fe; border-left: 5px solid #4f46e5; border-radius: 14px; padding: 14px 18px; margin-bottom: 14px; }

.rec-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 14px 16px; margin-bottom: 10px; box-shadow: 0 3px 10px rgba(15, 23, 42, 0.03); }
.rec-card-long { border-left: 5px solid #4f46e5; }
.rec-card-mid { border-left: 5px solid #0284c7; }
.rec-card-blend { border-left: 5px solid #0f766e; }
.rec-rank-pill { background: #0f172a; color: #ffffff; font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; font-weight: 800; padding: 2px 8px; border-radius: 6px; margin-right: 6px; }
.rec-score-pill { background: #eef2ff; color: #4338ca; font-family: 'JetBrains Mono', monospace; font-size: 0.75rem; font-weight: 800; padding: 2px 9px; border-radius: 999px; }
.rec-metrics { font-size: 0.76rem; color: #475569; font-family: 'JetBrains Mono', monospace; margin: 6px 0; }
.rec-reason { font-size: 0.84rem; color: #1e293b; line-height: 1.48; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 8px 11px; }

.acct-card { background: #ffffff; border: 1px solid #e2e8f0; border-top: 4px solid #4f46e5; border-radius: 14px; padding: 14px 16px; margin-bottom: 12px; box-shadow: 0 3px 10px rgba(15, 23, 42, 0.04); }
.acct-badge { display: inline-block; background: #eef2ff; color: #3730a3; font-size: 0.72rem; font-weight: 800; padding: 2px 8px; border-radius: 6px; margin-bottom: 6px; }
.div-top-card { background: #ffffff; border: 1px solid #e2e8f0; border-left: 5px solid #059669; border-radius: 14px; padding: 14px 16px; margin-bottom: 10px; box-shadow: 0 3px 10px rgba(15, 23, 42, 0.03); }
.tr-top-card { background: #ffffff; border: 1px solid #e2e8f0; border-left: 5px solid #4f46e5; border-radius: 14px; padding: 14px 16px; margin-bottom: 10px; box-shadow: 0 3px 10px rgba(15, 23, 42, 0.03); }
.div-rate-pill { background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; font-weight: 800; padding: 2px 9px; border-radius: 999px; }
.tr-rate-pill { background: #eef2ff; color: #3730a3; border: 1px solid #c7d2fe; font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; font-weight: 800; padding: 2px 9px; border-radius: 999px; }
</style>
""",
    unsafe_allow_html=True,
)

_KIS_TOKEN_LOCK = threading.Lock()
KST_TZ = ZoneInfo("Asia/Seoul")

STOCK_NAME_MAP = {
    "삼성전자": "005930.KS", "삼성전자우": "005935.KS", "삼성전자우선주": "005935.KS",
    "sk하이닉스": "000660.KS", "하이닉스": "000660.KS",
    "현대차": "005380.KS", "현대자동차": "005380.KS", "현대차우": "005385.KS",
    "현대차우선주": "005385.KS", "현대차2우b": "005387.KS", "현대차3우b": "005389.KS",
    "기아": "000270.KS", "lg전자": "066570.KS", "lg전자우": "066575.KS",
    "lg화학": "051910.KS", "lg화학우": "051915.KS", "lg생활건강": "051900.KS", "lg생활건강우": "051905.KS",
    "아모레퍼시픽": "090430.KS", "아모레퍼시픽우": "090435.KS",
    "삼성화재": "000810.KS", "삼성화재우": "000815.KS", "삼성전기": "009150.KS", "삼성전기우": "009155.KS",
    "삼성sdi": "006400.KS", "삼성sdi우": "006405.KS",
    "미래에셋증권": "006800.KS", "미래에셋증권2우b": "00680K.KS",
    "nh투자증권": "005940.KS", "nh투자증권우": "005945.KS",
    "두산": "000150.KS", "두산우": "000155.KS", "한화": "000880.KS", "한화3우b": "00088K.KS",
    "cj제일제당": "097950.KS", "cj제일제당우": "097955.KS",
    "naver": "035420.KS", "네이버": "035420.KS", "카카오": "035720.KS",
    "lg에너지솔루션": "373220.KS", "셀트리온": "068270.KS", "kb금융": "105560.KS",
    "신한지주": "055550.KS", "하나금융지주": "086790.KS", "메리츠금융지주": "138040.KS",
    "포스코홀딩스": "005490.KS", "삼성바이오로직스": "207940.KS", "삼성물산": "028260.KS",
    "한화에어로스페이스": "012450.KS", "한국항공우주": "047810.KS", "hd현대중공업": "329180.KS",
    "hd한국조선해양": "009540.KS", "한화오션": "042660.KS", "hd현대마린솔루션": "443060.KS",
    "두산로보틱스": "454910.KS", "레인보우로보틱스": "277810.KQ",
    "hd현대일렉트릭": "267260.KS", "현대로템": "064350.KS",
    "두산에너빌리티": "034020.KS", "한미반도체": "042700.KS", "크래프톤": "259960.KS",
    "알테오젠": "196170.KQ", "에코프로비엠": "247540.KQ", "에코프로": "086520.KQ",
    "hlb": "028300.KQ", "리노공업": "058470.KQ",
    "kodex 200": "069500.KS", "kodex 코리아밸류업": "495060.KS",
    "kodex 200타겟위클리커버드콜": "498400.KS",
    "kodex 코리아tdf2065 액티브": "0107G0.KS",
    "tiger 미국나스닥100": "133690.KS", "tiger 미국s&p500": "360750.KS",
    "tiger 미국나스닥100타겟데일리커버드콜": "486290.KS", "tiger 미국나스닥100레버리지": "418660.KS",
    "ace 미국반도체데일리타겟커버드콜(합성)": "480040.KS", "ace 미국반도체데일리타겟커버드콜": "480040.KS",
    "rise 코리아밸류업위클리고정커버드콜": "0094M0.KS",
    "ace 미국빅테크7+데일리타겟커버드콜(합성)": "480020.KS", "ace 미국빅테크7+데일리타겟커버드콜": "480020.KS",
    "ace 미국빅테크top7 plus": "465580.KS",
    "tiger 배당커버드콜액티브": "472150.KS",
    "rise 200위클리커버드콜": "475720.KS",
    "tiger 미국배당다우존스타겟커버드콜2호": "458760.KS",
    "kodex 미국배당커버드콜액티브": "441640.KS",
    "tiger 미국30년국채커버드콜액티브(h)": "476550.KS",
    "ace 미국배당다우존스": "402970.KS",
    "tiger 미국배당다우존스": "458730.KS",
    "sol 조선top3플러스": "466920.KS",
    "plus k방산": "449450.KS",
    "kodex ai전력핵심설비": "487240.KS",
    "아마존": "AMZN", "아마존닷컴": "AMZN", "애플": "AAPL", "엔비디아": "NVDA", "테슬라": "TSLA",
    "마이크로소프트": "MSFT", "마소": "MSFT", "구글": "GOOGL", "알파벳": "GOOGL",
    "알파벳a": "GOOGL", "알파벳c": "GOOG", "메타": "META", "메타플랫폼즈": "META",
    "브로드컴": "AVGO", "넷플릭스": "NFLX", "팔란티어": "PLTR", "amd": "AMD", "tsmc": "TSM",
    "아이온큐": "IONQ", "일라이릴리": "LLY", "버크셔해서웨이": "BRK-B", "코스트코": "COST",
    "쿠팡": "CPNG", "제이피모건": "JPM", "엑슨모빌": "XOM", "유나이티드헬스": "UNH",
    "비자": "V", "마스터카드": "MA", "존슨앤존슨": "JNJ", "홈디포": "HD", "머크": "MRK",
    "월마트": "WMT", "오라클": "ORCL", "마이크론": "MU", "서비스나우": "NOW", "우버": "UBER",
    "골드만삭스": "GS", "인텔": "INTC", "아메리칸익스프레스": "AXP", "모건스탠리": "MS",
    "나이키": "NKE", "팔로알토네트웍스": "PANW", "보잉": "BA", "록히드마틴": "LMT",
    "크라우드스트라이크": "CRWD", "아리스타네트웍스": "ANET", "페이팔": "PYPL",
    "슈퍼마이크로컴퓨터": "SMCI", "슈마컴": "SMCI", "퀄컴": "QCOM", "arm": "ARM", "asml": "ASML",
    "유니티": "U", "로블록스": "RBLX", "코인베이스": "COIN", "로빈후드": "HOOD",
    "스트래티지": "MSTR", "마이크로스트래티지": "MSTR", "소파이": "SOFI", "리비안": "RIVN",
    "루시드": "LCID", "스타벅스": "SBUX", "코카콜라": "KO", "펩시코": "PEP", "디즈니": "DIS",
    "맥도날드": "MCD", "schd": "SCHD", "qqq": "QQQ", "qqqm": "QQQM", "spy": "SPY",
    "voo": "VOO", "soxl": "SOXL", "tqqq": "TQQQ", "tsll": "TSLL", "nvdl": "NVDL",
}

ACCOUNT_ETF_CANONICAL_NAMES = {
    "0107G0.KS": "KODEX 코리아TDF2065 액티브",
    "360750.KS": "TIGER 미국S&P500",
    "133690.KS": "TIGER 미국나스닥100",
    "476550.KS": "TIGER 미국30년국채커버드콜액티브(H)",
    "402970.KS": "ACE 미국배당다우존스",
    "069500.KS": "KODEX 200",
    "499660.KS": "TIGER CD금리플러스액티브(합성)",
    "439870.KS": "KODEX 국고채30년액티브",
    "487240.KS": "KODEX AI전력핵심설비",
    "0094M0.KS": "RISE 코리아밸류업위클리고정커버드콜",
    "498400.KS": "KODEX 200타겟위클리커버드콜",
    "495060.KS": "KODEX 코리아밸류업",
    "091160.KS": "TIGER 반도체TOP10",
    "486290.KS": "TIGER 미국나스닥100타겟데일리커버드콜",
    "449450.KS": "PLUS K방산",
    "459580.KS": "KODEX CD금리액티브(합성)",
    "458730.KS": "TIGER 미국배당다우존스",
    "465580.KS": "ACE 미국빅테크TOP7 Plus",
    "448290.KS": "KODEX 미국30년국채액티브(H)",
    "466920.KS": "SOL 조선TOP3플러스",
    "423160.KS": "KODEX 금액티브",
    "480020.KS": "ACE 미국빅테크7+데일리타겟커버드콜(합성)",
    "472150.KS": "TIGER 배당커버드콜액티브",
    "480040.KS": "ACE 미국반도체데일리타겟커버드콜(합성)",
    "475720.KS": "RISE 200위클리커버드콜",
    "SCHD": "SCHD",
    "SMH": "SMH",
    "QQQ": "QQQ",
    "VOO": "VOO",
}

SCREENER_UNIVERSE_KR = [
    ("005930.KS", "삼성전자", "반도체"),
    ("000660.KS", "SK하이닉스", "반도체"),
    ("042700.KS", "한미반도체", "반도체"),
    ("012450.KS", "한화에어로스페이스", "방산"),
    ("064350.KS", "현대로템", "방산"),
    ("047810.KS", "한국항공우주", "우주"),
    ("329180.KS", "HD현대중공업", "조선"),
    ("009540.KS", "HD한국조선해양", "조선"),
    ("042660.KS", "한화오션", "조선"),
    ("443060.KS", "HD현대마린솔루션", "조선"),
    ("005380.KS", "현대차", "자동차"),
    ("000270.KS", "기아", "자동차"),
    ("454910.KS", "두산로보틱스", "로봇"),
    ("277810.KQ", "레인보우로보틱스", "로봇"),
    ("105560.KS", "KB금융", "금융"),
    ("055550.KS", "신한지주", "금융"),
    ("138040.KS", "메리츠금융지주", "금융"),
    ("267260.KS", "HD현대일렉트릭", "전력기기"),
    ("035420.KS", "NAVER", "플랫폼·AI"),
    ("034020.KS", "두산에너빌리티", "원전·에너지"),
]

KR_STRATEGIC_SECTOR_CONFIG = {
    "반도체": {"boost": 6.5, "growth_weight": 0.35, "tag": "AI·HBM·첨단공정"},
    "우주": {"boost": 7.0, "growth_weight": 0.40, "tag": "위성·발사체·국방우주"},
    "방산": {"boost": 6.0, "growth_weight": 0.25, "tag": "글로벌 수주·수익성"},
    "조선": {"boost": 5.5, "growth_weight": 0.25, "tag": "고부가 선박·수주잔고"},
    "자동차": {"boost": 4.5, "growth_weight": 0.20, "tag": "모빌리티·로보틱스·환원"},
    "로봇": {"boost": 7.0, "growth_weight": 0.40, "tag": "피지컬AI·휴머노이드"},
}

SCREENER_UNIVERSE_US = [
    ("NVDA", "엔비디아 (NVDA)", "AI 반도체"),
    ("MSFT", "마이크로소프트 (MSFT)", "클라우드·AI"),
    ("AAPL", "애플 (AAPL)", "빅테크·소비재"),
    ("GOOGL", "알파벳 A (GOOGL)", "AI·광고"),
    ("AMZN", "아마존 (AMZN)", "클라우드·커머스"),
    ("META", "메타 (META)", "AI·소셜"),
    ("AVGO", "브로드컴 (AVGO)", "AI 네트워크칩"),
    ("TSM", "TSMC (TSM)", "파운드리·반도체"),
    ("LLY", "일라이릴리 (LLY)", "헬스케어·비만치료"),
    ("BRK-B", "버크셔해서웨이 (BRK-B)", "가치·복합금융"),
    ("JPM", "JP모건 (JPM)", "미국 대형은행"),
    ("V", "비자 (V)", "결제 네트워크"),
    ("MA", "마스터카드 (MA)", "결제 네트워크"),
    ("COST", "코스트코 (COST)", "필수소비재"),
    ("WMT", "월마트 (WMT)", "유통·소비재"),
    ("UNH", "유나이티드헬스 (UNH)", "헬스케어"),
    ("ORCL", "오라클 (ORCL)", "엔터프라이즈 AI"),
    ("ANET", "아리스타네트웍스 (ANET)", "AI 데이터센터"),
    ("XOM", "엑슨모빌 (XOM)", "에너지·배당"),
    ("SCHD", "SCHD 배당성장 ETF", "미국 배당성장 ETF"),
]

ACCOUNT_PICKS_BY_KEY = {
    "ISA": [
        ("TIGER 미국S&P500 (360750.KS)", "미국 대표지수 코어로 ISA 손익통산·비과세 및 초과분 9.9% 저율분리과세 혜택을 동시에 살리기 좋은 기본 축입니다."),
        ("KODEX 200 (069500.KS)", "국내 증시 반등·순환 국면에서 유동성이 풍부하며, 비과세 한도 활용과 국내 주식 비중 조절에 적합합니다."),
        ("KODEX 200타겟위클리커버드콜 (498400.KS)", "월 현금흐름과 9.9% 분리과세 절세 효과를 함께 추구하기 좋은 인기 인컴형 선택지입니다."),
        ("TIGER 미국나스닥100 (133690.KS)", "성장 자산 수익과 손익통산 효과를 동시에 노릴 때 활용도가 높습니다."),
        ("ACE 미국배당다우존스 (402970.KS)", "일반 15.4% 배당소득세 부담을 낮추며 미국 배당성장 추세에 참여하기 좋습니다."),
    ],
    "연금저축": [
        ("TIGER 미국S&P500 (360750.KS)", "장기 적립 및 과세이연 복리 효과를 가장 안정적으로 누릴 수 있는 대표 연금 코어입니다."),
        ("TIGER 미국나스닥100 (133690.KS)", "장기 성장 자산의 과세이연 이점이 부각되는 대표 지수 ETF입니다."),
        ("TIGER 미국배당다우존스 (458730.KS)", "분배금 재투자 시 과세이연 복리를 이어가며 배당성장 흐름을 담기 좋습니다."),
        ("KODEX 200 (069500.KS)", "장기 연금 자산배분 내 국내 주식 비중을 균형 있게 조절하기 적합합니다."),
        ("TIGER 미국나스닥100타겟데일리커버드콜 (486290.KS)", "은퇴·현금흐름 병행 수요가 커지면서 연금 계좌 내 월배당 보완용으로 검토됩니다."),
    ],
    "IRP": [
        ("KODEX 코리아TDF2065 액티브 (0107G0.KS)", "IRP 위험자산 70% 한도 규율과 별도로 적격 TDF 관점에서 주식 비중을 효율적으로 가져가기 유리합니다."),
        ("TIGER 미국S&P500 (360750.KS)", "IRP 위험자산 한도 내에서 장기 성장 코어로 가장 널리 활용되는 선택지입니다."),
        ("TIGER 미국나스닥100 (133690.KS)", "장기 퇴직연금 자산의 성장 동력을 확보할 때 우선 검토되는 지수 ETF입니다."),
        ("TIGER 미국30년국채커버드콜액티브(H) (476550.KS)", "채권·인컴 성격으로 주식 변동성을 완충하며 현금흐름을 보완하기 좋습니다."),
        ("ACE 미국배당다우존스 (402970.KS)", "변동성을 상대적으로 낮추면서 장기 배당 복리를 추구하는 위험자산 후보입니다."),
    ],
    "일반증권": [
        ("KODEX 200 (069500.KS)", "납입 한도 제한 없이 국내 지수 유동성과 추세 대응력을 살리기 좋은 대표 ETF입니다."),
        ("SCHD", "절세 계좌 밖에서 미국 직상장 배당성장 코어를 구축할 때 대표적인 선택지입니다."),
        ("VOO", "미국 대표지수 직상장 코어로 연 250만 원 양도소득세 기본공제·손익통산 전략과 잘 맞습니다."),
        ("SMH", "글로벌 AI 반도체·장비·파운드리 핵심 성장 축에 직접 투자하기 유리합니다."),
        ("KODEX 200타겟위클리커버드콜 (498400.KS)", "한도 제약 없이 국내 지수 기반 월 현금흐름 전략을 운용할 때 활용됩니다."),
    ],
}

ACCOUNT_POPULAR_ETFS_6M = [
    {
        "account_key": "ISA",
        "account_title": "ISA (중개형·일임형) 인기 ETF TOP 10",
        "tax_benefit": "비과세 한도(일반 200만·서민/농어민 400만 원) + 초과분 9.9% 분리과세 · 손익통산",
        "popular_etfs": [
            {"etf": "TIGER 미국S&P500", "ticker": "360750.KS", "category": "미국 대표지수", "why": "손익통산과 비과세·9.9% 저율분리과세를 동시에 활용하기 좋은 대표 코어 ETF"},
            {"etf": "KODEX 200", "ticker": "069500.KS", "category": "국내 대표지수", "why": "국내 증시 반등과 비과세 한도 활용을 함께 노리는 기본 지수 ETF"},
            {"etf": "KODEX 200타겟위클리커버드콜", "ticker": "498400.KS", "category": "국내 월배당 커버드콜", "why": "월 현금흐름과 비과세·9.9% 분리과세 혜택을 결합한 인기 인컴형"},
            {"etf": "TIGER 미국나스닥100", "ticker": "133690.KS", "category": "미국 성장지수", "why": "성장주 수익과 손실 상쇄(손익통산) 효과를 노릴 때 자주 편입"},
            {"etf": "KODEX 코리아밸류업", "ticker": "495060.KS", "category": "국내 밸류업", "why": "주주환원·밸류업 테마를 절세 계좌에서 운용하는 수요"},
            {"etf": "TIGER 반도체TOP10", "ticker": "091160.KS", "category": "국내 반도체", "why": "반도체 업황 반등·추세 구간에 비과세 혜택을 더해 접근"},
            {"etf": "ACE 미국배당다우존스", "ticker": "402970.KS", "category": "미국 배당성장", "why": "배당금에 대한 일반 15.4% 과세 부담을 줄이면서 배당성장 추구"},
            {"etf": "TIGER 미국나스닥100타겟데일리커버드콜", "ticker": "486290.KS", "category": "미국 월배당 커버드콜", "why": "높은 월 분배금을 9.9% 분리과세로 수령하려는 인컴 투자자 수요"},
            {"etf": "PLUS K방산", "ticker": "449450.KS", "category": "국내 방산", "why": "수주 모멘텀을 보유한 중기 테마를 절세 계좌에 담는 선택지"},
            {"etf": "KODEX CD금리액티브(합성)", "ticker": "459580.KS", "category": "단기금리 파킹", "why": "관망·대기 자금을 이자 과세 부담 없이 굴리는 파킹용"},
        ],
        "strategy_note": "ISA는 의무기간 경과 후 만기 자금을 연금저축·IRP로 전환 납입하면 세액공제 추가 혜택까지 연계할 수 있습니다.",
    },
    {
        "account_key": "연금저축",
        "account_title": "연금저축계좌 (연금저축펀드) 인기 ETF TOP 10",
        "tax_benefit": "연간 세액공제(연금저축+IRP 합산 900만 원 한도) + 과세이연 + 연금 수령 시 3.3~5.5% 연금소득세",
        "popular_etfs": [
            {"etf": "TIGER 미국S&P500", "ticker": "360750.KS", "category": "미국 지수 적립", "why": "장기 적립·과세이연 복리 효과가 가장 큰 대표 연금 코어 ETF"},
            {"etf": "TIGER 미국나스닥100", "ticker": "133690.KS", "category": "미국 성장지수", "why": "장기 성장 자산의 과세이연 효과가 부각되는 대표 지수"},
            {"etf": "TIGER 미국배당다우존스", "ticker": "458730.KS", "category": "미국 배당성장", "why": "분배금 재투자 시 세금 차감 없이 복리를 이어갈 수 있음"},
            {"etf": "KODEX 200", "ticker": "069500.KS", "category": "국내 지수", "why": "장기 자산배분 내 국내 주식 비중을 담당하는 대표 지수"},
            {"etf": "TIGER 미국나스닥100타겟데일리커버드콜", "ticker": "486290.KS", "category": "미국 월배당 커버드콜", "why": "연금 수령·현금흐름 병행 수요 증가와 함께 관심 확대"},
            {"etf": "ACE 미국빅테크TOP7 Plus", "ticker": "465580.KS", "category": "미국 빅테크", "why": "미국 빅테크 상위 집중 투자로 장기 성장 비중 확보"},
            {"etf": "KODEX 미국30년국채액티브(H)", "ticker": "448290.KS", "category": "미국 장기채", "why": "주식 변동성 방어 및 금리 인하 국면 완충 자산"},
            {"etf": "KODEX 코리아밸류업", "ticker": "495060.KS", "category": "국내 밸류업", "why": "국내 배당·주주환원 흐름을 장기 연금 계좌에 편입"},
            {"etf": "SOL 조선TOP3플러스", "ticker": "466920.KS", "category": "국내 조선", "why": "다년간 수주 잔고 기반 중장기 산업 테마 편입"},
            {"etf": "KODEX 금액티브", "ticker": "423160.KS", "category": "단기금리·현금성", "why": "리밸런싱 대기 자금 및 변동성 방어용 현금성 비중"},
        ],
        "strategy_note": "과세이연 혜택을 극대화하되, 중도 인출 시 기타소득세(16.5%)가 발생할 수 있으므로 장기 운용 자금 위주로 구성하는 것이 좋습니다.",
    },
    {
        "account_key": "IRP",
        "account_title": "IRP (개인형 퇴직연금) 인기 ETF TOP 10",
        "tax_benefit": "퇴직금 수령·운용 + 연금저축 합산 세액공제 + 연금 수령 시 3.3~5.5% 저율과세 (위험자산 70% 한도 규율)",
        "popular_etfs": [
            {"etf": "KODEX 코리아TDF2065 액티브", "ticker": "0107G0.KS", "category": "적격 TDF(위험자산 100% 가능)", "why": "퇴직연금 위험자산 70% 한도 규제를 우회해 주식 비중을 높일 수 있는 적격 TDF"},
            {"etf": "TIGER 미국S&P500", "ticker": "360750.KS", "category": "위험자산(70% 한도 내)", "why": "IRP 위험자산 한도 내에서 가장 많이 선택되는 대표 성장 코어"},
            {"etf": "TIGER 미국나스닥100", "ticker": "133690.KS", "category": "위험자산(70% 한도 내)", "why": "장기 퇴직연금 성장 엔진으로 활용"},
            {"etf": "TIGER 미국30년국채커버드콜액티브(H)", "ticker": "476550.KS", "category": "채권·인컴형", "why": "채권형·인컴형 성격으로 안전자산/인컴 보완에 활용"},
            {"etf": "ACE 미국배당다우존스", "ticker": "402970.KS", "category": "위험자산 배당성장", "why": "변동성을 낮추면서 장기 배당 복리를 추구하는 위험자산 선택지"},
            {"etf": "KODEX 200", "ticker": "069500.KS", "category": "위험자산 국내지수", "why": "국내 증시 반등 구간 위험자산 한도 내 편입"},
            {"etf": "TIGER CD금리플러스액티브(합성)", "ticker": "499660.KS", "category": "단기금리·안전자산 분류", "why": "대기자금 운용 및 변동성 회피용"},
            {"etf": "KODEX 국고채30년액티브", "ticker": "439870.KS", "category": "국내 장기국채", "why": "금리 변동 방어 및 포트폴리오 완충"},
            {"etf": "KODEX AI전력핵심설비", "ticker": "487240.KS", "category": "위험자산 전력인프라", "why": "전력망·설비 투자 테마를 위험자산 한도 내에서 일부 편입"},
            {"etf": "RISE 코리아밸류업위클리고정커버드콜", "ticker": "0094M0.KS", "category": "국내 커버드콜", "why": "연금 계좌 내 월 현금흐름 보완용으로 검토되는 상품"},
        ],
        "strategy_note": "IRP는 위험자산 70% 한도와 안전자산(채권·적격TDF·원리금보장 등) 규칙을 지키면서 자산배분 균형을 맞추는 것이 핵심입니다.",
    },
    {
        "account_key": "일반증권",
        "account_title": "일반 증권 계좌 (국내 + 미국 ETF) 인기 ETF TOP 10",
        "tax_benefit": "납입·투자 한도 제한 없음 · 미국 직상장 ETF는 연 250만 원 공제 후 22% 분리과세 · 국내 ETF는 국내주식형 비과세(기타 배당소득세 15.4%)",
        "popular_etfs": [
            {"etf": "KODEX 200", "ticker": "069500.KS", "category": "국내 대표지수", "why": "국내 증시 매매·스윙·지수 추종 시 유동성과 호가가 가장 풍부한 대표 ETF"},
            {"etf": "SCHD", "ticker": "SCHD", "category": "미국 배당성장", "why": "절세 계좌에 담을 수 없는 미국 직상장 배당성장 ETF 대표 주자"},
            {"etf": "SMH", "ticker": "SMH", "category": "미국 반도체", "why": "글로벌 AI 반도체·장비·파운드리 핵심 기업에 직접 투자"},
            {"etf": "QQQ", "ticker": "QQQ", "category": "미국 나스닥100", "why": "한도 제약 없이 목돈 운용이나 양도세 250만 원 공제 활용에 적합"},
            {"etf": "KODEX 200타겟위클리커버드콜", "ticker": "498400.KS", "category": "국내 월배당 커버드콜", "why": "국내 지수 기반 월 현금흐름 전략을 한도 제한 없이 운용"},
            {"etf": "TIGER 반도체TOP10", "ticker": "091160.KS", "category": "국내 반도체", "why": "국내 반도체 주도주 흐름에 탄력적으로 대응하기 좋은 국내 상장 ETF"},
            {"etf": "SOL 조선TOP3플러스", "ticker": "466920.KS", "category": "국내 조선", "why": "다년간 수주 잔고 기반 중장기 산업 테마 편입"},
            {"etf": "PLUS K방산", "ticker": "449450.KS", "category": "국내 방산", "why": "국내 방산 테마 모멘텀 트레이딩 및 중기 비중 조절"},
            {"etf": "VOO", "ticker": "VOO", "category": "미국 S&P500", "why": "미국 직상장 S&P500 코어 자산으로 양도소득세 분리과세 활용"},
            {"etf": "KODEX AI전력핵심설비", "ticker": "487240.KS", "category": "국내 전력인프라", "why": "국내 전력기기·설비 테마 추세 추종용"},
        ],
        "strategy_note": "일반 계좌에서는 미국 직상장 ETF의 연 250만 원 양도소득세 기본공제 한도를 활용한 연말 손익통산과 국내 상장 ETF의 유동성·테마 대응을 병행할 수 있습니다.",
    },
]

MONTHLY_DIVIDEND_TOP_7 = [
    {
        "name": "ACE 미국빅테크7+데일리타겟커버드콜(합성)",
        "ticker": "480020.KS",
        "strategy": "미국 빅테크 + 데일리 커버드콜",
        "rate_label": "연 환산 ~35~36%대 · 월 ~3.0~3.2%대",
        "rate_score": 88.0,
        "manual_6m_tr_pct": None,
        "tr_weight": 0.50,
        "rate_weight": 0.50,
        "verdict": "분배율과 토탈리턴 균형 우위",
        "note": "월 3% 내외의 높은 분배율을 유지하면서도 미국 빅테크 기초자산의 회복력·분배금 합산 총수익률 방어가 비교적 양호한 편입니다.",
    },
    {
        "name": "TIGER 미국나스닥100타겟데일리커버드콜",
        "ticker": "486290.KS",
        "strategy": "나스닥100 + 타겟 데일리 커버드콜",
        "rate_label": "연 환산 ~15~17%대 · 월 ~1.2~1.4%대",
        "rate_score": 68.0,
        "manual_6m_tr_pct": None,
        "tr_weight": 0.50,
        "rate_weight": 0.50,
        "verdict": "성장 추세 + 월 분배 병행 적합",
        "note": "초고배당형 대비 분배율은 낮지만 나스닥100 추세 참여와 분배금 합산 토탈리턴 관점에서 원금 훼손 부담이 상대적으로 덜합니다.",
    },
    {
        "name": "TIGER 배당커버드콜액티브",
        "ticker": "472150.KS",
        "strategy": "국내 배당주·우선주 + 액티브 커버드콜",
        "rate_label": "연 환산 ~22~31%대 · 월 ~1.8~2.0%대",
        "rate_score": 78.0,
        "manual_6m_tr_pct": None,
        "tr_weight": 0.50,
        "rate_weight": 0.50,
        "verdict": "인컴 수준과 액티브 대응 양호",
        "note": "배당주·우선주 바탕에 액티브 콜매도 조절이 더해져 분배율과 총수익률 사이의 타협점을 찾기 좋은 상품입니다.",
    },
    {
        "name": "KODEX 200타겟위클리커버드콜",
        "ticker": "498400.KS",
        "strategy": "코스피200 + 타겟 위클리 커버드콜",
        "rate_label": "연 환산 ~22~23%대 · 월 ~1.7%대",
        "rate_score": 74.0,
        "manual_6m_tr_pct": None,
        "tr_weight": 0.50,
        "rate_weight": 0.50,
        "verdict": "유동성·분배율 우수 · 지수 TR 연동",
        "note": "순자산과 거래량이 풍부해 현금흐름과 유동성이 뛰어나며, 코스피200 지수 방향성에 따라 총수익률 변동폭이 결정됩니다.",
    },
    {
        "name": "TIGER 미국30년국채커버드콜액티브(H)",
        "ticker": "476550.KS",
        "strategy": "미국 30년 국채 + 커버드콜",
        "rate_label": "연 환산 ~11~13%대 · 월 ~0.9~1.0%대",
        "rate_score": 56.0,
        "manual_6m_tr_pct": None,
        "tr_weight": 0.50,
        "rate_weight": 0.50,
        "verdict": "채권 방어 · 총수익률 완충용",
        "note": "분배율은 주식형 초고배당 대비 낮지만 장기국채 성격으로 주식 커버드콜과 상관관계가 낮아 포트폴리오 TR 완충에 유리합니다.",
    },
    {
        "name": "ACE 미국반도체데일리타겟커버드콜(합성)",
        "ticker": "480040.KS",
        "strategy": "미국 반도체 + 데일리 커버드콜",
        "rate_label": "연 환산 ~38~39%대 · 월 ~3.0%대",
        "rate_score": 95.0,
        "manual_6m_tr_pct": None,
        "tr_weight": 0.50,
        "rate_weight": 0.50,
        "verdict": "분배율 최상위 · 변동성 TR 주의",
        "note": "분배율은 최상위권이나 반도체 기초자산 조정 시 주가 하락폭이 커 총수익률(TR) 변동성이 크므로 비중 조절이 필수입니다.",
    },
    {
        "name": "RISE 200위클리커버드콜",
        "ticker": "475720.KS",
        "strategy": "코스피200 + 위클리 커버드콜",
        "rate_label": "연 환산 ~29%대 · 월 ~2% 초중반대",
        "rate_score": 80.0,
        "manual_6m_tr_pct": -38.05,
        "tr_weight": 0.50,
        "rate_weight": 0.50,
        "verdict": "분배율 높으나 6M TR 부진 점검 필요",
        "note": "높은 분배율과 별도로 6개월 토탈리턴(-38.05%)이 크게 밀린 구간이 있어 분배율 착시를 경계해야 하는 대표 사례입니다.",
    },
]

FOREIGN_IB_KEYWORDS = (
    "모건스탠리", "morgan stanley", "골드만삭스", "goldman", "jp모건", "jpmorgan", "jp morgan",
    "씨티", "citi", "citigroup", "ubs", "노무라", "nomura", "clsa", "맥쿼리", "macquarie",
    "bofa", "뱅크오브아메리카", "메릴린치", "merrill", "바클레이즈", "barclays", "hsbc",
    "도이치", "deutsche", "제프리스", "jefferies", "다이와", "daiwa", "미즈호", "mizuho",
)

SECTOR_ETFS = {
    "XLK": "미국 테크(XLK)", "XLF": "미국 금융(XLF)", "XLV": "미국 헬스케어(XLV)",
    "XLE": "미국 에너지(XLE)", "XLI": "미국 산업재(XLI)",
}
REGION_ETFS = {
    "SPY": "미국 S&P500(SPY)", "EEM": "신흥국 EM(EEM)", "EWJ": "일본(EWJ)", "EZU": "유로존(EZU)",
}


def _has_corrupt_text(s: str | None) -> bool:
    if not s:
        return True
    txt = str(s).strip()
    if not txt:
        return True
    if "\ufffd" in txt or "" in txt:
        return True
    if re.search(r"[\u4e00-\u9fff]", txt) and re.search(r"[가-힣]", txt):
        return True
    return False


def _clean_display_text(raw: str | None, fallback: str = "") -> str:
    txt = (raw or "").strip()
    if txt and not _has_corrupt_text(txt):
        return txt
    return fallback


def _resolve_etf_display_name(ticker: str, candidates: list[str | None], fallback: str = "") -> str:
    if ticker in ACCOUNT_ETF_CANONICAL_NAMES:
        for c in candidates:
            if c and not _has_corrupt_text(c):
                c_clean = c.strip()
                if ticker.endswith((".KS", ".KQ")) and len(c_clean) >= 4 and not c_clean.upper().startswith("NPAY"):
                    return c_clean
        return ACCOUNT_ETF_CANONICAL_NAMES[ticker]
    for c in candidates:
        if c and not _has_corrupt_text(c):
            return c.strip()
    return fallback or ticker


def _render_pick5_box(title: str, picks: list[tuple[str, str]]):
    items_html = "".join(
        f"<li><b>{html.escape(_clean_display_text(name, name))}</b>: {html.escape(_clean_display_text(reason, reason))}</li>"
        for name, reason in picks
    )
    st.markdown(
        f"<div class='pick5-card'><div class='pick5-title'>{html.escape(title)}</div>"
        f"<ul class='pick5-list'>{items_html}</ul></div>",
        unsafe_allow_html=True,
    )


# ---------------- 공통 유틸 ----------------
def now_kst() -> datetime:
    return datetime.now(KST_TZ)


def get_secret_or_env(key_name: str) -> str:
    try:
        if key_name in st.secrets:
            val = str(st.secrets[key_name]).strip()
            if val:
                return val
    except Exception:
        pass
    return str(os.getenv(key_name, "")).strip()


def _get_query_param_admin() -> str:
    try:
        qp = st.query_params
        val = qp.get("admin", "")
        if isinstance(val, list):
            return str(val[0] if val else "").strip()
        return str(val or "").strip()
    except Exception:
        return ""


def _http_get(url: str, headers: dict | None = None, params: dict | None = None, timeout: float = 3.5):
    try:
        return requests.get(url, headers=headers, params=params, timeout=timeout)
    except Exception:
        return None


def _safe_json(resp):
    if resp is None or resp.status_code != 200:
        return None
    try:
        return resp.json()
    except Exception:
        return None


def _decode_kr_html(resp) -> str:
    if resp is None or resp.status_code != 200:
        return ""
    try:
        txt = resp.content.decode("euc-kr", errors="replace")
        if _has_corrupt_text(txt):
            txt_utf = resp.content.decode("utf-8", errors="replace")
            if not _has_corrupt_text(txt_utf):
                return txt_utf
        return txt
    except Exception:
        return ""


def _parse_num(val, signed: bool = False, positive_only: bool = False):
    if val is None or isinstance(val, bool):
        return None
    try:
        s = re.sub(r"[^0-9.\-]", "", str(val).replace(",", "").strip())
        if not s or s in (".", "-", "-."):
            return None
        f = float(s)
        if not math.isfinite(f):
            return None
        if positive_only or not signed:
            return f if f > 0 else None
        return f
    except Exception:
        return None


_safe_float = lambda v: _parse_num(v, signed=False, positive_only=True)
_safe_signed_float = lambda v: _parse_num(v, signed=True, positive_only=False)
_is_valid_num = lambda v: v is not None and not isinstance(v, bool) and math.isfinite(float(v))


def _fmt_num(val, suffix: str = "", fmt: str = ",.2f", integer: bool = False) -> str:
    if not _is_valid_num(val):
        return "-"
    fv = float(val)
    return f"{int(round(fv)):,}{suffix}" if integer else f"{fv:{fmt}}{suffix}"


def _normalize_ymd(raw_date: str) -> str:
    digits = re.sub(r"[^0-9]", "", str(raw_date or ""))
    if len(digits) == 6:
        return "20" + digits
    return digits[:8] if len(digits) >= 8 else ""


def _is_foreign_ib_name(name: str) -> bool:
    low = (name or "").lower()
    return any(k in low for k in FOREIGN_IB_KEYWORDS)


def _sanitize_url(raw_url: str) -> str:
    u = (raw_url or "").strip()
    return u if u.startswith(("http://", "https://")) else ""


def is_kr_market_closed(kst_dt: datetime, naver_fund: dict | None = None) -> bool:
    if kst_dt.weekday() >= 5:
        return True
    mins = kst_dt.hour * 60 + kst_dt.minute
    if mins < 540 or mins >= 930:
        return True
    st_txt = str((naver_fund or {}).get("market_status") or "").upper()
    return any(k in st_txt for k in ("CLOSE", "END", "AFTER"))


def _stat_tile_html(lbl: str, val: str, sub: str, guide: str = "", sm: bool = True) -> str:
    v_cls = "stat-tile-val-sm" if sm else "stat-tile-val"
    g_html = f"<div class='stat-tile-guide'>{guide}</div>" if guide else ""
    return (
        f"<div class='stat-tile'><div class='stat-tile-lbl'>{lbl}</div>"
        f"<div class='{v_cls}'>{val}</div><div class='stat-tile-sub'>{sub}</div>{g_html}</div>"
    )


def _base_bar_layout(height: int = 270, barmode: str | None = None) -> dict:
    kw = dict(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=28, b=12),
        height=height,
        dragmode="pan",
        xaxis=dict(showgrid=False, fixedrange=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0", fixedrange=False),
    )
    if barmode:
        kw["barmode"] = barmode
    return kw


# ---------------- 종목 해석 & 시세 수집 ----------------
def _search_naver_domestic_ticker(query: str) -> str | None:
    q_clean = re.sub(r"우선주$", "우", query.strip())
    cands = [query.strip()] + ([q_clean] if q_clean != query.strip() else [])
    for cand in cands:
        resp = _http_get(
            f"https://ac.stock.naver.com/ac?q={quote(cand)}&target=stock",
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://finance.naver.com/"},
            timeout=3.0,
        )
        data = _safe_json(resp)
        if not isinstance(data, dict):
            continue
        items = [it for it in (data.get("items") or []) if isinstance(it, dict) and str(it.get("nationCode") or "KOR") == "KOR"]
        if not items:
            continue
        norm_cand = cand.lower().replace(" ", "")
        best = next(
            (it for it in items if str(it.get("name") or "").lower().replace(" ", "") == norm_cand),
            items[0],
        )
        code = str(best.get("code") or "").strip()
        if len(code) == 6:
            tcode = str(best.get("typeCode") or "").upper()
            return f"{code}{'.KQ' if ('KOSDAQ' in tcode or 'KQ' in tcode) else '.KS'}"
    return None


@st.cache_data(ttl=86400)
def resolve_ticker(raw_input: str) -> str:
    q = (raw_input or "").strip()
    if not q:
        return "005930.KS"
    low = q.lower().replace(" ", "")
    cmap = {k.lower().replace(" ", ""): v for k, v in STOCK_NAME_MAP.items()}
    if low in cmap:
        return cmap[low]
    if low.endswith("우선주") and (low[:-3] + "우") in cmap:
        return cmap[low[:-3] + "우"]
    if re.fullmatch(r"[0-9A-Za-z]{6}", q) and q[0].isdigit():
        return f"{q.upper()}.KS"
    if re.fullmatch(r"[A-Za-z0-9.\-^=]+", q):
        return q.upper()
    if re.search(r"[가-힣]", q):
        nsym = _search_naver_domestic_ticker(q)
        if nsym:
            return nsym
    resp = _http_get(
        f"https://query2.finance.yahoo.com/v1/finance/search?q={quote(q)}&quotesCount=6&newsCount=0",
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=3.0,
    )
    data = _safe_json(resp)
    if isinstance(data, dict):
        quotes = data.get("quotes") or []
        if quotes and isinstance(quotes[0], dict) and quotes[0].get("symbol"):
            return str(quotes[0]["symbol"])
    return q.upper()


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_live_etf_names_map(tickers: tuple[str, ...]) -> dict[str, str]:
    out: dict[str, str] = {}
    unique_syms = tuple(dict.fromkeys([t for t in tickers if t]))
    if not unique_syms:
        return out

    def _one_name(sym: str) -> tuple[str, str]:
        fallback = ACCOUNT_ETF_CANONICAL_NAMES.get(sym, sym)
        is_kr = sym.endswith((".KS", ".KQ"))
        code = sym.split(".")[0] if is_kr else ""
        cands: list[str | None] = [ACCOUNT_ETF_CANONICAL_NAMES.get(sym)]

        if is_kr and len(code) == 6:
            hdrs = {"User-Agent": UA_MOBILE, "Referer": f"https://m.stock.naver.com/domestic/stock/{code}/total"}
            jb = _safe_json(_http_get(f"https://m.stock.naver.com/api/stock/{code}/basic", headers=hdrs, timeout=2.5))
            if isinstance(jb, dict):
                cands.append(str(jb.get("stockName") or "").strip())
            html_txt = _decode_kr_html(
                _http_get(
                    f"https://finance.naver.com/item/main.naver?code={code}",
                    headers={"User-Agent": UA_DESKTOP, "Referer": f"https://finance.naver.com/item/main.naver?code={code}"},
                    timeout=2.5,
                )
            )
            if html_txt:
                m_t = re.search(r"<title>([^<:]+)\s*[:<]", html_txt)
                if m_t:
                    nm = m_t.group(1).strip()
                    if nm and "네이버 금융" not in nm:
                        cands.append(nm)

        try:
            tk = yf.Ticker(sym)
            inf = tk.info or {}
            if isinstance(inf, dict):
                cands.append(str(inf.get("shortName") or inf.get("longName") or "").strip())
        except Exception:
            pass

        return sym, _resolve_etf_display_name(sym, cands, fallback=fallback)

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_one_name, s) for s in unique_syms]
        for fut in as_completed(futs):
            try:
                s, nm = fut.result()
                out[s] = nm
            except Exception:
                pass
    return out


@st.cache_data(ttl=180)
def fetch_naver_kr_history(code: str, count: int = 160) -> pd.DataFrame:
    resp = _http_get(
        f"https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count={count}&requestType=0",
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=3.5,
    )
    if not resp or resp.status_code != 200 or not resp.content:
        return pd.DataFrame()
    try:
        root = ET.fromstring(resp.content)
    except Exception:
        return pd.DataFrame()
    rows = []
    for item in root.findall(".//item"):
        parts = item.attrib.get("data", "").split("|")
        if len(parts) >= 6:
            dt = pd.to_datetime(parts[0], format="%Y%m%d", errors="coerce")
            c = _safe_float(parts[4])
            if pd.notna(dt) and c is not None:
                o = _safe_float(parts[1]) or c
                h = _safe_float(parts[2]) or c
                l = _safe_float(parts[3]) or c
                v = _safe_signed_float(parts[5]) or 0.0
                rows.append({"Date": dt, "Open": o, "High": h, "Low": l, "Close": c, "Volume": int(v)})
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).drop_duplicates(subset=["Date"]).set_index("Date").sort_index()


@st.cache_data(ttl=120)
def fetch_kospi200_futures() -> dict | None:
    hdrs = {"User-Agent": UA_MOBILE, "Referer": "https://m.stock.naver.com/"}
    for url in (
        "https://m.stock.naver.com/api/index/FUT/basic",
        "https://m.stock.naver.com/api/index/K200F/basic",
        "https://m.stock.naver.com/api/futures/kospi200/basic",
    ):
        d = _safe_json(_http_get(url, headers=hdrs, timeout=2.5))
        if isinstance(d, dict):
            val = _safe_float(d.get("closePrice") or d.get("nowVal") or d.get("currentPrice"))
            if val is not None:
                chg = _safe_signed_float(d.get("compareToPreviousClosePrice") or d.get("changeVal")) or 0.0
                pct = _safe_signed_float(d.get("fluctuationsRatio") or d.get("changeRate"))
                if pct is None:
                    prev = val - chg
                    pct = (chg / prev * 100.0) if prev > 0 else 0.0
                return {"val": val, "chg": chg, "pct": pct}
    return None


def _opinion_label_from_score(score: float | None) -> str:
    if not _is_valid_num(score):
        return "매수 우위"
    s = float(score)
    if s >= 4.5:
        return f"강력매수 ({s:.2f}/5)"
    if s >= 3.5:
        return f"매수 ({s:.2f}/5)"
    if s >= 2.5:
        return f"중립 ({s:.2f}/5)"
    return f"비중축소 ({s:.2f}/5)"


def _infer_opinion_from_text(txt: str) -> str:
    t = (txt or "").lower()
    if any(k in t for k in ["strong buy", "적극매수", "강력매수", "top pick"]):
        return "강력매수"
    if any(k in t for k in ["하향", "축소", "매도", "sell", "underperform", "reduce"]):
        return "비중축소/매도"
    if any(k in t for k in ["중립", "보유", "hold", "neutral", "market perform"]):
        return "중립/보유"
    return "매수"


def _extract_target_price_from_text(txt: str) -> float | None:
    s = txt or ""
    m_won = re.search(r"(?:목표\s*주가|목표가|목표치|tp|target)\s*[:\-]?\s*([0-9]{2,3}(?:,[0-9]{3})+)\s*원?", s, re.I)
    if m_won:
        v = _safe_float(m_won.group(1))
        if v and v >= 1000:
            return v
    m_man = re.search(r"(?:목표\s*주가|목표가|목표치|tp|target)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*만\s*원?", s, re.I)
    if m_man:
        v = _safe_float(m_man.group(1))
        if v:
            return v * 10000.0
    return None


def _parse_naver_pc_fundamentals_and_consensus(code: str) -> dict:
    out = {}
    html_txt = _decode_kr_html(
        _http_get(
            f"https://finance.naver.com/item/main.naver?code={code}",
            headers={"User-Agent": UA_DESKTOP, "Referer": f"https://finance.naver.com/item/main.naver?code={code}"},
            timeout=3.5,
        )
    )
    if not html_txt:
        return out
    for dom_id, (field_name, is_signed) in {
        "_per": ("per", False), "_cns_per": ("est_per", False), "_pbr": ("pbr", False),
        "_eps": ("eps", True), "_bps": ("bps", False), "_dvr": ("div_yield", False),
    }.items():
        m = re.search(rf'id=["\']{dom_id}["\'][^>]*>\s*([^<]+)<', html_txt, re.I)
        if m:
            val = _safe_signed_float(m.group(1)) if is_signed else _safe_float(m.group(1))
            if val is not None:
                out[field_name] = val
    m_op = re.search(r"투자의견\s*<[^>]*>.*?<em[^>]*>([0-9.]+)</em>", html_txt, re.S | re.I)
    if m_op:
        op_v = _safe_float(m_op.group(1))
        if op_v is not None:
            out["pc_recomm_mean"] = op_v
            out["kr_recomm_mean"] = op_v
            out["kr_recomm_label"] = _opinion_label_from_score(op_v)
    m_tp = re.search(r"목표주가\s*<[^>]*>.*?<em[^>]*>([0-9,]+)</em>", html_txt, re.S | re.I)
    if m_tp:
        tp_v = _safe_float(m_tp.group(1))
        if tp_v is not None:
            out["pc_target_mean"] = tp_v
            out["kr_target_mean"] = tp_v
    return out


def _normalize_trend_list(raw_list: list) -> list[dict]:
    cleaned = []
    if not isinstance(raw_list, list):
        return cleaned
    for r in raw_list:
        if not isinstance(r, dict):
            continue
        ymd = _normalize_ymd(r.get("bizdate") or r.get("date") or r.get("dt") or "")
        fq = _safe_signed_float(r.get("foreignerPureBuyQuant") if r.get("foreignerPureBuyQuant") is not None else r.get("frgnPureBuyQuant"))
        oq = _safe_signed_float(r.get("organPureBuyQuant") if r.get("organPureBuyQuant") is not None else r.get("orgnPureBuyQuant"))
        pq = _safe_signed_float(r.get("indiPureBuyQuant") if r.get("indiPureBuyQuant") is not None else r.get("prsnPureBuyQuant"))
        if len(ymd) == 8 and (fq is not None or oq is not None):
            cleaned.append({"bizdate": ymd, "foreignerPureBuyQuant": fq, "organPureBuyQuant": oq, "indiPureBuyQuant": pq})
    cleaned.sort(key=lambda x: x["bizdate"], reverse=True)
    return cleaned


def _fetch_naver_frgn_daily_rows(code: str) -> tuple[list[dict], str]:
    html_txt = _decode_kr_html(
        _http_get(
            f"https://finance.naver.com/item/frgn.naver?code={code}",
            headers={"User-Agent": UA_DESKTOP, "Referer": f"https://finance.naver.com/item/main.naver?code={code}"},
            timeout=3.0,
        )
    )
    if not html_txt:
        return [], ""
    m_t = re.search(r"(\d{1,2}:\d{2})\s*기준", html_txt)
    time_note = m_t.group(1) if m_t else ""
    rows = []
    for tr_inner in re.findall(r"<tr[^>]*>(.*?)</tr>", html_txt, re.S | re.I):
        m_dt = re.search(r"(\d{4}\.\d{2}\.\d{2})", tr_inner)
        if not m_dt:
            continue
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr_inner, re.S | re.I)
        if len(tds) >= 7:
            ov = _safe_signed_float(re.sub(r"<[^>]+>", "", tds[5]).strip())
            fv = _safe_signed_float(re.sub(r"<[^>]+>", "", tds[6]).strip())
            ymd = _normalize_ymd(m_dt.group(1))
            if fv is not None and len(ymd) == 8:
                rows.append({
                    "bizdate": ymd,
                    "foreignerPureBuyQuant": fv,
                    "organPureBuyQuant": ov,
                    "indiPureBuyQuant": -(fv + (ov or 0.0)) if ov is not None else None,
                })
                if len(rows) >= 10:
                    break
    rows.sort(key=lambda x: x["bizdate"], reverse=True)
    return rows, time_note


def _fetch_naver_research_reports(code: str) -> list[dict]:
    base_url = "https://finance.naver.com/research/"
    hdrs = {"User-Agent": UA_MOBILE, "Referer": f"https://finance.naver.com/item/main.naver?code={code}"}
    html_txt = _decode_kr_html(_http_get(f"{base_url}company_list.naver?searchType=itemCode&itemCode={code}&page=1", headers=hdrs, timeout=3.5))
    if not html_txt:
        return []
    entries = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html_txt, re.S | re.I):
        m_link = re.search(r'href=["\']([^"\']*company_read\.naver\?[^"\']*)["\'][^>]*>(.*?)</a>', tr, re.S | re.I)
        if not m_link:
            continue
        href, title_html = m_link.group(1), m_link.group(2)
        title_clean = _clean_display_text(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", title_html)).strip(), "")
        row_text = _clean_display_text(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", tr)).strip(), "")
        m_date = re.search(r"(\d{2,4}[./-]\d{1,2}[./-]\d{1,2})", row_text)
        tpos = row_text.find(title_clean) if title_clean else -1
        prefix = row_text[:tpos].strip() if tpos > 0 else ""
        ptoks = [t for t in re.split(r"\s+", prefix) if t and not t.isdigit()]
        if title_clean:
            entries.append({
                "증권사": _clean_display_text(ptoks[-1] if ptoks else "국내증권사", "국내증권사"),
                "리포트 제목": title_clean,
                "발행일": m_date.group(1) if m_date else "-",
                "detail_url": urljoin(base_url, href.replace("&amp;", "&")),
            })
        if len(entries) >= 12:
            break

    def _parse_detail(idx: int, e: dict) -> dict:
        tgt = _extract_target_price_from_text(e["리포트 제목"])
        opn = _infer_opinion_from_text(e["리포트 제목"])
        if idx < 6 and e.get("detail_url"):
            d_text = _clean_display_text(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _decode_kr_html(_http_get(e["detail_url"], headers=hdrs, timeout=2.2)))), "")
            if d_text:
                if tgt is None:
                    m_tp = re.search(r"목표가\s*[:\s]*([1-9][0-9]{1,2}(?:,[0-9]{3})+)", d_text)
                    if m_tp:
                        tgt = _safe_float(m_tp.group(1))
                    else:
                        prices = [_safe_float(x) for x in re.findall(r"([1-9][0-9]{1,2}(?:,[0-9]{3})+)\s*원?", d_text)]
                        prices = [p for p in prices if p and p >= 1000]
                        if prices:
                            tgt = prices[0]
                m_op = re.search(r"투자의견\s*[:\s]*([가-힣A-Za-z/]+(?:\s*[가-힣A-Za-z/]+)?)", d_text)
                if m_op:
                    opn = _infer_opinion_from_text(m_op.group(1))
        return {"증권사": e["증권사"], "투자의견": opn, "목표주가": tgt, "리포트 제목": e["리포트 제목"], "발행일": e["발행일"]}

    if not entries:
        return []
    reports = [None] * len(entries)
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(_parse_detail, idx, e): idx for idx, e in enumerate(entries)}
        for fut in as_completed(futs):
            idx = futs[fut]
            try:
                reports[idx] = fut.result()
            except Exception:
                e = entries[idx]
                reports[idx] = {"증권사": e["증권사"], "투자의견": "매수", "목표주가": None, "리포트 제목": e["리포트 제목"], "발행일": e["발행일"]}
    return [r for r in reports if r is not None]


@st.cache_data(ttl=25)
def fetch_naver_kr_fundamentals(code: str) -> dict:
    out = {}
    hdrs = {"User-Agent": UA_MOBILE, "Referer": f"https://m.stock.naver.com/domestic/stock/{code}/total"}

    with ThreadPoolExecutor(max_workers=6) as ex:
        f_basic = ex.submit(lambda: _safe_json(_http_get(f"https://m.stock.naver.com/api/stock/{code}/basic", headers=hdrs, timeout=3.0)))
        f_integ = ex.submit(lambda: _safe_json(_http_get(f"https://m.stock.naver.com/api/stock/{code}/integration", headers=hdrs, timeout=3.0)))
        f_trend = ex.submit(lambda: _safe_json(_http_get(f"https://m.stock.naver.com/api/stock/{code}/trend?pageSize=10&page=1", headers=hdrs, timeout=3.0)))
        f_frgn = ex.submit(_fetch_naver_frgn_daily_rows, code)
        f_pc = ex.submit(_parse_naver_pc_fundamentals_and_consensus, code)
        f_reps = ex.submit(_fetch_naver_research_reports, code)

    jb = f_basic.result()
    if isinstance(jb, dict):
        sym_k = f"{code}.KS"
        raw_nm = str(jb.get("stockName") or "").strip()
        safe_nm = _resolve_etf_display_name(sym_k, [raw_nm], fallback=raw_nm if not _has_corrupt_text(raw_nm) else code)
        out.update({
            "name": safe_nm,
            "price": _safe_float(jb.get("closePrice")),
            "chg": _safe_signed_float(jb.get("compareToPreviousClosePrice")),
            "chg_pct": _safe_signed_float(jb.get("fluctuationsRatio")),
            "market_status": jb.get("marketStatus"),
        })

    integ_trends = []
    ji = f_integ.result()
    if isinstance(ji, dict):
        kv = {}
        for item in (ji.get("totalInfos") or []):
            if not isinstance(item, dict):
                continue
            for k in (item.get("code"), item.get("key"), item.get("name")):
                if k:
                    kv[str(k).strip()] = item.get("value")
                    kv[str(k).strip().lower()] = item.get("value")
        out["per"] = _safe_float(kv.get("per"))
        out["est_per"] = _safe_float(kv.get("cnsper") or kv.get("추정per"))
        out["pbr"] = _safe_float(kv.get("pbr"))
        out["eps"] = _safe_signed_float(kv.get("eps"))
        out["bps"] = _safe_float(kv.get("bps"))
        out["div_yield"] = _safe_float(kv.get("dividendyieldratio") or kv.get("배당수익률"))
        out["frgn_rate"] = _safe_float(kv.get("foreignrate") or kv.get("외인소진율"))
        out["high_52w"] = _safe_float(kv.get("highpriceof52weeks") or kv.get("52주 최고"))
        out["low_52w"] = _safe_float(kv.get("lowpriceof52weeks") or kv.get("52주 최저"))
        integ_trends = _normalize_trend_list(ji.get("dealTrendInfos") or [])
        cons = ji.get("consensusInfo") or {}
        if isinstance(cons, dict) and cons:
            out["kr_target_mean"] = _safe_float(cons.get("priceTargetMean"))
            out["kr_target_high"] = _safe_float(cons.get("priceTargetHigh"))
            out["kr_target_low"] = _safe_float(cons.get("priceTargetLow"))
            out["kr_recomm_mean"] = _safe_float(cons.get("recommMean"))
            out["kr_recomm_label"] = cons.get("recommKey") or cons.get("opinion")
            cnt_num = _safe_float(cons.get("numberOfAnalystOpinions"))
            if cnt_num is not None:
                out["kr_analyst_cnt"] = int(cnt_num)

    mobile_trends = []
    p = f_trend.result()
    if p is not None:
        raw = p if isinstance(p, list) else (p.get("dealTrendInfos") or p.get("trends") or p.get("result") or []) if isinstance(p, dict) else []
        mobile_trends = _normalize_trend_list(raw)

    html_rows, html_time = f_frgn.result()
    cands = [lst for lst in (mobile_trends, html_rows, integ_trends) if lst]
    if cands:
        best = max(cands, key=lambda lst: (lst[0]["bizdate"], 1 if lst[0].get("indiPureBuyQuant") is not None else 0, len(lst)))
        out["naver_deal_trends"] = best[:7]
        if best[0].get("foreignerPureBuyQuant") is not None:
            out["naver_frgn_net"] = best[0]["foreignerPureBuyQuant"]
            out["naver_frgn_date"] = best[0]["bizdate"]
    if html_time:
        out["naver_frgn_time"] = html_time

    pc = f_pc.result()
    for k, v in pc.items():
        if out.get(k) is None and v is not None:
            out[k] = v

    reps = f_reps.result()
    if reps:
        out["kr_reports"] = reps
        out["kr_analyst_cnt"] = out.get("kr_analyst_cnt") or len(reps)
    return out


@st.cache_data(ttl=120, show_spinner=False)
def fetch_snapshot_prices_map(tickers: tuple[str, ...]) -> dict[str, dict]:
    out = {}
    unique_syms = tuple(dict.fromkeys([t for t in tickers if t]))
    if not unique_syms:
        return out

    try:
        raw = yf.download(list(unique_syms), period="7mo", interval="1d", group_by="ticker", threads=True, progress=False)
    except Exception:
        raw = None

    def _one(sym: str) -> dict:
        is_kr = sym.endswith((".KS", ".KQ"))
        price = None
        chg_pct = None
        ret_6m_pct = None

        cl = pd.Series(dtype=float)
        if raw is not None and not raw.empty:
            try:
                if isinstance(raw.columns, pd.MultiIndex):
                    if ("Close", sym) in raw.columns:
                        cl = raw[("Close", sym)].dropna()
                    elif (sym, "Close") in raw.columns:
                        cl = raw[(sym, "Close")].dropna()
                elif "Close" in raw.columns:
                    cl = raw["Close"].dropna()
            except Exception:
                cl = pd.Series(dtype=float)

        if len(cl) < 2 and is_kr and len(sym.split(".")[0]) == 6:
            nh = fetch_naver_kr_history(sym.split(".")[0], count=150)
            if not nh.empty and "Close" in nh.columns:
                cl = nh["Close"].dropna()

        if len(cl) < 1:
            try:
                h = yf.Ticker(sym).history(period="7mo", interval="1d")
                if h is not None and not h.empty and "Close" in h.columns:
                    cl = h["Close"].dropna()
            except Exception:
                pass

        if len(cl) >= 1:
            price = float(cl.iloc[-1])
            if len(cl) >= 2 and float(cl.iloc[-2]) > 0:
                chg_pct = (float(cl.iloc[-1]) / float(cl.iloc[-2]) - 1.0) * 100.0
            base_idx = max(0, len(cl) - 126)
            base_p = float(cl.iloc[base_idx])
            if base_p > 0:
                ret_6m_pct = (price / base_p - 1.0) * 100.0

        if is_kr and len(sym.split(".")[0]) == 6:
            nf = fetch_naver_kr_fundamentals(sym.split(".")[0])
            if nf.get("price") is not None:
                prev_for_6m = (price / (1.0 + ret_6m_pct / 100.0)) if (price and ret_6m_pct is not None and (1.0 + ret_6m_pct / 100.0) > 0) else None
                price = float(nf["price"])
                if nf.get("chg_pct") is not None:
                    chg_pct = _safe_signed_float(nf.get("chg_pct"))
                if prev_for_6m and prev_for_6m > 0:
                    ret_6m_pct = (price / prev_for_6m - 1.0) * 100.0

        return {"price": price, "chg_pct": chg_pct, "ret_6m_pct": ret_6m_pct, "is_kr": is_kr}

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(_one, s): s for s in unique_syms}
        for fut in as_completed(futs):
            s = futs[fut]
            try:
                out[s] = fut.result()
            except Exception:
                out[s] = {"price": None, "chg_pct": None, "ret_6m_pct": None, "is_kr": s.endswith((".KS", ".KQ"))}
    return out


@st.cache_data(ttl=3600, show_spinner=False)
def compute_6m_total_return_pct(ticker: str) -> float | None:
    if not ticker:
        return None
    try:
        end_dt = now_kst().date()
        start_dt = end_dt - timedelta(days=183)
        tk = yf.Ticker(ticker)
        hist = tk.history(
            start=start_dt.strftime("%Y-%m-%d"),
            end=(end_dt + timedelta(days=1)).strftime("%Y-%m-%d"),
            interval="1d",
            auto_adjust=False,
        )
        if hist is None or hist.empty or "Close" not in hist.columns:
            return None

        cl = hist["Close"].dropna()
        if len(cl) < 2:
            return None

        start_price = float(cl.iloc[0])
        end_price = float(cl.iloc[-1])
        if start_price <= 0:
            return None

        div_sum = 0.0
        if "Dividends" in hist.columns:
            divs = hist["Dividends"].dropna()
            if not divs.empty:
                div_sum = float(divs.sum())

        total_return_pct = ((end_price - start_price + div_sum) / start_price) * 100.0
        return round(total_return_pct, 2)
    except Exception:
        return None


def rank_monthly_dividend_top7(items: list[dict]) -> list[dict]:
    enriched = []
    for item in items:
        sym = item.get("ticker")
        calc_tr = compute_6m_total_return_pct(sym)
        manual_tr = item.get("manual_6m_tr_pct")
        final_tr = float(manual_tr) if _is_valid_num(manual_tr) else calc_tr

        rate_sc = float(item.get("rate_score") or 60.0)
        rw = float(item.get("rate_weight") or 0.50)
        tw = float(item.get("tr_weight") or 0.50)

        if _is_valid_num(final_tr):
            tr_sc = max(10.0, min(98.0, 55.0 + math.tanh(float(final_tr) / 25.0) * 40.0))
            tr_mode = "확인값" if _is_valid_num(manual_tr) else "자동산출(6M 가격+배당)"
        else:
            tr_sc = 52.0
            tr_mode = "추정중립(6M TR 집계대기)"

        combo_score = round(rate_sc * rw + tr_sc * tw, 1)
        enriched.append({
            **item,
            "actual_6m_tr_pct": final_tr,
            "tr_score": round(tr_sc, 1),
            "combo_score": combo_score,
            "tr_calc_mode": tr_mode,
        })

    enriched.sort(key=lambda x: (x["combo_score"], x["rate_score"]), reverse=True)
    return enriched[:7]


# ---------------- KIS API ----------------
def _kis_token_cache_path(app_key: str) -> str:
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        base_dir = os.getcwd()
    cache_dir = os.path.join(base_dir, ".cache")
    os.makedirs(cache_dir, exist_ok=True)
    return os.path.join(cache_dir, f"kis_token_{hashlib.sha256(app_key.encode()).hexdigest()[:12]}.json")


def _get_kis_access_token(app_key: str, app_secret: str, force_refresh: bool = False) -> tuple[str | None, str | None]:
    app_key, app_secret = (app_key or "").strip(), (app_secret or "").strip()
    if not (app_key and app_secret):
        return None, None
    with _KIS_TOKEN_LOCK:
        now_ts = time.time()
        today_str = now_kst().strftime("%Y-%m-%d")
        mem = st.session_state.get("_kis_token_mem") or {}
        path = _kis_token_cache_path(app_key)

        entry = mem.get(app_key)
        if not entry and os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    entry = json.load(f)
            except Exception:
                entry = None

        if isinstance(entry, dict) and entry.get("access_token"):
            exp_ts = float(entry.get("expires_at") or 0)
            issued_day = str(entry.get("issued_date") or "")
            if exp_ts - now_ts > 600 and (not force_refresh or issued_day == today_str):
                mem[app_key] = entry
                st.session_state["_kis_token_mem"] = mem
                return str(entry["access_token"]).strip(), None
            if issued_day == today_str and exp_ts > now_ts:
                mem[app_key] = entry
                st.session_state["_kis_token_mem"] = mem
                return str(entry["access_token"]).strip(), None

        fail_map = st.session_state.get("_kis_token_fail_ts") or {}
        if now_ts - float(fail_map.get(app_key) or 0) < 120.0:
            return None, f"한투 토큰 발급 재시도 대기 중({int(120.0 - (now_ts - float(fail_map.get(app_key) or 0)))}초 남음)"

        try:
            resp = requests.post(
                "https://openapi.koreainvestment.com:9443/oauth2/tokenP",
                json={"grant_type": "client_credentials", "appkey": app_key, "appsecret": app_secret},
                timeout=3.0,
            )
            tok_res = resp.json() if resp.status_code == 200 else {}
            if isinstance(tok_res, dict) and tok_res.get("access_token"):
                tok = str(tok_res["access_token"]).strip()
                exp_at = now_ts + float(_safe_float(tok_res.get("expires_in")) or 86400.0)
                payload = {"access_token": tok, "expires_at": exp_at, "issued_date": today_str}
                mem[app_key] = payload
                st.session_state["_kis_token_mem"] = mem
                try:
                    with open(path, "w", encoding="utf-8") as f:
                        json.dump(payload, f)
                except Exception:
                    pass
                return tok, None
            fail_map[app_key] = now_ts
            st.session_state["_kis_token_fail_ts"] = fail_map
            err_desc = tok_res.get("error_description", tok_res) if isinstance(tok_res, dict) else f"HTTP {resp.status_code}"
            return None, f"한투 토큰 발급 실패: {err_desc}"
        except Exception as e:
            fail_map[app_key] = now_ts
            st.session_state["_kis_token_fail_ts"] = fail_map
            return None, f"한투 API 연결 시간초과: {e}"


def _kis_get_json(url: str, headers: dict, params: dict) -> dict:
    data = _safe_json(_http_get(url, headers=headers, params=params, timeout=2.5))
    return data if isinstance(data, dict) else {}


def _request_kis_quotations(code: str, token: str, app_key: str, app_secret: str):
    base = "https://openapi.koreainvestment.com:9443"
    hdrs = {"content-type": "application/json; charset=utf-8", "authorization": f"Bearer {token}", "appkey": app_key, "appsecret": app_secret}
    p = {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code}
    with ThreadPoolExecutor(max_workers=3) as ex:
        f_inv = ex.submit(_kis_get_json, f"{base}/uapi/domestic-stock/v1/quotations/inquire-investor", {**hdrs, "tr_id": "FHKST01010900"}, p)
        f_prc = ex.submit(_kis_get_json, f"{base}/uapi/domestic-stock/v1/quotations/inquire-price", {**hdrs, "tr_id": "FHKST01010100"}, p)
        f_opn = ex.submit(
            _kis_get_json,
            f"{base}/uapi/domestic-stock/v1/quotations/invest-opinion",
            {**hdrs, "tr_id": "FHKST663300C0", "custtype": "P"},
            {
                "FID_COND_MRKT_DIV_CODE": "J", "FID_COND_SCR_DIV_CODE": "16633", "FID_INPUT_ISCD": code,
                "FID_INPUT_DATE_1": (now_kst() - timedelta(days=180)).strftime("%Y%m%d"),
                "FID_INPUT_DATE_2": now_kst().strftime("%Y%m%d"),
            },
        )
    return f_inv.result(), f_prc.result(), f_opn.result()


@st.cache_data(ttl=25, show_spinner=False)
def fetch_kis_full_data(ticker: str, app_key: str, app_secret: str):
    app_key, app_secret = (app_key or "").strip(), (app_secret or "").strip()
    if not (app_key and app_secret and ticker.endswith((".KS", ".KQ"))):
        return None, None, None, None
    code = ticker.split(".")[0]
    tok, tok_err = _get_kis_access_token(app_key, app_secret, force_refresh=False)
    if not tok:
        return None, None, None, tok_err
    try:
        r_inv, r_prc, r_opn = _request_kis_quotations(code, tok, app_key, app_secret)
        msg_cd = str(r_prc.get("msg_cd") or r_inv.get("msg_cd") or "")
        msg1_all = f"{r_prc.get('msg1') or ''} {r_inv.get('msg1') or ''}"
        if "EGW00123" in msg_cd or "만료" in msg1_all:
            st.session_state.get("_kis_token_mem", {}).pop(app_key, None)
            p = _kis_token_cache_path(app_key)
            if os.path.exists(p):
                os.remove(p)
            tok, tok_err = _get_kis_access_token(app_key, app_secret, force_refresh=True)
            if not tok:
                return None, None, None, tok_err
            r_inv, r_prc, r_opn = _request_kis_quotations(code, tok, app_key, app_secret)
        inv_out = r_inv.get("output") if isinstance(r_inv.get("output"), list) else []
        prc_out = r_prc.get("output") if isinstance(r_prc.get("output"), dict) else {}
        opn_out = r_opn.get("output") if isinstance(r_opn.get("output"), list) else []
        return inv_out[:7], prc_out, opn_out, None
    except Exception as e:
        return None, None, None, f"한투 API 통신 오류: {e}"


# ---------------- 거시·기술적 지표·뉴스 ----------------
@st.cache_data(ttl=180)
def fetch_vix_bonds_and_fx():
    sym_map = {"NQ": "NQ=F", "VIX": "^VIX", "US10Y": "^TNX", "US3M": "^IRX", "TLT": "TLT", "HYG": "HYG", "USDKRW": "USDKRW=X"}
    out = {k: None for k in sym_map}
    try:
        raw = yf.download(list(sym_map.values()), period="10d", interval="1d", group_by="ticker", threads=True, progress=False)
    except Exception:
        raw = None

    for k, sym in sym_map.items():
        cl = pd.Series(dtype=float)
        if raw is not None and not raw.empty:
            try:
                if isinstance(raw.columns, pd.MultiIndex):
                    if ("Close", sym) in raw.columns:
                        cl = raw[("Close", sym)].dropna()
                    elif (sym, "Close") in raw.columns:
                        cl = raw[(sym, "Close")].dropna()
                elif "Close" in raw.columns:
                    cl = raw["Close"].dropna()
            except Exception:
                cl = pd.Series(dtype=float)
        if len(cl) < 1:
            try:
                h = yf.Ticker(sym).history(period="10d", interval="1d")
                if h is not None and not h.empty and "Close" in h.columns:
                    cl = h["Close"].dropna()
            except Exception:
                pass
        if len(cl) >= 1:
            last_v = float(cl.iloc[-1])
            prev_v = float(cl.iloc[-2]) if len(cl) >= 2 else last_v
            chg_v = last_v - prev_v
            out[k] = {"val": last_v, "chg": chg_v, "pct": (chg_v / prev_v * 100) if prev_v else 0.0}

    out["spread_10y_3m"] = (out["US10Y"]["val"] - out["US3M"]["val"]) if (out.get("US10Y") and out.get("US3M")) else None
    return out


@st.cache_data(ttl=180)
def fetch_vix_history(period: str = "6mo") -> pd.Series:
    try:
        h = yf.Ticker("^VIX").history(period=period, interval="1d")
        if h is not None and not h.empty and "Close" in h.columns:
            return h["Close"].dropna()
    except Exception:
        pass
    return pd.Series(dtype=float)


def _rating_from_score(score: int) -> tuple[str, str]:
    if score < 25:
        return "EXTREME FEAR", "#dc2626"
    if score < 45:
        return "FEAR", "#ea580c"
    if score <= 55:
        return "NEUTRAL", "#475569"
    if score <= 75:
        return "GREED", "#65a30d"
    return "EXTREME GREED", "#16a34a"


@st.cache_data(ttl=300)
def fetch_cnn_fear_and_greed(vix_val: float | None = None, vix_series: pd.Series | None = None) -> dict:
    hdrs = {
        "User-Agent": UA_DESKTOP, "Accept": "application/json, text/plain, */*",
        "Origin": "https://edition.cnn.com", "Referer": "https://edition.cnn.com/markets/fear-and-greed",
    }
    today_ny = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    for url in (
        f"https://production.dataviz.cnn.io/index/fearandgreed/graphdata/{today_ny}",
        "https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
    ):
        data = _safe_json(_http_get(url, headers=hdrs, timeout=4.0))
        if isinstance(data, dict):
            fg = data.get("fear_and_greed") or {}
            if isinstance(fg, dict) and fg.get("score") is not None:
                sc = max(0, min(100, int(round(float(fg["score"])))))
                _, col = _rating_from_score(sc)
                pc = fg.get("previous_close")
                return {"score": sc, "rating": str(fg.get("rating") or _rating_from_score(sc)[0]).upper(), "color": col, "prev_close": f"{float(pc):.0f}" if pc is not None else "-", "source": "CNN Business"}

    sc = 50
    if vix_val is not None:
        base = 100.0 - ((vix_val - 11.0) / 26.0) * 85.0
        if vix_series is not None and len(vix_series) >= 20:
            ma20 = float(vix_series.tail(20).mean())
            base += ((ma20 - vix_val) / max(ma20, 1.0)) * 25.0
        sc = int(max(0, min(100, round(base))))
    r_txt, col = _rating_from_score(sc)
    return {"score": sc, "rating": r_txt, "color": col, "prev_close": "-", "source": "VIX 추정 폴백"}


def compute_stoch_rsi(close: pd.Series, rsi_len=14, stoch_len=14, smooth_k=3) -> float:
    cl = close.dropna()
    if len(cl) < 5:
        return 50.0
    delta = cl.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / rsi_len, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / rsi_len, adjust=False).mean()
    rsi = (100 - (100 / (1 + gain / loss.replace(0, np.nan)))).fillna(50.0)
    r_min, r_max = rsi.rolling(stoch_len, min_periods=2).min(), rsi.rolling(stoch_len, min_periods=2).max()
    stoch = ((rsi - r_min) / (r_max - r_min).replace(0, np.nan)) * 100.0
    val = stoch.rolling(smooth_k, min_periods=1).mean().iloc[-1]
    return float(val) if _is_valid_num(val) else 50.0


def build_technical_signals(close: pd.Series, ma20: float, ma60: float, low_52w: float, hist_df: pd.DataFrame | None = None):
    cl = close.dropna()
    curr = float(cl.iloc[-1])
    ma20 = float(ma20) if (_is_valid_num(ma20) and float(ma20) > 0) else float(cl.tail(20).mean())
    ma60 = float(ma60) if (_is_valid_num(ma60) and float(ma60) > 0) else float(cl.tail(60).mean())
    low_52w = float(low_52w) if (_is_valid_num(low_52w) and float(low_52w) > 0) else float(cl.min())

    roll20 = cl.rolling(20, min_periods=2)
    m20_s = roll20.mean().fillna(ma20)
    s20_s = roll20.std(ddof=0).fillna(curr * 0.025)
    bb_mid = float(m20_s.iloc[-1])
    bb_std = float(s20_s.iloc[-1]) if float(s20_s.iloc[-1]) > 0 else curr * 0.025
    z_score = ((curr - bb_mid) / bb_std) if bb_std > 1e-9 else 0.0
    stoch_rsi = compute_stoch_rsi(cl)

    atr14 = curr * 0.025
    vol_ratio = 1.0
    if hist_df is not None and not hist_df.empty and {"High", "Low", "Close"}.issubset(hist_df.columns):
        h_s = hist_df["High"].astype(float)
        l_s = hist_df["Low"].astype(float)
        c_prev = hist_df["Close"].astype(float).shift(1)
        tr = pd.concat([(h_s - l_s).abs(), (h_s - c_prev).abs(), (l_s - c_prev).abs()], axis=1).max(axis=1)
        atr_val = float(tr.rolling(14, min_periods=1).mean().iloc[-1])
        if _is_valid_num(atr_val) and atr_val > 0:
            atr14 = atr_val
        if "Volume" in hist_df.columns:
            v_s = hist_df["Volume"].astype(float)
            v20 = float(v_s.tail(20).mean())
            v_last = float(v_s.iloc[-1])
            if v20 > 0 and v_last > 0:
                vol_ratio = v_last / v20

    atr_pct = (atr14 / curr * 100.0) if curr > 0 else 2.5

    buy_1 = min(curr * 0.985, max(bb_mid - 2.0 * bb_std, 0.0) * 1.015) if curr > max(bb_mid - 2.0 * bb_std, 0.0) else curr * 0.985
    buy_2 = min(ma20 * 0.985, max(bb_mid - 2.0 * bb_std, 0.0))
    raw_buy3 = min(ma60 * 0.98, max(bb_mid - 2.0 * bb_std, 0.0) * 0.96)
    buy_3 = max(raw_buy3, low_52w * 1.01) if low_52w < buy_2 else buy_2 * 0.96

    sell_1 = max(curr * 1.03, bb_mid * 1.02)
    sell_2 = max((bb_mid + 2.0 * bb_std) * 0.99, curr * 1.06)
    sell_3 = (bb_mid + 2.0 * bb_std) * 1.03
    stop_ref = min(min(ma60 * 0.95, buy_3 * 0.96), curr * 0.93)

    if z_score <= -1.6 or stoch_rsi <= 22:
        sig_t, sig_d = ("과매도 눌림목 · 분할 매집 우위", "볼린저 하단 및 오실레이터 과매도권 근접 구간입니다. 중장기 관점의 1~2차 분할 매수로 접근하기 유리합니다.")
    elif z_score >= 1.8 or stoch_rsi >= 82:
        sig_t, sig_d = ("단기 과열 · 추격 자제 및 비중 조절", "볼린저 상단 접근 및 단기 과열 신호 구간입니다. 추격 매수보다 눌림목 대기 또는 일부 차익실현이 유리합니다.")
    else:
        sig_t, sig_d = ("중장기 추세·지지 확인 구간", "20일선·60일선 지지와 펀더멘털을 점검하는 구간입니다. 지지선 안착 시 분할 매집, 상단 밴드 접근 시 단계적 대응을 권고합니다.")

    return {
        "bb_upper": bb_mid + 2.0 * bb_std, "bb_mid": bb_mid, "bb_lower": max(bb_mid - 2.0 * bb_std, 0.0),
        "bb_upper_s": m20_s + 2.0 * s20_s, "bb_lower_s": m20_s - 2.0 * s20_s,
        "z_score": z_score, "stoch_rsi": stoch_rsi,
        "atr14": atr14, "atr_pct": atr_pct, "vol_ratio": vol_ratio,
        "buy_1": buy_1, "buy_2": buy_2, "buy_3": buy_3,
        "sell_1": sell_1, "sell_2": sell_2, "sell_3": sell_3, "stop_ref": stop_ref,
        "signal_title": sig_t, "signal_desc": sig_d,
    }


@st.cache_data(ttl=900)
def fetch_finnhub_recommendations(ticker: str, finnhub_key: str) -> list[dict]:
    k = (finnhub_key or "").strip()
    if not k or ticker.endswith((".KS", ".KQ")):
        return []
    data = _safe_json(_http_get(f"https://finnhub.io/api/v1/stock/recommendation?symbol={quote(ticker)}&token={quote(k)}", timeout=3.5))
    return [x for x in data[:6] if isinstance(x, dict)] if isinstance(data, list) else []


@st.cache_data(ttl=900)
def fetch_finnhub_price_target(ticker: str, finnhub_key: str) -> dict:
    k = (finnhub_key or "").strip()
    if not k or ticker.endswith((".KS", ".KQ")):
        return {}
    data = _safe_json(_http_get(f"https://finnhub.io/api/v1/stock/price-target?symbol={quote(ticker)}&token={quote(k)}", timeout=3.5))
    return data if isinstance(data, dict) else {}


@st.cache_data(ttl=86400)
def translate_en_to_ko(text: str) -> str:
    clean = _clean_display_text(text, "")
    if not clean or re.search(r"[가-힣]", clean):
        return clean
    data = _safe_json(
        _http_get(
            f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ko&dt=t&q={quote(clean)}",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=2.5,
        )
    )
    if isinstance(data, list) and data and isinstance(data[0], list):
        tr = "".join(str(c[0]) for c in data[0] if isinstance(c, list) and c and c[0]).strip()
        if tr and not _has_corrupt_text(tr):
            return tr
    return clean


def _format_kst_age(pub_dt: datetime, ref_dt: datetime) -> str:
    sec = max(0.0, (ref_dt - pub_dt).total_seconds())
    hrs = int(sec // 3600)
    if hrs < 1:
        return f"{pub_dt.strftime('%m-%d %H:%M')} ({max(1, int(sec // 60))}분 전)"
    if hrs < 24:
        return f"{pub_dt.strftime('%m-%d %H:%M')} ({hrs}시간 전)"
    return f"{pub_dt.strftime('%m-%d %H:%M')} ({int(sec // 86400)}일 전)"


@st.cache_data(ttl=900)
def fetch_google_news_rss_items(query: str, lang: str = "ko", limit: int = 16, max_age_days: int = 3) -> list[dict]:
    ref_dt = now_kst()
    cutoff = ref_dt - timedelta(days=max_age_days, hours=6)
    q_full = query if "when:" in query else f"{query} when:{max_age_days}d"
    url = (
        f"https://news.google.com/rss/search?q={quote(q_full)}&hl=ko&gl=KR&ceid=KR:ko"
        if lang == "ko"
        else f"https://news.google.com/rss/search?q={quote(q_full)}&hl=en-US&gl=US&ceid=US:en"
    )
    resp = _http_get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=3.0)
    if not resp or resp.status_code != 200 or not resp.content:
        return []
    try:
        root = ET.fromstring(resp.content)
    except Exception:
        return []
    out = []
    for item in root.findall(".//item"):
        t = _clean_display_text((item.findtext("title") or "").strip(), "")
        pr = (item.findtext("pubDate") or "").strip()
        lk = _sanitize_url(item.findtext("link") or "")
        if not t or not pr:
            continue
        try:
            pdt = parsedate_to_datetime(pr).astimezone(KST_TZ)
        except Exception:
            continue
        if pdt < cutoff or pdt > ref_dt + timedelta(hours=3):
            continue
        src_el = item.find("source")
        raw_src = src_el.text.strip() if (src_el is not None and src_el.text) else ("Google News KR" if lang == "ko" else "Google News US")
        out.append({
            "title": t,
            "url": lk,
            "source": _clean_display_text(raw_src, "Google News"),
            "is_foreign": lang != "ko",
            "pub_ts": pdt.timestamp(),
            "pub_date": _format_kst_age(pdt, ref_dt),
        })
        if len(out) >= limit:
            break
    return out


@st.cache_data(ttl=600)
def fetch_finnhub_news_items(ticker: str, finnhub_key: str, limit: int = 24, max_age_days: int = 3) -> list[dict]:
    k = (finnhub_key or "").strip()
    if not k or ticker.endswith((".KS", ".KQ")):
        return []
    ref_dt = now_kst()
    cutoff = ref_dt - timedelta(days=max_age_days, hours=6)
    data = _safe_json(
        _http_get(
            f"https://finnhub.io/api/v1/company-news?symbol={quote(ticker)}"
            f"&from={(ref_dt - timedelta(days=max_age_days + 1)).strftime('%Y-%m-%d')}"
            f"&to={ref_dt.strftime('%Y-%m-%d')}&token={quote(k)}",
            timeout=3.5,
        )
    )
    if not isinstance(data, list):
        return []
    out = []
    for item in data:
        if not isinstance(item, dict):
            continue
        hl = _clean_display_text(str(item.get("headline") or "").strip(), "")
        ts = item.get("datetime")
        lk = _sanitize_url(str(item.get("url") or ""))
        if not hl or not ts:
            continue
        try:
            pdt = datetime.fromtimestamp(int(ts), KST_TZ)
        except Exception:
            continue
        if pdt < cutoff or pdt > ref_dt + timedelta(hours=3):
            continue
        out.append({
            "title": hl,
            "url": lk,
            "source": _clean_display_text(str(item.get("source") or "Finnhub").strip(), "Finnhub"),
            "is_foreign": not bool(re.search(r"[가-힣]", hl)),
            "pub_ts": pdt.timestamp(),
            "pub_date": _format_kst_age(pdt, ref_dt),
        })
        if len(out) >= limit:
            break
    return out


def collect_and_analyze_news(ticker: str, is_kr: bool, display_name: str, finnhub_key: str = "") -> dict:
    pos_kw = ["상승", "급등", "호재", "돌파", "신고가", "흑자", "실적 개선", "수주", "확대", "매수", "목표가 상향", "최대 실적", "성장", "반등", "강세", "기대감", "투자 유치", "배당", "자사주", "회복", "surge", "soar", "jump", "rally", "beat", "upgrade", "bullish", "record", "gain", "growth", "strong", "outperform", "boost", "expand", "profit", "buy", "optimism", "breakthrough", "deal", "rebound"]
    neg_kw = ["하락", "급락", "악재", "이탈", "신저가", "적자", "실적 부진", "감소", "축소", "리콜", "소송", "관세", "우려", "매도", "목표가 하향", "약세", "둔화", "리스크", "규제", "경고", "충격", "부담", "drop", "plunge", "fall", "miss", "downgrade", "bearish", "loss", "cut", "lawsuit", "tariff", "risk", "warn", "weak", "decline", "slump", "investigation", "probe", "delay", "sell", "pressure"]

    def _gather(days: int) -> list[dict]:
        tasks = []
        with ThreadPoolExecutor(max_workers=5) as ex:
            if is_kr:
                qb = (display_name or ticker.split(".")[0]).strip()
                for q_txt, lg, lim in [(f"{qb} 주가", "ko", 16), (f"{qb} 호재 실적 상승 수주", "ko", 14), (f"{qb} 악재 하락 우려 리스크", "ko", 14), (f"{qb} stock", "en", 8)]:
                    tasks.append(ex.submit(fetch_google_news_rss_items, q_txt, lg, lim, days))
            else:
                tasks.append(ex.submit(fetch_finnhub_news_items, ticker, finnhub_key, 24, days))
                for q_txt, lg, lim in [(f"{ticker} stock", "en", 16), (f"{ticker} stock surge growth upgrade", "en", 12), (f"{ticker} stock drop risk warning downgrade", "en", 12)]:
                    tasks.append(ex.submit(fetch_google_news_rss_items, q_txt, lg, lim, days))
                if display_name and re.search(r"[가-힣]", display_name):
                    tasks.append(ex.submit(fetch_google_news_rss_items, f"{display_name} 주가", "ko", 10, days))
            items = []
            for t in as_completed(tasks):
                try:
                    items.extend(t.result() or [])
                except Exception:
                    pass
        return items

    win = 3
    seen, deduped = set(), []
    for days_try in (3, 7):
        batch = _gather(days_try)
        if days_try == 7 and len(deduped) >= 16:
            break
        if days_try == 7:
            win = 7
        for it in sorted(batch, key=lambda x: x.get("pub_ts", 0), reverse=True):
            ct = _clean_display_text(re.sub(r"\s+-\s+[^-]+$", "", it["title"]).strip(), "")
            if not ct:
                continue
            ks = re.sub(r"\s+", " ", ct).lower()[:55]
            if ks and ks not in seen:
                seen.add(ks)
                deduped.append({**it, "title": ct})

    pos_b, neg_b, neu_b = [], [], []
    for it in deduped:
        low = it["title"].lower()
        ph = sum(1 for k in pos_kw if k in low)
        nh = sum(1 for k in neg_kw if k in low)
        cp = {**it, "p_hits": ph, "n_hits": nh}
        if ph > nh or (ph == nh and ph > 0):
            pos_b.append(cp)
        elif nh > ph:
            neg_b.append(cp)
        else:
            neu_b.append(cp)

    pos_b.sort(key=lambda x: (x["p_hits"], x.get("pub_ts", 0)), reverse=True)
    neg_b.sort(key=lambda x: (x["n_hits"], x.get("pub_ts", 0)), reverse=True)
    neu_b.sort(key=lambda x: x.get("pub_ts", 0), reverse=True)
    while len(pos_b) < 10 and neu_b:
        pos_b.append({**neu_b.pop(0), "fallback_tag": "최신 동향"})
    while len(neg_b) < 10 and neu_b:
        neg_b.append({**neu_b.pop(0), "fallback_tag": "체크 변수"})

    pos_f, neg_f = pos_b[:10], neg_b[:10]
    with ThreadPoolExecutor(max_workers=6) as ex:
        tr_map = {}
        for it in pos_f + neg_f:
            if it.get("is_foreign") and not re.search(r"[가-힣]", it["title"]):
                tr_map[id(it)] = ex.submit(translate_en_to_ko, it["title"])
        for it in pos_f + neg_f:
            fut = tr_map.get(id(it))
            if fut:
                try:
                    it["ko_title"] = _clean_display_text(fut.result(), it["title"])
                except Exception:
                    it["ko_title"] = it["title"]
            else:
                it["ko_title"] = it["title"]

    pc_n = sum(1 for x in pos_f if x.get("p_hits", 0) > 0)
    nc_n = sum(1 for x in neg_f if x.get("n_hits", 0) > 0)
    pw = sum(max(1, x.get("p_hits", 0)) for x in pos_f)
    nw = sum(max(1, x.get("n_hits", 0)) for x in neg_f)

    if pc_n > nc_n or (pc_n == nc_n and pw > nw + 1):
        dom = f"긍정(호재) 우세 · 최근 {win}일"
        sline = f"최근 {win}일 보도에서는 <b>긍정(호재) 요인이 주가에 더 우세</b>합니다 (호재 {pc_n}건 vs 악재 {nc_n}건). 반등 모멘텀과 실적·수급 개선 기대가 경계 요인을 앞서고 있습니다."
    elif nc_n > pc_n or (pc_n == nc_n and nw > pw + 1):
        dom = f"부정(악재) 우세 · 최근 {win}일"
        sline = f"최근 {win}일 보도에서는 <b>부정(악재·리스크) 요인이 주가에 더 우세</b>합니다 (악재 {nc_n}건 vs 호재 {pc_n}건). 가격·업황 경계감이 상단을 누르고 있어 지지선 확인 후 보수적 대응이 유리합니다."
    else:
        dom = f"호재 · 악재 혼조 · 최근 {win}일"
        sline = f"최근 {win}일 보도에서는 <b>호재와 악재 재료가 팽팽하게 맞서는 혼조 국면</b>입니다 (호재 {pc_n}건 vs 악재 {nc_n}건). 뉴스 추격보다 이평선·수급 확인 후 대응이 적절합니다."

    return {"pos": pos_f, "neg": neg_f, "dominant": dom, "summary_line": sline, "window_days": win}


@st.cache_data(ttl=900)
def fetch_global_ib_reports(ticker: str, display_name: str, is_kr: bool) -> list[dict]:
    if is_kr:
        combined = (
            fetch_google_news_rss_items(f'"{display_name}" (모건스탠리 OR 골드만삭스 OR JP모건 OR 씨티 OR UBS OR 노무라 OR CLSA OR 맥쿼리 OR BofA) when:30d', lang="ko", limit=8, max_age_days=30)
            + fetch_google_news_rss_items(f'"{display_name}" (Morgan Stanley OR Goldman Sachs OR JPMorgan OR Citi OR UBS OR Nomura OR CLSA OR Macquarie) when:30d', lang="en", limit=6, max_age_days=30)
        )
        if display_name:
            combined = [it for it in combined if display_name.lower() in (it.get("title") or "").lower()]
    else:
        combined = fetch_google_news_rss_items(
            f"{ticker} (Morgan Stanley OR Goldman Sachs OR JPMorgan OR Citi OR UBS OR Bank of America OR Barclays OR Jefferies OR Wedbush OR Bernstein) (price target OR rating OR upgrade OR downgrade) when:21d",
            lang="en", limit=10, max_age_days=21,
        )
    seen, out = set(), []
    for it in sorted(combined, key=lambda x: x.get("pub_ts", 0), reverse=True):
        ct = _clean_display_text(re.sub(r"\s+-\s+[^-]+$", "", it["title"]).strip(), "")
        if not ct:
            continue
        k = ct.lower()[:50]
        if k and k not in seen:
            seen.add(k)
            out.append({
                "매체/기관": _clean_display_text(it.get("source"), "Global IB"),
                "해외 IB 컨센서스": translate_en_to_ko(ct) if it.get("is_foreign") else ct,
                "원문": ct if it.get("is_foreign") else "-",
                "시점": it.get("pub_date") or "-",
            })
        if len(out) >= 8:
            break
    return out


# ---------------- 메인 데이터 조회 & 가격 동기화 ----------------
@st.cache_data(ttl=90)
def fetch_real_market_data(ticker: str, display_query: str, finnhub_key: str = ""):
    is_kr = ticker.endswith((".KS", ".KQ"))
    code = ticker.split(".")[0] if is_kr else ""
    tk = yf.Ticker(ticker)
    hist = pd.DataFrame()
    naver_fund = {}

    if is_kr and len(code) == 6 and code[0].isdigit():
        with ThreadPoolExecutor(max_workers=2) as ex:
            fh = ex.submit(fetch_naver_kr_history, code, 160)
            ff = ex.submit(fetch_naver_kr_fundamentals, code)
            hist = fh.result()
            naver_fund = ff.result()

    if hist.empty:
        try:
            hist = tk.history(period="6mo")
            if (hist is None or hist.empty) and ticker.endswith(".KS"):
                ticker = ticker.replace(".KS", ".KQ")
                tk = yf.Ticker(ticker)
                hist = tk.history(period="6mo")
        except Exception:
            hist = pd.DataFrame()

    if hist is None or hist.empty or "Close" not in hist.columns:
        return None
    hist = hist.dropna(subset=["Close"]).copy()
    if hist.empty:
        return None

    try:
        info = tk.info or {}
        if not isinstance(info, dict):
            info = {}
    except Exception:
        info = {}

    if not is_kr:
        if not info.get("targetMeanPrice"):
            fh_pt = fetch_finnhub_price_target(ticker, finnhub_key)
            if fh_pt:
                info.update({"targetMeanPrice": fh_pt.get("targetMean"), "targetHighPrice": fh_pt.get("targetHigh"), "targetLowPrice": fh_pt.get("targetLow")})
        if not info.get("recommendationKey"):
            recs = fetch_finnhub_recommendations(ticker, finnhub_key)
            if recs:
                r0 = recs[0]
                b = int(r0.get("strongBuy") or 0) + int(r0.get("buy") or 0)
                h = int(r0.get("hold") or 0)
                s = int(r0.get("sell") or 0) + int(r0.get("strongSell") or 0)
                if b + h + s > 0:
                    info["numberOfAnalystOpinions"] = b + h + s
                    info["recommendationKey"] = "BUY" if b >= max(h, s) else ("HOLD" if h >= s else "SELL")

    close = hist["Close"].astype(float)
    curr_price = float(close.iloc[-1])
    prev_price = float(close.iloc[-2]) if len(close) >= 2 else curr_price
    chg = curr_price - prev_price
    chg_pct = (chg / prev_price * 100) if prev_price else 0.0

    if is_kr and naver_fund.get("price"):
        curr_price = float(naver_fund["price"])
        if naver_fund.get("chg") is not None:
            chg = float(naver_fund["chg"])
        if naver_fund.get("chg_pct") is not None:
            chg_pct = float(naver_fund["chg_pct"])
        close.iloc[-1] = curr_price
        hist.loc[hist.index[-1], "Close"] = curr_price

    ma20_s = close.rolling(20, min_periods=1).mean()
    ma60_s = close.rolling(60, min_periods=1).mean()
    ma20, ma60 = float(ma20_s.iloc[-1]), float(ma60_s.iloc[-1])
    high_52w = float(_safe_float(naver_fund.get("high_52w")) or _safe_float(info.get("fiftyTwoWeekHigh")) or float(hist["High"].max() if "High" in hist.columns and not hist["High"].dropna().empty else curr_price))
    low_52w = float(_safe_float(naver_fund.get("low_52w")) or _safe_float(info.get("fiftyTwoWeekLow")) or float(hist["Low"].min() if "Low" in hist.columns and not hist["Low"].dropna().empty else curr_price))

    ext_est = None
    if not is_kr:
        kst_dt = now_kst()
        post_p, pre_p, reg_p = _safe_float(info.get("postMarketPrice")), _safe_float(info.get("preMarketPrice")), _safe_float(info.get("regularMarketPrice"))
        intra_last = None
        try:
            intra = tk.history(period="2d", interval="5m", prepost=True)
            if intra is not None and not intra.empty and "Close" in intra.columns:
                cl = intra["Close"].dropna()
                if len(cl) >= 1:
                    intra_last = float(cl.iloc[-1])
        except Exception:
            pass
        night = (kst_dt.hour >= 17) or (kst_dt.hour < 9)
        pairs = (
            [(pre_p, "해외 프리 추정"), (post_p, "해외 장후 추정"), (intra_last, "해외 실시간 추정")]
            if night
            else [(post_p, "애프터마켓 추정"), (pre_p, "프리마켓 추정"), (reg_p, "실시간 추정"), (intra_last, "장외 추정")]
        )
        cp, lbl = next(((p, l) for p, l in pairs if p and abs(p - curr_price) > 1e-6), (None, ""))
        if cp is not None and curr_price > 0:
            ext_est = {"label": lbl, "price": cp, "diff": cp - curr_price, "pct": ((cp - curr_price) / curr_price) * 100.0}

    resolved_name = (
        _resolve_etf_display_name(ticker, [naver_fund.get("name"), display_query], fallback=display_query or ticker)
        if is_kr
        else _clean_display_text(info.get("shortName") or info.get("longName") or display_query, ticker)
    )
    q_name = _clean_display_text(naver_fund.get("name"), display_query or resolved_name)

    with ThreadPoolExecutor(max_workers=2) as ex:
        f_news = ex.submit(collect_and_analyze_news, ticker, is_kr, q_name, finnhub_key)
        f_gib = ex.submit(fetch_global_ib_reports, ticker, q_name, is_kr)
        news_bundle = f_news.result()
        global_ib_reports = f_gib.result()

    return {
        "ticker": ticker, "is_kr": is_kr, "name": resolved_name,
        "sector": _clean_display_text(info.get("sector"), "국내 주식 · KRX" if is_kr else "Global Equity"),
        "currency": "KRW" if is_kr else (info.get("currency") or "USD"),
        "price": curr_price, "chg": chg, "chg_pct": chg_pct, "ext_est": ext_est,
        "_info": info, "_naver_fund": naver_fund,
        "ma20": ma20, "ma60": ma60, "ma20_series": ma20_s, "ma60_series": ma60_s,
        "high_52w": high_52w, "low_52w": low_52w,
        "per": naver_fund.get("per") if is_kr and naver_fund.get("per") is not None else info.get("trailingPE"),
        "forward_per": naver_fund.get("est_per") if is_kr and naver_fund.get("est_per") is not None else info.get("forwardPE"),
        "pbr": naver_fund.get("pbr") if is_kr and naver_fund.get("pbr") is not None else info.get("priceToBook"),
        "target_mean": info.get("targetMeanPrice"),
        "hist": hist,
        "news_bundle": news_bundle,
        "global_ib_reports": global_ib_reports,
        "tech": build_technical_signals(close, ma20, ma60, low_52w, hist),
    }


def _sync_kr_market_price(market_data: dict, kis_price: dict | None, naver_fund: dict, kst_dt: datetime) -> str:
    if not market_data["is_kr"]:
        return ""
    closed = is_kr_market_closed(kst_dt, naver_fund)
    kis_curr = _safe_float(kis_price.get("stck_prpr")) if isinstance(kis_price, dict) else None
    kis_chg = _safe_signed_float(kis_price.get("prdy_vrss")) if isinstance(kis_price, dict) else None
    kis_rate = _safe_signed_float(kis_price.get("prdy_ctrt")) if isinstance(kis_price, dict) else None

    cl = market_data["hist"]["Close"].astype(float)
    last_c = float(cl.iloc[-1]) if len(cl) >= 1 else None
    prev_c = float(cl.iloc[-2]) if len(cl) >= 2 else last_c

    if kis_curr is not None:
        market_data["price"] = kis_curr
        if kis_chg is not None:
            market_data["chg"] = kis_chg
            market_data["chg_pct"] = kis_rate if kis_rate is not None else ((kis_chg / (kis_curr - kis_chg) * 100.0) if (kis_curr - kis_chg) > 0 else 0.0)
        elif prev_c and prev_c > 0:
            market_data["chg"] = kis_curr - prev_c
            market_data["chg_pct"] = (market_data["chg"] / prev_c) * 100.0
    elif closed and last_c is not None:
        market_data["price"] = last_c
        if prev_c and prev_c > 0:
            market_data["chg"] = last_c - prev_c
            market_data["chg_pct"] = (market_data["chg"] / prev_c) * 100.0
    elif naver_fund.get("price") is not None:
        market_data["price"] = float(naver_fund["price"])
        if naver_fund.get("chg") is not None:
            market_data["chg"] = float(naver_fund["chg"])
        if naver_fund.get("chg_pct") is not None:
            market_data["chg_pct"] = float(naver_fund["chg_pct"])

    if not market_data["hist"].empty:
        market_data["hist"].loc[market_data["hist"].index[-1], "Close"] = market_data["price"]
        cs = market_data["hist"]["Close"].astype(float)
        market_data["ma20_series"] = cs.rolling(20, min_periods=1).mean()
        market_data["ma60_series"] = cs.rolling(60, min_periods=1).mean()
        market_data["ma20"] = float(market_data["ma20_series"].iloc[-1])
        market_data["ma60"] = float(market_data["ma60_series"].iloc[-1])
        market_data["tech"] = build_technical_signals(cs, market_data["ma20"], market_data["ma60"], market_data["low_52w"], market_data["hist"])

    if not closed:
        return '<span class="live-dot-badge">장중 실시간</span>'
    dt_lbl = f" ({market_data['hist'].index[-1].strftime('%m/%d')})" if not market_data["hist"].empty else ""
    return f'<span class="closed-badge">장마감 종가{dt_lbl}</span>'


# ---------------- Quant v3.5: 정규화 스코어링 & 기여도 분해 엔진 ----------------
def compute_quant_scores(
    market_data: dict,
    vix_bonds: dict,
    kis_flow: list | None,
    per_val: float | None,
    pbr_val: float | None,
    horizon: str,
    fh_recs: list | None = None,
    kr_consensus: dict | None = None,
    frgn_rate: float | None = None,
):
    tech = market_data["tech"]
    hist = market_data.get("hist")
    price = float(market_data["price"])
    ma20 = float(market_data["ma20"])
    ma60 = float(market_data["ma60"])
    chg_pct = float(market_data["chg_pct"])
    z_val = float(tech["z_score"])
    srsi_val = float(tech["stoch_rsi"])
    atr_pct = float(tech.get("atr_pct") or 2.5)
    vol_ratio = float(tech.get("vol_ratio") or 1.0)
    is_kr = bool(market_data.get("is_kr"))

    clamp = lambda x: int(max(15, min(95, round(x))))

    flow_sc = 55.0
    vix_d = (vix_bonds or {}).get("VIX")
    vix_val = float(vix_d["val"]) if (vix_d and vix_d.get("val") is not None) else 18.0
    flow_sc += max(-10.0, min(10.0, (18.5 - vix_val) * 0.85))
    flow_sc += max(-8.0, min(8.0, -z_val * 3.2))
    flow_sc += max(-6.0, min(6.0, (50.0 - srsi_val) * 0.14))

    avg_vol_5d = 0.0
    if hist is not None and not hist.empty and "Volume" in hist.columns:
        vols = hist["Volume"].astype(float).tail(5)
        pos_vols = vols[vols > 0]
        if not pos_vols.empty:
            avg_vol_5d = float(pos_vols.mean())

    frgn_5d_list, inst_5d_list = [], []
    if kis_flow:
        for r in kis_flow[:5]:
            if isinstance(r, dict):
                fq = _safe_signed_float(r.get("frgn_ntby_qty"))
                oq = _safe_signed_float(r.get("orgn_ntby_qty"))
                if fq is not None:
                    frgn_5d_list.append(fq)
                if oq is not None:
                    inst_5d_list.append(oq)
    else:
        nt = (market_data.get("_naver_fund") or {}).get("naver_deal_trends") or []
        for r in nt[:5]:
            if isinstance(r, dict):
                fq = _safe_signed_float(r.get("foreignerPureBuyQuant") or r.get("frgnPureBuyQuant"))
                oq = _safe_signed_float(r.get("organPureBuyQuant") or r.get("orgnPureBuyQuant"))
                if fq is not None:
                    frgn_5d_list.append(fq)
                if oq is not None:
                    inst_5d_list.append(oq)

    frgn_vol_ratio_pct = None
    inst_vol_ratio_pct = None
    frgn_buy_days = sum(1 for x in frgn_5d_list if x > 0)
    flow_detail_txt = "해외·거래량 기반 수급 추정"

    if frgn_5d_list:
        f_sum = sum(frgn_5d_list)
        o_sum = sum(inst_5d_list) if inst_5d_list else 0.0
        n_days = max(1, len(frgn_5d_list))
        if avg_vol_5d > 0:
            frgn_vol_ratio_pct = (f_sum / (avg_vol_5d * n_days)) * 100.0
            inst_vol_ratio_pct = (o_sum / (avg_vol_5d * n_days)) * 100.0
            f_norm = math.tanh(frgn_vol_ratio_pct / 2.2) * 14.0
            i_norm = math.tanh(inst_vol_ratio_pct / 2.5) * 7.0
            streak_norm = ((frgn_buy_days / n_days) - 0.5) * 6.0
            ownership_mult = 1.15 if (_is_valid_num(frgn_rate) and float(frgn_rate) >= 20.0) else 1.0
            flow_sc += (f_norm * ownership_mult) + i_norm + streak_norm
            flow_detail_txt = f"외인5D 비중 {frgn_vol_ratio_pct:+.2f}% ({frgn_buy_days}/{n_days}일) · 기관 {inst_vol_ratio_pct:+.2f}%"
        else:
            flow_sc += 8.0 if f_sum > 0 else (-7.0 if f_sum < 0 else 0.0)
            flow_detail_txt = f"외인5D {f_sum:+,.0f}주 ({frgn_buy_days}/{n_days}일 순매수)"
    else:
        vol_z = math.tanh((vol_ratio - 1.0) * 1.5) * (4.0 if chg_pct >= 0 else -4.0)
        flow_sc += vol_z
        flow_detail_txt = f"상대거래량 {vol_ratio:.2f}x · VIX {vix_val:.1f}"

    ib_sc = 58.0
    upside_pct = None
    buy_ratio_pct = None
    analyst_n = 0

    if fh_recs:
        r0 = fh_recs[0]
        sb, b = int(r0.get("strongBuy") or 0), int(r0.get("buy") or 0)
        h = int(r0.get("hold") or 0)
        s, ss = int(r0.get("sell") or 0), int(r0.get("strongSell") or 0)
        analyst_n = sb + b + h + s + ss
        if analyst_n > 0:
            buy_ratio_pct = ((sb * 1.15 + b * 1.0 - s * 1.0 - ss * 1.15) / analyst_n) * 100.0
            ib_sc += max(-12.0, min(14.0, (buy_ratio_pct - 40.0) * 0.22))
    elif kr_consensus and kr_consensus.get("counts"):
        cnts = kr_consensus["counts"]
        sb, b = int(cnts.get("강력매수") or 0), int(cnts.get("매수") or 0)
        h = int(cnts.get("중립/보유") or 0)
        s = int(cnts.get("비중축소/매도") or 0)
        analyst_n = sb + b + h + s
        if analyst_n > 0:
            buy_ratio_pct = ((sb * 1.15 + b * 1.0 - s * 1.1) / analyst_n) * 100.0
            ib_sc += max(-12.0, min(14.0, (buy_ratio_pct - 40.0) * 0.22))

    t_mean = (kr_consensus or {}).get("target_mean") or market_data.get("target_mean")
    if t_mean and price > 0:
        upside_pct = (float(t_mean) / price - 1.0) * 100.0
        ib_sc += math.tanh(upside_pct / 22.0) * 15.0

    ib_detail_txt = (
        f"목표가 여력 {upside_pct:+.1f}%" if upside_pct is not None else "목표가 미집계"
    ) + (f" · 매수의견 {buy_ratio_pct:.0f}%({analyst_n}건)" if buy_ratio_pct is not None else "")

    macro_sc = 62.0
    y10 = float(vix_bonds["US10Y"]["val"]) if ((vix_bonds or {}).get("US10Y") and vix_bonds["US10Y"].get("val") is not None) else 4.2
    spr_10_3 = (vix_bonds or {}).get("spread_10y_3m")
    macro_sc += max(-9.0, min(9.0, (4.15 - y10) * 8.0))
    if _is_valid_num(spr_10_3):
        macro_sc += max(-5.0, min(5.0, float(spr_10_3) * 3.5))

    g60_pct = ((price / ma60 - 1.0) * 100.0) if ma60 > 0 else 0.0
    norm_trend_60 = g60_pct / max(atr_pct * 2.2, 2.0)
    macro_sc += math.tanh(norm_trend_60) * (15.0 if not is_kr else 12.0)
    macro_detail_txt = f"US10Y {y10:.2f}% · ATR보정 60D추세 {norm_trend_60:+.2f}σ"

    micro_sc = 62.0
    micro_parts = []
    if _is_valid_num(per_val) and float(per_val) > 0:
        pv = float(per_val)
        earnings_yield = 100.0 / pv
        ey_scale = 9.0 if not is_kr else 14.0
        micro_sc += math.tanh((earnings_yield - (4.2 if not is_kr else 6.5)) / 5.5) * ey_scale
        micro_parts.append(f"PER {pv:.1f}x(E/P {earnings_yield:.1f}%)")
    if _is_valid_num(pbr_val) and float(pbr_val) > 0:
        bv = float(pbr_val)
        pbr_ref = 4.5 if not is_kr else 1.5
        pbr_scale = 4.5 if not is_kr else 7.5
        micro_sc += max(-10.0, min(12.0, -math.log(bv / pbr_ref) * pbr_scale))
        micro_parts.append(f"PBR {bv:.2f}x")
    micro_detail_txt = " · ".join(micro_parts) if micro_parts else "밸류에이션 중립(ETF/우선주 등)"

    sc = {
        "flow": clamp(flow_sc),
        "ib": clamp(ib_sc),
        "macro": clamp(macro_sc),
        "micro": clamp(micro_sc),
    }

    if is_kr:
        w_map = {
            "중기": (0.25, 0.25, 0.25, 0.25),
            "장기": (0.15, 0.30, 0.20, 0.35),
        }
    else:
        w_map = {
            "중기": (0.20, 0.25, 0.35, 0.20),
            "장기": (0.15, 0.25, 0.35, 0.25),
        }
    w = w_map.get(horizon[:2], (0.15, 0.30, 0.20, 0.35))

    keys_order = ("flow", "ib", "macro", "micro")
    labels_order = ("수급·변동성", "컨센서스", "거시·추세", "미시 밸류")
    weighted_pts = {k: round(sc[k] * w[i], 1) for i, k in enumerate(keys_order)}
    net_contrib = {k: round((sc[k] - 50) * w[i], 1) for i, k in enumerate(keys_order)}
    raw_total = sum(sc[k] * w[i] for i, k in enumerate(keys_order))
    total = clamp(raw_total)
    total_net_from_50 = round(total - 50.0, 1)

    ranked_factors = sorted(
        [(labels_order[i], keys_order[i], sc[keys_order[i]], weighted_pts[keys_order[i]], net_contrib[keys_order[i]]) for i in range(4)],
        key=lambda x: x[4],
        reverse=True,
    )
    top_driver = ranked_factors[0]

    stance = (
        "중장기 적극 매집 우위" if total >= 76
        else ("중장기 분할 매수 · 눌림목 유효" if total >= 65
        else ("중립 · 추세·지지 확인" if total >= 52
        else "보수적 관망 · 비중 조절"))
    )

    quant_meta = {
        "weights": w,
        "weighted_pts": weighted_pts,
        "net_contrib": net_contrib,
        "total_net_from_50": total_net_from_50,
        "top_driver": top_driver,
        "flow_sub": flow_detail_txt,
        "ib_sub": ib_detail_txt,
        "macro_sub": macro_detail_txt,
        "micro_sub": micro_detail_txt,
        "frgn_vol_ratio_pct": frgn_vol_ratio_pct,
        "inst_vol_ratio_pct": inst_vol_ratio_pct,
        "atr_pct": atr_pct,
        "vol_ratio": vol_ratio,
        "upside_pct": upside_pct,
        "g60_pct": g60_pct,
        "norm_trend_60": norm_trend_60,
        "y10": y10,
        "vix_val": vix_val,
    }

    stop_str = f"{tech['stop_ref']:,.0f}원" if market_data.get("is_kr") else f"${tech['stop_ref']:,.2f}"
    g20 = (price / ma20 - 1) * 100 if ma20 > 0 else 0.0

    pos = [
        f"단기({g20:+.1f}%)와 중기({g60_pct:+.1f}%) 추세선 위에 모두 올라서며 변동성 보정 추세 강도({norm_trend_60:+.2f}σ)가 양호합니다."
        if (g20 >= 0 and g60_pct >= 0)
        else (f"단기 추세선(20일선)을 {g20:.1f}% 웃돌며 최근 조정을 딛고 반등 흐름에 올라탔습니다." if g20 >= 0 else "단기 낙폭 확대로 중장기 분할 매집 매력이 커진 가격대입니다.")
    ]
    if frgn_vol_ratio_pct is not None and frgn_vol_ratio_pct > 0.4:
        pos.append(f"최근 5일 거래량 대비 외국인 순매수 비중이 {frgn_vol_ratio_pct:+.2f}%로 실질 수급 유입 강도가 뒷받침됩니다.")
    elif sc["micro"] >= 72 and sc["ib"] >= 72:
        pos.append("이익수익률(E/P) 기반 저평가 매력과 증권가 목표가 여력이 동시에 확보되어 있습니다.")
    elif sc["macro"] >= 72 and not is_kr:
        pos.append("글로벌 AI·빅테크 추세와 모멘텀 점수가 견조해 중장기 추세 추종 관점이 유효합니다.")
    elif sc["micro"] >= 72:
        pos.append("밸류에이션 정규화 점수가 높아 하방 경직성과 저점 반발 매수세가 유입되기 좋은 구간입니다.")
    else:
        pos.append(f"Quant v3.5 종합 {total}점(최대 견인: {top_driver[0]} {top_driver[4]:+.1f}pt)으로 '{stance}' 관점의 분할 대응이 유효합니다.")

    neg = [
        f"단기 과열 신호(Z-Score {z_val:+.2f}σ, StochRSI {srsi_val:.0f})가 포착되어 일시적 숨고르기 매물이 출회될 수 있습니다."
        if (srsi_val >= 80 or z_val >= 1.6)
        else (f"일일 변동률({chg_pct:+.1f}%)이 평균 일변동폭(ATR {atr_pct:.1f}%) 대비 크게 확대되어 추격 매수보다 눌림목 확인이 유리합니다." if abs(chg_pct) >= atr_pct * 1.4 else "뚜렷한 방향성 탐색 구간으로 장중 변동폭 확대에 유의해야 합니다.")
    ]
    if frgn_vol_ratio_pct is not None and frgn_vol_ratio_pct < -0.4:
        neg.append(f"최근 5일 거래량 대비 외국인 순매도 비중({frgn_vol_ratio_pct:+.2f}%)이 출회 중이므로 수급 진정 확인 후 접근해야 합니다.")
    else:
        neg.append(f"돌발 악재로 핵심 지지선({stop_str})이 무너지면 추세 전환 위험이 커지므로 비중 관리가 필요합니다.")

    return sc, total, stance, " ".join(pos), " ".join(neg), quant_meta


def build_mid_long_term_view(
    market_data: dict,
    q_scores: dict,
    total_score: int,
    quant_meta: dict,
    fmt: str,
    unit: str,
) -> dict:
    tech = market_data["tech"]
    ma60 = float(market_data["ma60"])
    g60 = float(quant_meta.get("g60_pct") or 0.0)
    norm_60 = float(quant_meta.get("norm_trend_60") or 0.0)
    upside = quant_meta.get("upside_pct")
    frgn_r = quant_meta.get("frgn_vol_ratio_pct")
    inst_r = quant_meta.get("inst_vol_ratio_pct")
    y10 = float(quant_meta.get("y10") or 4.2)
    vix_v = float(quant_meta.get("vix_val") or 18.0)

    if market_data.get("is_kr"):
        long_composite = int(round(q_scores["ib"] * 0.35 + q_scores["micro"] * 0.35 + q_scores["macro"] * 0.15 + q_scores["flow"] * 0.15))
    else:
        long_composite = int(round(q_scores["macro"] * 0.35 + q_scores["ib"] * 0.25 + q_scores["micro"] * 0.20 + q_scores["flow"] * 0.20))

    if long_composite >= 72 and g60 >= -3.0:
        stance_badge = "중장기 비중 확대·적립 유효"
    elif long_composite >= 58 or (q_scores["micro"] >= 70 and g60 < -5.0):
        stance_badge = "중장기 분할 매집·눌림 활용"
    elif g60 < -10.0 and q_scores["ib"] < 55:
        stance_badge = "중장기 추세 회복 확인 우선"
    else:
        stance_badge = "중장기 균형 비중·선별 접근"

    trend_desc = (
        f"60일선 대비 괴리율은 <b>{g60:+.1f}%</b> (ATR 보정 <b>{norm_60:+.2f}σ</b>)이며, "
        f"컨센서스 <b>{q_scores['ib']}점</b> · 미시 밸류 <b>{q_scores['micro']}점</b>입니다. "
    )
    if upside is not None:
        trend_desc += f"평균 목표가 대비 괴리 여력은 <b>{upside:+.1f}%</b>로 "
        trend_desc += "중장기 리레이팅·상방 여력이 열려 있는 편입니다." if upside >= 10 else ("목표가 수준에 근접해 있어 실적·이익 성장 확인이 중요합니다." if upside >= -3 else "현재가가 목표가를 상회 중이므로 추격보다 실적 상향 여부를 점검해야 합니다.")
    else:
        trend_desc += "밸류에이션·추세 균형을 기준으로 중장기 적립 페이스를 조절하는 구간입니다."

    macro_desc = f"거시·추세 점수는 <b>{q_scores['macro']}점</b>(미 10년물 <b>{y10:.2f}%</b>, VIX <b>{vix_v:.1f}</b>), 수급 점수는 <b>{q_scores['flow']}점</b>입니다. "
    if frgn_r is not None:
        inst_part = f", 기관 {inst_r:+.2f}%" if inst_r is not None else ""
        macro_desc += f"최근 5일 거래량 대비 외인 순매수 비중(<b>{frgn_r:+.2f}%</b>{inst_part})이 중기 추세의 지속성을 가늠하는 핵심 지표입니다."
    else:
        macro_desc += "금리 변동성과 변동성 지수(VIX) 안정 여부가 중장기 멀티플(PER/PBR)에 영향을 줍니다."

    m60_str = f"{ma60:{fmt}}{unit}"
    buy2_str = f"{tech['buy_2']:{fmt}}{unit}"
    stop_str = f"{tech['stop_ref']:{fmt}}{unit}"
    plan_desc = (
        f"• <b>3~6개월(중기):</b> 60일선(<b>{m60_str}</b>) 지지 여부와 2차 매수가(<b>{buy2_str}</b>) 부근 분할 매수를 병행하고, "
        f"과열 구간 도달 시 일부 차익실현으로 현금·비중을 탄력 운용하세요.<br>"
        f"• <b>1년 이상(장기):</b> 밸류에이션·실적 훼손이 없는 한 단기 노이즈에 일희일비하기보다 분할 적립 관점을 유지하되, "
        f"핵심 방어선(<b>{stop_str}</b>) 이탈 시에는 리스크 관리 규칙을 우선 적용하세요."
    )

    top_drv = quant_meta["top_driver"]
    summary_lead = (
        f"종합 <b>{total_score}점</b>(중립 50점 대비 <b>{quant_meta['total_net_from_50']:+.1f}pt</b> · 최대 견인 <b>{top_drv[0]} {top_drv[4]:+.1f}pt</b>) · "
        f"중장기 가중 기준 <b>{long_composite}점</b>입니다. 현재 60일 추세(<b>{g60:+.1f}%</b>)와 펀더멘털·수급 지표를 함께 볼 때 "
        f"<b>'{stance_badge}'</b> 관점이 적합합니다."
    )

    return {
        "badge": stance_badge,
        "long_score": long_composite,
        "lead": summary_lead,
        "trend_desc": trend_desc,
        "macro_desc": macro_desc,
        "plan_desc": plan_desc,
    }


# ---------------- Quant v3.5: 3개월+ 중장기 유니버스 병렬 퀀트 스크리너 ----------------
@st.cache_data(ttl=3600, show_spinner=False)
def _fetch_screener_ticker_meta(ticker: str) -> dict:
    is_kr = ticker.endswith((".KS", ".KQ"))
    meta = {
        "per": None, "pbr": None, "roe": None, "op_margin": None,
        "rev_growth": None, "earn_growth": None, "div_yield": None,
        "target_mean": None, "upside_pct": None,
    }
    if is_kr:
        code = ticker.split(".")[0]
        hdrs_m = {"User-Agent": UA_MOBILE, "Referer": f"https://m.stock.naver.com/domestic/stock/{code}/total"}
        hdrs_d = {"User-Agent": UA_DESKTOP, "Referer": f"https://finance.naver.com/item/main.naver?code={code}"}
        with ThreadPoolExecutor(max_workers=2) as ex:
            f_ji = ex.submit(lambda: _safe_json(_http_get(f"https://m.stock.naver.com/api/stock/{code}/integration", headers=hdrs_m, timeout=2.8)))
            f_ht = ex.submit(lambda: _decode_kr_html(_http_get(f"https://finance.naver.com/item/main.naver?code={code}", headers=hdrs_d, timeout=3.0)))
            ji = f_ji.result()
            html_txt = f_ht.result()

        if isinstance(ji, dict):
            kv = {}
            for item in (ji.get("totalInfos") or []):
                if isinstance(item, dict):
                    for k in (item.get("code"), item.get("key"), item.get("name")):
                        if k:
                            kv[str(k).strip().lower()] = item.get("value")
            meta["per"] = _safe_float(kv.get("cnsper") or kv.get("per"))
            meta["pbr"] = _safe_float(kv.get("pbr"))
            meta["div_yield"] = _safe_float(kv.get("dividendyieldratio") or kv.get("배당수익률"))
            cons = ji.get("consensusInfo") or {}
            if isinstance(cons, dict):
                meta["target_mean"] = _safe_float(cons.get("priceTargetMean"))

        if html_txt:
            m_tp = re.search(r"목표주가\s*<[^>]*>.*?<em[^>]*>([0-9,]+)</em>", html_txt, re.S | re.I)
            if m_tp and meta["target_mean"] is None:
                meta["target_mean"] = _safe_float(m_tp.group(1))
            m_roe = re.search(r"ROE[^<]*</th>.*?<td[^>]*>\s*([\-0-9.]+)", html_txt, re.S | re.I)
            if m_roe:
                meta["roe"] = _safe_signed_float(m_roe.group(1))
            m_opm = re.search(r"영업이익률[^<]*</th>.*?<td[^>]*>\s*([\-0-9.]+)", html_txt, re.S | re.I)
            if m_opm:
                meta["op_margin"] = _safe_signed_float(m_opm.group(1))
    else:
        try:
            inf = yf.Ticker(ticker).info or {}
            if isinstance(inf, dict):
                meta["per"] = _safe_float(inf.get("forwardPE") or inf.get("trailingPE"))
                meta["pbr"] = _safe_float(inf.get("priceToBook"))
                roe_raw = _safe_signed_float(inf.get("returnOnEquity"))
                if roe_raw is not None:
                    meta["roe"] = roe_raw * 100.0 if abs(roe_raw) <= 2.5 else roe_raw
                opm_raw = _safe_signed_float(inf.get("operatingMargins"))
                if opm_raw is not None:
                    meta["op_margin"] = opm_raw * 100.0 if abs(opm_raw) <= 1.5 else opm_raw
                eg_raw = _safe_signed_float(inf.get("earningsGrowth") or inf.get("revenueGrowth"))
                if eg_raw is not None:
                    meta["earn_growth"] = eg_raw * 100.0 if abs(eg_raw) <= 3.0 else eg_raw
                dy_raw = _safe_float(inf.get("dividendYield") or inf.get("trailingAnnualDividendYield"))
                if dy_raw is not None:
                    meta["div_yield"] = dy_raw * 100.0 if dy_raw < 0.25 else dy_raw
                meta["target_mean"] = _safe_float(inf.get("targetMeanPrice"))
        except Exception:
            pass
    return meta


@st.cache_data(ttl=1800, show_spinner=False)
def run_quant_screener(market_group: str = "KR") -> list[dict]:
    universe = SCREENER_UNIVERSE_KR if market_group == "KR" else SCREENER_UNIVERSE_US
    symbols = [u[0] for u in universe]
    try:
        raw = yf.download(symbols, period="1y", interval="1d", group_by="ticker", threads=True, progress=False)
    except Exception:
        raw = None

    def _extract_series(sym: str) -> tuple[pd.Series, pd.Series]:
        cl = pd.Series(dtype=float)
        vol = pd.Series(dtype=float)
        if raw is not None and not raw.empty:
            try:
                if isinstance(raw.columns, pd.MultiIndex):
                    if ("Close", sym) in raw.columns:
                        cl = raw[("Close", sym)].dropna()
                    elif (sym, "Close") in raw.columns:
                        cl = raw[(sym, "Close")].dropna()
                    if ("Volume", sym) in raw.columns:
                        vol = raw[("Volume", sym)].dropna()
                    elif (sym, "Volume") in raw.columns:
                        vol = raw[(sym, "Volume")].dropna()
                elif "Close" in raw.columns:
                    cl = raw["Close"].dropna()
            except Exception:
                cl = pd.Series(dtype=float)
        if len(cl) < 25 and sym.endswith((".KS", ".KQ")):
            nh = fetch_naver_kr_history(sym.split(".")[0], count=240)
            if not nh.empty:
                cl = nh["Close"].dropna()
                vol = nh["Volume"].dropna()
        return cl, vol

    price_map: dict[str, tuple[pd.Series, pd.Series]] = {}
    meta_map: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        f_prices = {ex.submit(_extract_series, sym): sym for sym in symbols}
        f_metas = {ex.submit(_fetch_screener_ticker_meta, sym): sym for sym in symbols}
        for fut in as_completed(f_prices):
            sym = f_prices[fut]
            try:
                price_map[sym] = fut.result()
            except Exception:
                price_map[sym] = (pd.Series(dtype=float), pd.Series(dtype=float))
        for fut in as_completed(f_metas):
            sym = f_metas[fut]
            try:
                meta_map[sym] = fut.result() or {}
            except Exception:
                meta_map[sym] = {}

    clamp = lambda x: int(max(20, min(97, round(x))))
    results = []

    for sym, disp_name, sector_lbl in universe:
        cl, _ = price_map.get(sym, (pd.Series(dtype=float), pd.Series(dtype=float)))
        if len(cl) < 25:
            continue

        price = float(cl.iloc[-1])
        if price <= 0 or not math.isfinite(price):
            continue
        prev_p = float(cl.iloc[-2]) if len(cl) >= 2 else price
        chg_pct = ((price / prev_p - 1.0) * 100.0) if prev_p > 0 else 0.0
        ma20 = float(cl.tail(20).mean())
        ma60 = float(cl.tail(60).mean())
        ma120 = float(cl.tail(120).mean()) if len(cl) >= 120 else ma60
        high_250 = float(cl.tail(250).max()) if len(cl) >= 20 else price
        near_high_pct = ((price / high_250) * 100.0) if high_250 > 0 else 80.0

        g20 = (price / ma20 - 1.0) * 100.0 if ma20 > 0 else 0.0
        g60 = (price / ma60 - 1.0) * 100.0 if ma60 > 0 else 0.0
        g120 = (price / ma120 - 1.0) * 100.0 if ma120 > 0 else 0.0

        meta = meta_map.get(sym) or {}
        per = meta.get("per")
        pbr = meta.get("pbr")
        roe = meta.get("roe")
        opm = meta.get("op_margin")
        eg = meta.get("earn_growth")
        div_y = meta.get("div_yield")
        t_mean = meta.get("target_mean")
        upside = ((t_mean / price - 1.0) * 100.0) if (t_mean and price > 0) else None

        is_kr_sym = sym.endswith((".KS", ".KQ"))
        sec_cfg = KR_STRATEGIC_SECTOR_CONFIG.get(sector_lbl) if is_kr_sym else None

        qual_sc = 58.0
        if _is_valid_num(roe):
            qual_sc += math.tanh((float(roe) - 10.0) / 10.0) * 18.0
        if _is_valid_num(opm):
            qual_sc += math.tanh((float(opm) - 10.0) / 12.0) * 12.0
        if _is_valid_num(eg):
            qual_sc += math.tanh(float(eg) / 18.0) * 14.0

        trend_mom_sc = (
            55.0
            + math.tanh(g60 / 10.0) * 14.0
            + math.tanh(g120 / 16.0) * 14.0
            + max(-10.0, min(12.0, (near_high_pct - 85.0) * 0.8))
        )

        val_sc = 58.0
        if _is_valid_num(per) and float(per) > 0:
            ey = 100.0 / float(per)
            if is_kr_sym:
                val_sc += math.tanh((ey - 6.0) / 5.5) * 16.0
            else:
                val_sc += math.tanh((ey - 4.0) / 5.5) * 9.0
        if _is_valid_num(pbr) and float(pbr) > 0:
            if is_kr_sym:
                val_sc += max(-10.0, min(12.0, -math.log(float(pbr) / 1.5) * 7.0))
            else:
                val_sc += max(-7.0, min(9.0, -math.log(float(pbr) / 4.5) * 4.0))
        if _is_valid_num(div_y) and float(div_y) > 0:
            val_sc += min(8.0 if is_kr_sym else 4.0, float(div_y) * (1.8 if is_kr_sym else 0.9))

        ib_sc = 58.0
        if upside is not None:
            ib_sc += math.tanh(upside / 22.0) * 20.0

        if is_kr_sym:
            sec_boost = float(sec_cfg["boost"]) if sec_cfg else 0.0
            gw = float(sec_cfg["growth_weight"]) if sec_cfg else 0.0
            q_eff = qual_sc * (1.0 + gw * 0.25) + trend_mom_sc * (gw * 0.25)
            mid_raw = (
                56.0
                + math.tanh(g60 / 9.0) * 14.0
                + (ib_sc - 58.0) * 0.55
                + (q_eff - 58.0) * 0.35
                + (val_sc - 58.0) * 0.30
                + sec_boost * 0.65
            )
            long_raw = (
                q_eff * 0.35
                + val_sc * 0.28
                + ib_sc * 0.22
                + trend_mom_sc * 0.15
                + sec_boost
            )
        else:
            mid_raw = (
                56.0
                + math.tanh(g60 / 8.5) * 16.0
                + (trend_mom_sc - 55.0) * 0.50
                + (ib_sc - 58.0) * 0.50
                + (qual_sc - 58.0) * 0.35
                + (val_sc - 58.0) * 0.15
            )
            long_raw = (
                trend_mom_sc * 0.35
                + qual_sc * 0.30
                + ib_sc * 0.20
                + val_sc * 0.15
            )

        sc_mid = clamp(mid_raw)
        sc_long = clamp(long_raw)
        sc_blend = clamp(sc_long * 0.60 + sc_mid * 0.40)

        reasons_long = []
        if sec_cfg:
            reasons_long.append(f"6대 전략섹터({sector_lbl}·{sec_cfg['tag']})")
        if _is_valid_num(roe) and float(roe) >= 12.0:
            reasons_long.append(f"ROE {float(roe):.1f}%")
        if _is_valid_num(opm) and float(opm) >= 12.0:
            reasons_long.append(f"영업이익률 {float(opm):.1f}%")
        if is_kr_sym and _is_valid_num(per) and float(per) <= 15.0:
            reasons_long.append(f"PER {float(per):.1f}배")
        if upside is not None and upside >= 12.0:
            reasons_long.append(f"목표가 여력 {upside:+.1f}%")
        if g120 >= 0 or g60 >= 0:
            reasons_long.append(f"60D {g60:+.1f}% · 120D {g120:+.1f}%")
        if not reasons_long:
            reasons_long.append(f"60일선({g60:+.1f}%)·펀더멘털 균형 양호")

        reasons_mid = []
        if sec_cfg:
            reasons_mid.append(f"{sector_lbl} 주도 섹터")
        if g60 >= 2.0:
            reasons_mid.append(f"60일 추세선({g60:+.1f}%) 우위")
        if upside is not None and upside >= 10.0:
            reasons_mid.append(f"목표가 괴리 {upside:+.1f}%")
        if not is_kr_sym and near_high_pct >= 92.0:
            reasons_mid.append(f"52주 고점 근접({near_high_pct:.0f}%)")
        if not reasons_mid:
            reasons_mid.append(f"중기 추세({g60:+.1f}%) 및 수급 안정 구간")

        reasons_blend = []
        if sec_cfg:
            reasons_blend.append(f"{sector_lbl} 전략")
        if upside is not None and upside >= 10.0:
            reasons_blend.append(f"여력 {upside:+.1f}%")
        if _is_valid_num(roe) and float(roe) >= 10.0:
            reasons_blend.append(f"ROE {float(roe):.1f}%")
        if g60 >= 0 or g120 >= 0:
            reasons_blend.append(f"60D {g60:+.1f}% · 120D {g120:+.1f}%")
        if not reasons_blend:
            reasons_blend.append("장기 퀄리티와 중기 추세 균형 상위")

        results.append({
            "ticker": sym,
            "name": _clean_display_text(disp_name, sym),
            "sector": _clean_display_text(sector_lbl, "Equity"),
            "is_kr": is_kr_sym,
            "price": price,
            "chg_pct": chg_pct,
            "per": per,
            "pbr": pbr,
            "roe": roe,
            "op_margin": opm,
            "div_yield": div_y,
            "upside": upside,
            "g20": g20,
            "g60": g60,
            "g120": g120,
            "score_mid": sc_mid,
            "score_long": sc_long,
            "score_blend": sc_blend,
            "reason_mid": " · ".join(reasons_mid[:3]),
            "reason_long": " · ".join(reasons_long[:3]),
            "reason_blend": " · ".join(reasons_blend[:3]),
        })

    return results


@st.cache_data(ttl=1800)
def fetch_global_flows():
    all_map = {**SECTOR_ETFS, **REGION_ETFS}
    rows = []
    try:
        raw = yf.download(list(all_map.keys()), period="4mo", interval="1d", group_by="ticker", threads=True, progress=False)
    except Exception:
        raw = None
    for sym, lbl in all_map.items():
        cl = pd.Series(dtype=float)
        if raw is not None and not raw.empty:
            try:
                if isinstance(raw.columns, pd.MultiIndex):
                    if ("Close", sym) in raw.columns:
                        cl = raw[("Close", sym)].dropna()
                    elif (sym, "Close") in raw.columns:
                        cl = raw[(sym, "Close")].dropna()
                elif "Close" in raw.columns:
                    cl = raw["Close"].dropna()
            except Exception:
                cl = pd.Series(dtype=float)
        if len(cl) < 22:
            try:
                h = yf.Ticker(sym).history(period="4mo", interval="1d")
                if h is not None and not h.empty and "Close" in h.columns:
                    cl = h["Close"].dropna()
            except Exception:
                pass
        if len(cl) < 22:
            continue
        lp, m1 = float(cl.iloc[-1]), float(cl.iloc[-21])
        m3 = float(cl.iloc[-63]) if len(cl) >= 63 else float(cl.iloc[0])
        ma20 = float(cl.tail(20).mean())
        r1 = ((lp / m1 - 1) * 100) if m1 > 0 else 0.0
        r3 = ((lp / m3 - 1) * 100) if m3 > 0 else 0.0
        gap = ((lp / ma20 - 1) * 100) if ma20 > 0 else 0.0
        status = "자금 유입 우위" if (r1 >= 2.0 and gap >= 0) else ("자금 유출·조정" if (r1 <= -2.0 and gap < 0) else "중립·순환 관망")
        rows.append({"구분": "업종(Sector)" if sym in SECTOR_ETFS else "지역(Region)", "ETF": lbl, "1개월 수익": f"{r1:+.2f}%", "3개월 수익": f"{r3:+.2f}%", "20일선 괴리": f"{gap:+.2f}%", "동향 판단": status, "_s": r1})
    return pd.DataFrame(rows).sort_values("_s", ascending=True).drop(columns=["_s"]) if rows else pd.DataFrame()


def build_kr_consensus_bundle(naver_fund: dict, kis_opinions: list | None) -> dict:
    nf = naver_fund or {}
    reports = list(nf.get("kr_reports") or [])
    if kis_opinions and isinstance(kis_opinions, list):
        krows = []
        for it in kis_opinions[:15]:
            if isinstance(it, dict) and str(it.get("mbcr_name") or "").strip():
                firm = _clean_display_text(str(it.get("mbcr_name")).strip(), "국내증권사")
                opn = _clean_display_text(str(it.get("invt_opnn") or it.get("invt_opnn_cls_code") or "매수").strip(), "매수")
                krows.append({"증권사": firm, "투자의견": opn, "목표주가": _safe_float(it.get("hts_goal_prc")), "리포트 제목": f"{firm} 투자의견 ({opn})", "발행일": str(it.get("stck_bsop_date") or "-")})
        if krows:
            reports = krows

    counts = {"강력매수": 0, "매수": 0, "중립/보유": 0, "비중축소/매도": 0}
    targets = []
    for r in reports:
        if not isinstance(r, dict):
            continue
        op_u = str(r.get("투자의견") or "").upper()
        if any(k in op_u for k in ["STRONG", "적극", "강력"]):
            counts["강력매수"] += 1
        elif any(k in op_u for k in ["BUY", "매수", "OUTPERFORM", "시장수익률상회"]):
            counts["매수"] += 1
        elif any(k in op_u for k in ["SELL", "매도", "UNDERPERFORM", "비중축소"]):
            counts["비중축소/매도"] += 1
        else:
            counts["중립/보유"] += 1
        tv = _safe_float(r.get("목표주가"))
        if tv is not None:
            targets.append(float(tv))

    rec_score = _safe_float(nf.get("kr_recomm_mean"))
    rec_lbl = nf.get("kr_recomm_label") or (_opinion_label_from_score(rec_score) if rec_score is not None else ("매수 우위" if (counts["강력매수"] + counts["매수"]) >= counts["비중축소/매도"] else "비중축소 우위"))
    return {
        "target_mean": float(np.mean(targets)) if targets else _safe_float(nf.get("kr_target_mean")),
        "target_high": float(np.max(targets)) if targets else _safe_float(nf.get("kr_target_high")),
        "target_low": float(np.min(targets)) if targets else _safe_float(nf.get("kr_target_low")),
        "recomm_label": rec_lbl,
        "analyst_cnt": len(reports) if reports else (nf.get("kr_analyst_cnt") or 0),
        "counts": counts,
        "reports": reports,
    }


def build_price_chart(data: dict, chart_height: int = 340, show_trade_lines: bool = True) -> go.Figure:
    hist, tech = data["hist"], data["tech"]
    fmt = ",.0f" if data["currency"] == "KRW" else ",.2f"
    unit = "원" if data["currency"] == "KRW" else f" {data['currency']}"
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hist.index, y=tech["bb_upper_s"], name="볼린저 상단(+2σ)", line=dict(color="rgba(148,163,184,0.55)", width=1.1, dash="dot"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=hist.index, y=tech["bb_lower_s"], name="볼린저 하단(-2σ)", line=dict(color="rgba(148,163,184,0.55)", width=1.1, dash="dot"), fill="tonexty", fillcolor="rgba(148,163,184,0.10)", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=hist.index, y=hist["Close"], name="종가(일간)", line=dict(color="#4f46e5", width=2.5), hovertemplate="%{x|%Y-%m-%d}<br>종가: %{y:" + fmt + "}" + unit + "<extra></extra>"))
    fig.add_trace(go.Scatter(x=hist.index, y=data["ma20_series"], name="20일선", line=dict(color="#f59e0b", width=1.6, dash="dash")))
    fig.add_trace(go.Scatter(x=hist.index, y=data["ma60_series"], name="60일선", line=dict(color="#10b981", width=1.6, dash="dashdot")))
    if show_trade_lines:
        for val, col, lbl, pos in [
            (tech["sell_1"], "#1d4ed8", f"1차 익절 {tech['sell_1']:{fmt}}", "top right"),
            (tech["buy_1"], "#15803d", f"1차 매수 {tech['buy_1']:{fmt}}", "bottom right"),
            (tech["stop_ref"], "#b91c1c", f"손절·관망 {tech['stop_ref']:{fmt}}", "bottom left"),
        ]:
            fig.add_hline(y=val, line_dash="dot", line_color=col, line_width=1.3, annotation_text=lbl, annotation_position=pos, annotation_font=dict(size=10, color=col))
    fig.update_layout(
        **_base_bar_layout(height=chart_height),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hovermode="x unified",
    )
    return fig


def build_vix_chart(vix_series: pd.Series) -> go.Figure:
    fig = go.Figure()
    if vix_series is not None and not vix_series.empty:
        fig.add_trace(go.Scatter(x=vix_series.index, y=vix_series, name="CBOE VIX", line=dict(color="#dc2626", width=2.4), fill="tozeroy", fillcolor="rgba(220,38,38,0.08)"))
        fig.add_trace(go.Scatter(x=vix_series.index, y=vix_series.rolling(20, min_periods=1).mean(), name="VIX 20일선", line=dict(color="#4f46e5", width=1.5, dash="dash")))
        fig.add_hline(y=20, line_dash="dot", line_color="#d97706", annotation_text="경계(20)", annotation_position="top left")
        fig.add_hline(y=30, line_dash="dot", line_color="#991b1b", annotation_text="공포(30)", annotation_position="top left")
    fig.update_layout(
        **_base_bar_layout(height=320),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hovermode="x unified",
    )
    return fig


def build_cnn_fear_greed_html(fg: dict) -> str:
    sc = int(fg.get("score", 50))
    rating = str(fg.get("rating", "NEUTRAL")).upper()
    col = fg.get("color", "#475569")
    cx, cy, r = 190.0, 168.0, 122.0
    p_xy = lambda s: (cx + r * math.cos(math.radians(180.0 - (max(0.0, min(100.0, s)) / 100.0) * 180.0)), cy - r * math.sin(math.radians(180.0 - (max(0.0, min(100.0, s)) / 100.0) * 180.0)))
    segs = []
    for a, b, c in [(0.0, 24.4, "#ef4444"), (25.6, 44.4, "#f97316"), (45.6, 54.4, "#cbd5e1"), (55.6, 74.4, "#84cc16"), (75.6, 100.0, "#22c55e")]:
        x0, y0 = p_xy(a)
        x1, y1 = p_xy(b)
        boost = " filter='drop-shadow(0px 2px 5px rgba(15,23,42,0.22))'" if ((a <= sc <= b + 1.0) or (a - 1.0 <= sc <= b)) else ""
        segs.append(f"<path d='M {x0:.2f} {y0:.2f} A {r:.2f} {r:.2f} 0 0 1 {x1:.2f} {y1:.2f}' fill='none' stroke='{c}' stroke-width='26'{boost}/>")
    nx, ny = cx + (r - 12.0) * math.cos(math.radians(180.0 - sc * 1.8)), cy - (r - 12.0) * math.sin(math.radians(180.0 - sc * 1.8))
    ticks = "".join(
        f"<text x='{cx + (r + 24.0) * math.cos(math.radians(180.0 - tv * 1.8)):.1f}' y='{cy - (r + 24.0) * math.sin(math.radians(180.0 - tv * 1.8)) + 4:.1f}' text-anchor='middle' font-size='11' font-weight='700' fill='#64748b'>{tv}</text>"
        for tv in [0, 25, 50, 75, 100]
    )
    return (
        f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-radius:14px; padding:14px 16px; text-align:center;">'
        f'<div style="display:flex; justify-content:space-between; align-items:center;"><span style="font-size:0.9rem; font-weight:800; color:#0f172a;">CNN Fear &amp; Greed Index</span>'
        f'<span style="font-size:0.72rem; font-weight:700; color:#4f46e5; background:#eef2ff; padding:2px 8px; border-radius:999px;">{fg.get("source", "CNN Business")}</span></div>'
        f'<div style="margin-top:6px; font-size:0.78rem; font-weight:700; color:#64748b;">{rating}</div>'
        f'<div style="font-size:2.05rem; font-weight:800; color:#0f172a; line-height:1.1; font-family:\'JetBrains Mono\', monospace; margin:2px 0 4px 0;">{sc}</div>'
        f'<svg viewBox="0 0 380 215" style="width:100%; max-width:350px; height:auto; margin:0 auto; display:block;">{"".join(segs)}{ticks}'
        f'<text x="42" y="196" text-anchor="start" font-size="10" font-weight="800" fill="#dc2626">EXTREME FEAR</text><text x="338" y="196" text-anchor="end" font-size="10" font-weight="800" fill="#16a34a">EXTREME GREED</text>'
        f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="#0f172a" stroke-width="4.5" stroke-linecap="round"/><circle cx="{cx}" cy="{cy}" r="9" fill="{col}" stroke="#0f172a" stroke-width="2.5"/></svg>'
        f'<div style="font-size:0.76rem; color:#64748b; border-top:1px solid #f1f5f9; padding-top:8px; margin-top:4px; display:flex; justify-content:space-between;">'
        f'<span>Previous close</span><strong style="color:#0f172a; font-family:\'JetBrains Mono\', monospace;">{fg.get("prev_close", "-")}</strong></div></div>'
    )


# ---------------- 비밀 키 & URL 기반 관리자 사이드바 ----------------
secret_finnhub = get_secret_or_env("FINNHUB_API_KEY")
secret_kis_key = get_secret_or_env("KIS_APP_KEY")
secret_kis_secret = get_secret_or_env("KIS_APP_SECRET")
admin_pin_expected = get_secret_or_env("ADMIN_PIN")

finnhub_key = st.session_state.get("_override_finnhub", secret_finnhub)
kis_key = st.session_state.get("_override_kis_key", secret_kis_key)
kis_secret = st.session_state.get("_override_kis_secret", secret_kis_secret)

qp_admin = _get_query_param_admin()
is_admin_by_url = bool(admin_pin_expected and qp_admin == admin_pin_expected)

if is_admin_by_url:
    with st.sidebar:
        st.markdown("### 관리자 모드 (URL 인증)")
        st.success("Secrets 자동 연결됨")
        finnhub_key = st.text_input("Finnhub API Key", value=finnhub_key, type="password")
        kis_key = st.text_input("KIS APP KEY", value=kis_key, type="password")
        kis_secret = st.text_input("KIS APP SECRET", value=kis_secret, type="password")
        st.session_state["_override_finnhub"] = finnhub_key
        st.session_state["_override_kis_key"] = kis_key
        st.session_state["_override_kis_secret"] = kis_secret

kst_now_dt = now_kst()
kst_now = kst_now_dt.strftime("%Y-%m-%d %H:%M:%S (KST)")

with ThreadPoolExecutor(max_workers=2) as ex:
    f_vb = ex.submit(fetch_vix_bonds_and_fx)
    f_k2 = ex.submit(fetch_kospi200_futures)
    vix_bonds = f_vb.result()
    k200_fut = f_k2.result()

nq_d = vix_bonds.get("NQ")
nq_badge = f'<span class="{"nq-pill-pos" if nq_d["chg"] >= 0 else "nq-pill-neg"}">NQ=F {nq_d["val"]:,.2f} ({nq_d["pct"]:+.2f}%)</span>' if nq_d else '<span class="meta-pill">NQ=F -</span>'
k200_badge = f'<span class="{"nq-pill-pos" if k200_fut["chg"] >= 0 else "nq-pill-neg"}">K200선물 {k200_fut["val"]:,.2f} ({k200_fut["pct"]:+.2f}%)</span>' if k200_fut else '<span class="meta-pill">K200선물 -</span>'

st.markdown(
    f'<div class="top-nav"><div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">'
    f'<span class="brand-title">Skylit Stock Intelligence</span>'
    f'<span class="quant-nav-pill">QUANT ENGINE v3.5 · 3M+ MID/LONG</span>'
    f'<span class="live-pill">KIS · FINNHUB · NAVER</span></div>'
    f'<div class="meta-group">{nq_badge}{k200_badge}<div class="meta-pill">기준: {kst_now}</div></div></div>',
    unsafe_allow_html=True,
)

if "_pending_selected_query" in st.session_state:
    st.session_state["selected_query"] = st.session_state.pop("_pending_selected_query")

if "selected_query" not in st.session_state:
    st.session_state["selected_query"] = "삼성전자"

s1, s2, s3 = st.columns([3.4, 1.3, 1.2])
with s1:
    user_query = st.text_input("종목 검색", key="selected_query", label_visibility="collapsed", placeholder="한글 종목명·우선주·ETF 또는 티커 입력 (예: 삼성전자, 현대차2우B, 한미반도체, NVDA, SCHD)")
with s2:
    horizon = st.selectbox("투자 시계 (3개월 이상)", ["중기 (3~6개월)", "장기 (1년+)"], index=1, label_visibility="collapsed")
with s3:
    quick_btn = _render_primary_button("빠른 시세 조회", key="quick_lookup_btn")

if quick_btn:
    st.cache_data.clear()

ticker = resolve_ticker(user_query)
with st.spinner("실시간 시세·수급 정규화·중장기 팩터 기여도 분석 중..."):
    market_data = fetch_real_market_data(ticker, user_query.strip(), finnhub_key)

if not market_data:
    st.error(f"'{user_query}'({ticker}) 데이터를 찾지 못했습니다. 정확한 한글 종목명이나 6자리 종목코드 또는 티커를 입력해 주세요.")
    st.stop()

kis_flow, kis_price, kis_opinions, kis_err = fetch_kis_full_data(market_data["ticker"], kis_key, kis_secret)
naver_fund = market_data.get("_naver_fund") or {}
price_session_badge = _sync_kr_market_price(market_data, kis_price, naver_fund, kst_now_dt)
tech = market_data["tech"]
kr_consensus = build_kr_consensus_bundle(naver_fund, kis_opinions) if market_data["is_kr"] else {}

fmt = ",.0f" if market_data["currency"] == "KRW" else ",.2f"
unit = "원" if market_data["currency"] == "KRW" else f" {market_data['currency']}"
chg_cls = "chg-badge-pos" if market_data["chg"] >= 0 else "chg-badge-neg"

if market_data["is_kr"]:
    closed = is_kr_market_closed(kst_now_dt, naver_fund)
    today_ymd, today_mmdd = kst_now_dt.strftime("%Y%m%d"), kst_now_dt.strftime("%m/%d")
    k_qty = _safe_signed_float(kis_flow[0].get("frgn_ntby_qty")) if (kis_flow and isinstance(kis_flow[0], dict)) else None
    k_ymd = _normalize_ymd(kis_flow[0].get("stck_bsop_date")) if (kis_flow and isinstance(kis_flow[0], dict)) else ""
    n_qty = _safe_signed_float(naver_fund.get("naver_frgn_net"))
    n_ymd = _normalize_ymd(naver_fund.get("naver_frgn_date"))
    n_tm = str(naver_fund.get("naver_frgn_time") or "").strip()
    k_intra = _safe_signed_float(kis_price.get("frgn_ntby_qty")) if isinstance(kis_price, dict) else None

    frgn_qty, src_note, is_final = None, "", False
    if not closed:
        if n_qty is not None and n_ymd == today_ymd:
            frgn_qty, src_note = n_qty, f"KRX 잠정{f' {n_tm}집계' if n_tm else ''}"
        elif k_qty is not None and k_ymd == today_ymd:
            frgn_qty, src_note = k_qty, "KIS 잠정"
        elif k_intra is not None and abs(k_intra) > 0:
            frgn_qty, src_note = k_intra, "KIS 실시간추정"
    else:
        for q_v, d_v, s_lbl in [(n_qty, n_ymd, "NAVER"), (k_qty, k_ymd, "KIS")]:
            if q_v is not None and d_v == today_ymd:
                frgn_qty, src_note, is_final = q_v, f"{today_mmdd} 확정", True
                break
        if frgn_qty is None:
            for q_v, d_v in [(n_qty, n_ymd), (k_qty, k_ymd)]:
                if q_v is not None and len(d_v) == 8:
                    frgn_qty, src_note, is_final = q_v, f"{d_v[4:6]}/{d_v[6:8]} 확정·당일미반영", True
                    break

    badge_h = '<span class="closed-badge">장마감 확정</span>' if (closed and is_final) else ('<span class="closed-badge">장마감</span>' if closed else '<span class="live-dot-badge">장중 잠정</span>')
    if frgn_qty is not None:
        qi = int(round(frgn_qty))
        eok = (qi * market_data["price"]) / 1e8 if market_data["price"] > 0 else 0.0
        sub_t = f"약 {eok:+,.0f}억 · {'순매수' if qi > 0 else ('순매도' if qi < 0 else '보합')} ({src_note})" if abs(eok) >= 1 else f"{'순매수' if qi > 0 else ('순매도' if qi < 0 else '보합')} ({src_note})"
        right_box_html = f'<div class="ext-price-box"><div class="ext-price-lbl">{badge_h}<span>외국인 순매매</span></div><div class="ext-price-val {"frgn-buy" if qi > 0 else ("frgn-sell" if qi < 0 else "")}">{qi:+,d}주</div><div class="ext-price-sub">{sub_t}</div></div>'
    else:
        right_box_html = f'<div class="ext-price-box"><div class="ext-price-lbl">{badge_h}<span>외국인 순매매</span></div><div class="ext-price-val" style="color:#64748b;">집계 대기</div><div class="ext-price-sub">09:30 첫 장중잠정 집계 전</div></div>'
else:
    ext = market_data.get("ext_est")
    right_box_html = f'<div class="ext-price-box"><div class="ext-price-lbl">{ext["label"]}</div><div><span class="ext-price-val">{ext["price"]:{fmt}}{unit}</span><span class="{"ext-chg-pos" if ext["diff"] >= 0 else "ext-chg-neg"}">({ext["pct"]:+.2f}%)</span></div></div>' if ext else ""

per_val = (_safe_float(kis_price.get("per")) if isinstance(kis_price, dict) else None) or naver_fund.get("per") or market_data.get("per")
fwd_per_val = naver_fund.get("est_per") or market_data.get("forward_per") or per_val
pbr_val = (_safe_float(kis_price.get("pbr")) if isinstance(kis_price, dict) else None) or naver_fund.get("pbr") or market_data.get("pbr")
frgn_rate = (_safe_float(kis_price.get("hts_frgn_ehrt")) if isinstance(kis_price, dict) else None) or naver_fund.get("frgn_rate")

q_scores, total_score, stance_label, core_thesis, key_risk, quant_meta = compute_quant_scores(
    market_data, vix_bonds, kis_flow, fwd_per_val, pbr_val, horizon, None, kr_consensus, frgn_rate
)
qw = quant_meta["weights"]
w_str = f"{int(qw[0]*100)}/{int(qw[1]*100)}/{int(qw[2]*100)}/{int(qw[3]*100)}"
w_pts = quant_meta["weighted_pts"]
n_ctr = quant_meta["net_contrib"]
top_drv = quant_meta["top_driver"]
ml_view = build_mid_long_term_view(market_data, q_scores, total_score, quant_meta, fmt, unit)

t_mean_active = kr_consensus.get("target_mean") if market_data["is_kr"] else market_data.get("target_mean")
upside_str = f" (컨센서스 목표가 여력 {((t_mean_active / market_data['price'] - 1) * 100):+.1f}%)" if (t_mean_active and market_data["price"] > 0) else ""
cons_buy = f"1차({tech['buy_1']:{fmt}}{unit})·2차({tech['buy_2']:{fmt}}{unit}) 분할 매집 유리" if (tech["z_score"] <= -1.5 and total_score >= 65) else (f"추격 매수보다 20일선({market_data['ma20']:{fmt}}{unit}) 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 부근 눌림목 분할 접근" if market_data["price"] >= market_data["ma20"] else f"반등 확인 후 20일선({market_data['ma20']:{fmt}}{unit}) 안착 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 지지 시 분할 매집")
cons_sell = f"1차 익절 {tech['sell_1']:{fmt}}{unit}·2차 {tech['sell_2']:{fmt}}{unit} 단계적 비중 조절, 손절·관망 기준 {tech['stop_ref']:{fmt}}{unit} 이탈 시 리스크 관리{upside_str}"

mkt_tag = market_data["ticker"].split(".")[-1] if "." in market_data["ticker"] else "US"
h_left, h_right = st.columns([1.05, 1.35])
with h_left:
    st.markdown(
        f'<div class="hero-card"><div style="display:flex; align-items:center; flex-wrap:wrap; gap:4px;">'
        f'<span class="tag-chip" style="margin:0;">{mkt_tag} · {market_data["currency"]}</span>'
        f'<span class="tag-chip tag-quant" style="margin:0;">QUANT v3.5</span>'
        f'<span class="tag-chip tag-gray" style="margin:0;">{html.escape(market_data["sector"])}</span>'
        f'{price_session_badge}</div>'
        f'<div class="stock-name">{html.escape(market_data["name"])}<span class="stock-ticker">{html.escape(market_data["ticker"])}</span></div>'
        f'<div class="price-row"><div class="price-main-group"><span class="price-big">{market_data["price"]:{fmt}}{unit}</span>'
        f'<span class="{chg_cls}">{market_data["chg"]:+{fmt}}{unit} ({market_data["chg_pct"]:+.2f}%)</span></div>{right_box_html}</div></div>',
        unsafe_allow_html=True,
    )
    st.write("")
    mini_items = [
        ("수급·변동성", "flow", q_scores["flow"], f"비중 {int(qw[0]*100)}%"),
        ("국내·IB 컨센" if market_data["is_kr"] else "해외IB 컨센", "ib", q_scores["ib"], f"비중 {int(qw[1]*100)}%"),
        ("거시(Macro)", "macro", q_scores["macro"], f"비중 {int(qw[2]*100)}%"),
        ("미시(Micro)", "micro", q_scores["micro"], f"비중 {int(qw[3]*100)}%"),
    ]
    for col_b, (lbl, fkey, sc, w_lbl) in zip(st.columns(4), mini_items):
        nc_val = n_ctr[fkey]
        wp_val = w_pts[fkey]
        c_cls = "contrib-pos" if nc_val > 0 else ("contrib-neg" if nc_val < 0 else "contrib-neu")
        with col_b:
            st.markdown(
                f'<div class="mini-score"><div class="mini-score-top"><span>{lbl}</span><span style="color:#4f46e5;">{sc}</span></div>'
                f'<div class="mini-score-sub"><span>{w_lbl}({wp_val:.1f}점)</span><span class="{c_cls}">{nc_val:+.1f}pt</span></div>'
                f'<div class="mini-bar-bg"><div class="mini-bar-fill" style="width:{sc}%;"></div></div></div>',
                unsafe_allow_html=True,
            )

with h_right:
    deg = int(max(0, min(100, total_score)) * 3.6)
    r_col, t_col = st.columns([0.85, 2.15])
    with r_col:
        st.markdown(
            f'<div class="hero-card" style="text-align:center; display:flex; flex-direction:column; justify-content:center;">'
            f'<div style="font-size:0.82rem; font-weight:700; color:#475569; margin-bottom:10px;">퀀트 종합 매력도</div>'
            f'<div class="score-ring" style="background: conic-gradient(#4f46e5 {deg}deg, #e2e8f0 0deg);"><div class="score-ring-inner">'
            f'<div style="font-size:1.55rem; font-weight:800; color:#0f172a; line-height:1;">{total_score}</div><div style="font-size:0.7rem; color:#64748b; margin-top:2px;">/ 100점</div></div></div>'
            f'<div><span class="stance-pill">{stance_label}</span></div>'
            f'<div class="quant-badge-box">Quant v3.5 · 비중 {w_str}<br>최대견인: {top_drv[0]} ({top_drv[4]:+.1f}pt)</div></div>',
            unsafe_allow_html=True,
        )
    with t_col:
        st.markdown(
            f'<div class="hero-card">'
            f'<div class="thesis-pos"><div style="font-size:0.82rem; font-weight:800; color:#15803d; margin-bottom:4px;">핵심 상승 동력 (Quant Core Thesis)</div><div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{core_thesis}</div></div>'
            f'<div class="thesis-neg"><div style="font-size:0.82rem; font-weight:800; color:#b91c1c; margin-bottom:4px;">핵심 경계 리스크 (Quant Key Risk)</div><div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{key_risk}</div></div>'
            f'<div class="conservative-box"><div style="font-size:0.8rem; font-weight:800; color:#0f172a; margin-bottom:4px;">보수적 매수 · 매도 요약</div><div style="font-size:0.84rem; color:#1e293b; line-height:1.48;"><b>매수:</b> {cons_buy}<br><b>매도·방어:</b> {cons_sell}</div></div></div>',
            unsafe_allow_html=True,
        )

st.write("")
st.markdown(
    f'<div class="quant-audit-card">'
    f'<div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:8px;">'
    f'<div><span class="quant-nav-pill">QUANT v3.5 · FACTOR CONTRIBUTION</span>'
    f'<div class="quant-audit-heading-main" style="margin-top:6px;">4-Factor 퀀트 산출 및 팩터별 점수 기여도</div>'
    f'<div class="quant-audit-heading-sub">{html.escape(horizon)}</div></div>'
    f'<span style="font-size:0.76rem; color:#cbd5e1; font-family:\'JetBrains Mono\', monospace;">기준(50점) + 순기여({quant_meta["total_net_from_50"]:+.1f}pt) = <b>{total_score}점</b> · ATR(14) {quant_meta["atr_pct"]:.2f}%</span></div>'
    f'<div class="quant-audit-grid">'
    f'<div class="quant-audit-item"><div class="quant-audit-title"><span>① 수급·변동성 (tanh 정규화)</span><span>{q_scores["flow"]}점</span></div>'
    f'<div class="quant-audit-contrib"><span>가중 {int(qw[0]*100)}% → <b>{w_pts["flow"]:.1f}점</b></span><span>중립대비 <b>{n_ctr["flow"]:+.1f}pt</b></span></div>'
    f'<div class="quant-audit-metric">{quant_meta["flow_sub"]}</div>'
    f'<div class="quant-audit-desc">5일 거래량 대비 외인·기관 순매수 비율(%), 연속 매수일수, Z-Score({tech["z_score"]:+.2f}σ) 및 VIX 결합 정규화</div></div>'
    f'<div class="quant-audit-item"><div class="quant-audit-title"><span>② 컨센서스 (기대수익률 스케일)</span><span>{q_scores["ib"]}점</span></div>'
    f'<div class="quant-audit-contrib"><span>가중 {int(qw[1]*100)}% → <b>{w_pts["ib"]:.1f}점</b></span><span>중립대비 <b>{n_ctr["ib"]:+.1f}pt</b></span></div>'
    f'<div class="quant-audit-metric">{quant_meta["ib_sub"]}</div>'
    f'<div class="quant-audit-desc">목표가 괴리율(±22% 기준 tanh 연속 함수) 및 애널리스트 매수·강력매수 비중 가중 결합</div></div>'
    f'<div class="quant-audit-item"><div class="quant-audit-title"><span>③ 거시·ATR 보정 추세</span><span>{q_scores["macro"]}점</span></div>'
    f'<div class="quant-audit-contrib"><span>가중 {int(qw[2]*100)}% → <b>{w_pts["macro"]:.1f}점</b></span><span>중립대비 <b>{n_ctr["macro"]:+.1f}pt</b></span></div>'
    f'<div class="quant-audit-metric">{quant_meta["macro_sub"]}</div>'
    f'<div class="quant-audit-desc">미 10년물 국채금리 편차, 10Y-3M 스프레드, 60일 이격도를 종목 고유 변동성(ATR)으로 표준화</div></div>'
    f'<div class="quant-audit-item"><div class="quant-audit-title"><span>④ 미시 밸류 (이익수익률·로그PBR)</span><span>{q_scores["micro"]}점</span></div>'
    f'<div class="quant-audit-contrib"><span>가중 {int(qw[3]*100)}% → <b>{w_pts["micro"]:.1f}점</b></span><span>중립대비 <b>{n_ctr["micro"]:+.1f}pt</b></span></div>'
    f'<div class="quant-audit-metric">{quant_meta["micro_sub"]}</div>'
    f'<div class="quant-audit-desc">PER 역수(이익수익률 E/P) 및 PBR 로그 스케일 정규화로 극단치 왜곡 방지</div></div>'
    f'</div></div>',
    unsafe_allow_html=True,
)

st.markdown(
    f'<div class="mid-long-card">'
    f'<div class="mid-long-header">'
    f'<div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">'
    f'<span class="mid-long-badge">중장기 관점 의견 (3~6개월 · 1년+)</span>'
    f'<strong style="font-size:0.98rem; color:#0f172a;">{html.escape(market_data["name"])} 퀀트 분석 기반 중장기 전략</strong></div>'
    f'<div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">'
    f'<span class="mid-long-tag">중장기 지수 {ml_view["long_score"]}점</span>'
    f'<span class="tag-chip" style="margin:0;">{ml_view["badge"]}</span></div></div>'
    f'<div style="font-size:0.88rem; color:#1e293b; line-height:1.55;">{ml_view["lead"]}</div>'
    f'<div class="mid-long-grid">'
    f'<div class="mid-long-box"><div class="mid-long-box-title">중기 추세 · 목표가·밸류 여력</div><div class="mid-long-box-body">{ml_view["trend_desc"]}</div></div>'
    f'<div class="mid-long-box"><div class="mid-long-box-title">수급 지속성 · 금리·변동성 환경</div><div class="mid-long-box-body">{ml_view["macro_desc"]}</div></div>'
    f'<div class="mid-long-box"><div class="mid-long-box-title">중장기(3~6M / 1Y+) 대응 방향</div><div class="mid-long-box-body">{ml_view["plan_desc"]}</div></div>'
    f'</div></div>',
    unsafe_allow_html=True,
)

st.markdown(
    f'<div class="sub-card" style="padding:16px 20px; margin-bottom:10px;"><div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:10px;">'
    f'<div><span class="tag-chip">DAILY CHART &amp; INDICATORS</span><div class="tab-banner-title">{html.escape(market_data["name"])} ({html.escape(market_data["ticker"])}) 일간 차트 · 이평선·볼린저·타점</div></div>'
    f'<div class="chart-meta-stack">'
    f'<span>20일선 {market_data["ma20"]:{fmt}}{unit} · 60일선 {market_data["ma60"]:{fmt}}{unit}</span>'
    f'<span>Z-Score {tech["z_score"]:+.2f}σ · StochRSI {tech["stoch_rsi"]:.1f} · ATR {tech["atr_pct"]:.2f}%</span>'
    f'</div></div></div>',
    unsafe_allow_html=True,
)
_render_plotly(build_price_chart(market_data, chart_height=350, show_trade_lines=True), config=TOUCH_CHART_CONFIG, key="top_daily_chart")

tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9 = st.tabs([
    "1. VIX · 채권 & 글로벌 수급",
    "2. 종목 수급 (외국인·기관)",
    "3. 국내증권 · 해외IB 컨센서스",
    "4. 거시·미시 지표",
    "5. 최근 뉴스 (호재 vs 악재)",
    "6. 기술적 매수·매도 & 시나리오",
    "7. 퀀트 추천 종목 (3개월+ 중장기)",
    "8. 계좌별 인기 ETF (최근 6개월)",
    "9. 월배당 TOP 7 (분배율·TR)",
])

with tab1:
    st.markdown('<div class="sub-card"><span class="tag-chip">SENTIMENT · VOLATILITY & BONDS</span><div class="tab-banner-title">나스닥 100 선물, CNN 공포·탐욕 지수, VIX 및 주요 채권 지표</div></div>', unsafe_allow_html=True)
    vix_series = fetch_vix_history("6mo")
    cnn_fg = fetch_cnn_fear_and_greed(vix_bonds["VIX"]["val"] if vix_bonds.get("VIX") else None, vix_series)
    df_global = fetch_global_flows()

    vix_d, us10_d, us3m_d, tlt_d, hyg_d, spr_val = (vix_bonds.get(k) for k in ("VIX", "US10Y", "US3M", "TLT", "HYG", "spread_10y_3m"))
    tiles = [
        ("나스닥 100 선물 (NQ=F)", f"{nq_d['val']:,.2f}" if nq_d else "-", f"전일비 {nq_d['chg']:+.2f} ({nq_d['pct']:+.2f}%)" if nq_d else "조회 대기", "해외 야간·기술주 선행 온도 참고 지표"),
        ("CBOE VIX 지수", f"{vix_d['val']:.2f}" if vix_d else "-", f"전일비 {vix_d['chg']:+.2f} ({vix_d['pct']:+.2f}%)" if vix_d else "조회 대기", "20 미만 안정, 20~30 경계, 30 이상 공포 구간"),
        ("미국 10년물 국채금리", f"{us10_d['val']:.2f}%" if us10_d else "-", f"전일비 {us10_d['chg']:+.2f}%p" if us10_d else "조회 대기", "장기 할인율·성장주 밸류에이션 기준 금리"),
        ("미 10Y-3M 금리차", f"{spr_val:+.2f}%p" if spr_val is not None else "-", f"3개월물 {us3m_d['val']:.2f}%" if us3m_d else "단기금리 대기", "플러스 전환/확대 시 경기·유동성 국면 점검"),
        ("미 장기국채 ETF (TLT)", f"${tlt_d['val']:.2f}" if tlt_d else "-", f"전일비 {tlt_d['pct']:+.2f}%" if tlt_d else "조회 대기", "금리 하락·안전선호 유입 시 반등, 금리 상승 시 하락"),
        ("미 하이일드 채권 (HYG)", f"${hyg_d['val']:.2f}" if hyg_d else "-", f"전일비 {hyg_d['pct']:+.2f}%" if hyg_d else "조회 대기", "신용스프레드 안정 여부 확인 (하락 시 신용 경계)"),
    ]
    for c_box, (lbl, v_s, s_s, g_s) in zip(st.columns(6), tiles):
        with c_box:
            st.markdown(_stat_tile_html(lbl, v_s, s_s, g_s), unsafe_allow_html=True)
    st.write("")
    gl, gr = st.columns([1.05, 1.55])
    with gl:
        st.markdown(build_cnn_fear_greed_html(cnn_fg), unsafe_allow_html=True)
    with gr:
        _render_plotly(build_vix_chart(vix_series), config=TOUCH_CHART_CONFIG, key="vix_chart")

    st.write("")
    st.markdown('<div class="sub-card"><span class="tag-chip">GLOBAL SECTOR & REGION FLOWS</span><div class="tab-banner-title">글로벌 업종·지역 ETF 자금 순환 및 상대 강도</div></div>', unsafe_allow_html=True)
    if not df_global.empty:
        _render_df(df_global, hide_index=True)
        g_plot = df_global.copy()
        g_plot["_r1"] = pd.to_numeric(g_plot["1개월 수익"].str.replace("%", "", regex=False), errors="coerce")
        g_plot = g_plot.dropna(subset=["_r1"]).sort_values("_r1", ascending=True)
        if not g_plot.empty:
            fig_g = go.Figure(go.Bar(
                x=g_plot["ETF"],
                y=g_plot["_r1"],
                marker_color=["#dc2626" if x >= 0 else "#2563eb" for x in g_plot["_r1"]],
                text=[f"{x:+.2f}%" for x in g_plot["_r1"]],
                textposition="outside",
            ))
            fig_g.update_layout(**_base_bar_layout(height=270))
            fig_g.update_yaxes(title_text="1개월 수익률 (%)")
            _render_plotly(fig_g, config=TOUCH_CHART_CONFIG, key="global_flow_chart")
    else:
        st.info("글로벌 ETF 추이 데이터를 불러오지 못했습니다.")

with tab2:
    st.markdown(f'<div class="sub-card"><span class="tag-chip">INVESTOR FLOW</span><div class="tab-banner-title">{html.escape(market_data["name"])} 외국인·기관 수급 및 수급 점수({q_scores["flow"]}점)</div></div>', unsafe_allow_html=True)
    if market_data["is_kr"]:
        t_rows = []
        if kis_flow:
            for r in kis_flow[:7]:
                if isinstance(r, dict):
                    dt_s = str(r.get("stck_bsop_date") or "")
                    fv, ov, pv = _safe_signed_float(r.get("frgn_ntby_qty")), _safe_signed_float(r.get("orgn_ntby_qty")), _safe_signed_float(r.get("prsn_ntby_qty"))
                    if dt_s and (fv is not None or ov is not None):
                        t_rows.append({"일자": dt_s, "외국인 순매수(주)": int(fv or 0), "기관 순매수(주)": int(ov or 0), "개인 순매수(주)": int(pv or 0)})
        if not t_rows:
            for r in (naver_fund.get("naver_deal_trends") or [])[:7]:
                t_rows.append({"일자": r["bizdate"], "외국인 순매수(주)": int(r.get("foreignerPureBuyQuant") or 0), "기관 순매수(주)": int(r.get("organPureBuyQuant") or 0), "개인 순매수(주)": int(r.get("indiPureBuyQuant") or 0)})
        if t_rows:
            # 표는 최신순, 바 차트는 최근 날짜가 오른쪽에 오도록 오름차순 정렬
            df_t = pd.DataFrame(t_rows)
            _render_df(df_t, hide_index=True)

            df_chart = df_t.sort_values("일자", ascending=True).reset_index(drop=True)
            df_chart["일자_라벨"] = df_chart["일자"].astype(str)
            fig_f = go.Figure()
            fig_f.add_trace(go.Bar(x=df_chart["일자_라벨"], y=df_chart["외국인 순매수(주)"], name="외국인 순매수(주)", marker_color="#4f46e5"))
            fig_f.add_trace(go.Bar(x=df_chart["일자_라벨"], y=df_chart["기관 순매수(주)"], name="기관 순매수(주)", marker_color="#10b981"))
            fig_f.update_layout(**_base_bar_layout(height=280, barmode="group"))
            fig_f.update_xaxes(type="category")
            _render_plotly(fig_f, config=TOUCH_CHART_CONFIG, key="kr_flow_chart")
        else:
            st.info(kis_err or "일별 외국인·기관 순매수 수급 데이터를 조회 중입니다.")
    else:
        st.info(f"미국·해외 종목은 1일 거래량 비율({quant_meta['vol_ratio']:.2f}x), Z-Score({tech['z_score']:+.2f}σ), VIX({quant_meta['vix_val']:.1f})를 결합해 수급·변동성 점수 {q_scores['flow']}점을 산출합니다.")

with tab3:
    st.markdown(f'<div class="sub-card"><span class="tag-chip">CONSENSUS · ANALYST & IB</span><div class="tab-banner-title">{html.escape(market_data["name"])} 증권사 컨센서스 및 목표주가 분석</div></div>', unsafe_allow_html=True)
    if market_data["is_kr"]:
        t_mean, t_high, t_low, rec_lbl, acnt, cnts, reps = (
            kr_consensus.get("target_mean"), kr_consensus.get("target_high"), kr_consensus.get("target_low"),
            kr_consensus.get("recomm_label") or "매수 우위", kr_consensus.get("analyst_cnt") or 0,
            kr_consensus.get("counts") or {}, kr_consensus.get("reports") or [],
        )
        up_s = f"현재가 대비 {((t_mean / market_data['price'] - 1) * 100):+.1f}%" if (t_mean and market_data["price"] > 0) else "목표가 기준"
        for c_b, (l, v, s) in zip(st.columns(4), [
            ("국내 증권사 투자의견", str(rec_lbl), f"집계 리포트 {acnt}건"),
            ("평균 목표주가", _fmt_num(t_mean, "원", ",.0f"), up_s),
            ("목표주가 최고 / 최저", f"{_fmt_num(t_high, '', ',.0f')} / {_fmt_num(t_low, '', ',.0f')}", "원 기준 레인지"),
            ("의견 분포", f"매수 {cnts.get('강력매수',0)+cnts.get('매수',0)} · 중립 {cnts.get('중립/보유',0)}", f"축소/매도 {cnts.get('비중축소/매도',0)}"),
        ]):
            with c_b:
                st.markdown(_stat_tile_html(l, v, s, sm=True), unsafe_allow_html=True)
        st.write("")
        if reps:
            _render_df(pd.DataFrame([{"증권사": r.get("증권사", "-"), "투자의견": r.get("투자의견", "매수"), "목표주가": _fmt_num(r.get("목표주가"), "원", ",.0f"), "리포트 제목": r.get("리포트 제목", "-"), "발행일": r.get("발행일", "-")} for r in reps[:10]]), hide_index=True)
        else:
            st.info("현재 집계된 국내 증권사 리포트가 없습니다.")
        gib = market_data.get("global_ib_reports") or []
        if gib:
            st.write("")
            st.markdown(f'<div class="sub-card"><span class="tag-chip">GLOBAL IB ON KOREA</span><div class="tab-banner-title">해외 IB {html.escape(market_data["name"])} 관련 최근 보도</div></div>', unsafe_allow_html=True)
            _render_df(pd.DataFrame(gib), hide_index=True)
    else:
        info_d = market_data["_info"]
        t_mean, t_high, t_low, acnt = _safe_float(info_d.get("targetMeanPrice")), _safe_float(info_d.get("targetHighPrice")), _safe_float(info_d.get("targetLowPrice")), int(_safe_float(info_d.get("numberOfAnalystOpinions")) or 0)
        rec_raw = str(info_d.get("recommendationKey") or "").upper().replace("_", " ")
        rec_lbl = f"{rec_raw} ({acnt}명)" if (rec_raw and acnt > 0) else (rec_raw or ("매수 우위" if q_scores["ib"] >= 65 else "중립/관망"))
        up_s = f"현재가 대비 {((t_mean / market_data['price'] - 1) * 100):+.1f}%" if (t_mean and market_data["price"] > 0) else "월가 컨센서스"
        for c_b, (l, v, s) in zip(st.columns(4), [
            ("월가 애널리스트 의견", rec_lbl, f"커버리지 {acnt}명" if acnt > 0 else "컨센서스 기준"),
            ("평균 목표주가 (Mean)", _fmt_num(t_mean, f" {market_data['currency']}", ",.2f"), up_s),
            ("목표주가 High / Low", f"{_fmt_num(t_high, '', ',.2f')} / {_fmt_num(t_low, '', ',.2f')}", f"{market_data['currency']} 레인지"),
            ("IB 컨센서스 점수", f"{q_scores['ib']}점", f"가중 {int(qw[1]*100)}% 반영"),
        ]):
            with c_b:
                st.markdown(_stat_tile_html(l, v, s, sm=True), unsafe_allow_html=True)
        gib = market_data.get("global_ib_reports") or []
        if gib:
            st.write("")
            st.markdown(f'<div class="sub-card"><span class="tag-chip">GLOBAL IB CONSENSUS</span><div class="tab-banner-title">해외 IB {html.escape(market_data["ticker"])} 투자의견·목표가 뉴스</div></div>', unsafe_allow_html=True)
            _render_df(pd.DataFrame(gib), hide_index=True)

with tab4:
    st.markdown(f'<div class="sub-card"><span class="tag-chip">MACRO & MICRO METRICS</span><div class="tab-banner-title">{html.escape(market_data["name"])} 거시 금리·환율 및 미시 밸류에이션 지표</div></div>', unsafe_allow_html=True)
    us10_d, fx_d = vix_bonds.get("US10Y"), vix_bonds.get("USDKRW")
    for c_b, (l, v, s) in zip(st.columns(4), [
        ("미국 10년물 국채금리", f"{us10_d['val']:.2f}%" if us10_d else "-", f"전일비 {us10_d['chg']:+.2f}%p" if us10_d else "조회 대기"),
        ("원/달러 환율 (USD/KRW)", f"{fx_d['val']:,.2f}원" if fx_d else "-", f"전일비 {fx_d['chg']:+.2f}원" if fx_d else "조회 대기"),
        ("PER / 추정PER", f"{_fmt_num(per_val, '배', ',.1f')} / {_fmt_num(fwd_per_val, '배', ',.1f')}", "주가수익비율(낮을수록 이익대비 저평가)"),
        ("PBR / 외국인 지분율", f"{_fmt_num(pbr_val, '배', ',.2f')} / {_fmt_num(frgn_rate, '%', ',.2f')}", "장부가치 대비 배수 및 외인 보유율"),
    ]):
        with c_b:
            st.markdown(_stat_tile_html(l, v, s, sm=True), unsafe_allow_html=True)

with tab5:
    nb = market_data["news_bundle"]
    w_days = nb.get("window_days", 3)
    st.markdown(f'<div class="sub-card"><span class="tag-chip">NEWS SENTIMENT · {w_days}D WINDOW</span><div class="tab-banner-title">{html.escape(market_data["name"])} 최근 {w_days}일 호재 vs 악재 뉴스 비교</div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="news-verdict-box"><div style="font-size:0.8rem; font-weight:800; color:#3730a3; margin-bottom:4px;">종합 뉴스 판정 · {nb["dominant"]}</div><div style="font-size:0.88rem; color:#1e293b; line-height:1.52;">{nb["summary_line"]}</div></div>', unsafe_allow_html=True)
    c_pos, c_neg = st.columns(2)
    for col_box, items, cls_card, cls_badge, cls_item, cls_link, badge_txt, empty_txt in [
        (
            c_pos,
            nb["pos"],
            "news-card-pos",
            "news-badge-pos",
            "news-item-pos",
            "news-link-pos",
            "긍정 · 호재 요인",
            "최근 기간 내 뚜렷한 호재 기사가 적습니다.",
        ),
        (
            c_neg,
            nb["neg"],
            "news-card-neg",
            "news-badge-neg",
            "news-item-neg",
            "news-link-neg",
            "부정 · 악재·리스크 요인",
            "최근 기간 내 뚜렷한 악재 기사가 적습니다.",
        ),
    ]:
        with col_box:
            st.markdown(
                f'<div class="{cls_card}">'
                f'<span class="{cls_badge}">{badge_txt}</span>'
                f'<div style="font-size:0.96rem; font-weight:800; color:#0f172a; margin-bottom:10px;">{badge_txt} TOP 10</div>',
                unsafe_allow_html=True,
            )
            if items:
                for it in items:
                    dt = _clean_display_text(it.get("ko_title") or it.get("title"), "")
                    if not dt:
                        continue
                    ot = _clean_display_text(it.get("title"), "")
                    sub_o = f'<div class="news-item-orig">원문: {html.escape(ot)}</div>' if (ot and ot != dt) else ""
                    u = _sanitize_url(it.get("url") or "")
                    th = (
                        f'<a class="{cls_link}" href="{html.escape(u)}" target="_blank" rel="noopener noreferrer">{html.escape(dt)}</a>'
                        f'<a class="news-ext-pill" href="{html.escape(u)}" target="_blank" rel="noopener noreferrer">원문 ↗</a>'
                        if u
                        else html.escape(dt)
                    )
                    ft = f" · {html.escape(it['fallback_tag'])}" if it.get("fallback_tag") else ""
                    st.markdown(
                        f'<div class="{cls_item}"><div class="news-item-title">{th}</div>'
                        f'<div style="font-size:0.72rem; color:#475569; margin-top:4px;">{html.escape(it.get("source",""))} · {html.escape(it.get("pub_date",""))}{ft}</div>{sub_o}</div>',
                        unsafe_allow_html=True,
                    )
            else:
                st.info(empty_txt)
            st.markdown("</div>", unsafe_allow_html=True)

with tab6:
    st.markdown(f'<div class="sub-card"><span class="tag-chip">TECHNICAL SIGNALS</span><div class="tab-banner-title">{html.escape(market_data["name"])} 기술적 매수·매도 타점 및 시나리오</div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="sub-card"><div style="font-size:0.95rem; font-weight:800; color:#0f172a; margin-bottom:6px;">{tech["signal_title"]}</div><div style="font-size:0.86rem; color:#334155; line-height:1.5;">{tech["signal_desc"]}</div></div>', unsafe_allow_html=True)

    for c_b, (l, v, s, card_cls) in zip(st.columns(4), [
        ("1차 · 2차 매수가", f"{tech['buy_1']:{fmt}} / {tech['buy_2']:{fmt}}{unit}", f"3차 매수 {tech['buy_3']:{fmt}}{unit}", "tech-card-buy"),
        ("1차 · 2차 매도가", f"{tech['sell_1']:{fmt}} / {tech['sell_2']:{fmt}}{unit}", f"3차 목표 {tech['sell_3']:{fmt}}{unit}", "tech-card-sell"),
        ("손절·관망 기준선", f"{tech['stop_ref']:{fmt}}{unit}", "지지 이탈 시 비중 축소", "tech-card-stop"),
        ("Z-Score / StochRSI", f"{tech['z_score']:+.2f}σ / {tech['stoch_rsi']:.1f}", f"20일선 {market_data['ma20']:{fmt}}{unit}", ""),
    ]):
        with c_b:
            st.markdown(f'<div class="tech-target-card {card_cls}"><div class="tech-target-lbl">{l}</div><div class="tech-target-val">{v}</div><div class="tech-target-sub">{s}</div></div>', unsafe_allow_html=True)

    # 요청 반영: 기술적 매수·매도 맨 밑에 있던 일봉 차트는 제거함

with tab7:
    st.markdown(
        '<div class="sub-card"><span class="tag-chip">QUANT SCREENER · 3M+ MID & LONG</span>'
        '<div class="tab-banner-title">3개월 이상 중장기 관점 퀀트 추천 종목 (국내 전략섹터 가중 · 미국 성장·퀄리티)</div>'
        '<div style="font-size:0.82rem; color:#475569; margin-top:4px;">'
        '국내 종목은 <b>반도체·우주·방산·조선·자동차·로봇</b> 6대 핵심 섹터 가중치와 ROE·영업이익률·PER·목표가 여력을 결합해 산출하며, '
        '미국 종목은 60일·120일 추세 강도, 52주 고점 근접도, 이익 성장·퀄리티, 월가 목표가 괴리를 종합합니다.</div></div>',
        unsafe_allow_html=True,
    )

    sc_col1, sc_col2, sc_col3 = st.columns([1.4, 1.4, 1.2])
    with sc_col1:
        scr_market = st.radio("시장 선택", ["국내 (KR)", "미국 (US)"], horizontal=True, key="scr_market_radio")
    with sc_col2:
        scr_horizon = st.selectbox("추천 기준 시계", ["장기 (1년+)", "중기 (3~6개월)", "중장기 균형 (3M~1Y+)"], index=0, key="scr_horizon_sel")
    with sc_col3:
        st.write("")
        if st.button("퀀트 유니버스 재계산", key="scr_refresh_btn"):
            run_quant_screener.clear()
            _fetch_screener_ticker_meta.clear()

    m_code = "KR" if scr_market.startswith("국내") else "US"
    with st.spinner(f"{scr_market} 유니버스 20개 종목 퀀트 점수 산출 중..."):
        scr_rows = run_quant_screener(m_code)

    if not scr_rows:
        st.info("퀀트 스크리너 데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.")
    else:
        if scr_horizon.startswith("장기"):
            s_key, r_key, card_cls, mode_lbl = "score_long", "reason_long", "rec-card-long", "장기(1년+) 퀀트 점수"
        elif scr_horizon.startswith("중기"):
            s_key, r_key, card_cls, mode_lbl = "score_mid", "reason_mid", "rec-card-mid", "중기(3~6개월) 퀀트 점수"
        else:
            s_key, r_key, card_cls, mode_lbl = "score_blend", "reason_blend", "rec-card-blend", "중장기 균형 퀀트 점수"

        ranked = sorted(scr_rows, key=lambda x: x[s_key], reverse=True)
        top5 = ranked[:5]

        st.markdown(f"#### 🏆 {scr_market} {mode_lbl} TOP 5")
        for idx, item in enumerate(top5, start=1):
            is_k = item["is_kr"]
            p_str = f"{item['price']:,.0f}원" if is_k else f"${item['price']:,.2f}"
            per_s = f"{item['per']:.1f}x" if _is_valid_num(item.get("per")) else "-"
            roe_s = f"{item['roe']:.1f}%" if _is_valid_num(item.get("roe")) else "-"
            up_s = f"{item['upside']:+.1f}%" if _is_valid_num(item.get("upside")) else "-"
            safe_name = _clean_display_text(item["name"], item["ticker"])
            safe_sec = _clean_display_text(item["sector"], "Equity")
            safe_reason = _clean_display_text(item[r_key], "중장기 퀀트 팩터 상위")

            c_card, c_act = st.columns([4.2, 1.0])
            with c_card:
                st.markdown(
                    f'<div class="rec-card {card_cls}">'
                    f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">'
                    f'<div><span class="rec-rank-pill">TOP {idx}</span>'
                    f'<strong style="font-size:1.02rem; color:#0f172a;">{html.escape(safe_name)}</strong>'
                    f'<span class="stock-ticker">{html.escape(item["ticker"])}</span>'
                    f'<span class="tag-chip tag-gray" style="margin-left:6px;">{html.escape(safe_sec)}</span></div>'
                    f'<span class="rec-score-pill">{item[s_key]}점</span></div>'
                    f'<div class="rec-metrics">현재가 {p_str} ({item["chg_pct"]:+.2f}%) · 60D {item["g60"]:+.1f}% · 120D {item["g120"]:+.1f}% · PER {per_s} · ROE {roe_s} · 목표가여력 {up_s}</div>'
                    f'<div class="rec-reason"><b>선정 근거:</b> {html.escape(safe_reason)}</div></div>',
                    unsafe_allow_html=True,
                )
            with c_act:
                st.write("")
                st.write("")
                if st.button("종목 상세 분석", key=f"pick_analyze_{m_code}_{item['ticker']}_{idx}"):
                    st.session_state["_pending_selected_query"] = safe_name
                    st.rerun()

        st.write("")
        with st.expander(f"전체 {len(ranked)}개 스크리닝 종목 비교표 보기", expanded=False):
            tbl_rows = []
            for rank_i, it in enumerate(ranked, start=1):
                is_k = it["is_kr"]
                tbl_rows.append({
                    "순위": rank_i,
                    "종목명": _clean_display_text(it["name"], it["ticker"]),
                    "티커": it["ticker"],
                    "섹터": _clean_display_text(it["sector"], "Equity"),
                    "현재가": f"{it['price']:,.0f}원" if is_k else f"${it['price']:,.2f}",
                    "60D 수익": f"{it['g60']:+.1f}%",
                    "120D 수익": f"{it['g120']:+.1f}%",
                    "PER": f"{it['per']:.1f}" if _is_valid_num(it.get("per")) else "-",
                    "ROE": f"{it['roe']:.1f}%" if _is_valid_num(it.get("roe")) else "-",
                    "장기점수": it["score_long"],
                    "중기점수": it["score_mid"],
                    "핵심 근거": _clean_display_text(it[r_key], ""),
                })
            _render_df(pd.DataFrame(tbl_rows), hide_index=True)

with tab8:
    st.markdown(
        '<div class="sub-card"><span class="tag-chip">ACCOUNT ETF GUIDE · 6M POPULAR</span>'
        '<div class="tab-banner-title">계좌별 인기 ETF (ISA · 연금저축 · IRP · 일반 증권 계좌 · 최근 6개월)</div>'
        '<div style="font-size:0.82rem; color:#475569; margin-top:4px;">'
        '각 계좌의 세제 혜택과 운용 규제 특성을 반영해 <b>최근 6개월간 투자자 선호·관심이 높았던 대표 ETF TOP 10</b>과 '
        '계좌별 <b>핵심 추천 5개 · 추천 이유</b>를 정리했습니다. (실제 매수 전 분배금·보수·위험자산 한도를 확인하세요.)</div></div>',
        unsafe_allow_html=True,
    )

    all_acct_tickers = tuple(dict.fromkeys([e["ticker"] for a in ACCOUNT_POPULAR_ETFS_6M for e in a["popular_etfs"]]))
    with st.spinner("계좌별 인기 ETF 시세·6개월 추이 및 종목명 조회 중..."):
        acct_prices = fetch_snapshot_prices_map(all_acct_tickers)
        acct_names_map = fetch_live_etf_names_map(all_acct_tickers)

    acct_sub_tabs = st.tabs(["ISA", "연금저축", "IRP", "일반 증권 계좌"])
    for sub_t, acct in zip(acct_sub_tabs, ACCOUNT_POPULAR_ETFS_6M):
        with sub_t:
            a_key = acct["account_key"]
            _render_pick5_box(f"⭐ {acct['account_title'].split(' 인기')[0]} 핵심 추천 5개 · 추천 이유", ACCOUNT_PICKS_BY_KEY.get(a_key, []))

            st.markdown(
                f'<div class="acct-card"><span class="acct-badge">{html.escape(a_key)} · 6M POPULAR TOP 10</span>'
                f'<div style="font-size:1.05rem; font-weight:800; color:#0f172a; margin-bottom:4px;">{html.escape(acct["account_title"])}</div>'
                f'<div style="font-size:0.83rem; color:#3730a3; font-weight:700; margin-bottom:6px;">세제·규정 포인트: {html.escape(acct["tax_benefit"])}</div>'
                f'<div style="font-size:0.83rem; color:#334155; line-height:1.5;">{html.escape(acct["strategy_note"])}</div></div>',
                unsafe_allow_html=True,
            )

            rows_etf = []
            for idx_e, ef in enumerate(acct["popular_etfs"], start=1):
                sym_e = ef["ticker"]
                pm = acct_prices.get(sym_e) or {}
                pr_v = pm.get("price")
                r6_v = pm.get("ret_6m_pct")
                is_k_e = bool(pm.get("is_kr", sym_e.endswith((".KS", ".KQ"))))
                p_str = (f"{pr_v:,.0f}원" if is_k_e else f"${pr_v:,.2f}") if _is_valid_num(pr_v) else "-"
                r6_str = f"{r6_v:+.2f}%" if _is_valid_num(r6_v) else "-"
                clean_etf_name = _resolve_etf_display_name(
                    sym_e,
                    [acct_names_map.get(sym_e), ef.get("etf")],
                    fallback=ef.get("etf") or sym_e,
                )
                rows_etf.append({
                    "순위": f"{idx_e}위",
                    "ETF명": clean_etf_name,
                    "티커": sym_e,
                    "유형": _clean_display_text(ef.get("category"), "ETF"),
                    "현재가": p_str,
                    "6M 가격추이": r6_str,
                    "선호·편입 이유": _clean_display_text(ef.get("why"), ""),
                })
            _render_df(pd.DataFrame(rows_etf), hide_index=True)

with tab9:
    st.markdown(
        '<div class="sub-card"><span class="tag-chip">MONTHLY DIVIDEND TOP 7 · RATE & 6M TR</span>'
        '<div class="tab-banner-title">월배당 ETF TOP 7 — 분배율(연·월) &amp; 6개월 토탈리턴(6M TR) 비교</div>'
        '<div style="font-size:0.82rem; color:#475569; margin-top:4px;">'
        '커버드콜·인컴형 월배당 ETF는 <b>높은 분배율과 원금·주가 변동이 합산된 총수익률(TR)이 다를 수 있습니다.</b> '
        '분배율 비중과 6개월 토탈리턴(TR) 비중을 조절해 본인 성향에 맞는 순위를 확인해 보세요.</div></div>',
        unsafe_allow_html=True,
    )

    w_col1, w_col2, w_col3 = st.columns([1.5, 1.5, 1.0])
    with w_col1:
        tr_weight_pct = st.slider("6개월 토탈리턴(6M TR) 비중 (%)", min_value=0, max_value=100, value=50, step=10, key="div_tr_w_slider")
    with w_col2:
        rate_weight_pct = 100 - tr_weight_pct
        st.markdown(
            f'<div class="stat-tile" style="padding:10px 14px;"><div class="stat-tile-lbl">분배율 비중 (자동 보완)</div>'
            f'<div class="stat-tile-val-sm">{rate_weight_pct}% : TR {tr_weight_pct}%</div>'
            f'<div class="stat-tile-sub">총수익률(TR) 중시 시 TR 비중 상향</div></div>',
            unsafe_allow_html=True,
        )
    with w_col3:
        st.write("")
        if st.button("분배율·TR 재계산", key="div_tr_recalc_btn"):
            compute_6m_total_return_pct.clear()
            fetch_snapshot_prices_map.clear()
            fetch_live_etf_names_map.clear()

    custom_items = [
        {**it, "tr_weight": tr_weight_pct / 100.0, "rate_weight": rate_weight_pct / 100.0}
        for it in MONTHLY_DIVIDEND_TOP_7
    ]
    div_tickers = tuple([it["ticker"] for it in custom_items])
    with st.spinner("월배당 TOP 7 종목의 6개월 토탈리턴(TR) 및 시세 산출 중..."):
        ranked_div7 = rank_monthly_dividend_top7(custom_items)
        div_prices = fetch_snapshot_prices_map(div_tickers)
        div_names_map = fetch_live_etf_names_map(div_tickers)

    by_rate = sorted(ranked_div7, key=lambda x: x["rate_score"], reverse=True)
    by_tr = sorted(
        ranked_div7,
        key=lambda x: (x["actual_6m_tr_pct"] if _is_valid_num(x.get("actual_6m_tr_pct")) else -999.0, x["combo_score"]),
        reverse=True,
    )

    col_r, col_t = st.columns(2)
    with col_r:
        st.markdown("#### 💰 분배율 기준 상위 3개")
        for idx_r, it in enumerate(by_rate[:3], start=1):
            clean_nm = _resolve_etf_display_name(it["ticker"], [div_names_map.get(it["ticker"]), it.get("name")], fallback=it.get("name") or it["ticker"])
            st.markdown(
                f'<div class="div-top-card"><div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">'
                f'<div><span class="rec-rank-pill">분배 {idx_r}위</span><strong style="color:#0f172a;">{html.escape(clean_nm)}</strong>'
                f'<span class="stock-ticker">{html.escape(it["ticker"])}</span></div>'
                f'<span class="div-rate-pill">{html.escape(it["rate_label"])}</span></div>'
                f'<div style="font-size:0.82rem; color:#334155; margin-top:6px;">{html.escape(it["note"])}</div></div>',
                unsafe_allow_html=True,
            )

    with col_t:
        st.markdown("#### 📈 6개월 토탈리턴(6M TR) 기준 상위 3개")
        for idx_t, it in enumerate(by_tr[:3], start=1):
            tr_v = it.get("actual_6m_tr_pct")
            tr_disp = f"6M TR {tr_v:+.2f}%" if _is_valid_num(tr_v) else "6M TR 집계중"
            clean_nm = _resolve_etf_display_name(it["ticker"], [div_names_map.get(it["ticker"]), it.get("name")], fallback=it.get("name") or it["ticker"])
            st.markdown(
                f'<div class="tr-top-card"><div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">'
                f'<div><span class="rec-rank-pill">TR {idx_t}위</span><strong style="color:#0f172a;">{html.escape(clean_nm)}</strong>'
                f'<span class="stock-ticker">{html.escape(it["ticker"])}</span></div>'
                f'<span class="tr-rate-pill">{tr_disp}</span></div>'
                f'<div style="font-size:0.82rem; color:#334155; margin-top:6px;">{html.escape(it["note"])}</div></div>',
                unsafe_allow_html=True,
            )

    st.write("")
    st.markdown("#### 📊 월배당 ETF TOP 7 종합 비교표 (분배율 vs 6M TR)")
    div_table_rows = []
    for rank_i, it in enumerate(ranked_div7, start=1):
        sym_d = it["ticker"]
        pm = div_prices.get(sym_d) or {}
        pr_v = pm.get("price")
        tr_v = it.get("actual_6m_tr_pct")
        clean_nm = _resolve_etf_display_name(sym_d, [div_names_map.get(sym_d), it.get("name")], fallback=it.get("name") or sym_d)
        div_table_rows.append({
            "순위": f"{rank_i}위",
            "ETF명": clean_nm,
            "티커": sym_d,
            "전략": _clean_display_text(it.get("strategy"), ""),
            "분배율(연·월)": _clean_display_text(it.get("rate_label"), ""),
            "6M TR (%)": f"{tr_v:+.2f}%" if _is_valid_num(tr_v) else "-",
            "현재가": f"{pr_v:,.0f}원" if _is_valid_num(pr_v) else "-",
            "종합점수": it["combo_score"],
            "핵심 판단": _clean_display_text(it.get("verdict"), ""),
        })
    _render_df(pd.DataFrame(div_table_rows), hide_index=True)

    st.caption(
        "※ 분배율은 최근 공시·운용사 분배 수준 기준 참고치이며, 6개월 토탈리턴(6M TR)은 최근 6개월 가격 변동과 배당(분배금) 합산을 반영한 추정치입니다. "
        "RISE 200위클리커버드콜(475720.KS)의 6M TR(-38.05%)은 확인된 기준값을 반영했습니다."
    )

st.write("")
st.caption("※ 본 화면의 퀀트 점수·목표가·기술적 기준가·계좌별 ETF 및 월배당 TOP 7은 참고용 데이터이며, 실제 투자 판단과 책임은 투자자 본인에게 있습니다.")
