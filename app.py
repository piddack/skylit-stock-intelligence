import hashlib
import json
import math
import os
import re
import tempfile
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
    page_title="Skylit Stock Intelligence",
    layout="wide",
    initial_sidebar_state="collapsed",
)

TOUCH_CHART_CONFIG = {
    "scrollZoom": True,
    "displayModeBar": True,
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
}

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }
.stApp { background: linear-gradient(180deg, #f3f6fb 0%, #eef2f8 100%); color: #0f172a; }
.top-nav { background: #0f172a; color: #f8fafc; border-radius: 14px; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin-bottom: 16px; box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12); }
.brand-title { font-size: 1.15rem; font-weight: 800; letter-spacing: -0.02em; color: #ffffff; }
.live-pill { background: rgba(16, 185, 129, 0.18); color: #34d399; border: 1px solid rgba(52, 211, 153, 0.4); font-size: 0.72rem; font-weight: 700; padding: 3px 9px; border-radius: 999px; }
.meta-group { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.meta-pill { background: rgba(255, 255, 255, 0.08); color: #cbd5e1; font-size: 0.78rem; padding: 5px 12px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.nq-pill-pos { background: rgba(239, 68, 68, 0.18); color: #fca5a5; border: 1px solid rgba(248, 113, 113, 0.4); font-size: 0.76rem; font-weight: 700; padding: 5px 11px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.nq-pill-neg { background: rgba(59, 130, 246, 0.18); color: #93c5fd; border: 1px solid rgba(96, 165, 250, 0.4); font-size: 0.76rem; font-weight: 700; padding: 5px 11px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.hero-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 18px; padding: 20px 22px; box-shadow: 0 6px 20px rgba(15, 23, 42, 0.05); height: 100%; }
.tag-chip { display: inline-block; font-size: 0.75rem; font-weight: 600; padding: 3px 9px; border-radius: 6px; background: #eef2ff; color: #4338ca; margin-right: 6px; }
.tag-gray { background: #f1f5f9; color: #475569; }
.tab-banner-title { font-size: 1.05rem; font-weight: 800; color: #0f172a; margin-top: 8px; line-height: 1.4; }
.tab-banner-title-spaced { font-size: 1.05rem; font-weight: 800; color: #0f172a; margin-top: 16px; line-height: 1.4; }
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
.closed-badge { display: inline-block; background: #0f172a; color: #ffffff; font-size: 0.64rem; font-weight: 800; padding: 1px 6px; border-radius: 5px; letter-spacing: 0.02em; }
.live-dot-badge { display: inline-block; background: #dcfce7; color: #15803d; border: 1px solid #86efac; font-size: 0.64rem; font-weight: 800; padding: 1px 6px; border-radius: 5px; }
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
.mini-score-top { display: flex; justify-content: space-between; font-size: 0.76rem; font-weight: 700; color: #334155; margin-bottom: 6px; }
.mini-bar-bg { height: 5px; background: #e2e8f0; border-radius: 999px; overflow: hidden; }
.mini-bar-fill { height: 100%; background: #4f46e5; border-radius: 999px; }
.score-ring { width: 104px; height: 104px; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center; margin: 0 auto; }
.score-ring-inner { width: 82px; height: 82px; border-radius: 50%; background: #ffffff; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.stance-pill { background: #eef2ff; color: #4338ca; font-weight: 700; font-size: 0.78rem; padding: 5px 12px; border-radius: 999px; display: inline-block; margin-top: 10px; }
.thesis-pos { background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 12px; padding: 12px 14px; margin-bottom: 10px; }
.thesis-neg { background: #fef2f2; border: 1px solid #fecaca; border-radius: 12px; padding: 12px 14px; }
.conservative-box { background: #f8fafc; border: 1px solid #cbd5e1; border-left: 4px solid #334155; border-radius: 12px; padding: 12px 14px; margin-top: 10px; }
button[data-baseweb="tab"] { font-weight: 700 !important; font-size: 0.88rem !important; padding: 10px 14px !important; border-radius: 10px !important; }
button[data-baseweb="tab"][aria-selected="true"] { background-color: #4f46e5 !important; color: #ffffff !important; }
.sub-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 16px 20px; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04); margin-bottom: 14px; }
.stat-tile { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 14px 16px; height: 100%; }
.stat-tile-lbl { font-size: 0.76rem; color: #64748b; font-weight: 600; }
.stat-tile-val { font-size: 1.25rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; margin-top: 4px; }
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

.news-item { background: #ffffff; border: 1px solid rgba(15, 23, 42, 0.08); border-radius: 10px; padding: 10px 12px; margin-bottom: 9px; line-height: 1.48; }
.news-item-title { font-size: 0.89rem; font-weight: 700; color: #0f172a; }
.news-item-orig { font-size: 0.76rem; color: #64748b; margin-top: 3px; }
.news-verdict-box { background: linear-gradient(135deg, #f8fafc 0%, #eef2ff 100%); border: 1px solid #c7d2fe; border-left: 5px solid #4f46e5; border-radius: 14px; padding: 14px 18px; margin-bottom: 14px; }
</style>
""",
    unsafe_allow_html=True,
)

_KIS_TOKEN_LOCK = threading.Lock()


def now_kst() -> datetime:
    return datetime.now(ZoneInfo("Asia/Seoul"))


def is_kr_market_closed(kst_dt: datetime, naver_fund: dict | None = None) -> bool:
    if kst_dt.weekday() >= 5:
        return True
    mins = kst_dt.hour * 60 + kst_dt.minute
    if mins < 540 or mins >= 930:
        return True
    if naver_fund:
        st_txt = str(naver_fund.get("market_status") or "").upper()
        if any(k in st_txt for k in ("CLOSE", "END", "AFTER")):
            return True
    return False


def get_secret_or_env(key_name: str) -> str:
    try:
        if key_name in st.secrets:
            val = str(st.secrets[key_name]).strip()
            if val:
                return val
    except Exception:
        pass
    return str(os.getenv(key_name, "")).strip()


STOCK_NAME_MAP = {
    "삼성전자": "005930.KS",
    "삼성전자우": "005935.KS",
    "삼성전자우선주": "005935.KS",
    "sk하이닉스": "000660.KS",
    "하이닉스": "000660.KS",
    "현대차": "005380.KS",
    "현대자동차": "005380.KS",
    "현대차우": "005385.KS",
    "현대차우선주": "005385.KS",
    "현대차2우b": "005387.KS",
    "현대차3우b": "005389.KS",
    "기아": "000270.KS",
    "lg전자": "066570.KS",
    "lg전자우": "066575.KS",
    "lg화학": "051910.KS",
    "lg화학우": "051915.KS",
    "lg생활건강": "051900.KS",
    "lg생활건강우": "051905.KS",
    "아모레퍼시픽": "090430.KS",
    "아모레퍼시픽우": "090435.KS",
    "삼성화재": "000810.KS",
    "삼성화재우": "000815.KS",
    "삼성전기": "009150.KS",
    "삼성전기우": "009155.KS",
    "삼성sdi": "006400.KS",
    "삼성sdi우": "006405.KS",
    "미래에셋증권": "006800.KS",
    "미래에셋증권2우b": "00680K.KS",
    "nh투자증권": "005940.KS",
    "nh투자증권우": "005945.KS",
    "두산": "000150.KS",
    "두산우": "000155.KS",
    "한화": "000880.KS",
    "한화3우b": "00088K.KS",
    "cj제일제당": "097950.KS",
    "cj제일제당우": "097955.KS",
    "naver": "035420.KS",
    "네이버": "035420.KS",
    "카카오": "035720.KS",
    "lg에너지솔루션": "373220.KS",
    "셀트리온": "068270.KS",
    "kb금융": "105560.KS",
    "신한지주": "055550.KS",
    "포스코홀딩스": "005490.KS",
    "삼성바이오로직스": "207940.KS",
    "한화에어로스페이스": "012450.KS",
    "두산에너빌리티": "034020.KS",
    "한미반도체": "042700.KS",
    "알테오젠": "196170.KQ",
    "에코프로비엠": "247540.KQ",
    "에코프로": "086520.KQ",
    "hlb": "028300.KQ",
    "리노공업": "058470.KQ",
    "kodex 200": "069500.KS",
    "kodex 200타겟위클리커버드콜": "498400.KS",
    "tiger 미국나스닥100": "133690.KS",
    "tiger 미국s&p500": "360750.KS",
    "tiger 미국나스닥100타겟데일리커버드콜": "486290.KS",
    "tiger 미국나스닥100레버리지": "418660.KS",
    "아마존": "AMZN",
    "아마존닷컴": "AMZN",
    "애플": "AAPL",
    "엔비디아": "NVDA",
    "테슬라": "TSLA",
    "마이크로소프트": "MSFT",
    "마소": "MSFT",
    "구글": "GOOGL",
    "알파벳": "GOOGL",
    "알파벳a": "GOOGL",
    "알파벳c": "GOOG",
    "메타": "META",
    "메타플랫폼즈": "META",
    "브로드컴": "AVGO",
    "넷플릭스": "NFLX",
    "팔란티어": "PLTR",
    "amd": "AMD",
    "tsmc": "TSM",
    "아이온큐": "IONQ",
    "일라이릴리": "LLY",
    "버크셔해서웨이": "BRK-B",
    "코스트코": "COST",
    "쿠팡": "CPNG",
    "제이피모건": "JPM",
    "엑슨모빌": "XOM",
    "유나이티드헬스": "UNH",
    "비자": "V",
    "마스터카드": "MA",
    "존슨앤존슨": "JNJ",
    "홈디포": "HD",
    "머크": "MRK",
    "월마트": "WMT",
    "오라클": "ORCL",
    "마이크론": "MU",
    "서비스나우": "NOW",
    "우버": "UBER",
    "골드만삭스": "GS",
    "인텔": "INTC",
    "아메리칸익스프레스": "AXP",
    "모건스탠리": "MS",
    "나이키": "NKE",
    "팔로알토네트웍스": "PANW",
    "보잉": "BA",
    "록히드마틴": "LMT",
    "크라우드스트라이크": "CRWD",
    "아리스타네트웍스": "ANET",
    "페이팔": "PYPL",
    "슈퍼마이크로컴퓨터": "SMCI",
    "슈마컴": "SMCI",
    "퀄컴": "QCOM",
    "arm": "ARM",
    "asml": "ASML",
    "유니티": "U",
    "로블록스": "RBLX",
    "코인베이스": "COIN",
    "로빈후드": "HOOD",
    "스트래티지": "MSTR",
    "마이크로스트래티지": "MSTR",
    "소파이": "SOFI",
    "리비안": "RIVN",
    "루시드": "LCID",
    "스타벅스": "SBUX",
    "코카콜라": "KO",
    "펩시코": "PEP",
    "디즈니": "DIS",
    "맥도날드": "MCD",
    "schd": "SCHD",
    "qqq": "QQQ",
    "qqqm": "QQQM",
    "spy": "SPY",
    "voo": "VOO",
    "soxl": "SOXL",
    "tqqq": "TQQQ",
    "tsll": "TSLL",
    "nvdl": "NVDL",
}

FOREIGN_IB_KEYWORDS = (
    "모건스탠리", "morgan stanley", "골드만삭스", "goldman", "jp모건", "jpmorgan", "jp morgan",
    "씨티", "citi", "citigroup", "ubs", "노무라", "nomura", "clsa", "맥쿼리", "macquarie",
    "bofa", "뱅크오브아메리카", "메릴린치", "merrill", "바클레이즈", "barclays", "hsbc",
    "도이치", "deutsche", "제프리스", "jefferies", "다이와", "daiwa", "미즈호", "mizuho",
)

SECTOR_ETFS = {
    "XLK": "미국 테크(XLK)",
    "XLF": "미국 금융(XLF)",
    "XLV": "미국 헬스케어(XLV)",
    "XLE": "미국 에너지(XLE)",
    "XLI": "미국 산업재(XLI)",
}

REGION_ETFS = {
    "SPY": "미국 S&P500(SPY)",
    "EEM": "신흥국 EM(EEM)",
    "EWJ": "일본(EWJ)",
    "EZU": "유로존(EZU)",
}


def _is_foreign_ib_name(name: str) -> bool:
    low = (name or "").lower()
    return any(k in low for k in FOREIGN_IB_KEYWORDS)


def _extract_close_series(df: pd.DataFrame, sym: str) -> pd.Series:
    if df is None or df.empty:
        return pd.Series(dtype=float)
    if isinstance(df.columns, pd.MultiIndex):
        if ("Close", sym) in df.columns:
            return df[("Close", sym)].dropna()
        if sym in df.columns.get_level_values(0):
            sub = df[sym]
            if isinstance(sub, pd.DataFrame) and "Close" in sub.columns:
                return sub["Close"].dropna()
        if sym in df.columns.get_level_values(-1):
            sub = df.xs(sym, axis=1, level=-1)
            if isinstance(sub, pd.DataFrame) and "Close" in sub.columns:
                return sub["Close"].dropna()
            if isinstance(sub, pd.Series):
                return sub.dropna()
    if "Close" in df.columns:
        return df["Close"].dropna()
    return pd.Series(dtype=float)


def _search_naver_domestic_ticker(query: str) -> str | None:
    q_clean = re.sub(r"우선주$", "우", query.strip())
    candidates = [query.strip()]
    if q_clean != query.strip():
        candidates.append(q_clean)

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://finance.naver.com/",
    }
    for cand in candidates:
        try:
            url = f"https://ac.stock.naver.com/ac?q={quote(cand)}&target=stock"
            resp = requests.get(url, headers=headers, timeout=3.0)
            if resp.status_code != 200:
                continue
            items = (resp.json() or {}).get("items") or []
            if not items:
                continue

            norm_cand = cand.lower().replace(" ", "")
            best_item = None
            for it in items:
                if str(it.get("nationCode") or "KOR") != "KOR":
                    continue
                it_name = str(it.get("name") or "").lower().replace(" ", "")
                if it_name == norm_cand:
                    best_item = it
                    break
            if best_item is None:
                for it in items:
                    if str(it.get("nationCode") or "KOR") == "KOR":
                        best_item = it
                        break

            if best_item:
                code = str(best_item.get("code") or "").strip()
                type_code = str(best_item.get("typeCode") or "").upper()
                if len(code) == 6:
                    suffix = ".KQ" if ("KOSDAQ" in type_code or "KQ" in type_code) else ".KS"
                    return f"{code}{suffix}"
        except Exception:
            continue
    return None


@st.cache_data(ttl=86400)
def resolve_ticker(raw_input: str) -> str:
    q = raw_input.strip()
    if not q:
        return "005930.KS"

    low = q.lower().replace(" ", "")
    compact_map = {k.lower().replace(" ", ""): v for k, v in STOCK_NAME_MAP.items()}
    if low in compact_map:
        return compact_map[low]

    if low.endswith("우선주"):
        alt_low = low[:-3] + "우"
        if alt_low in compact_map:
            return compact_map[alt_low]

    if re.fullmatch(r"[0-9A-Za-z]{6}", q) and q[0].isdigit():
        return f"{q.upper()}.KS"

    if re.fullmatch(r"[A-Za-z0-9.\-^=]+", q):
        return q.upper()

    if re.search(r"[가-힣]", q):
        naver_sym = _search_naver_domestic_ticker(q)
        if naver_sym:
            return naver_sym

    try:
        search_url = f"https://query2.finance.yahoo.com/v1/finance/search?q={quote(q)}&quotesCount=6&newsCount=0"
        res = requests.get(search_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=3.0).json()
        quotes = res.get("quotes", [])
        if quotes:
            return quotes[0]["symbol"]
    except Exception:
        pass

    return q.upper()


def _safe_float(val):
    if val is None:
        return None
    try:
        s = re.sub(r"[^0-9.\-]", "", str(val).replace(",", "").strip())
        if not s or s in (".", "-", "-."):
            return None
        f = float(s)
        return f if math.isfinite(f) and f > 0 else None
    except Exception:
        return None


def _safe_signed_float(val):
    if val is None:
        return None
    try:
        s = re.sub(r"[^0-9.\-]", "", str(val).replace(",", "").strip())
        if not s or s in (".", "-", "-."):
            return None
        f = float(s)
        return f if math.isfinite(f) else None
    except Exception:
        return None


def _is_valid_num(val) -> bool:
    if val is None:
        return False
    try:
        return math.isfinite(float(val))
    except Exception:
        return False


def _normalize_ymd(raw_date: str) -> str:
    digits = re.sub(r"[^0-9]", "", str(raw_date or ""))
    if len(digits) == 6:
        return "20" + digits
    return digits[:8] if len(digits) >= 8 else ""


def _find_first_num_by_keys(obj, target_keys: set[str], signed: bool = False):
    parser = _safe_signed_float if signed else _safe_float
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).strip().lower() in target_keys:
                num = parser(v)
                if num is not None:
                    return num
        for v in obj.values():
            found = _find_first_num_by_keys(v, target_keys, signed=signed)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_first_num_by_keys(item, target_keys, signed=signed)
            if found is not None:
                return found
    return None


def extract_kis_fundamentals(kis_price: dict | None) -> dict:
    if not isinstance(kis_price, dict) or not kis_price:
        return {"per": None, "pbr": None, "eps": None, "bps": None, "frgn_rate": None, "frgn_ntby": None}

    return {
        "per": _safe_float(kis_price.get("per")) or _safe_float(kis_price.get("perr")),
        "pbr": _safe_float(kis_price.get("pbr")) or _safe_float(kis_price.get("pbrr")),
        "eps": _safe_signed_float(kis_price.get("eps")),
        "bps": _safe_float(kis_price.get("bps")),
        "frgn_rate": _safe_float(kis_price.get("hts_frgn_ehrt")),
        "frgn_ntby": _safe_signed_float(kis_price.get("frgn_ntby_qty")),
    }


def _pick_metric_with_source(is_kr: bool, kis_val, naver_val, other_val=None) -> tuple[float | None, str]:
    if is_kr:
        if _is_valid_num(kis_val):
            return float(kis_val), "KIS"
        if _is_valid_num(naver_val):
            return float(naver_val), "NAVER"
        return None, "미제공"
    if _is_valid_num(other_val):
        return float(other_val), "YF"
    return None, "미제공"


def _pick_forward_per_with_source(
    is_kr: bool, naver_est_per, yf_forward_per, fallback_per=None, fallback_src: str = "현재 PER"
) -> tuple[float | None, str]:
    if is_kr:
        if _is_valid_num(naver_est_per):
            return float(naver_est_per), "NAVER 추정"
        if _is_valid_num(yf_forward_per):
            return float(yf_forward_per), "YF Forward"
        if _is_valid_num(fallback_per):
            return float(fallback_per), f"{fallback_src} 폴백"
        return None, "미제공"
    if _is_valid_num(yf_forward_per):
        return float(yf_forward_per), "YF Forward"
    if _is_valid_num(fallback_per):
        return float(fallback_per), f"{fallback_src} 폴백"
    return None, "미제공"


def format_kis_metric_box(
    kis_price: dict | None,
    kis_err: str | None,
    naver_fund: dict | None = None,
) -> str:
    if not kis_err and kis_price:
        kf = extract_kis_fundamentals(kis_price)
        k_per = f"{kf['per']:.2f}배" if kf["per"] is not None else "-"
        k_pbr = f"{kf['pbr']:.2f}배" if kf["pbr"] is not None else "-"
        k_eps = f"{int(round(kf['eps'])):,}원" if kf["eps"] is not None else "-"
        k_bps = f"{int(round(kf['bps'])):,}원" if kf["bps"] is not None else "-"
        k_frgn = f"{kf['frgn_rate']:.2f}%" if kf["frgn_rate"] is not None else "-"
        return (
            f"<div class='sub-card' style='border-left:4px solid #4f46e5;'>"
            f"<div style='font-weight:800; color:#0f172a; margin-bottom:8px; font-size:0.95rem;'>한국투자증권(KIS) Open API 조회 지표</div>"
            f"<div style='display:flex; flex-wrap:wrap; gap:16px; font-size:0.86rem; color:#1e293b; font-family:\"JetBrains Mono\", monospace;'>"
            f"<span><b>PER:</b> {k_per}</span><span><b>PBR:</b> {k_pbr}</span>"
            f"<span><b>EPS:</b> {k_eps}</span><span><b>BPS:</b> {k_bps}</span>"
            f"<span><b>외인소진율:</b> {k_frgn}</span></div></div>"
        )

    nf = naver_fund or {}
    n_per = f"{nf['per']:.2f}배" if _is_valid_num(nf.get("per")) else "-"
    n_pbr = f"{nf['pbr']:.2f}배" if _is_valid_num(nf.get("pbr")) else "-"
    n_eps = f"{int(round(nf['eps'])):,}원" if _is_valid_num(nf.get("eps")) else "-"
    n_bps = f"{int(round(nf['bps'])):,}원" if _is_valid_num(nf.get("bps")) else "-"
    n_div = f"{nf['div_yield']:.2f}%" if _is_valid_num(nf.get("div_yield")) else "-"
    n_frgn = f"{nf['frgn_rate']:.2f}%" if _is_valid_num(nf.get("frgn_rate")) else "-"
    return (
        f"<div class='sub-card' style='border-left:4px solid #059669;'>"
        f"<div style='font-weight:800; color:#0f172a; margin-bottom:8px; font-size:0.95rem;'>네이버 금융 펀더멘털 지표 <span style='font-size:0.74rem; font-weight:600; color:#64748b;'>(KIS 미연결 자동 폴백)</span></div>"
        f"<div style='display:flex; flex-wrap:wrap; gap:16px; font-size:0.86rem; color:#1e293b; font-family:\"JetBrains Mono\", monospace;'>"
        f"<span><b>PER:</b> {n_per}</span><span><b>PBR:</b> {n_pbr}</span>"
        f"<span><b>EPS:</b> {n_eps}</span><span><b>BPS:</b> {n_bps}</span>"
        f"<span><b>배당수익률:</b> {n_div}</span><span><b>외인소진율:</b> {n_frgn}</span></div></div>"
    )


@st.cache_data(ttl=180)
def fetch_naver_kr_history(code: str, count: int = 160) -> pd.DataFrame:
    try:
        url = f"https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count={count}&requestType=0"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=4.0)
        if resp.status_code != 200:
            return pd.DataFrame()
        root = ET.fromstring(resp.content)
        rows = []
        for item in root.findall(".//item"):
            parts = item.attrib.get("data", "").split("|")
            if len(parts) >= 6:
                dt = pd.to_datetime(parts[0], format="%Y%m%d", errors="coerce")
                o, h, l = _safe_float(parts[1]), _safe_float(parts[2]), _safe_float(parts[3])
                c = _safe_float(parts[4])
                v = _safe_signed_float(parts[5]) or 0.0
                if pd.notna(dt) and c is not None:
                    rows.append({
                        "Date": dt,
                        "Open": o if o is not None else c,
                        "High": h if h is not None else c,
                        "Low": l if l is not None else c,
                        "Close": c,
                        "Volume": int(v),
                    })
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame(rows).drop_duplicates(subset=["Date"]).set_index("Date").sort_index()
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=120)
def fetch_kospi200_futures() -> dict | None:
    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Referer": "https://m.stock.naver.com/",
    }
    endpoints = [
        "https://m.stock.naver.com/api/index/FUT/basic",
        "https://m.stock.naver.com/api/index/K200F/basic",
        "https://m.stock.naver.com/api/futures/kospi200/basic",
    ]
    for url in endpoints:
        try:
            resp = requests.get(url, headers=headers, timeout=3.0)
            if resp.status_code != 200:
                continue
            data = resp.json()
            if not isinstance(data, dict):
                continue
            val = _safe_float(data.get("closePrice") or data.get("nowVal") or data.get("currentPrice"))
            chg = _safe_signed_float(data.get("compareToPreviousClosePrice") or data.get("changeVal"))
            pct = _safe_signed_float(data.get("fluctuationsRatio") or data.get("changeRate"))
            if val is not None:
                if chg is None:
                    chg = 0.0
                if pct is None:
                    prev = val - chg
                    pct = (chg / prev * 100.0) if prev > 0 else 0.0
                return {"val": val, "chg": chg, "pct": pct}
        except Exception:
            continue

    try:
        ac_resp = requests.get(
            f"https://ac.stock.naver.com/ac?q={quote('코스피200 선물')}&target=stock",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=3.0,
        )
        if ac_resp.status_code == 200:
            items = (ac_resp.json() or {}).get("items") or []
            for it in items:
                code = str(it.get("code") or "").strip()
                if code:
                    r_b = requests.get(
                        f"https://m.stock.naver.com/api/stock/{quote(code)}/basic",
                        headers=headers,
                        timeout=3.0,
                    )
                    if r_b.status_code == 200:
                        jb = r_b.json()
                        val = _safe_float(jb.get("closePrice"))
                        chg = _safe_signed_float(jb.get("compareToPreviousClosePrice"))
                        pct = _safe_signed_float(jb.get("fluctuationsRatio"))
                        if val is not None:
                            return {
                                "val": val,
                                "chg": chg if chg is not None else 0.0,
                                "pct": pct if pct is not None else 0.0,
                            }
    except Exception:
        pass

    return None


def _opinion_label_from_score(score: float | None) -> str:
    if score is None or not _is_valid_num(score):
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
    m_won = re.search(r"(?:목표\s*주가|목표가|목표치|tp|target)\s*[:\-]?\s*([0-9]{2,3}(?:,[0-9]{3})+)\s*원?", s, flags=re.IGNORECASE)
    if m_won:
        val = _safe_float(m_won.group(1))
        if val and val >= 1000:
            return val
    m_man = re.search(r"(?:목표\s*주가|목표가|목표치|tp|target)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*만\s*원?", s, flags=re.IGNORECASE)
    if m_man:
        val = _safe_float(m_man.group(1))
        if val:
            return val * 10000.0
    return None


def _extract_all_won_prices(text: str) -> list[float]:
    vals = []
    for m in re.findall(r"([1-9][0-9]{1,2}(?:,[0-9]{3})+)\s*원?", text or ""):
        v = _safe_float(m)
        if v is not None and v >= 1000:
            vals.append(float(v))
    return vals


def _parse_naver_pc_fundamentals_and_consensus(code: str) -> dict:
    out = {}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": f"https://finance.naver.com/item/main.naver?code={code}",
    }
    try:
        url = f"https://finance.naver.com/item/main.naver?code={code}"
        resp = requests.get(url, headers=headers, timeout=4.0)
        if resp.status_code == 200:
            html = resp.content.decode("euc-kr", errors="replace")
            for dom_id, (field_name, is_signed) in {
                "_per": ("per", False),
                "_cns_per": ("est_per", False),
                "_pbr": ("pbr", False),
                "_eps": ("eps", True),
                "_bps": ("bps", False),
                "_dvr": ("div_yield", False),
            }.items():
                m = re.search(rf'id=["\']{dom_id}["\'][^>]*>\s*([^<]+)<', html, flags=re.IGNORECASE)
                if m:
                    val = _safe_signed_float(m.group(1)) if is_signed else _safe_float(m.group(1))
                    if val is not None:
                        out[field_name] = val

            m_op_em = re.search(r"투자의견\s*<[^>]*>.*?<em[^>]*>([0-9.]+)</em>", html, flags=re.DOTALL | re.IGNORECASE)
            if m_op_em:
                op_v = _safe_float(m_op_em.group(1))
                if op_v is not None:
                    out["pc_recomm_mean"] = op_v
                    out["kr_recomm_mean"] = op_v
                    out["kr_recomm_label"] = _opinion_label_from_score(op_v)

            m_tp_em = re.search(r"목표주가\s*<[^>]*>.*?<em[^>]*>([0-9,]+)</em>", html, flags=re.DOTALL | re.IGNORECASE)
            if m_tp_em:
                tp_v = _safe_float(m_tp_em.group(1))
                if tp_v is not None:
                    out["pc_target_mean"] = tp_v
                    out["kr_target_mean"] = tp_v
    except Exception:
        pass
    return out


def _normalize_trend_list(raw_list: list) -> list[dict]:
    cleaned = []
    if not isinstance(raw_list, list):
        return cleaned
    for r in raw_list:
        if not isinstance(r, dict):
            continue
        ymd = _normalize_ymd(r.get("bizdate") or r.get("date") or r.get("dt") or "")
        f_q = _safe_signed_float(
            r.get("foreignerPureBuyQuant")
            if r.get("foreignerPureBuyQuant") is not None
            else r.get("frgnPureBuyQuant")
        )
        o_q = _safe_signed_float(
            r.get("organPureBuyQuant")
            if r.get("organPureBuyQuant") is not None
            else r.get("orgnPureBuyQuant")
        )
        p_q = _safe_signed_float(
            r.get("indiPureBuyQuant")
            if r.get("indiPureBuyQuant") is not None
            else r.get("prsnPureBuyQuant")
        )
        if len(ymd) == 8 and (f_q is not None or o_q is not None):
            cleaned.append({
                "bizdate": ymd,
                "foreignerPureBuyQuant": f_q,
                "organPureBuyQuant": o_q,
                "indiPureBuyQuant": p_q,
            })
    cleaned.sort(key=lambda x: x["bizdate"], reverse=True)
    return cleaned


def _fetch_naver_mobile_trend_api(code: str, headers: dict) -> list[dict]:
    for url in (
        f"https://m.stock.naver.com/api/stock/{code}/trend?pageSize=10&page=1",
        f"https://m.stock.naver.com/api/stock/{code}/trend",
    ):
        try:
            resp = requests.get(url, headers=headers, timeout=3.5)
            if resp.status_code != 200:
                continue
            payload = resp.json()
            raw_items = (
                payload
                if isinstance(payload, list)
                else (payload.get("dealTrendInfos") or payload.get("trends") or payload.get("result") or [])
            )
            norm = _normalize_trend_list(raw_items)
            if norm:
                return norm
        except Exception:
            continue
    return []


def _fetch_naver_frgn_daily_rows(code: str) -> tuple[list[dict], str]:
    rows = []
    time_note = ""
    try:
        url = f"https://finance.naver.com/item/frgn.naver?code={code}"
        resp = requests.get(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Referer": f"https://finance.naver.com/item/main.naver?code={code}",
            },
            timeout=3.5,
        )
        if resp.status_code != 200:
            return [], ""
        html = resp.content.decode("euc-kr", errors="replace")

        m_t = re.search(r"(\d{1,2}:\d{2})\s*기준", html)
        if m_t:
            time_note = m_t.group(1)

        tr_blocks = re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.DOTALL | re.IGNORECASE)
        for tr_inner in tr_blocks:
            m_dt = re.search(r"(\d{4}\.\d{2}\.\d{2})", tr_inner)
            if not m_dt:
                continue
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr_inner, flags=re.DOTALL | re.IGNORECASE)
            if len(tds) >= 7:
                organ_txt = re.sub(r"<[^>]+>", "", tds[5]).strip()
                frgn_txt = re.sub(r"<[^>]+>", "", tds[6]).strip()
                organ_val = _safe_signed_float(organ_txt)
                frgn_val = _safe_signed_float(frgn_txt)
                ymd = _normalize_ymd(m_dt.group(1))
                if frgn_val is not None and len(ymd) == 8:
                    rows.append({
                        "bizdate": ymd,
                        "foreignerPureBuyQuant": frgn_val,
                        "organPureBuyQuant": organ_val,
                        "indiPureBuyQuant": -(frgn_val + (organ_val or 0.0)) if organ_val is not None else None,
                    })
                    if len(rows) >= 10:
                        break
    except Exception:
        pass
    rows.sort(key=lambda x: x["bizdate"], reverse=True)
    return rows, time_note


def _fetch_naver_research_reports(code: str) -> list[dict]:
    reports = []
    base_url = "https://finance.naver.com/research/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Referer": f"https://finance.naver.com/item/main.naver?code={code}",
    }
    try:
        url = f"{base_url}company_list.naver?searchType=itemCode&itemCode={code}&page=1"
        resp = requests.get(url, headers=headers, timeout=4.0)
        if resp.status_code != 200:
            return []
        html = resp.content.decode("euc-kr", errors="replace")

        tr_list = re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.DOTALL | re.IGNORECASE)
        entries = []
        for tr in tr_list:
            m_link = re.search(
                r'href=["\']([^"\']*company_read\.naver\?[^"\']*)["\'][^>]*>(.*?)</a>',
                tr,
                flags=re.DOTALL | re.IGNORECASE,
            )
            if not m_link:
                continue
            href, title_html = m_link.group(1), m_link.group(2)
            title_clean = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", title_html)).strip()
            row_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", tr)).strip()

            m_date = re.search(r"(\d{2,4}[./-]\d{1,2}[./-]\d{1,2})", row_text)
            pub_dt = m_date.group(1) if m_date else "-"

            title_pos = row_text.find(title_clean) if title_clean else -1
            prefix = row_text[:title_pos].strip() if title_pos > 0 else ""
            prefix_tokens = [t for t in re.split(r"\s+", prefix) if t and not t.isdigit()]
            broker = prefix_tokens[-1] if prefix_tokens else "국내증권사"

            if title_clean:
                entries.append({
                    "증권사": broker,
                    "리포트 제목": title_clean,
                    "발행일": pub_dt,
                    "detail_url": urljoin(base_url, href.replace("&amp;", "&")),
                })
            if len(entries) >= 12:
                break

        for idx, entry in enumerate(entries):
            tgt = _extract_target_price_from_text(entry["리포트 제목"])
            opn = _infer_opinion_from_text(entry["리포트 제목"])

            if idx < 8 and entry.get("detail_url"):
                try:
                    d_resp = requests.get(entry["detail_url"], headers=headers, timeout=2.5)
                    if d_resp.status_code == 200:
                        d_html = d_resp.content.decode("euc-kr", errors="replace")
                        d_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", d_html))
                        if tgt is None:
                            m_tp = re.search(r"목표가\s*[:\s]*([1-9][0-9]{1,2}(?:,[0-9]{3})+)", d_text)
                            if m_tp:
                                tgt = _safe_float(m_tp.group(1))
                        if tgt is None:
                            prices_found = _extract_all_won_prices(d_text)
                            if prices_found:
                                tgt = prices_found[0]
                        m_op = re.search(r"투자의견\s*[:\s]*([가-힣A-Za-z/]+(?:\s*[가-힣A-Za-z/]+)?)", d_text)
                        if m_op:
                            opn = _infer_opinion_from_text(m_op.group(1))
                except Exception:
                    pass

            reports.append({
                "증권사": entry["증권사"],
                "투자의견": opn,
                "목표주가": tgt,
                "리포트 제목": entry["리포트 제목"],
                "발행일": entry["발행일"],
            })
    except Exception:
        pass
    return reports


def _extract_naver_consensus(ji: dict) -> dict:
    out = {
        "kr_target_mean": None, "kr_target_high": None, "kr_target_low": None,
        "kr_recomm_mean": None, "kr_recomm_label": None, "kr_analyst_cnt": None, "kr_reports": [],
    }
    if not isinstance(ji, dict):
        return out
    cons = ji.get("consensusInfo") or ji.get("consensus") or {}
    if isinstance(cons, dict) and cons:
        out["kr_target_mean"] = _safe_float(cons.get("priceTargetMean") or cons.get("targetPriceMean") or cons.get("targetMean"))
        out["kr_target_high"] = _safe_float(cons.get("priceTargetHigh") or cons.get("targetPriceHigh") or cons.get("targetHigh"))
        out["kr_target_low"] = _safe_float(cons.get("priceTargetLow") or cons.get("targetPriceLow") or cons.get("targetLow"))
        out["kr_recomm_mean"] = _safe_float(cons.get("recommMean") or cons.get("recommendationMean") or cons.get("score"))
        lbl = cons.get("recommKey") or cons.get("recommendationKey") or cons.get("opinion")
        if lbl:
            out["kr_recomm_label"] = str(lbl).strip()
        cnt = cons.get("numberOfAnalystOpinions") or cons.get("analystCount") or cons.get("totalCount")
        if cnt is not None:
            num_cnt = _safe_float(cnt)
            if num_cnt is not None:
                out["kr_analyst_cnt"] = int(num_cnt)

    reports = []
    raw_list = ji.get("researchList") or ji.get("reportList") or ji.get("investOpinionList") or (cons.get("reportList") if isinstance(cons, dict) else None) or []
    if isinstance(raw_list, list):
        for r in raw_list[:15]:
            if not isinstance(r, dict):
                continue
            firm = str(r.get("brokerName") or r.get("증권사") or r.get("companyName") or r.get("source") or "-").strip()
            opn = str(r.get("investmentOpinion") or r.get("opinion") or r.get("invtOpnn") or "매수").strip()
            tgt = _safe_float(r.get("targetPrice") or r.get("goalPrice") or r.get("목표주가"))
            title = str(r.get("title") or r.get("reportTitle") or r.get("subject") or f"{firm} 리포트").strip()
            dt = str(r.get("writingDate") or r.get("date") or r.get("regDate") or "-").strip()
            if firm != "-" or tgt is not None:
                reports.append({"증권사": firm, "투자의견": opn, "목표주가": tgt, "리포트 제목": title, "발행일": dt})
    out["kr_reports"] = reports
    return out


@st.cache_data(ttl=20)
def fetch_naver_kr_fundamentals(code: str) -> dict:
    out = {}
    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Referer": f"https://m.stock.naver.com/domestic/stock/{code}/total",
    }
    try:
        r_basic = requests.get(f"https://m.stock.naver.com/api/stock/{code}/basic", headers=headers, timeout=3.5)
        if r_basic.status_code == 200:
            jb = r_basic.json()
            out["name"] = jb.get("stockName")
            out["price"] = _safe_float(jb.get("closePrice"))
            out["chg"] = _safe_signed_float(jb.get("compareToPreviousClosePrice"))
            out["chg_pct"] = _safe_signed_float(jb.get("fluctuationsRatio"))
            out["market_status"] = jb.get("marketStatus")
            over = jb.get("overMarketPriceInfo") or {}
            if over:
                out["over_price"] = _safe_float(over.get("overPrice"))
                out["over_chg"] = _safe_signed_float(over.get("overCompareToPreviousClosePrice"))
                out["over_pct"] = _safe_signed_float(over.get("overFluctuationsRatio"))
    except Exception:
        pass

    integ_trends = []
    try:
        r_integ = requests.get(f"https://m.stock.naver.com/api/stock/{code}/integration", headers=headers, timeout=3.5)
        if r_integ.status_code == 200:
            ji = r_integ.json()
            kv = {}
            for item in (ji.get("totalInfos") or []):
                k = str(item.get("code") or item.get("key") or "").strip()
                lbl = str(item.get("name") or "").strip()
                v = item.get("value")
                if k:
                    kv[k] = v
                    kv[k.lower()] = v
                if lbl:
                    kv[lbl] = v
            out["per"] = _safe_float(kv.get("per") or kv.get("PER")) or _find_first_num_by_keys(ji, {"per", "trailingper"})
            out["est_per"] = _safe_float(kv.get("cnsper") or kv.get("cnsPer") or kv.get("추정PER")) or _find_first_num_by_keys(ji, {"cnsper", "forwardper", "estper", "추정per"})
            out["pbr"] = _safe_float(kv.get("pbr") or kv.get("PBR")) or _find_first_num_by_keys(ji, {"pbr", "pricetobook"})
            out["eps"] = _safe_signed_float(kv.get("eps") or kv.get("EPS")) or _find_first_num_by_keys(ji, {"eps"}, signed=True)
            out["bps"] = _safe_float(kv.get("bps") or kv.get("BPS")) or _find_first_num_by_keys(ji, {"bps"})
            out["div_yield"] = _safe_float(kv.get("dividendyieldratio") or kv.get("dividendYieldRatio") or kv.get("배당수익률"))
            out["frgn_rate"] = _safe_float(kv.get("foreignrate") or kv.get("foreignRate") or kv.get("외인소진율"))
            out["high_52w"] = _safe_float(kv.get("highpriceof52weeks") or kv.get("highPriceOf52Weeks") or kv.get("52주 최고"))
            out["low_52w"] = _safe_float(kv.get("lowpriceof52weeks") or kv.get("lowPriceOf52Weeks") or kv.get("52주 최저"))

            integ_trends = _normalize_trend_list(ji.get("dealTrendInfos") or [])
            out.update(_extract_naver_consensus(ji))
    except Exception:
        pass

    mobile_trends = _fetch_naver_mobile_trend_api(code, headers)
    html_rows, html_time = _fetch_naver_frgn_daily_rows(code)

    candidates = [lst for lst in (mobile_trends, html_rows, integ_trends) if lst]
    if candidates:
        best_trends = max(
            candidates,
            key=lambda lst: (
                lst[0]["bizdate"],
                1 if lst[0].get("indiPureBuyQuant") is not None else 0,
                len(lst),
            ),
        )
        out["naver_deal_trends"] = best_trends[:7]
        if best_trends[0].get("foreignerPureBuyQuant") is not None:
            out["naver_frgn_net"] = best_trends[0]["foreignerPureBuyQuant"]
            out["naver_frgn_date"] = best_trends[0]["bizdate"]

    if html_time:
        out["naver_frgn_time"] = html_time

    pc_fund = _parse_naver_pc_fundamentals_and_consensus(code)
    for k, v in pc_fund.items():
        if out.get(k) is None and v is not None:
            out[k] = v
    if out.get("kr_target_mean") is None and pc_fund.get("pc_target_mean"):
        out["kr_target_mean"] = pc_fund["pc_target_mean"]
    if out.get("kr_recomm_mean") is None and pc_fund.get("pc_recomm_mean"):
        out["kr_recomm_mean"] = pc_fund["pc_recomm_mean"]
    if not out.get("kr_recomm_label") and pc_fund.get("kr_recomm_label"):
        out["kr_recomm_label"] = pc_fund["kr_recomm_label"]

    if not out.get("kr_reports"):
        res_reports = _fetch_naver_research_reports(code)
        if res_reports:
            out["kr_reports"] = res_reports
            if not out.get("kr_analyst_cnt"):
                out["kr_analyst_cnt"] = len(res_reports)

    return out


def build_kr_right_panel_html(
    kis_price: dict | None,
    kis_flow: list | None,
    naver_fund: dict | None,
    curr_price: float,
    kst_dt: datetime,
) -> str:
    closed = is_kr_market_closed(kst_dt, naver_fund)
    today_ymd = kst_dt.strftime("%Y%m%d")
    today_mmdd = kst_dt.strftime("%m/%d")

    kis_daily_qty, kis_daily_ymd = None, ""
    if isinstance(kis_flow, list) and kis_flow and isinstance(kis_flow[0], dict):
        kis_daily_qty = _safe_signed_float(kis_flow[0].get("frgn_ntby_qty"))
        kis_daily_ymd = _normalize_ymd(kis_flow[0].get("stck_bsop_date"))

    naver_qty, naver_ymd, naver_time = None, "", ""
    if isinstance(naver_fund, dict):
        naver_qty = _safe_signed_float(naver_fund.get("naver_frgn_net"))
        naver_ymd = _normalize_ymd(naver_fund.get("naver_frgn_date"))
        naver_time = str(naver_fund.get("naver_frgn_time") or "").strip()

    kis_intraday_qty = _safe_signed_float(kis_price.get("frgn_ntby_qty")) if isinstance(kis_price, dict) else None

    frgn_qty = None
    src_note = ""
    is_confirmed_final = False

    if not closed:
        if naver_qty is not None and naver_ymd == today_ymd:
            frgn_qty = naver_qty
            t_lbl = f" {naver_time}집계" if naver_time else ""
            src_note = f"KRX 잠정{t_lbl}"
        elif kis_daily_qty is not None and kis_daily_ymd == today_ymd:
            frgn_qty = kis_daily_qty
            src_note = "KIS 잠정"
        elif kis_intraday_qty is not None and abs(kis_intraday_qty) > 0:
            frgn_qty = kis_intraday_qty
            src_note = "KIS 실시간추정"
    else:
        if naver_qty is not None and naver_ymd == today_ymd:
            frgn_qty = naver_qty
            src_note = f"{today_mmdd} 확정"
            is_confirmed_final = True
        elif kis_daily_qty is not None and kis_daily_ymd == today_ymd:
            frgn_qty = kis_daily_qty
            src_note = f"{today_mmdd} 확정"
            is_confirmed_final = True
        elif naver_qty is not None and len(naver_ymd) == 8:
            frgn_qty = naver_qty
            dt_disp = f"{naver_ymd[4:6]}/{naver_ymd[6:8]}"
            src_note = f"{dt_disp} 확정·당일미반영"
            is_confirmed_final = True
        elif kis_daily_qty is not None and len(kis_daily_ymd) == 8:
            frgn_qty = kis_daily_qty
            dt_disp = f"{kis_daily_ymd[4:6]}/{kis_daily_ymd[6:8]}"
            src_note = f"{dt_disp} 확정·당일미반영"
            is_confirmed_final = True

    if closed:
        status_badge = '<span class="closed-badge">장마감 확정</span>' if is_confirmed_final else '<span class="closed-badge">장마감</span>'
        title_txt = "외국인 순매매"
    else:
        status_badge = '<span class="live-dot-badge">장중 잠정</span>'
        title_txt = "외국인 순매매"

    if frgn_qty is not None:
        qty_int = int(round(frgn_qty))
        val_cls = "frgn-buy" if qty_int > 0 else ("frgn-sell" if qty_int < 0 else "")
        side_lbl = "순매수" if qty_int > 0 else ("순매도" if qty_int < 0 else "보합")
        est_amt_eok = (qty_int * curr_price) / 1e8 if curr_price > 0 else 0.0
        if abs(est_amt_eok) >= 1:
            amt_str = f"약 {est_amt_eok:+,.0f}억 · {side_lbl} ({src_note})"
        else:
            amt_str = f"{side_lbl} ({src_note})"
        val_html = f'<div class="ext-price-val {val_cls}">{qty_int:+,d}주</div>'
        sub_html = f'<div class="ext-price-sub">{amt_str}</div>'
    else:
        val_html = '<div class="ext-price-val" style="color:#64748b;">집계 대기</div>'
        sub_html = '<div class="ext-price-sub">09:30 첫 장중잠정 집계 전</div>'

    return (
        f'<div class="ext-price-box">'
        f'<div class="ext-price-lbl">{status_badge}<span>{title_txt}</span></div>'
        f'{val_html}'
        f'{sub_html}'
        f'</div>'
    )


def _fetch_us_extended_estimate(tk: yf.Ticker, info: dict, regular_price: float, kst_dt: datetime):
    post_p = _safe_float(info.get("postMarketPrice"))
    pre_p = _safe_float(info.get("preMarketPrice"))
    reg_m_p = _safe_float(info.get("regularMarketPrice"))
    intraday_last = None
    try:
        intra = tk.history(period="2d", interval="5m", prepost=True)
        if intra is not None and not intra.empty and "Close" in intra.columns:
            cl = intra["Close"].dropna()
            if len(cl) >= 1:
                intraday_last = float(cl.iloc[-1])
    except Exception:
        intraday_last = None

    is_evening_or_night = (kst_dt.hour >= 17) or (kst_dt.hour < 9)
    cand_price, label = None, "시간외 추정"
    if is_evening_or_night:
        if pre_p and abs(pre_p - regular_price) > 1e-6:
            cand_price, label = pre_p, "해외 프리 추정"
        elif post_p and abs(post_p - regular_price) > 1e-6:
            cand_price, label = post_p, "해외 장후 추정"
        elif intraday_last and abs(intraday_last - regular_price) > 1e-6:
            cand_price, label = intraday_last, "해외 실시간 추정"
    else:
        if post_p and abs(post_p - regular_price) > 1e-6:
            cand_price, label = post_p, "애프터마켓 추정"
        elif pre_p and abs(pre_p - regular_price) > 1e-6:
            cand_price, label = pre_p, "프리마켓 추정"
        elif reg_m_p and abs(reg_m_p - regular_price) > 1e-6:
            cand_price, label = reg_m_p, "실시간 추정"
        elif intraday_last and abs(intraday_last - regular_price) > 1e-6:
            cand_price, label = intraday_last, "장외 추정"

    if cand_price is None or regular_price <= 0:
        return None
    diff = cand_price - regular_price
    return {"label": label, "price": cand_price, "diff": diff, "pct": (diff / regular_price) * 100.0}


@st.cache_data(ttl=180)
def fetch_vix_bonds_and_fx():
    sym_map = {
        "NQ": "NQ=F",
        "VIX": "^VIX",
        "US10Y": "^TNX",
        "US3M": "^IRX",
        "TLT": "TLT",
        "HYG": "HYG",
        "USDKRW": "USDKRW=X",
    }
    out = {k: None for k in sym_map}
    for key, sym in sym_map.items():
        try:
            h = yf.Ticker(sym).history(period="10d", interval="1d")
            if h is not None and not h.empty and "Close" in h.columns:
                cl = h["Close"].dropna()
                if len(cl) >= 1:
                    last_v = float(cl.iloc[-1])
                    prev_v = float(cl.iloc[-2]) if len(cl) >= 2 else last_v
                    chg_v = last_v - prev_v
                    out[key] = {"val": last_v, "chg": chg_v, "pct": (chg_v / prev_v * 100) if prev_v else 0.0}
        except Exception:
            out[key] = None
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
    browser_headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Origin": "https://edition.cnn.com",
        "Referer": "https://edition.cnn.com/markets/fear-and-greed",
    }

    today_ny = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    cnn_endpoints = [
        f"https://production.dataviz.cnn.io/index/fearandgreed/graphdata/{today_ny}",
        "https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
    ]

    for url in cnn_endpoints:
        try:
            resp = requests.get(url, headers=browser_headers, timeout=4.5)
            if resp.status_code == 200:
                fg = (resp.json() or {}).get("fear_and_greed") or {}
                if fg.get("score") is not None:
                    score = max(0, min(100, int(round(float(fg["score"])))))
                    rating_raw = str(fg.get("rating") or _rating_from_score(score)[0]).strip().upper()
                    _, color = _rating_from_score(score)
                    prev_close = fg.get("previous_close")
                    return {
                        "score": score,
                        "rating": rating_raw,
                        "color": color,
                        "prev_close": f"{float(prev_close):.0f}" if prev_close is not None else "-",
                        "source": "CNN Business",
                    }
        except Exception:
            continue

    fallback_json_urls = [
        "https://raw.githubusercontent.com/whit3rabbit/fear-greed-data/main/fear-greed-2011-2023.json",
        "https://raw.githubusercontent.com/hackingthemarkets/fear-and-greed-index/master/data/fear-and-greed.json",
    ]
    for f_url in fallback_json_urls:
        try:
            f_resp = requests.get(f_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=4.0)
            if f_resp.status_code == 200:
                payload = f_resp.json()
                fg = payload.get("fear_and_greed") if isinstance(payload, dict) else None
                if isinstance(fg, dict) and fg.get("score") is not None:
                    score = max(0, min(100, int(round(float(fg["score"])))))
                    rating_raw = str(fg.get("rating") or _rating_from_score(score)[0]).strip().upper()
                    _, color = _rating_from_score(score)
                    prev_close = fg.get("previous_close")
                    return {
                        "score": score,
                        "rating": rating_raw,
                        "color": color,
                        "prev_close": f"{float(prev_close):.0f}" if prev_close is not None else "-",
                        "source": "External JSON",
                    }
        except Exception:
            continue

    score = 50
    if vix_val is not None:
        base_score = 100.0 - ((vix_val - 11.0) / 26.0) * 85.0
        if vix_series is not None and len(vix_series) >= 20:
            ma20 = float(vix_series.tail(20).mean())
            base_score += ((ma20 - vix_val) / max(ma20, 1.0)) * 25.0
        score = int(max(0, min(100, round(base_score))))
    rating_txt, color = _rating_from_score(score)
    return {
        "score": score,
        "rating": rating_txt,
        "color": color,
        "prev_close": "-",
        "source": "VIX 추정 폴백",
    }


def _polar_xy(cx: float, cy: float, r: float, score: float) -> tuple[float, float]:
    rad = math.radians(180.0 - (max(0.0, min(100.0, score)) / 100.0) * 180.0)
    return cx + r * math.cos(rad), cy - r * math.sin(rad)


def _arc_segment_path(cx: float, cy: float, r: float, s0: float, s1: float) -> str:
    x0, y0 = _polar_xy(cx, cy, r, s0)
    x1, y1 = _polar_xy(cx, cy, r, s1)
    large_arc = 1 if abs((s1 - s0) / 100.0 * 180.0) > 180.0 else 0
    sweep_flag = 1 if s1 >= s0 else 0
    return f"M {x0:.2f} {y0:.2f} A {r:.2f} {r:.2f} 0 {large_arc} {sweep_flag} {x1:.2f} {y1:.2f}"


def build_cnn_fear_greed_html(fg_data: dict) -> str:
    score = int(fg_data.get("score", 50))
    rating = str(fg_data.get("rating", "NEUTRAL")).upper()
    color = fg_data.get("color", "#475569")
    prev_close = fg_data.get("prev_close", "-")
    source_lbl = fg_data.get("source", "CNN Business")
    cx, cy, r = 190.0, 168.0, 122.0
    segments = [
        (0.0, 24.4, "#ef4444"),
        (25.6, 44.4, "#f97316"),
        (45.6, 54.4, "#cbd5e1"),
        (55.6, 74.4, "#84cc16"),
        (75.6, 100.0, "#22c55e"),
    ]
    paths_svg = []
    for a, b, col in segments:
        boost = (
            " filter='drop-shadow(0px 2px 5px rgba(15,23,42,0.22))'"
            if ((a <= score <= b + 1.0) or (a - 1.0 <= score <= b))
            else ""
        )
        paths_svg.append(
            f"<path d='{_arc_segment_path(cx, cy, r, a, b)}' fill='none' stroke='{col}' stroke-width='26' stroke-linecap='butt'{boost}/>"
        )
    nx, ny = _polar_xy(cx, cy, r - 12.0, float(score))
    tick_labels = []
    for t_val in [0, 25, 50, 75, 100]:
        tx, ty = _polar_xy(cx, cy, r + 24.0, float(t_val))
        tick_labels.append(
            f"<text x='{tx:.1f}' y='{ty + 4:.1f}' text-anchor='middle' font-size='11' font-weight='700' fill='#64748b'>{t_val}</text>"
        )
    return (
        f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-radius:14px; padding:14px 16px; text-align:center;">'
        f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:2px;">'
        f'<span style="font-size:0.9rem; font-weight:800; color:#0f172a;">CNN Fear &amp; Greed Index</span>'
        f'<span style="font-size:0.72rem; font-weight:700; color:#4f46e5; background:#eef2ff; padding:2px 8px; border-radius:999px;">{source_lbl}</span></div>'
        f'<div style="margin-top:6px;"><span style="font-size:0.78rem; font-weight:700; color:#64748b; letter-spacing:0.04em;">{rating}</span></div>'
        f'<div style="font-size:2.05rem; font-weight:800; color:#0f172a; line-height:1.1; font-family:\'JetBrains Mono\', monospace; margin:2px 0 4px 0;">{score}</div>'
        f'<svg viewBox="0 0 380 215" style="width:100%; max-width:350px; height:auto; margin:0 auto; display:block;">'
        f'{"".join(paths_svg)}{"".join(tick_labels)}'
        f'<text x="42" y="196" text-anchor="start" font-size="10" font-weight="800" fill="#dc2626">EXTREME FEAR</text>'
        f'<text x="338" y="196" text-anchor="end" font-size="10" font-weight="800" fill="#16a34a">EXTREME GREED</text>'
        f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="#0f172a" stroke-width="4.5" stroke-linecap="round"/>'
        f'<circle cx="{cx}" cy="{cy}" r="9" fill="{color}" stroke="#0f172a" stroke-width="2.5"/></svg>'
        f'<div style="font-size:0.76rem; color:#64748b; border-top:1px solid #f1f5f9; padding-top:8px; margin-top:4px; display:flex; justify-content:space-between;">'
        f'<span>Previous close</span><strong style="color:#0f172a; font-family:\'JetBrains Mono\', monospace;">{prev_close}</strong></div></div>'
    )


def build_vix_chart(vix_series: pd.Series) -> go.Figure:
    fig = go.Figure()
    if vix_series is not None and not vix_series.empty:
        fig.add_trace(
            go.Scatter(
                x=vix_series.index,
                y=vix_series,
                name="CBOE VIX",
                line=dict(color="#dc2626", width=2.4),
                fill="tozeroy",
                fillcolor="rgba(220, 38, 38, 0.08)",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=vix_series.index,
                y=vix_series.rolling(20, min_periods=1).mean(),
                name="VIX 20일선",
                line=dict(color="#4f46e5", width=1.5, dash="dash"),
            )
        )
        fig.add_hline(y=20, line_dash="dot", line_color="#d97706", annotation_text="경계(20)", annotation_position="top left")
        fig.add_hline(y=30, line_dash="dot", line_color="#991b1b", annotation_text="공포(30)", annotation_position="top left")
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=28, b=12),
        height=320,
        dragmode="pan",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=False, fixedrange=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0", fixedrange=False),
        hovermode="x unified",
    )
    return fig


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


def build_technical_signals(close: pd.Series, ma20: float, ma60: float, low_52w: float):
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
    bb_upper, bb_lower = bb_mid + 2.0 * bb_std, max(bb_mid - 2.0 * bb_std, 0.0)
    z_score = ((curr - bb_mid) / bb_std) if bb_std > 1e-9 else 0.0
    stoch_rsi = compute_stoch_rsi(cl)

    buy_1 = min(curr * 0.985, bb_lower * 1.015) if curr > bb_lower else curr * 0.985
    buy_2 = min(ma20 * 0.985, bb_lower)
    raw_buy3 = min(ma60 * 0.98, bb_lower * 0.96)
    buy_3 = max(raw_buy3, low_52w * 1.01) if low_52w < buy_2 else buy_2 * 0.96

    sell_1 = max(curr * 1.03, bb_mid * 1.02)
    sell_2 = max(bb_upper * 0.99, curr * 1.06)
    sell_3 = bb_upper * 1.03
    stop_ref = min(min(ma60 * 0.95, buy_3 * 0.96), curr * 0.93)

    if z_score <= -1.6 or stoch_rsi <= 22:
        signal_title, signal_desc = (
            "과매도 눌림목 · 분할 매수 우위",
            "볼린저 하단 및 오실레이터 과매도권 근접 구간입니다. 1~2차 분할 매수로 접근하고 반등 시 20일선·볼린저 중심선을 1차 목표로 대응합니다.",
        )
    elif z_score >= 1.8 or stoch_rsi >= 82:
        signal_title, signal_desc = (
            "단기 과열 · 분할 익절 검토",
            "볼린저 상단 접근 및 단기 과열 신호 구간입니다. 추격 매수보다 보유 물량 일부 차익실현과 지지선 상향 점검이 유리합니다.",
        )
    else:
        signal_title, signal_desc = (
            "추세·이평선 대응 구간",
            "20일선·60일선 지지와 저항을 확인하는 구간입니다. 지지선 안착 시 분할 매수, 상단 밴드 접근 시 단계적 이익 실현을 고려합니다.",
        )

    return {
        "bb_upper": bb_upper,
        "bb_mid": bb_mid,
        "bb_lower": bb_lower,
        "bb_upper_s": m20_s + 2.0 * s20_s,
        "bb_lower_s": m20_s - 2.0 * s20_s,
        "z_score": z_score,
        "stoch_rsi": stoch_rsi,
        "buy_1": buy_1,
        "buy_2": buy_2,
        "buy_3": buy_3,
        "sell_1": sell_1,
        "sell_2": sell_2,
        "sell_3": sell_3,
        "stop_ref": stop_ref,
        "signal_title": signal_title,
        "signal_desc": signal_desc,
    }


def _clamp_score(val: float) -> int:
    return int(max(15, min(95, round(val))))


@st.cache_data(ttl=900)
def fetch_finnhub_recommendations(ticker: str, finnhub_key: str) -> list[dict]:
    api_key = (finnhub_key or "").strip()
    if not api_key or ticker.endswith((".KS", ".KQ")):
        return []
    try:
        resp = requests.get(
            f"https://finnhub.io/api/v1/stock/recommendation?symbol={quote(ticker)}&token={quote(api_key)}",
            timeout=4.0,
        )
        if resp.status_code == 200 and isinstance(resp.json(), list):
            return resp.json()[:6]
    except Exception:
        pass
    return []


@st.cache_data(ttl=900)
def fetch_finnhub_price_target(ticker: str, finnhub_key: str) -> dict:
    api_key = (finnhub_key or "").strip()
    if not api_key or ticker.endswith((".KS", ".KQ")):
        return {}
    try:
        resp = requests.get(
            f"https://finnhub.io/api/v1/stock/price-target?symbol={quote(ticker)}&token={quote(api_key)}",
            timeout=4.0,
        )
        if resp.status_code == 200 and isinstance(resp.json(), dict):
            return resp.json()
    except Exception:
        pass
    return {}


def extract_foreign_ib_from_kis_and_naver(kis_opinions: list | None, naver_fund: dict | None) -> list[dict]:
    out = []
    seen = set()
    if isinstance(kis_opinions, list):
        for item in kis_opinions:
            if not isinstance(item, dict):
                continue
            firm = str(item.get("mbcr_name") or "").strip()
            if firm and _is_foreign_ib_name(firm):
                opn = str(item.get("invt_opnn") or item.get("invt_opnn_cls_code") or "매수").strip()
                tgt = _safe_float(item.get("hts_goal_prc"))
                dt = str(item.get("stck_bsop_date") or "-").strip()
                key = f"{firm}_{dt}_{tgt}"
                if key not in seen:
                    seen.add(key)
                    tp_txt = f" · 목표가 {int(tgt):,}원" if tgt else ""
                    out.append({
                        "매체/기관": firm,
                        "해외 IB 컨센서스": f"[{firm}] 투자의견 {opn}{tp_txt}",
                        "원문": "-",
                        "시점": dt,
                        "_target": tgt,
                        "_opinion": opn,
                    })
    for r in (naver_fund or {}).get("kr_reports") or []:
        firm = str(r.get("증권사") or "").strip()
        if firm and _is_foreign_ib_name(firm):
            opn = str(r.get("투자의견") or "매수").strip()
            tgt = _safe_float(r.get("목표주가"))
            dt = str(r.get("발행일") or "-").strip()
            title = str(r.get("리포트 제목") or "").strip()
            key = f"{firm}_{dt}_{title[:20]}"
            if key not in seen:
                seen.add(key)
                out.append({
                    "매체/기관": firm,
                    "해외 IB 컨센서스": title or f"[{firm}] 투자의견 {opn}",
                    "원문": "-",
                    "시점": dt,
                    "_target": tgt,
                    "_opinion": opn,
                })
    return out


@st.cache_data(ttl=900)
def fetch_global_ib_reports(ticker: str, display_name: str, is_kr: bool) -> list[dict]:
    if is_kr:
        q_ko = f'"{display_name}" (모건스탠리 OR 골드만삭스 OR JP모건 OR 씨티 OR UBS OR 노무라 OR CLSA OR 맥쿼리 OR BofA) when:30d'
        q_en = f'"{display_name}" (Morgan Stanley OR Goldman Sachs OR JPMorgan OR Citi OR UBS OR Nomura OR CLSA OR Macquarie) when:30d'
        items = fetch_google_news_rss_items(q_ko, lang="ko", limit=10, max_age_days=30)
        en_items = fetch_google_news_rss_items(q_en, lang="en", limit=8, max_age_days=30)
        combined = items + en_items
        if display_name:
            combined = [it for it in combined if display_name.lower() in (it.get("title") or "").lower()]
    else:
        q_en = f'{ticker} (Morgan Stanley OR Goldman Sachs OR JPMorgan OR Citi OR UBS OR Bank of America OR Barclays OR Jefferies OR Wedbush OR Bernstein) (price target OR rating OR upgrade OR downgrade) when:21d'
        combined = fetch_google_news_rss_items(q_en, lang="en", limit=10, max_age_days=21)

    seen, out = set(), []
    for it in sorted(combined, key=lambda x: x.get("pub_ts", 0), reverse=True):
        clean_t = re.sub(r"\s+-\s+[^-]+$", "", it["title"]).strip()
        key = clean_t.lower()[:50]
        if key and key not in seen:
            seen.add(key)
            ko_t = translate_en_to_ko(clean_t) if it.get("is_foreign") else clean_t
            out.append({
                "매체/기관": it.get("source") or "Global IB",
                "해외 IB 컨센서스": ko_t,
                "원문": clean_t if it.get("is_foreign") else "-",
                "시점": it.get("pub_date") or "-",
            })
        if len(out) >= 8:
            break
    return out


def compute_quant_scores(
    market_data: dict,
    vix_bonds: dict,
    kis_flow,
    per_val,
    pbr_val,
    horizon: str,
    fh_recs: list[dict] | None = None,
    kr_consensus: dict | None = None,
) -> tuple[dict, int, str, str, str]:
    tech = market_data["tech"]
    price = float(market_data["price"])
    ma20 = float(market_data["ma20"])
    ma60 = float(market_data["ma60"])
    chg_pct = float(market_data["chg_pct"])
    z_val = float(tech["z_score"])
    srsi_val = float(tech["stoch_rsi"])

    flow_sc = 72.0
    vix_obj = vix_bonds.get("VIX") if vix_bonds else None
    if vix_obj and vix_obj.get("val") is not None:
        v_val = float(vix_obj["val"])
        flow_sc += (
            5.0
            if v_val < 16
            else (2.0 if v_val < 20 else (-8.0 if v_val >= 30 else (-4.0 if v_val >= 22 else 0.0)))
        )
    flow_sc += 5.0 if z_val <= -1.5 else (-5.0 if z_val >= 1.8 else 0.0)
    flow_sc += 4.0 if srsi_val <= 20 else (-4.0 if srsi_val >= 80 else 0.0)
    if kis_flow:
        frgn_sum = sum(float(str(row.get("frgn_ntby_qty", "0")).replace(",", "") or 0) for row in kis_flow[:5])
        flow_sc += 6.0 if frgn_sum > 0 else (-5.0 if frgn_sum < 0 else 0.0)
    else:
        naver_trends = (market_data.get("_naver_fund") or {}).get("naver_deal_trends") or []
        if naver_trends:
            n_sum = sum(
                _safe_signed_float(r.get("foreignerPureBuyQuant") or r.get("frgnPureBuyQuant")) or 0.0
                for r in naver_trends[:5]
                if isinstance(r, dict)
            )
            flow_sc += 6.0 if n_sum > 0 else (-5.0 if n_sum < 0 else 0.0)

    ib_sc = 72.0
    if fh_recs:
        r0 = fh_recs[0]
        sb = int(r0.get("strongBuy") or 0)
        b = int(r0.get("buy") or 0)
        h = int(r0.get("hold") or 0)
        s = int(r0.get("sell") or 0)
        ss = int(r0.get("strongSell") or 0)
        tot_r = sb + b + h + s + ss
        if tot_r > 0:
            ib_sc += (
                10.0
                if (sb + b) / tot_r >= 0.75
                else (5.0 if (sb + b) / tot_r >= 0.55 else (-8.0 if (s + ss) / tot_r >= 0.30 else 0.0))
            )
    target_mean = (kr_consensus or {}).get("target_mean") or market_data.get("target_mean")
    if target_mean and price > 0:
        upside = (float(target_mean) / price - 1.0) * 100.0
        ib_sc += (
            8.0
            if upside >= 25
            else (5.0 if upside >= 12 else (2.0 if upside >= 0 else (-8.0 if upside <= -15 else -3.0)))
        )

    macro_sc = 70.0
    if vix_bonds.get("US10Y") and vix_bonds["US10Y"].get("val") is not None:
        y10 = float(vix_bonds["US10Y"]["val"])
        macro_sc += 4.0 if y10 <= 3.8 else (-5.0 if y10 >= 4.7 else 0.0)
    if ma60 > 0:
        gap60 = (price / ma60 - 1.0) * 100.0
        macro_sc += 5.0 if gap60 >= 5.0 else (2.0 if gap60 >= 0 else (-5.0 if gap60 <= -10.0 else -2.0))

    micro_sc = 72.0
    if per_val is not None and _is_valid_num(per_val):
        p_v = float(per_val)
        micro_sc += (
            7.0
            if 0 < p_v <= 10
            else (4.0 if 10 < p_v <= 20 else (-6.0 if p_v > 50 else (-3.0 if p_v > 35 else 0.0)))
        )
    if pbr_val is not None and _is_valid_num(pbr_val):
        b_v = float(pbr_val)
        micro_sc += 5.0 if 0 < b_v < 1.0 else (2.0 if b_v <= 2.5 else (-4.0 if b_v > 8.0 else 0.0))

    scores = {
        "flow": _clamp_score(flow_sc),
        "ib": _clamp_score(ib_sc),
        "macro": _clamp_score(macro_sc),
        "micro": _clamp_score(micro_sc),
    }

    if "단기" in horizon:
        total = scores["flow"] * 0.35 + scores["micro"] * 0.25 + scores["macro"] * 0.20 + scores["ib"] * 0.20
    elif "장기" in horizon:
        total = scores["micro"] * 0.35 + scores["ib"] * 0.30 + scores["macro"] * 0.20 + scores["flow"] * 0.15
    else:
        total = scores["flow"] * 0.25 + scores["ib"] * 0.25 + scores["macro"] * 0.25 + scores["micro"] * 0.25

    total_score = _clamp_score(total)
    stance = (
        "적극 분할 매수 우위"
        if total_score >= 78
        else (
            "분할 매수 · 눌림목 유효"
            if total_score >= 68
            else ("중립 · 추세·지지 확인" if total_score >= 55 else "보수적 관망 · 비중 조절")
        )
    )

    is_kr = bool(market_data.get("is_kr"))
    stop_str = f"{tech['stop_ref']:,.0f}원" if is_kr else f"${tech['stop_ref']:,.2f}"
    gap20 = (price / ma20 - 1) * 100 if ma20 > 0 else 0.0
    gap60 = (price / ma60 - 1) * 100 if ma60 > 0 else 0.0

    pos_reasons = []
    if gap20 >= 0 and gap60 >= 0:
        pos_reasons.append(f"단기({gap20:+.1f}%)와 중기({gap60:+.1f}%) 추세선 위에 모두 올라서며 상승 흐름이 살아있습니다.")
    elif gap20 >= 0:
        pos_reasons.append(f"단기 추세선(20일선)을 {gap20:.1f}% 웃돌며 최근 조정을 딛고 반등 흐름에 올라탔습니다.")
    else:
        pos_reasons.append("단기 낙폭 확대로 저점 매수 매력이 커진 가격대입니다.")

    if scores["micro"] >= 75 and scores["ib"] >= 75:
        pos_reasons.append("기업 실적·가치 대비 저평가 매력과 증권가 목표가 여력이 뒷받침되고 있습니다.")
    elif scores["micro"] >= 75:
        pos_reasons.append("기업 이익 체력과 밸류에이션 매력이 탄탄해 주가가 눌릴 때마다 반발 매수세가 유입되기 좋습니다.")
    elif scores["flow"] >= 75:
        pos_reasons.append("시장 공포 심리가 진정되고 수급 여건이 우호적이라 추가 반등 시도가 유리한 환경입니다.")
    else:
        pos_reasons.append(f"종합 매력도 {total_score}점으로 '{stance}' 관점의 분할 대응이 유효합니다.")

    neg_reasons = []
    if srsi_val >= 80 or z_val >= 1.5:
        neg_reasons.append(f"단기 반등 속도가 빨라 과열 신호(StochRSI {srsi_val:.0f})가 켜진 만큼 단기 차익실현 매물이 나올 수 있습니다.")
    elif chg_pct >= 2.0:
        neg_reasons.append(f"하루 만에 {chg_pct:+.1f}% 급반등한 직후라 추격 매수보다는 숨고르기 여부를 확인할 때입니다.")
    elif z_val <= -1.5:
        neg_reasons.append("단기 하락 압력이 강하게 누적된 상태라 바닥 확인 전까지는 변동성이 클 수 있습니다.")
    else:
        neg_reasons.append("뚜렷한 방향성 탐색 구간으로 장중 등락 폭이 커질 수 있습니다.")

    if gap60 < -5.0:
        neg_reasons.append(
            f"아직 중기 추세선(60일선 대비 {gap60:.1f}%) 아래에 머물러 있어 위쪽 매물 소화 과정이 필요하며, 핵심 지지선({stop_str}) 이탈 시 보수적 대응이 필요합니다."
        )
    else:
        neg_reasons.append(f"돌발 악재로 핵심 지지선({stop_str})이 무너지면 하락 추세로 전환될 수 있으니 유의해야 합니다.")

    return scores, total_score, stance, " ".join(pos_reasons), " ".join(neg_reasons)


@st.cache_data(ttl=1800)
def fetch_global_flows():
    all_map = {**SECTOR_ETFS, **REGION_ETFS}
    syms = list(all_map.keys())
    rows = []
    raw = None
    try:
        raw = yf.download(syms, period="4mo", interval="1d", group_by="ticker", threads=True, progress=False)
    except Exception:
        raw = None

    for sym, label in all_map.items():
        grp = "업종(Sector)" if sym in SECTOR_ETFS else "지역(Region)"
        cl = _extract_close_series(raw, sym) if raw is not None else pd.Series(dtype=float)
        if len(cl) < 22:
            try:
                h = yf.Ticker(sym).history(period="4mo", interval="1d")
                if h is not None and not h.empty and "Close" in h.columns:
                    cl = h["Close"].dropna()
            except Exception:
                pass
        if len(cl) < 22:
            continue
        last_p, m1_p = float(cl.iloc[-1]), float(cl.iloc[-21])
        m3_p = float(cl.iloc[-63]) if len(cl) >= 63 else float(cl.iloc[0])
        ma20_p = float(cl.tail(20).mean())
        ret_1m = (last_p / m1_p - 1) * 100
        ret_3m = (last_p / m3_p - 1) * 100
        vs_ma20 = (last_p / ma20_p - 1) * 100
        flow_status = (
            "자금 유입 우위"
            if (ret_1m >= 2.0 and vs_ma20 >= 0)
            else ("자금 유출·조정" if (ret_1m <= -2.0 and vs_ma20 < 0) else "중립·순환 관망")
        )
        rows.append({
            "구분": grp,
            "ETF": label,
            "1개월 수익": f"{ret_1m:+.2f}%",
            "3개월 수익": f"{ret_3m:+.2f}%",
            "20일선 괴리": f"{vs_ma20:+.2f}%",
            "동향 판단": flow_status,
            "_sort": ret_1m,
        })

    return pd.DataFrame(rows).sort_values(by="_sort", ascending=False).drop(columns=["_sort"]) if rows else pd.DataFrame()


@st.cache_data(ttl=86400)
def translate_en_to_ko(text: str) -> str:
    clean = (text or "").strip()
    if not clean or re.search(r"[가-힣]", clean):
        return clean
    try:
        resp = requests.get(
            f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ko&dt=t&q={quote(clean)}",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=3.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and data and isinstance(data[0], list):
                translated = "".join(str(c[0]) for c in data[0] if isinstance(c, list) and c and c[0]).strip()
                if translated:
                    return translated
    except Exception:
        pass
    return clean


def _format_kst_age(pub_dt: datetime, ref_dt: datetime) -> str:
    diff_sec = max(0.0, (ref_dt - pub_dt).total_seconds())
    hours = int(diff_sec // 3600)
    if hours < 1:
        return f"{pub_dt.strftime('%m-%d %H:%M')} ({max(1, int(diff_sec // 60))}분 전)"
    if hours < 24:
        return f"{pub_dt.strftime('%m-%d %H:%M')} ({hours}시간 전)"
    return f"{pub_dt.strftime('%m-%d %H:%M')} ({int(diff_sec // 86400)}일 전)"


@st.cache_data(ttl=900)
def fetch_google_news_rss_items(query: str, lang: str = "ko", limit: int = 16, max_age_days: int = 3) -> list[dict]:
    ref_dt = now_kst()
    cutoff_dt = ref_dt - timedelta(days=max_age_days, hours=6)
    q_with_when = query if "when:" in query else f"{query} when:{max_age_days}d"
    try:
        url = (
            f"https://news.google.com/rss/search?q={quote(q_with_when)}&hl=ko&gl=KR&ceid=KR:ko"
            if lang == "ko"
            else f"https://news.google.com/rss/search?q={quote(q_with_when)}&hl=en-US&gl=US&ceid=US:en"
        )
        res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=3.5)
        root = ET.fromstring(res.content)
        out = []
        for item in root.findall(".//item"):
            t = (item.findtext("title") or "").strip()
            pub_raw = (item.findtext("pubDate") or "").strip()
            if not t or not pub_raw:
                continue
            try:
                pub_dt = parsedate_to_datetime(pub_raw).astimezone(ZoneInfo("Asia/Seoul"))
            except Exception:
                continue
            if pub_dt < cutoff_dt or pub_dt > ref_dt + timedelta(hours=3):
                continue
            src_el = item.find("source")
            src_name = (
                src_el.text.strip()
                if (src_el is not None and src_el.text)
                else ("Google News KR" if lang == "ko" else "Google News US")
            )
            out.append({
                "title": t,
                "source": src_name,
                "is_foreign": (lang != "ko"),
                "pub_ts": pub_dt.timestamp(),
                "pub_date": _format_kst_age(pub_dt, ref_dt),
            })
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []


@st.cache_data(ttl=600)
def fetch_finnhub_news_items(ticker: str, finnhub_key: str, limit: int = 24, max_age_days: int = 3) -> list[dict]:
    api_key = (finnhub_key or "").strip()
    if not api_key or ticker.endswith((".KS", ".KQ")):
        return []
    ref_dt = now_kst()
    cutoff_dt = ref_dt - timedelta(days=max_age_days, hours=6)
    try:
        url = (
            f"https://finnhub.io/api/v1/company-news?symbol={quote(ticker)}"
            f"&from={(ref_dt - timedelta(days=max_age_days + 1)).strftime('%Y-%m-%d')}"
            f"&to={ref_dt.strftime('%Y-%m-%d')}&token={quote(api_key)}"
        )
        resp = requests.get(url, timeout=4.0)
        if resp.status_code == 200 and isinstance(resp.json(), list):
            out = []
            for item in resp.json():
                hl = str(item.get("headline") or "").strip()
                ts = item.get("datetime")
                if not hl or not ts:
                    continue
                try:
                    pub_dt = datetime.fromtimestamp(int(ts), ZoneInfo("Asia/Seoul"))
                except Exception:
                    continue
                if pub_dt < cutoff_dt or pub_dt > ref_dt + timedelta(hours=3):
                    continue
                out.append({
                    "title": hl,
                    "source": str(item.get("source") or "Finnhub").strip(),
                    "is_foreign": not bool(re.search(r"[가-힣]", hl)),
                    "pub_ts": pub_dt.timestamp(),
                    "pub_date": _format_kst_age(pub_dt, ref_dt),
                })
                if len(out) >= limit:
                    break
            return out
    except Exception:
        pass
    return []


def collect_and_analyze_news(ticker: str, is_kr: bool, display_name: str, finnhub_key: str = "") -> dict:
    pos_kw = [
        "상승", "급등", "호재", "돌파", "신고가", "흑자", "실적 개선", "수주", "확대", "매수",
        "목표가 상향", "최대 실적", "성장", "반등", "강세", "기대감", "투자 유치", "배당", "자사주", "회복",
        "surge", "soar", "jump", "rally", "beat", "upgrade", "bullish", "record", "gain", "growth",
        "strong", "outperform", "boost", "expand", "profit", "buy", "optimism", "breakthrough", "deal", "rebound",
    ]
    neg_kw = [
        "하락", "급락", "악재", "이탈", "신저가", "적자", "실적 부진", "감소", "축소", "리콜",
        "소송", "관세", "우려", "매도", "목표가 하향", "약세", "둔화", "리스크", "규제", "경고", "충격", "부담",
        "drop", "plunge", "fall", "miss", "downgrade", "bearish", "loss", "cut", "lawsuit",
        "tariff", "risk", "warn", "weak", "decline", "slump", "investigation", "probe", "delay", "sell", "pressure",
    ]

    def _gather_within_days(days_window: int) -> list[dict]:
        items: list[dict] = []
        if is_kr:
            q_base = (display_name or ticker.split(".")[0]).strip()
            items.extend(fetch_google_news_rss_items(f"{q_base} 주가", lang="ko", limit=15, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{q_base} 호재 실적 상승 수주", lang="ko", limit=12, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{q_base} 악재 하락 우려 리스크", lang="ko", limit=12, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{q_base} stock", lang="en", limit=8, max_age_days=days_window))
        else:
            items.extend(fetch_finnhub_news_items(ticker, finnhub_key, limit=24, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{ticker} stock", lang="en", limit=15, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{ticker} stock surge growth upgrade", lang="en", limit=12, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{ticker} stock drop risk warning downgrade", lang="en", limit=12, max_age_days=days_window))
            if display_name and re.search(r"[가-힣]", display_name):
                items.extend(fetch_google_news_rss_items(f"{display_name} 주가", lang="ko", limit=10, max_age_days=days_window))
        return items

    window_used = 3
    raw_items = _gather_within_days(3)
    seen, deduped = set(), []
    for it in sorted(raw_items, key=lambda x: x.get("pub_ts", 0), reverse=True):
        clean_title = re.sub(r"\s+-\s+[^-]+$", "", it["title"]).strip()
        key_short = re.sub(r"\s+", " ", clean_title).lower()[:55]
        if key_short and key_short not in seen:
            seen.add(key_short)
            deduped.append({**it, "title": clean_title})

    if len(deduped) < 10:
        window_used = 7
        for it in sorted(_gather_within_days(7), key=lambda x: x.get("pub_ts", 0), reverse=True):
            clean_title = re.sub(r"\s+-\s+[^-]+$", "", it["title"]).strip()
            key_short = re.sub(r"\s+", " ", clean_title).lower()[:55]
            if key_short and key_short not in seen:
                seen.add(key_short)
                deduped.append({**it, "title": clean_title})

    pos_bucket, neg_bucket, neutral_bucket = [], [], []
    for it in deduped:
        low = it["title"].lower()
        p_hits = sum(1 for k in pos_kw if k in low)
        n_hits = sum(1 for k in neg_kw if k in low)
        item_copy = {**it, "p_hits": p_hits, "n_hits": n_hits}
        if p_hits > n_hits:
            pos_bucket.append(item_copy)
        elif n_hits > p_hits:
            neg_bucket.append(item_copy)
        elif p_hits > 0:
            pos_bucket.append(item_copy)
        else:
            neutral_bucket.append(item_copy)

    pos_bucket.sort(key=lambda x: (x["p_hits"], x.get("pub_ts", 0)), reverse=True)
    neg_bucket.sort(key=lambda x: (x["n_hits"], x.get("pub_ts", 0)), reverse=True)
    neutral_bucket.sort(key=lambda x: x.get("pub_ts", 0), reverse=True)

    while len(pos_bucket) < 5 and neutral_bucket:
        cand = neutral_bucket.pop(0)
        cand["fallback_tag"] = "최신 동향"
        pos_bucket.append(cand)
    while len(neg_bucket) < 5 and neutral_bucket:
        cand = neutral_bucket.pop(0)
        cand["fallback_tag"] = "체크 변수"
        neg_bucket.append(cand)

    pos_final, neg_final = pos_bucket[:6], neg_bucket[:6]
    for bucket in (pos_final, neg_final):
        for it in bucket:
            it["ko_title"] = (
                translate_en_to_ko(it["title"])
                if (it.get("is_foreign") and not re.search(r"[가-힣]", it["title"]))
                else it["title"]
            )

    pos_cnt = sum(1 for x in pos_final if x.get("p_hits", 0) > 0)
    neg_cnt = sum(1 for x in neg_final if x.get("n_hits", 0) > 0)
    pos_w = sum(max(1, x.get("p_hits", 0)) for x in pos_final)
    neg_w = sum(max(1, x.get("n_hits", 0)) for x in neg_final)

    if pos_cnt > neg_cnt or (pos_cnt == neg_cnt and pos_w > neg_w + 1):
        dominant = f"긍정(호재) 우세 · 최근 {window_used}일"
        summary_line = (
            f"최근 {window_used}일 보도에서는 <b>긍정(호재) 요인이 주가에 더 우세</b>합니다 "
            f"(호재 {pos_cnt}건 vs 악재 {neg_cnt}건). 반등 모멘텀과 실적·수급 개선 기대가 경계 요인을 앞서고 있습니다."
        )
    elif neg_cnt > pos_cnt or (pos_cnt == neg_cnt and neg_w > pos_w + 1):
        dominant = f"부정(악재) 우세 · 최근 {window_used}일"
        summary_line = (
            f"최근 {window_used}일 보도에서는 <b>부정(악재·리스크) 요인이 주가에 더 우세</b>합니다 "
            f"(악재 {neg_cnt}건 vs 호재 {pos_cnt}건). 가격·업황 경계감이 상단을 누르고 있어 지지선 확인 후 보수적 대응이 유리합니다."
        )
    else:
        dominant = f"호재 · 악재 혼조 · 최근 {window_used}일"
        summary_line = (
            f"최근 {window_used}일 보도에서는 <b>호재와 악재 재료가 팽팽하게 맞서는 혼조 국면</b>입니다 "
            f"(호재 {pos_cnt}건 vs 악재 {neg_cnt}건). 뉴스 추격보다 이평선·수급 확인 후 대응이 적절합니다."
        )

    return {
        "pos": pos_final,
        "neg": neg_final,
        "dominant": dominant,
        "summary_line": summary_line,
        "window_days": window_used,
    }


@st.cache_data(ttl=90)
def fetch_real_market_data(ticker: str, display_query: str, finnhub_key: str = ""):
    is_kr = ticker.endswith((".KS", ".KQ"))
    code = ticker.split(".")[0] if is_kr else ""
    tk = yf.Ticker(ticker)
    hist = pd.DataFrame()
    naver_fund = {}

    if is_kr and len(code) == 6 and code[0].isdigit():
        hist = fetch_naver_kr_history(code, count=160)
        naver_fund = fetch_naver_kr_fundamentals(code)

    if hist.empty:
        try:
            hist = tk.history(period="6mo")
            if hist.empty and ticker.endswith(".KS"):
                ticker = ticker.replace(".KS", ".KQ")
                tk = yf.Ticker(ticker)
                hist = tk.history(period="6mo")
        except Exception:
            hist = pd.DataFrame()

    if not hist.empty and "Close" in hist.columns:
        hist = hist.dropna(subset=["Close"])
    if hist.empty:
        return None

    info = {}
    try:
        info = tk.info or {}
    except Exception:
        info = {}

    if not is_kr and not info.get("targetMeanPrice"):
        fh_pt = fetch_finnhub_price_target(ticker, finnhub_key)
        if fh_pt:
            info["targetMeanPrice"] = fh_pt.get("targetMean")
            info["targetHighPrice"] = fh_pt.get("targetHigh")
            info["targetLowPrice"] = fh_pt.get("targetLow")
        if not info.get("recommendationKey"):
            recs_tmp = fetch_finnhub_recommendations(ticker, finnhub_key)
            if recs_tmp:
                r0 = recs_tmp[0]
                buy_cnt = int(r0.get("strongBuy") or 0) + int(r0.get("buy") or 0)
                hold_cnt = int(r0.get("hold") or 0)
                sell_cnt = int(r0.get("sell") or 0) + int(r0.get("strongSell") or 0)
                tot_cnt = buy_cnt + hold_cnt + sell_cnt
                if tot_cnt > 0:
                    info["numberOfAnalystOpinions"] = tot_cnt
                    info["recommendationKey"] = "BUY" if buy_cnt >= max(hold_cnt, sell_cnt) else ("HOLD" if hold_cnt >= sell_cnt else "SELL")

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

    ma20_series = close.rolling(20, min_periods=1).mean()
    ma60_series = close.rolling(60, min_periods=1).mean()
    ma20 = float(ma20_series.iloc[-1])
    ma60 = float(ma60_series.iloc[-1])
    high_52w = float(naver_fund.get("high_52w") or info.get("fiftyTwoWeekHigh") or hist["High"].max())
    low_52w = float(naver_fund.get("low_52w") or info.get("fiftyTwoWeekLow") or hist["Low"].min())

    kst_dt = now_kst()
    ext_est = None if is_kr else _fetch_us_extended_estimate(tk, info, curr_price, kst_dt)
    resolved_name = (
        (naver_fund.get("name") or display_query)
        if is_kr
        else (info.get("shortName") or info.get("longName") or ticker)
    )
    news_bundle = collect_and_analyze_news(
        ticker=ticker,
        is_kr=is_kr,
        display_name=naver_fund.get("name") or display_query or resolved_name,
        finnhub_key=finnhub_key,
    )
    global_ib_reports = fetch_global_ib_reports(
        ticker=ticker,
        display_name=naver_fund.get("name") or display_query or resolved_name,
        is_kr=is_kr,
    )
    tech = build_technical_signals(close, ma20, ma60, low_52w)

    return {
        "ticker": ticker,
        "is_kr": is_kr,
        "name": resolved_name,
        "sector": info.get("sector") or ("국내 주식 · KRX" if is_kr else "Global Equity"),
        "currency": "KRW" if is_kr else (info.get("currency") or "USD"),
        "price": curr_price,
        "chg": chg,
        "chg_pct": chg_pct,
        "ext_est": ext_est,
        "_info": info,
        "_naver_fund": naver_fund,
        "ma20": ma20,
        "ma60": ma60,
        "ma20_series": ma20_series,
        "ma60_series": ma60_series,
        "high_52w": high_52w,
        "low_52w": low_52w,
        "volume": int(hist["Volume"].iloc[-1]) if "Volume" in hist.columns else 0,
        "per": naver_fund.get("per") if (is_kr and naver_fund.get("per") is not None) else info.get("trailingPE"),
        "forward_per": (
            naver_fund.get("est_per")
            if (is_kr and naver_fund.get("est_per") is not None)
            else info.get("forwardPE")
        ),
        "pbr": naver_fund.get("pbr") if (is_kr and naver_fund.get("pbr") is not None) else info.get("priceToBook"),
        "eps_naver": naver_fund.get("eps"),
        "bps_naver": naver_fund.get("bps"),
        "div_yield_naver": naver_fund.get("div_yield"),
        "frgn_rate_naver": naver_fund.get("frgn_rate"),
        "op_margin": info.get("operatingMargins"),
        "target_mean": info.get("targetMeanPrice"),
        "target_high": info.get("targetHighPrice"),
        "target_low": info.get("targetLowPrice"),
        "rec_key": info.get("recommendationKey"),
        "analyst_count": info.get("numberOfAnalystOpinions"),
        "inst_held": info.get("heldPercentInstitutions"),
        "short_ratio": info.get("shortRatio"),
        "hist": hist,
        "news_bundle": news_bundle,
        "global_ib_reports": global_ib_reports,
        "tech": tech,
    }


def _kis_token_cache_path(app_key: str) -> str:
    key_hash = hashlib.sha256(app_key.encode("utf-8")).hexdigest()[:12]
    return os.path.join(tempfile.gettempdir(), f"skylit_kis_token_{key_hash}.json")


def _load_persisted_kis_token(app_key: str) -> tuple[str | None, float]:
    now_ts = time.time()
    mem_cache = st.session_state.get("_kis_token_mem") or {}
    m_entry = mem_cache.get(app_key)
    if isinstance(m_entry, dict):
        tok = str(m_entry.get("access_token") or "").strip()
        exp = float(m_entry.get("expires_at") or 0.0)
        if tok and exp - now_ts > 600:
            return tok, exp

    path = _kis_token_cache_path(app_key)
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                tok = str(data.get("access_token") or "").strip()
                exp = float(data.get("expires_at") or 0.0)
                if tok and exp - now_ts > 600:
                    mem_cache[app_key] = {"access_token": tok, "expires_at": exp}
                    st.session_state["_kis_token_mem"] = mem_cache
                    return tok, exp
    except Exception:
        pass
    return None, 0.0


def _save_persisted_kis_token(app_key: str, token: str, expires_at: float) -> None:
    mem_cache = st.session_state.get("_kis_token_mem") or {}
    mem_cache[app_key] = {"access_token": token, "expires_at": expires_at}
    st.session_state["_kis_token_mem"] = mem_cache
    path = _kis_token_cache_path(app_key)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"access_token": token, "expires_at": expires_at}, f)
    except Exception:
        pass


def _clear_persisted_kis_token(app_key: str) -> None:
    mem_cache = st.session_state.get("_kis_token_mem") or {}
    mem_cache.pop(app_key, None)
    st.session_state["_kis_token_mem"] = mem_cache
    path = _kis_token_cache_path(app_key)
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def _get_kis_access_token(
    app_key: str, app_secret: str, force_refresh: bool = False
) -> tuple[str | None, str | None]:
    app_key, app_secret = (app_key or "").strip(), (app_secret or "").strip()
    if not (app_key and app_secret):
        return None, None

    with _KIS_TOKEN_LOCK:
        if not force_refresh:
            cached_tok, _ = _load_persisted_kis_token(app_key)
            if cached_tok:
                return cached_tok, None

        cooldown_map = st.session_state.get("_kis_token_fail_ts") or {}
        last_fail = float(cooldown_map.get(app_key) or 0.0)
        if time.time() - last_fail < 60.0:
            rem = int(60.0 - (time.time() - last_fail))
            return None, f"한투 토큰 발급 재시도 대기 중({rem}초 남음)"

        try:
            token_res = requests.post(
                "https://openapi.koreainvestment.com:9443/oauth2/tokenP",
                json={
                    "grant_type": "client_credentials",
                    "appkey": app_key,
                    "appsecret": app_secret,
                },
                timeout=3.0,
            ).json()
            if token_res.get("access_token"):
                tok = str(token_res["access_token"]).strip()
                expires_in = _safe_float(token_res.get("expires_in")) or 86400.0
                expires_at = time.time() + float(expires_in)
                _save_persisted_kis_token(app_key, tok, expires_at)
                return tok, None

            cooldown_map[app_key] = time.time()
            st.session_state["_kis_token_fail_ts"] = cooldown_map
            return None, f"한투 토큰 발급 실패: {token_res.get('error_description', token_res)}"
        except Exception as e:
            cooldown_map[app_key] = time.time()
            st.session_state["_kis_token_fail_ts"] = cooldown_map
            return None, f"한투 API 연결 시간초과: {e}"


def _request_kis_quotations(code: str, access_token: str, app_key: str, app_secret: str):
    base = "https://openapi.koreainvestment.com:9443"
    common_headers = {
        "content-type": "application/json; charset=utf-8",
        "authorization": f"Bearer {access_token}",
        "appkey": app_key,
        "appsecret": app_secret,
    }
    params = {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code}
    res_inv = requests.get(
        f"{base}/uapi/domestic-stock/v1/quotations/inquire-investor",
        headers={**common_headers, "tr_id": "FHKST01010900"},
        params=params,
        timeout=2.5,
    ).json()
    res_prc = requests.get(
        f"{base}/uapi/domestic-stock/v1/quotations/inquire-price",
        headers={**common_headers, "tr_id": "FHKST01010100"},
        params=params,
        timeout=2.5,
    ).json()
    res_opn = {}
    try:
        res_opn = requests.get(
            f"{base}/uapi/domestic-stock/v1/quotations/invest-opinion",
            headers={**common_headers, "tr_id": "FHKST663300C0", "custtype": "P"},
            params={
                "FID_COND_MRKT_DIV_CODE": "J",
                "FID_COND_SCR_DIV_CODE": "16633",
                "FID_INPUT_ISCD": code,
                "FID_INPUT_DATE_1": (now_kst() - timedelta(days=180)).strftime("%Y%m%d"),
                "FID_INPUT_DATE_2": now_kst().strftime("%Y%m%d"),
            },
            timeout=2.5,
        ).json()
    except Exception:
        res_opn = {}
    return res_inv, res_prc, res_opn


@st.cache_data(ttl=25, show_spinner=False)
def fetch_kis_full_data(ticker: str, app_key: str, app_secret: str):
    app_key, app_secret = (app_key or "").strip(), (app_secret or "").strip()
    if not (app_key and app_secret and ticker.endswith((".KS", ".KQ"))):
        return None, None, None, None
    code = ticker.split(".")[0]
    access_token, tok_err = _get_kis_access_token(app_key, app_secret, force_refresh=False)
    if not access_token:
        return None, None, None, tok_err
    try:
        res_inv, res_prc, res_opn = _request_kis_quotations(code, access_token, app_key, app_secret)
        msg_cd = str(res_prc.get("msg_cd") or res_inv.get("msg_cd") or "")
        msg1_all = f"{res_prc.get('msg1') or ''} {res_inv.get('msg1') or ''}"
        if "EGW00123" in msg_cd or "만료" in msg1_all:
            _clear_persisted_kis_token(app_key)
            access_token, tok_err = _get_kis_access_token(app_key, app_secret, force_refresh=True)
            if not access_token:
                return None, None, None, tok_err
            res_inv, res_prc, res_opn = _request_kis_quotations(code, access_token, app_key, app_secret)
        return (
            res_inv.get("output", [])[:7],
            res_prc.get("output", {}),
            (res_opn.get("output", []) if isinstance(res_opn, dict) else []),
            None,
        )
    except Exception as e:
        return None, None, None, f"한투 API 통신 오류: {e}"


def build_kr_consensus_bundle(naver_fund: dict, kis_opinions: list | None) -> dict:
    nf = naver_fund or {}
    reports = list(nf.get("kr_reports") or [])
    if kis_opinions and isinstance(kis_opinions, list):
        kis_rows = []
        for item in kis_opinions[:15]:
            if not isinstance(item, dict):
                continue
            firm = str(item.get("mbcr_name") or item.get("stck_bsop_date") or "-").strip()
            opn = str(item.get("invt_opnn") or item.get("invt_opnn_cls_code") or "매수").strip()
            tgt = _safe_float(item.get("hts_goal_prc") or item.get("stck_prpr"))
            dt = str(item.get("stck_bsop_date") or "-").strip()
            if firm and firm != "-":
                kis_rows.append({"증권사": firm, "투자의견": opn, "목표주가": tgt, "리포트 제목": f"{firm} 투자의견 ({opn})", "발행일": dt})
        if kis_rows:
            reports = kis_rows

    counts = {"강력매수": 0, "매수": 0, "중립/보유": 0, "비중축소/매도": 0}
    targets = []
    for r in reports:
        op_raw = str(r.get("투자의견") or "").upper()
        if any(k in op_raw for k in ["STRONG", "적극", "강력"]):
            counts["강력매수"] += 1
        elif any(k in op_raw for k in ["BUY", "매수", "OUTPERFORM", "시장수익률상회"]):
            counts["매수"] += 1
        elif any(k in op_raw for k in ["SELL", "매도", "UNDERPERFORM", "비중축소"]):
            counts["비중축소/매도"] += 1
        else:
            counts["중립/보유"] += 1
        tgt_val = _safe_float(r.get("목표주가"))
        if tgt_val is not None:
            targets.append(float(tgt_val))

    raw_mean = _safe_float(nf.get("kr_target_mean"))
    target_mean = float(np.mean(targets)) if targets else raw_mean

    target_high = float(np.max(targets)) if targets else _safe_float(nf.get("kr_target_high"))
    target_low = float(np.min(targets)) if targets else _safe_float(nf.get("kr_target_low"))

    rec_score = _safe_float(nf.get("kr_recomm_mean"))
    recomm_label = nf.get("kr_recomm_label")
    if not recomm_label:
        if rec_score is not None:
            recomm_label = _opinion_label_from_score(rec_score)
        elif (counts["강력매수"] + counts["매수"]) > counts["비중축소/매도"]:
            recomm_label = "매수 우위"
        elif counts["비중축소/매도"] > (counts["강력매수"] + counts["매수"]):
            recomm_label = "비중축소 우위"
        else:
            recomm_label = "중립"

    analyst_cnt = len(reports) if reports else (nf.get("kr_analyst_cnt") or 0)

    return {
        "target_mean": target_mean,
        "target_high": target_high,
        "target_low": target_low,
        "recomm_mean": rec_score,
        "recomm_label": recomm_label,
        "analyst_cnt": analyst_cnt,
        "counts": counts,
        "reports": reports,
    }


def build_kr_consensus_chart(kr_consensus: dict, curr_price: float) -> go.Figure:
    counts = kr_consensus.get("counts") or {}
    opinion_keys = ["강력매수", "매수", "중립/보유", "비중축소/매도"]
    opinion_colors = ["#15803d", "#22c55e", "#f59e0b", "#ef4444"]
    opinion_vals = [int(counts.get(k) or 0) for k in opinion_keys]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=opinion_keys,
            y=opinion_vals,
            marker_color=opinion_colors,
            text=[f"{v}건" for v in opinion_vals],
            textposition="auto",
            name="투자의견 건수",
        )
    )
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=28, b=12),
        height=270,
        dragmode="pan",
        xaxis=dict(showgrid=False, fixedrange=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0", fixedrange=False),
        hovermode="closest",
    )
    return fig


def build_kr_target_price_chart(kr_consensus: dict, curr_price: float) -> go.Figure:
    reports = kr_consensus.get("reports") or []
    rows = []
    for r in reports:
        tgt = _safe_float(r.get("목표주가"))
        firm = str(r.get("증권사") or "증권사").strip()
        if tgt is not None:
            rows.append((firm, float(tgt)))

    fig = go.Figure()
    if rows:
        firms = [x[0] for x in rows[:10]]
        vals = [x[1] for x in rows[:10]]
        fig.add_trace(
            go.Bar(
                x=firms,
                y=vals,
                marker_color="#4f46e5",
                text=[f"{int(round(v)):,}" for v in vals],
                textposition="auto",
                name="목표주가(원)",
            )
        )
        if curr_price > 0:
            fig.add_hline(
                y=curr_price,
                line_dash="dash",
                line_color="#dc2626",
                annotation_text=f"현재가 {int(round(curr_price)):,}원",
                annotation_position="top right",
            )
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=28, b=12),
        height=270,
        dragmode="pan",
        xaxis=dict(showgrid=False, fixedrange=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0", fixedrange=False),
        hovermode="closest",
    )
    return fig


def build_price_chart(data: dict, chart_height: int = 330, show_trade_lines: bool = True) -> go.Figure:
    hist, tech = data["hist"], data["tech"]
    fmt = ",.0f" if data["currency"] == "KRW" else ",.2f"
    unit = "원" if data["currency"] == "KRW" else f" {data['currency']}"
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=hist.index,
            y=tech["bb_upper_s"],
            name="볼린저 상단(+2σ)",
            line=dict(color="rgba(148, 163, 184, 0.55)", width=1.1, dash="dot"),
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hist.index,
            y=tech["bb_lower_s"],
            name="볼린저 하단(-2σ)",
            line=dict(color="rgba(148, 163, 184, 0.55)", width=1.1, dash="dot"),
            fill="tonexty",
            fillcolor="rgba(148, 163, 184, 0.10)",
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hist.index,
            y=hist["Close"],
            name="종가(일간)",
            line=dict(color="#4f46e5", width=2.5),
            hovertemplate="%{x|%Y-%m-%d}<br>종가: %{y:" + fmt + "}" + unit + "<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hist.index,
            y=data["ma20_series"],
            name="20일선",
            line=dict(color="#f59e0b", width=1.6, dash="dash"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hist.index,
            y=data["ma60_series"],
            name="60일선",
            line=dict(color="#10b981", width=1.6, dash="dashdot"),
        )
    )
    if show_trade_lines:
        fig.add_hline(
            y=tech["sell_1"],
            line_dash="dot",
            line_color="#1d4ed8",
            line_width=1.3,
            annotation_text=f"1차 익절 {tech['sell_1']:{fmt}}",
            annotation_position="top right",
            annotation_font=dict(size=10, color="#1d4ed8"),
        )
        fig.add_hline(
            y=tech["buy_1"],
            line_dash="dot",
            line_color="#15803d",
            line_width=1.3,
            annotation_text=f"1차 매수 {tech['buy_1']:{fmt}}",
            annotation_position="bottom right",
            annotation_font=dict(size=10, color="#15803d"),
        )
        fig.add_hline(
            y=tech["stop_ref"],
            line_dash="dot",
            line_color="#b91c1c",
            line_width=1.3,
            annotation_text=f"손절·관망 {tech['stop_ref']:{fmt}}",
            annotation_position="bottom left",
            annotation_font=dict(size=10, color="#b91c1c"),
        )
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=28, b=12),
        height=chart_height,
        dragmode="pan",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=False, fixedrange=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0", fixedrange=False),
        hovermode="x unified",
    )
    return fig


def build_ib_recs_chart(fh_recs: list[dict]) -> go.Figure:
    rows = list(reversed(fh_recs))
    periods = [str(r.get("period", "")) for r in rows]
    fig = go.Figure()
    for key, lbl, col in [
        ("strongBuy", "Strong Buy", "#15803d"),
        ("buy", "Buy", "#22c55e"),
        ("hold", "Hold", "#f59e0b"),
        ("sell", "Sell", "#f97316"),
        ("strongSell", "Strong Sell", "#dc2626"),
    ]:
        fig.add_trace(go.Bar(name=lbl, x=periods, y=[int(r.get(key) or 0) for r in rows], marker_color=col))
    fig.update_layout(
        barmode="stack",
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=28, b=12),
        height=270,
        dragmode="pan",
        xaxis=dict(showgrid=False, fixedrange=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0", fixedrange=False),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    return fig


default_finnhub = get_secret_or_env("FINNHUB_API_KEY")
default_kis_key = get_secret_or_env("KIS_APP_KEY")
default_kis_secret = get_secret_or_env("KIS_APP_SECRET")

with st.sidebar:
    st.markdown("### API 키 설정")
    if default_finnhub or (default_kis_key and default_kis_secret):
        st.success("Secrets 키가 자동 연결되었습니다.")
    finnhub_key = st.text_input("Finnhub API Key (무료)", value=default_finnhub, type="password")
    kis_key = st.text_input("KIS APP KEY", value=default_kis_key, type="password")
    kis_secret = st.text_input("KIS APP SECRET", value=default_kis_secret, type="password")

kst_now_dt = now_kst()
kst_now = kst_now_dt.strftime("%Y-%m-%d %H:%M:%S (KST)")

with st.spinner("실시간 시세·수급·국내외 증권사 및 해외 IB 컨센서스 불러오는 중..."):
    vix_bonds = fetch_vix_bonds_and_fx()
    k200_fut = fetch_kospi200_futures()
    nq_d = vix_bonds.get("NQ") if vix_bonds else None

    if nq_d:
        nq_cls = "nq-pill-pos" if nq_d["chg"] >= 0 else "nq-pill-neg"
        nq_badge_html = f'<span class="{nq_cls}">NQ=F {nq_d["val"]:,.2f} ({nq_d["pct"]:+.2f}%)</span>'
    else:
        nq_badge_html = '<span class="meta-pill">NQ=F -</span>'

    if k200_fut:
        k200_cls = "nq-pill-pos" if k200_fut["chg"] >= 0 else "nq-pill-neg"
        k200_badge_html = f'<span class="{k200_cls}">K200선물 {k200_fut["val"]:,.2f} ({k200_fut["pct"]:+.2f}%)</span>'
    else:
        k200_badge_html = '<span class="meta-pill">K200선물 -</span>'

    st.markdown(
        f'<div class="top-nav"><div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">'
        f'<span class="brand-title">Skylit Stock Intelligence</span>'
        f'<span class="live-pill">KIS · FINNHUB · NAVER · QUANT</span>'
        f'<span style="font-size:0.78rem; color:#94a3b8;">국내외 전 종목(우선주·ETF 포함) · 실시간 수급 · 국내외 컨센서스</span></div>'
        f'<div class="meta-group">{nq_badge_html}{k200_badge_html}<div class="meta-pill">기준: {kst_now}</div></div></div>',
        unsafe_allow_html=True,
    )

    s1, s2, s3 = st.columns([3.4, 1.3, 1.2])
    with s1:
        user_query = st.text_input(
            "종목 검색",
            value="삼성전자",
            label_visibility="collapsed",
            placeholder="한글 종목명·우선주·ETF 또는 티커 입력 (예: 삼성전자우, 현대차2우B, 한미반도체, NVDA, SCHD)",
        )
    with s2:
        horizon = st.selectbox("투자 시계", ["단기 (1~4주)", "중기 (1~6개월)", "장기 (1년+)"], label_visibility="collapsed")
    with s3:
        quick_btn = st.button("빠른 시세 조회", type="primary", width="stretch")

    if quick_btn:
        resolve_ticker.clear()
        fetch_real_market_data.clear()
        fetch_naver_kr_history.clear()
        fetch_naver_kr_fundamentals.clear()
        fetch_kospi200_futures.clear()
        fetch_kis_full_data.clear()
        fetch_finnhub_recommendations.clear()
        fetch_finnhub_price_target.clear()
        fetch_global_ib_reports.clear()
        fetch_finnhub_news_items.clear()
        fetch_google_news_rss_items.clear()
        fetch_cnn_fear_and_greed.clear()
        fetch_vix_bonds_and_fx.clear()
        fetch_vix_history.clear()

    ticker = resolve_ticker(user_query)
    market_data = fetch_real_market_data(ticker, user_query.strip(), finnhub_key)
    if not market_data:
        st.error(f"'{user_query}'({ticker}) 데이터를 찾지 못했습니다. 정확한 한글 종목명이나 6자리 종목코드(예: 005935) 또는 티커를 입력해 주세요.")
        st.stop()
    vix_series = fetch_vix_history("6mo")
    cnn_fg = fetch_cnn_fear_and_greed(vix_bonds["VIX"]["val"] if vix_bonds.get("VIX") else None, vix_series)
    kis_flow, kis_price, kis_opinions, kis_err = fetch_kis_full_data(market_data["ticker"], kis_key, kis_secret)
    fh_recs = fetch_finnhub_recommendations(market_data["ticker"], finnhub_key)
    df_global = fetch_global_flows()

kis_curr = _safe_float(kis_price.get("stck_prpr")) if kis_price else None
kis_prev_chg = _safe_signed_float(kis_price.get("prdy_vrss")) if kis_price else None
kis_prev_rate = _safe_signed_float(kis_price.get("prdy_ctrt")) if kis_price else None

naver_fund = market_data.get("_naver_fund") or {}
kr_closed = is_kr_market_closed(kst_now_dt, naver_fund) if market_data["is_kr"] else False
price_session_badge = ""

if market_data["is_kr"]:
    hist_close = market_data["hist"]["Close"].astype(float)
    last_chart_close = float(hist_close.iloc[-1]) if len(hist_close) >= 1 else None
    prev_chart_close = float(hist_close.iloc[-2]) if len(hist_close) >= 2 else last_chart_close

    if not kr_closed:
        if kis_curr is not None:
            market_data["price"] = kis_curr
            if kis_prev_chg is not None:
                market_data["chg"] = kis_prev_chg
                if kis_prev_rate is not None:
                    market_data["chg_pct"] = kis_prev_rate
                else:
                    base_prev = kis_curr - kis_prev_chg
                    market_data["chg_pct"] = (kis_prev_chg / base_prev * 100.0) if base_prev > 0 else 0.0
            elif prev_chart_close and prev_chart_close > 0:
                market_data["chg"] = kis_curr - prev_chart_close
                market_data["chg_pct"] = (market_data["chg"] / prev_chart_close) * 100.0
        elif naver_fund.get("price") is not None:
            market_data["price"] = float(naver_fund["price"])
            if naver_fund.get("chg") is not None:
                market_data["chg"] = float(naver_fund["chg"])
            if naver_fund.get("chg_pct") is not None:
                market_data["chg_pct"] = float(naver_fund["chg_pct"])
        price_session_badge = '<span class="live-dot-badge" style="margin-left:6px;">장중 실시간</span>'
    else:
        if kis_curr is not None:
            market_data["price"] = kis_curr
            if kis_prev_chg is not None:
                market_data["chg"] = kis_prev_chg
                if kis_prev_rate is not None:
                    market_data["chg_pct"] = kis_prev_rate
                else:
                    base_prev = kis_curr - kis_prev_chg
                    market_data["chg_pct"] = (kis_prev_chg / base_prev * 100.0) if base_prev > 0 else 0.0
            elif prev_chart_close and prev_chart_close > 0:
                market_data["chg"] = kis_curr - prev_chart_close
                market_data["chg_pct"] = (market_data["chg"] / prev_chart_close) * 100.0
        elif last_chart_close is not None:
            market_data["price"] = last_chart_close
            if prev_chart_close and prev_chart_close > 0:
                market_data["chg"] = last_chart_close - prev_chart_close
                market_data["chg_pct"] = (market_data["chg"] / prev_chart_close) * 100.0
        elif naver_fund.get("price") is not None:
            market_data["price"] = float(naver_fund["price"])
            if naver_fund.get("chg") is not None:
                market_data["chg"] = float(naver_fund["chg"])
            if naver_fund.get("chg_pct") is not None:
                market_data["chg_pct"] = float(naver_fund["chg_pct"])

        last_dt_lbl = ""
        if not market_data["hist"].empty:
            last_dt_lbl = f" ({market_data['hist'].index[-1].strftime('%m/%d')})"
        price_session_badge = f'<span class="closed-badge" style="margin-left:6px;">장마감 종가{last_dt_lbl}</span>'

    if not market_data["hist"].empty:
        market_data["hist"].iloc[-1, market_data["hist"].columns.get_loc("Close")] = market_data["price"]
        cl_sync = market_data["hist"]["Close"].astype(float)
        market_data["ma20_series"] = cl_sync.rolling(20, min_periods=1).mean()
        market_data["ma60_series"] = cl_sync.rolling(60, min_periods=1).mean()
        market_data["ma20"] = float(market_data["ma20_series"].iloc[-1])
        market_data["ma60"] = float(market_data["ma60_series"].iloc[-1])
        market_data["tech"] = build_technical_signals(
            cl_sync, market_data["ma20"], market_data["ma60"], market_data["low_52w"]
        )

kis_fund = extract_kis_fundamentals(kis_price)

per_val, per_src = _pick_metric_with_source(
    market_data["is_kr"], kis_fund["per"], naver_fund.get("per"), market_data.get("per")
)
fwd_per_val, fwd_per_src = _pick_forward_per_with_source(
    market_data["is_kr"],
    naver_fund.get("est_per"),
    market_data.get("forward_per"),
    fallback_per=per_val,
    fallback_src=per_src,
)
pbr_val, pbr_src = _pick_metric_with_source(
    market_data["is_kr"], kis_fund["pbr"], naver_fund.get("pbr"), market_data.get("pbr")
)
eps_val, eps_src = _pick_metric_with_source(market_data["is_kr"], kis_fund["eps"], naver_fund.get("eps"), None)
bps_val, bps_src = _pick_metric_with_source(market_data["is_kr"], kis_fund["bps"], naver_fund.get("bps"), None)
frgn_rate, frgn_src = _pick_metric_with_source(
    market_data["is_kr"], kis_fund["frgn_rate"], naver_fund.get("frgn_rate"), None
)
tech = market_data["tech"]
kr_consensus = build_kr_consensus_bundle(naver_fund, kis_opinions) if market_data["is_kr"] else {}

fmt = ",.0f" if market_data["currency"] == "KRW" else ",.2f"
unit = "원" if market_data["currency"] == "KRW" else f" {market_data['currency']}"
chg_cls = "chg-badge-pos" if market_data["chg"] >= 0 else "chg-badge-neg"

if market_data["is_kr"]:
    right_box_html = build_kr_right_panel_html(
        kis_price=kis_price,
        kis_flow=kis_flow,
        naver_fund=naver_fund,
        curr_price=market_data["price"],
        kst_dt=kst_now_dt,
    )
else:
    ext_est = market_data.get("ext_est")
    if ext_est:
        ext_cls = "ext-chg-pos" if ext_est["diff"] >= 0 else "ext-chg-neg"
        right_box_html = (
            f'<div class="ext-price-box"><div class="ext-price-lbl">{ext_est["label"]}</div>'
            f'<div><span class="ext-price-val">{ext_est["price"]:{fmt}}{unit}</span>'
            f'<span class="{ext_cls}">({ext_est["pct"]:+.2f}%)</span></div></div>'
        )
    else:
        right_box_html = ""

q_scores, total_score, stance_label, core_thesis, key_risk = compute_quant_scores(
    market_data,
    vix_bonds,
    kis_flow,
    fwd_per_val if fwd_per_val is not None else per_val,
    pbr_val,
    horizon,
    fh_recs,
    kr_consensus,
)

active_target_mean = kr_consensus.get("target_mean") if market_data["is_kr"] else market_data.get("target_mean")
upside_pct = ((active_target_mean / market_data["price"] - 1) * 100) if active_target_mean else None

if tech["z_score"] <= -1.5 and total_score >= 65:
    cons_buy = f"1차({tech['buy_1']:{fmt}}{unit})·2차({tech['buy_2']:{fmt}}{unit}) 분할 매수 유리"
elif market_data["price"] >= market_data["ma20"]:
    cons_buy = f"추격 매수보다 20일선({market_data['ma20']:{fmt}}{unit}) 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 부근 눌림목 분할 접근"
else:
    cons_buy = f"반등 확인 후 20일선({market_data['ma20']:{fmt}}{unit}) 안착 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 지지 시 소액 분할"

upside_note = f" (컨센서스 목표가 여력 {upside_pct:+.1f}%)" if upside_pct is not None else ""
cons_sell = (
    f"1차 익절 {tech['sell_1']:{fmt}}{unit}·2차 {tech['sell_2']:{fmt}}{unit} 단계적 차익실현, "
    f"손절·관망 기준 {tech['stop_ref']:{fmt}}{unit} 이탈 시 비중 축소{upside_note}"
)

mkt_tag = market_data["ticker"].split(".")[-1] if "." in market_data["ticker"] else "US"
hero_left_html = (
    f'<div class="hero-card"><div>'
    f'<span class="tag-chip">{mkt_tag} · {market_data["currency"]}</span>'
    f'<span class="tag-chip tag-gray">{market_data["sector"]}</span>'
    f'<span class="tag-chip tag-gray">{horizon}</span>{price_session_badge}</div>'
    f'<div class="stock-name">{market_data["name"]}<span class="stock-ticker">{market_data["ticker"]}</span></div>'
    f'<div class="price-row"><div class="price-main-group">'
    f'<span class="price-big">{market_data["price"]:{fmt}}{unit}</span>'
    f'<span class="{chg_cls}">{market_data["chg"]:+{fmt}}{unit} ({market_data["chg_pct"]:+.2f}%)</span></div>'
    f'{right_box_html}</div></div>'
)

h_left, h_right = st.columns([1.05, 1.35])
with h_left:
    st.markdown(hero_left_html, unsafe_allow_html=True)
    st.write("")
    g1, g2, g3, g4 = st.columns(4)
    cons_lbl = "국내·IB 컨센" if market_data["is_kr"] else "해외IB 컨센"
    for col_box, lbl, sc in [
        (g1, "수급·변동성", q_scores["flow"]),
        (g2, cons_lbl, q_scores["ib"]),
        (g3, "거시(Macro)", q_scores["macro"]),
        (g4, "미시(Micro)", q_scores["micro"]),
    ]:
        sc_clamped = max(10, min(100, int(sc)))
        with col_box:
            st.markdown(
                f'<div class="mini-score"><div class="mini-score-top"><span>{lbl}</span><span style="color:#4f46e5;">{sc_clamped}</span></div>'
                f'<div class="mini-bar-bg"><div class="mini-bar-fill" style="width:{sc_clamped}%;"></div></div></div>',
                unsafe_allow_html=True,
            )

with h_right:
    deg = int(max(0, min(100, total_score)) * 3.6)
    r_col, t_col = st.columns([0.85, 2.15])
    with r_col:
        st.markdown(
            f'<div class="hero-card" style="text-align:center; display:flex; flex-direction:column; justify-content:center;">'
            f'<div style="font-size:0.82rem; font-weight:700; color:#475569; margin-bottom:10px;">종합 투자 매력도</div>'
            f'<div class="score-ring" style="background: conic-gradient(#4f46e5 {deg}deg, #e2e8f0 0deg);">'
            f'<div class="score-ring-inner"><div style="font-size:1.55rem; font-weight:800; color:#0f172a; line-height:1;">{total_score}</div>'
            f'<div style="font-size:0.7rem; color:#64748b; margin-top:2px;">/ 100점</div></div></div>'
            f'<div><span class="stance-pill">{stance_label}</span></div></div>',
            unsafe_allow_html=True,
        )
    with t_col:
        st.markdown(
            f'<div class="hero-card">'
            f'<div class="thesis-pos"><div style="font-size:0.82rem; font-weight:800; color:#15803d; margin-bottom:4px;">핵심 상승 동력 (Core Thesis)</div>'
            f'<div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{core_thesis}</div></div>'
            f'<div class="thesis-neg"><div style="font-size:0.82rem; font-weight:800; color:#b91c1c; margin-bottom:4px;">핵심 경계 리스크 (Key Risk)</div>'
            f'<div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{key_risk}</div></div>'
            f'<div class="conservative-box"><div style="font-size:0.8rem; font-weight:800; color:#0f172a; margin-bottom:4px;">보수적 매수 · 매도 요약</div>'
            f'<div style="font-size:0.84rem; color:#1e293b; line-height:1.48;"><b>매수:</b> {cons_buy}<br><b>매도·방어:</b> {cons_sell}</div></div></div>',
            unsafe_allow_html=True,
        )

st.write("")

st.markdown(
    f'<div class="sub-card" style="padding:16px 20px; margin-bottom:10px;">'
    f'<div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:8px;">'
    f'<div><span class="tag-chip">DAILY CHART &amp; INDICATORS</span>'
    f'<div class="tab-banner-title">{market_data["name"]} ({market_data["ticker"]}) 일간 차트 · 이평선·볼린저·타점</div></div>'
    f'<span class="tag-gray tag-chip">20일선 {market_data["ma20"]:{fmt}}{unit} · 60일선 {market_data["ma60"]:{fmt}}{unit} · Z-Score {tech["z_score"]:+.2f}σ · StochRSI {tech["stoch_rsi"]:.1f}</span>'
    f'</div></div>',
    unsafe_allow_html=True,
)
st.plotly_chart(
    build_price_chart(market_data, chart_height=350, show_trade_lines=True),
    width="stretch",
    config=TOUCH_CHART_CONFIG,
    key="top_daily_chart",
)

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "1. VIX · 채권 & 글로벌 수급",
    "2. 종목 수급 (외국인·기관)",
    "3. 국내증권 · 해외IB 컨센서스",
    "4. 거시·미시 지표",
    "5. 최근 뉴스 (호재 vs 악재)",
    "6. 기술적 매수·매도 & 시나리오",
])

with tab1:
    vix_d, us10_d, us3m_d, tlt_d, hyg_d, spr_val = (
        vix_bonds.get("VIX"),
        vix_bonds.get("US10Y"),
        vix_bonds.get("US3M"),
        vix_bonds.get("TLT"),
        vix_bonds.get("HYG"),
        vix_bonds.get("spread_10y_3m"),
    )
    st.markdown(
        '<div class="sub-card"><span class="tag-chip">SENTIMENT · VOLATILITY & BONDS</span>'
        '<div class="tab-banner-title">나스닥 100 선물, CNN 공포·탐욕 지수, VIX 및 주요 채권 지표</div></div>',
        unsafe_allow_html=True,
    )

    nq_val_str = f"{nq_d['val']:,.2f}" if nq_d else "-"
    nq_sub_str = f"전일비 {nq_d['chg']:+.2f} ({nq_d['pct']:+.2f}%)" if nq_d else "조회 대기"
    vix_val_str = f"{vix_d['val']:.2f}" if vix_d else "-"
    vix_sub_str = f"전일비 {vix_d['chg']:+.2f} ({vix_d['pct']:+.2f}%)" if vix_d else "조회 대기"
    us10_val_str = f"{us10_d['val']:.2f}%" if us10_d else "-"
    us10_sub_str = f"전일비 {us10_d['chg']:+.2f}%p" if us10_d else "조회 대기"
    spr_val_str = f"{spr_val:+.2f}%p" if spr_val is not None else "-"
    spr_sub_str = f"3개월물 {us3m_d['val']:.2f}%" if us3m_d else "단기금리 대기"
    tlt_val_str = f"${tlt_d['val']:.2f}" if tlt_d else "-"
    tlt_sub_str = f"전일비 {tlt_d['pct']:+.2f}%" if tlt_d else "조회 대기"
    hyg_val_str = f"${hyg_d['val']:.2f}" if hyg_d else "-"
    hyg_sub_str = f"전일비 {hyg_d['pct']:+.2f}%" if hyg_d else "조회 대기"

    b1, b2, b3, b4, b5, b6 = st.columns(6)
    with b1:
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>나스닥 100 선물 (NQ=F)</div>"
            f"<div class='stat-tile-val-sm'>{nq_val_str}</div>"
            f"<div class='stat-tile-sub'>{nq_sub_str}</div>"
            f"<div class='stat-tile-guide'>해외 야간·기술주 선행 온도 참고 지표</div></div>",
            unsafe_allow_html=True,
        )
    with b2:
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>CBOE VIX 지수</div>"
            f"<div class='stat-tile-val-sm'>{vix_val_str}</div>"
            f"<div class='stat-tile-sub'>{vix_sub_str}</div>"
            f"<div class='stat-tile-guide'>20 미만 안정, 20~30 경계, 30 이상 공포 구간</div></div>",
            unsafe_allow_html=True,
        )
    with b3:
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>미국 10년물 국채금리</div>"
            f"<div class='stat-tile-val-sm'>{us10_val_str}</div>"
            f"<div class='stat-tile-sub'>{us10_sub_str}</div>"
            f"<div class='stat-tile-guide'>장기 할인율·성장주 밸류에이션 기준 금리</div></div>",
            unsafe_allow_html=True,
        )
    with b4:
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>미 10Y-3M 금리차</div>"
            f"<div class='stat-tile-val-sm'>{spr_val_str}</div>"
            f"<div class='stat-tile-sub'>{spr_sub_str}</div>"
            f"<div class='stat-tile-guide'>플러스 전환/확대 시 경기·유동성 국면 점검</div></div>",
            unsafe_allow_html=True,
        )
    with b5:
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>미 장기국채 ETF (TLT)</div>"
            f"<div class='stat-tile-val-sm'>{tlt_val_str}</div>"
            f"<div class='stat-tile-sub'>{tlt_sub_str}</div>"
            f"<div class='stat-tile-guide'>금리 하락·안전선호 유입 시 반등, 금리 상승 시 하락</div></div>",
            unsafe_allow_html=True,
        )
    with b6:
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>미 하이일드 채권 (HYG)</div>"
            f"<div class='stat-tile-val-sm'>{hyg_val_str}</div>"
            f"<div class='stat-tile-sub'>{hyg_sub_str}</div>"
            f"<div class='stat-tile-guide'>신용스프레드 안정 여부 확인 (하락 시 신용 경계)</div></div>",
            unsafe_allow_html=True,
        )
    st.write("")
    g_left, g_right = st.columns([1.05, 1.55])
    with g_left:
        st.markdown(build_cnn_fear_greed_html(cnn_fg), unsafe_allow_html=True)
    with g_right:
        st.plotly_chart(
            build_vix_chart(vix_series),
            width="stretch",
            config=TOUCH_CHART_CONFIG,
            key="tab1_vix_chart",
        )
    st.write("")
    if not df_global.empty:
        st.dataframe(df_global, width="stretch", hide_index=True)

with tab2:
    st.markdown(
        '<div class="sub-card"><span class="tag-chip">FLOW · FOREIGN & INSTITUTION</span>'
        '<div class="tab-banner-title">종목 수급 (외국인 · 기관 · 개인)</div></div>',
        unsafe_allow_html=True,
    )
    c_l, c_r = st.columns([1.15, 1.25])
    naver_trends = naver_fund.get("naver_deal_trends") or []
    with c_l:
        if kis_flow:
            df_flow = pd.DataFrame(kis_flow)[["stck_bsop_date", "frgn_ntby_qty", "orgn_ntby_qty", "prsn_ntby_qty"]]
            df_flow.columns = ["일자", "외국인 순매수", "기관 순매수", "개인 순매수"]
            for col in ["외국인 순매수", "기관 순매수", "개인 순매수"]:
                df_flow[col] = pd.to_numeric(df_flow[col], errors="coerce").map(lambda x: f"{x:+,.0f}" if pd.notna(x) else "-")
            st.dataframe(df_flow, width="stretch", hide_index=True)
        elif naver_trends:
            n_rows = []
            for r in naver_trends[:7]:
                if not isinstance(r, dict):
                    continue
                raw_d = _normalize_ymd(r.get("bizdate") or r.get("date") or "")
                b_dt = f"{raw_d[:4]}-{raw_d[4:6]}-{raw_d[6:8]}" if len(raw_d) == 8 else str(r.get("bizdate") or "-")
                f_q = _safe_signed_float(r.get("foreignerPureBuyQuant") or r.get("frgnPureBuyQuant"))
                o_q = _safe_signed_float(r.get("organPureBuyQuant") or r.get("orgnPureBuyQuant"))
                p_q = _safe_signed_float(r.get("indiPureBuyQuant") or r.get("prsnPureBuyQuant"))
                n_rows.append({
                    "일자": b_dt,
                    "외국인 순매수": f"{f_q:+,.0f}" if f_q is not None else "-",
                    "기관 순매수": f"{o_q:+,.0f}" if o_q is not None else "-",
                    "개인 순매수": f"{p_q:+,.0f}" if p_q is not None else "-",
                })
            if n_rows:
                st.dataframe(pd.DataFrame(n_rows), width="stretch", hide_index=True)
            else:
                frgn_disp = f"{frgn_rate:.2f}% ({frgn_src})" if frgn_rate else "집계 미제공"
                st.info(f"**외인 소진율:** {frgn_disp}")
        else:
            frgn_disp = f"{frgn_rate:.2f}% ({frgn_src})" if frgn_rate else "집계 미제공"
            st.info(f"**외인 소진율:** {frgn_disp}")
    with c_r:
        if kis_flow:
            frgn_5d = sum(float(str(r.get("frgn_ntby_qty", "0")).replace(",", "") or 0) for r in kis_flow[:5])
            orgn_5d = sum(float(str(r.get("orgn_ntby_qty", "0")).replace(",", "") or 0) for r in kis_flow[:5])
            flow_txt = f"최근 5일 누적 <b>외국인 {frgn_5d:+,.0f}주</b>, <b>기관 {orgn_5d:+,.0f}주</b> 순매수 흐름입니다 (KIS 기준)."
        elif naver_trends:
            frgn_5d = sum(
                _safe_signed_float(r.get("foreignerPureBuyQuant") or r.get("frgnPureBuyQuant")) or 0.0
                for r in naver_trends[:5]
                if isinstance(r, dict)
            )
            orgn_5d = sum(
                _safe_signed_float(r.get("organPureBuyQuant") or r.get("orgnPureBuyQuant")) or 0.0
                for r in naver_trends[:5]
                if isinstance(r, dict)
            )
            frgn_r_note = f"<br>현재 외국인 보유(소진)율: <b>{frgn_rate:.2f}%</b>" if frgn_rate else ""
            flow_txt = f"최근 5거래일 누적 <b>외국인 {frgn_5d:+,.0f}주</b>, <b>기관 {orgn_5d:+,.0f}주</b> 순매수 흐름입니다 (NAVER 기준).{frgn_r_note}"
        else:
            flow_txt = "일별 수급 표가 제공되지 않는 종목입니다."
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>수급 요약</div>"
            f"<div style='font-size:0.9rem; line-height:1.65; color:#1e293b; margin-top:8px;'>{flow_txt}</div></div>",
            unsafe_allow_html=True,
        )

with tab3:
    kis_foreign_ibs = extract_foreign_ib_from_kis_and_naver(kis_opinions, naver_fund) if market_data["is_kr"] else []
    global_ib_list = kis_foreign_ibs + (market_data.get("global_ib_reports") or [])
    for row in global_ib_list:
        if "내용 요약" in row and "해외 IB 컨센서스" not in row:
            row["해외 IB 컨센서스"] = row.pop("내용 요약")

    if market_data["is_kr"]:
        st.markdown(
            '<div class="sub-card"><span class="tag-chip">CONSENSUS · BROKER & GLOBAL IB</span>'
            '<div class="tab-banner-title">국내 증권사 컨센서스 · 투자의견 및 리포트</div></div>',
            unsafe_allow_html=True,
        )
        kr_t_mean = kr_consensus.get("target_mean")
        t_mean_str = f"{kr_t_mean:,.0f}원" if kr_t_mean else "집계 대기 (우선주 등)"
        t_upside_str = f"현재가 대비 {(kr_t_mean / market_data['price'] - 1) * 100:+.1f}%" if kr_t_mean else "우선주는 본주 리포트 참고"
        t_hi_str = f"{kr_consensus['target_high']:,.0f}원" if kr_consensus.get("target_high") else "-"
        t_lo_str = f"하단 {kr_consensus['target_low']:,.0f}원" if kr_consensus.get("target_low") else "-"
        k1, k2, k3 = st.columns(3)
        with k1:
            st.markdown(
                f"<div class='stat-tile'><div class='stat-tile-lbl'>국내 증권사 평균 목표주가</div>"
                f"<div class='stat-tile-val-sm'>{t_mean_str}</div>"
                f"<div class='stat-tile-sub'>{t_upside_str}</div></div>",
                unsafe_allow_html=True,
            )
        with k2:
            st.markdown(
                f"<div class='stat-tile'><div class='stat-tile-lbl'>국내 컨센서스 투자의견</div>"
                f"<div class='stat-tile-val-sm'>{kr_consensus.get('recomm_label') or '매수 우위'}</div>"
                f"<div class='stat-tile-sub'>참여 {kr_consensus.get('analyst_cnt') or 0}건</div></div>",
                unsafe_allow_html=True,
            )
        with k3:
            st.markdown(
                f"<div class='stat-tile'><div class='stat-tile-lbl'>국내 목표주가 상단 / 하단</div>"
                f"<div class='stat-tile-val-sm'>{t_hi_str}</div>"
                f"<div class='stat-tile-sub'>{t_lo_str}</div></div>",
                unsafe_allow_html=True,
            )
        st.write("")
        ch_op, ch_tp = st.columns(2)
        with ch_op:
            st.markdown("**국내 증권사 투자의견 분포**")
            st.plotly_chart(
                build_kr_consensus_chart(kr_consensus, market_data["price"]),
                width="stretch",
                config=TOUCH_CHART_CONFIG,
                key="tab3_kr_opinion_bar",
            )
        with ch_tp:
            st.markdown("**국내 증권사별 목표주가 비교**")
            st.plotly_chart(
                build_kr_target_price_chart(kr_consensus, market_data["price"]),
                width="stretch",
                config=TOUCH_CHART_CONFIG,
                key="tab3_kr_target_bar",
            )

        st.write("")
        if kr_consensus.get("reports"):
            df_rep = pd.DataFrame(kr_consensus["reports"])
            if "목표주가" in df_rep.columns:
                df_rep["목표주가"] = df_rep["목표주가"].map(lambda x: f"{int(x):,}원" if pd.notna(x) and x else "-")
            st.dataframe(df_rep, width="stretch", hide_index=True)

        if global_ib_list:
            st.write("")
            df_gib = pd.DataFrame(global_ib_list)
            show_cols = [c for c in ["매체/기관", "해외 IB 컨센서스", "원문", "시점"] if c in df_gib.columns]
            st.dataframe(df_gib[show_cols], width="stretch", hide_index=True)

    else:
        st.markdown(
            '<div class="sub-card"><span class="tag-chip">CONSENSUS · GLOBAL IB & ANALYSTS</span>'
            '<div class="tab-banner-title">해외 IB · 애널리스트 투자의견 및 목표가 컨센서스</div></div>',
            unsafe_allow_html=True,
        )
        if fh_recs:
            st.plotly_chart(
                build_ib_recs_chart(fh_recs),
                width="stretch",
                config=TOUCH_CHART_CONFIG,
                key="tab3_ib_bar",
            )
        if global_ib_list:
            st.markdown("**최근 해외 IB · 증권사 목표가 · 투자의견 변경 동향**")
            df_gib = pd.DataFrame(global_ib_list)
            show_cols = [c for c in ["매체/기관", "해외 IB 컨센서스", "원문", "시점"] if c in df_gib.columns]
            st.dataframe(df_gib[show_cols], width="stretch", hide_index=True)

with tab4:
    st.markdown(
        '<div class="sub-card"><span class="tag-chip">MACRO · MICRO & VALUATION</span>'
        '<div class="tab-banner-title">거시(Macro) · 미시(Micro) 핵심 지표</div></div>',
        unsafe_allow_html=True,
    )
    if market_data["is_kr"]:
        st.markdown(format_kis_metric_box(kis_price, kis_err, naver_fund), unsafe_allow_html=True)
    fper_disp = f"{fwd_per_val:.2f}배" if fwd_per_val else "-"
    pbr_disp = f"{pbr_val:.2f}배" if pbr_val else "-"
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>12M 선행 PER</div>"
            f"<div class='stat-tile-val-sm'>{fper_disp}</div>"
            f"<div class='stat-tile-sub'>출처: {fwd_per_src}</div></div>",
            unsafe_allow_html=True,
        )
    with m2:
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>PBR</div>"
            f"<div class='stat-tile-val-sm'>{pbr_disp}</div>"
            f"<div class='stat-tile-sub'>출처: {pbr_src}</div></div>",
            unsafe_allow_html=True,
        )
    with m3:
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>Z-Score (20일)</div>"
            f"<div class='stat-tile-val-sm'>{tech['z_score']:+.2f}σ</div>"
            f"<div class='stat-tile-sub'>20일 평균 대비 표준편차</div></div>",
            unsafe_allow_html=True,
        )
    with m4:
        st.markdown(
            f"<div class='stat-tile'><div class='stat-tile-lbl'>StochRSI</div>"
            f"<div class='stat-tile-val-sm'>{tech['stoch_rsi']:.1f}</div>"
            f"<div class='stat-tile-sub'>0~100 과열/침체 지표</div></div>",
            unsafe_allow_html=True,
        )

with tab5:
    nb = market_data["news_bundle"]
    pos_items, neg_items = nb["pos"], nb["neg"]
    st.markdown(
        '<div class="sub-card"><span class="tag-chip">NEWS · BULLISH VS BEARISH</span>'
        '<div class="tab-banner-title-spaced">최근 뉴스 (호재 vs 악재 영향 분석)</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<div class="news-verdict-box">'
        f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:6px;">'
        f'<strong style="font-size:1.0rem; color:#0f172a;">호재 vs 악재 주가 영향력 요약</strong>'
        f'<span class="tag-chip">{nb["dominant"]}</span></div>'
        f'<div style="font-size:0.92rem; color:#1e293b; line-height:1.58;">{nb["summary_line"]}</div></div>',
        unsafe_allow_html=True,
    )

    def _render_news_cards(items: list[dict], is_pos: bool) -> str:
        if not items:
            return "<div class='news-item'>수집된 뉴스가 없습니다.</div>"
        blocks = []
        num_col = "#15803d" if is_pos else "#b91c1c"
        for idx, it in enumerate(items, start=1):
            ko_t = it.get("ko_title") or it.get("title") or ""
            orig_t = it.get("title") or ""
            src_t = it.get("source") or "News"
            dt_t = f" · {it['pub_date']}" if it.get("pub_date") else ""
            tr_badge = (
                "<span style='display:inline-block; background:#e0e7ff; color:#3730a3; font-size:0.68rem; "
                "font-weight:700; padding:1px 6px; border-radius:4px; margin-left:6px;'>해외·한글번역</span>"
                if (it.get("is_foreign") and ko_t != orig_t)
                else ""
            )
            fb_badge = (
                f"<span style='display:inline-block; background:#f1f5f9; color:#475569; font-size:0.68rem; "
                f"font-weight:600; padding:1px 6px; border-radius:4px; margin-left:6px;'>{it['fallback_tag']}</span>"
                if it.get("fallback_tag")
                else ""
            )
            orig_line = (
                f"<div class='news-item-orig'>원문({src_t}{dt_t}): {orig_t}</div>"
                if (it.get("is_foreign") and ko_t != orig_t)
                else f"<div class='news-item-orig'>출처: {src_t}{dt_t}</div>"
            )
            blocks.append(
                f"<div class='news-item'><div class='news-item-title'>"
                f"<span style='color:{num_col}; font-family:\"JetBrains Mono\", monospace;'>#{idx}</span> "
                f"{ko_t}{tr_badge}{fb_badge}</div>{orig_line}</div>"
            )
        return "".join(blocks)

    n1, n2 = st.columns(2)
    with n1:
        st.markdown(
            f'<div class="thesis-pos" style="padding:18px 20px;">'
            f'<div style="font-weight:800; color:#15803d; font-size:1.0rem; margin-bottom:12px;">긍정적 뉴스 ({len(pos_items)}건)</div>'
            f'{_render_news_cards(pos_items, True)}</div>',
            unsafe_allow_html=True,
        )
    with n2:
        st.markdown(
            f'<div class="thesis-neg" style="padding:18px 20px;">'
            f'<div style="font-weight:800; color:#b91c1c; font-size:1.0rem; margin-bottom:12px;">부정적 뉴스 ({len(neg_items)}건)</div>'
            f'{_render_news_cards(neg_items, False)}</div>',
            unsafe_allow_html=True,
        )

with tab6:
    st.markdown(
        f'<div class="sub-card"><div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:8px; margin-bottom:8px;">'
        f'<div><span class="tag-chip">TECHNICAL LEVELS &amp; SCENARIOS</span>'
        f'<div class="tab-banner-title">기술적 매수 · 매도 타점 및 시나리오 ({tech["signal_title"]})</div></div>'
        f'<span class="tag-chip tag-gray">Z-Score {tech["z_score"]:+.2f} · StochRSI {tech["stoch_rsi"]:.1f}</span></div>'
        f'<div style="font-size:0.88rem; color:#475569; margin-top:6px;">{tech["signal_desc"]}</div></div>',
        unsafe_allow_html=True,
    )
    t_cols = st.columns(6)
    level_items = [
        ("1차 매수 (30%)", f"{tech['buy_1']:{fmt}}{unit}", "단기 지지/하단", "tech-card-buy"),
        ("2차 매수 (35%)", f"{tech['buy_2']:{fmt}}{unit}", "20일선/밴드 하단", "tech-card-buy"),
        ("3차 매수 (35%)", f"{tech['buy_3']:{fmt}}{unit}", "60일선/심층 지지", "tech-card-buy"),
        ("1차 매도·익절", f"{tech['sell_1']:{fmt}}{unit}", "중심선/단기 저항", "tech-card-sell"),
        ("2차 매도·익절", f"{tech['sell_2']:{fmt}}{unit}", "볼린저 상단 접근", "tech-card-sell"),
        ("손절·관망 기준", f"{tech['stop_ref']:{fmt}}{unit}", "지지 이탈 시 점검", "tech-card-stop"),
    ]
    for col_box, (lbl, val_txt, sub_txt, card_cls) in zip(t_cols, level_items):
        with col_box:
            st.markdown(
                f"<div class='tech-target-card {card_cls}'>"
                f"<div class='tech-target-lbl'>{lbl}</div>"
                f"<div class='tech-target-val'>{val_txt}</div>"
                f"<div class='tech-target-sub'>{sub_txt}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
