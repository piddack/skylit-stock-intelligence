import os
import re
import json
import xml.etree.ElementTree as ET
import requests
import pandas as pd
import yfinance as yf
import streamlit as st
import plotly.graph_objects as go
from datetime import datetime
from urllib.parse import quote
from google import genai
from google.genai import types

st.set_page_config(
    page_title="Skylit Stock Intelligence",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    .stApp {
        background: linear-gradient(180deg, #f3f6fb 0%, #eef2f8 100%);
        color: #0f172a;
    }

    /* 탑 내비게이션 바 */
    .top-nav {
        background: #0f172a;
        color: #f8fafc;
        border-radius: 14px;
        padding: 12px 20px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 12px;
        margin-bottom: 16px;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
    }
    .brand-title {
        font-size: 1.15rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: #ffffff;
    }
    .live-pill {
        background: rgba(16, 185, 129, 0.18);
        color: #34d399;
        border: 1px solid rgba(52, 211, 153, 0.4);
        font-size: 0.72rem;
        font-weight: 700;
        padding: 3px 9px;
        border-radius: 999px;
    }
    .meta-pill {
        background: rgba(255, 255, 255, 0.08);
        color: #cbd5e1;
        font-size: 0.78rem;
        padding: 5px 12px;
        border-radius: 999px;
        font-family: 'JetBrains Mono', monospace;
    }

    /* 상단 히어로 요약 카드 */
    .hero-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 18px;
        padding: 22px 24px;
        box-shadow: 0 6px 20px rgba(15, 23, 42, 0.05);
        height: 100%;
    }
    .tag-chip {
        display: inline-block;
        font-size: 0.75rem;
        font-weight: 600;
        padding: 3px 9px;
        border-radius: 6px;
        background: #eef2ff;
        color: #4338ca;
        margin-right: 6px;
    }
    .tag-gray {
        background: #f1f5f9;
        color: #475569;
    }
    .stock-name {
        font-size: 1.85rem;
        font-weight: 800;
        color: #0f172a;
        margin: 8px 0 2px 0;
        letter-spacing: -0.03em;
    }
    .stock-ticker {
        font-size: 0.95rem;
        color: #64748b;
        font-weight: 600;
        font-family: 'JetBrains Mono', monospace;
        margin-left: 6px;
    }
    .price-big {
        font-size: 2.35rem;
        font-weight: 800;
        color: #0f172a;
        font-family: 'JetBrains Mono', monospace;
        letter-spacing: -0.03em;
    }
    .chg-badge-pos {
        display: inline-block;
        background: #dcfce7;
        color: #15803d;
        font-weight: 700;
        font-size: 0.92rem;
        padding: 4px 10px;
        border-radius: 999px;
        margin-left: 10px;
        font-family: 'JetBrains Mono', monospace;
    }
    .chg-badge-neg {
        display: inline-block;
        background: #fee2e2;
        color: #b91c1c;
        font-weight: 700;
        font-size: 0.92rem;
        padding: 4px 10px;
        border-radius: 999px;
        margin-left: 10px;
        font-family: 'JetBrains Mono', monospace;
    }

    /* 미니 점수 바 카드 */
    .mini-score {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 9px 10px;
    }
    .mini-score-top {
        display: flex;
        justify-content: space-between;
        font-size: 0.76rem;
        font-weight: 700;
        color: #334155;
        margin-bottom: 6px;
    }
    .mini-bar-bg {
        height: 5px;
        background: #e2e8f0;
        border-radius: 999px;
        overflow: hidden;
    }
    .mini-bar-fill {
        height: 100%;
        background: #4f46e5;
        border-radius: 999px;
    }

    /* 도넛 매력도 배지 */
    .score-ring {
        width: 104px;
        height: 104px;
        border-radius: 50%;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        margin: 0 auto;
    }
    .score-ring-inner {
        width: 82px;
        height: 82px;
        border-radius: 50%;
        background: #ffffff;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
    }
    .stance-pill {
        background: #eef2ff;
        color: #4338ca;
        font-weight: 700;
        font-size: 0.78rem;
        padding: 5px 12px;
        border-radius: 999px;
        display: inline-block;
        margin-top: 10px;
    }

    /* 핵심 동력 / 경계 리스크 박스 */
    .thesis-pos {
        background: #f0fdf4;
        border: 1px solid #bbf7d0;
        border-radius: 12px;
        padding: 12px 14px;
        margin-bottom: 10px;
    }
    .thesis-neg {
        background: #fef2f2;
        border: 1px solid #fecaca;
        border-radius: 12px;
        padding: 12px 14px;
    }

    /* 탭 스타일 강화 */
    button[data-baseweb="tab"] {
        font-weight: 700 !important;
        font-size: 0.9rem !important;
        padding: 10px 16px !important;
        border-radius: 10px !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background-color: #4f46e5 !important;
        color: #ffffff !important;
    }

    /* 내부 섹션 카드 */
    .sub-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 16px;
        padding: 20px 22px;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
        margin-bottom: 14px;
    }
    .stat-tile {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 14px 16px;
        height: 100%;
    }
    .stat-tile-lbl {
        font-size: 0.76rem;
        color: #64748b;
        font-weight: 600;
    }
    .stat-tile-val {
        font-size: 1.25rem;
        font-weight: 800;
        color: #0f172a;
        font-family: 'JetBrains Mono', monospace;
        margin-top: 4px;
    }
    .stat-tile-sub {
        font-size: 0.78rem;
        color: #475569;
        margin-top: 4px;
    }
</style>
""", unsafe_allow_html=True)

def get_secret_or_env(key_name: str) -> str:
    try:
        if key_name in st.secrets:
            val = str(st.secrets[key_name]).strip()
            if val:
                return val
    except Exception:
        pass
    return str(os.getenv(key_name, "")).strip()

KR_NAME_MAP = {
    "삼성전자": "005930.KS",
    "sk하이닉스": "000660.KS",
    "하이닉스": "000660.KS",
    "현대차": "005380.KS",
    "기아
