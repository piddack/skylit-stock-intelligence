import os
import re
import json
import time
import xml.etree.ElementTree as ET
import requests
import numpy as np
import pandas as pd
import yfinance as yf
import streamlit as st
import plotly.graph_objects as go
from datetime import datetime
from zoneinfo import ZoneInfo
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
    .conservative-box {
        background: #f8fafc;
        border: 1px solid #cbd5e1;
        border-left: 4px solid #334155;
        border-radius: 12px;
        padding: 12px 14px;
        margin-top: 10px;
    }

    button[data-baseweb="tab"] {
        font-weight: 700 !important;
        font-size: 0.88rem !important;
        padding: 10px 14px !important;
        border-radius: 10px !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background-color: #4f46e5 !important;
        color: #ffffff !important;
    }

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
    .stat-tile-guide {
        font-size: 0.8rem;
        color: #334155;
        background: #ffffff;
        border-top: 1px dashed #cbd5e1;
        padding-top: 8px;
        margin-top: 10px;
        line-height: 1.5;
    }
</style>
""", unsafe_allow_html=True)

def now_kst() -> datetime:
    return datetime.now(ZoneInfo("Asia/Seoul"))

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
    "sk하이닉스": "000660.KS",
    "하이닉스": "000660.KS",
    "현대차": "005380.KS",
    "현대자동차": "005380.KS",
    "기아": "000270.KS",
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
    "kodex 200타겟위클리커버드콜": "498400.KS",
    "tiger 미국나스닥100타겟데일리커버드콜": "486290.KS",
    "tiger 미국나스닥100레버리지": "418660.KS",
    "아마존": "AMZN",
    "애플": "AAPL",
    "엔비디아": "NVDA",
    "테슬라": "TSLA",
    "마이크로소프트": "MSFT",
    "마소": "MSFT",
    "구글": "GOOGL",
    "알파벳": "GOOGL",
    "메타": "META",
    "페이스북": "META",
    "브로드컴": "AVGO",
    "넷플릭스": "NFLX",
    "팔란티어": "PLTR",
    "amd": "AMD",
    "tsmc": "TSM",
    "아이온큐": "IONQ",
    "일라이릴리": "LLY",
    "버크셔해서웨이": "BRK-B",
    "코스트코": "COST",
    "스타벅스": "SBUX",
    "쿠팡": "CPNG",
}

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

def _fg_label_kr(score: float) -> str:
    if score < 25:
        return "극단적 공포 (Extreme Fear)"
    if score < 45:
        return "공포 (Fear)"
    if score <= 55:
        return "중립 (Neutral)"
    if score <= 75:
        return "탐욕 (Greed)"
    return "극단적 탐욕 (Extreme Greed)"

@st.cache_data(ttl=180)
def fetch_fear_and_greed_index():
    """CNN 공포·탐욕 지수(0~100) 및 일별 추이 조회 (실패 시 시장지표 기반 일별 근사치 폴백)"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.cnn.com/markets/fear-and-greed",
    }
    try:
        res = requests.get(
            "https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
            headers=headers,
            timeout=5,
        )
        res.raise_for_status()
        payload = res.json()
        fg = payload.get("fear_and_greed", {})
        score_raw = fg.get("score")
        hist_pts = payload.get("fear_and_greed_historical", {}).get("data", [])

        if score_raw is not None:
            curr_score = float(score_raw)
            prev_close = float(fg["previous_close"]) if fg.get("previous_close") is not None else curr_score
            chg_1d = curr_score - prev_close
            rating = fg.get("rating") or _fg_label_kr(curr_score)

            series_dict = {}
            for pt in hist_pts:
                ts_ms = pt.get("x")
                y_val = pt.get("y")
                if ts_ms is not None and y_val is not None:
                    dt_kst = datetime.fromtimestamp(ts_ms / 1000.0, tz=ZoneInfo("Asia/Seoul")).date()
                    series_dict[dt_kst] = float(y_val)

            if series_dict:
                s = pd.Series(series_dict).sort_index().tail(90)
                return {
                    "score": curr_score,
                    "chg_1d": chg_1d,
                    "rating": f"{_fg_label_kr(curr_score)} · {rating.upper()}",
                    "source": "CNN Fear & Greed 실시간",
                    "series": s,
                }
    except Exception:
        pass

    # 폴백: ^VIX와 SPY 추세로 일별 공포·탐욕 근사 시리즈(0~100) 산출
    try:
        vix_h = yf.Ticker("^VIX").history(period="5mo", interval="1d")["Close"].dropna()
        spy_h = yf.Ticker("SPY").history(period="5mo", interval="1d")["Close"].dropna()
        df_m = pd.DataFrame({"vix": vix_h, "spy": spy_h}).dropna()
        if not df_m.empty:
            spy_ma50 = df_m["spy"].rolling(50).mean().bfill()
            spy_mom = ((df_m["spy"] / spy_ma50 - 1.0) * 100).clip(-15.0, 15.0)
            spy_score = ((spy_mom + 15.0) / 30.0) * 100.0
            vix_score = (100.0 - ((df_m["vix"] - 12.0) / 28.0) * 100.0).clip(0.0, 100.0)
            fg_series = (0.55 * vix_score + 0.45 * spy_score).clip(0.0, 100.0).tail(90)

            curr_s = float(fg_series.iloc[-1])
            prev_s = float(fg_series.iloc[-2]) if len(fg_series) >= 2 else curr_s
            return {
                "score": curr_s,
                "chg_1d": curr_s - prev_s,
                "rating": _fg_label_kr(curr_s),
                "source": "VIX·S&P500 기반 일별 근사치",
                "series": fg_series,
            }
    except Exception:
        pass

    return None

def build_fear_greed_chart(fg_data: dict) -> go.Figure:
    fig = go.Figure()
    if fg_data and isinstance(fg_data.get("series"), pd.Series) and not fg_data["series"].empty:
        s = fg_data["series"]
        fig.add_trace(go.Scatter(
            x=s.index,
            y=s.values,
            name="공포·탐욕 지수 (0~100)",
            line=dict(color="#4f46e5", width=2.4),
            fill="tozeroy",
            fillcolor="rgba(79, 70, 229, 0.09)",
            hovertemplate="%{x|%Y-%m-%d}<br>공포·탐욕 지수: %{y:.1f}<extra></extra>"
        ))
        fig.add_hline(y=25, line_dash="dot", line_color="#dc2626", annotation_text="공포(25)", annotation_position="top left")
        fig.add_hline(y=50, line_dash="dash", line_color="#64748b", annotation_text="중립(50)", annotation_position="top left")
        fig.add_hline(y=75, line_dash="dot", line_color="#16a34a", annotation_text="탐욕(75)", annotation_position="top left")

    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=24, b=12),
        height=300,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=False),
        yaxis=dict(range=[0, 100], showgrid=True, gridcolor="#e2e8f0"),
        hovermode="x unified"
    )
    return fig

@st.cache_data(ttl=86400)
def resolve_ticker(raw_input: str) -> str:
    q = raw_input.strip()
    if not q:
        return "005930.KS"

    low = q.lower().replace(" ", "")
    compact_map = {k.lower().replace(" ", ""): v for k, v in STOCK_NAME_MAP.items()}
    if low in compact_map:
        return compact_map[low]

    if q.isdigit() and len(q) == 6:
        return f"{q}.KS"

    if re.fullmatch(r"[A-Za-z0-9.\-^=]+", q):
        return q.upper()

    try:
        search_url = f"https://query2.finance.yahoo.com/v1/finance/search?q={quote(q)}&quotesCount=5&newsCount=0"
        res = requests.get(search_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=2.5).json()
        quotes = res.get("quotes", [])
        if quotes:
            return quotes[0]["symbol"]
    except Exception:
        pass

    return q.upper()

@st.cache_data(ttl=180)
def fetch_vix_bonds_and_fx():
    """VIX, 주요 채권 지표 및 원/달러 환율을 실시간에 가깝게 조회"""
    sym_map = {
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
                    pct_v = (chg_v / prev_v * 100) if prev_v else 0.0
                    out[key] = {"val": last_v, "chg": chg_v, "pct": pct_v}
        except Exception:
            out[key] = None

    out["spread_10y_3m"] = (
        out["US10Y"]["val"] - out["US3M"]["val"]
        if (out.get("US10Y") and out.get("US3M")) else None
    )
    return out

def compute_stoch_rsi(close: pd.Series, rsi_len=14, stoch_len=14, smooth_k=3) -> float:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(rsi_len).mean()
    loss = (-delta.clip(upper=0)).rolling(rsi_len).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    r_min = rsi.rolling(stoch_len).min()
    r_max = rsi.rolling(stoch_len).max()
    stoch = ((rsi - r_min) / (r_max - r_min).replace(0, np.nan)) * 100
    k_line = stoch.rolling(smooth_k).mean()
    val = k_line.iloc[-1]
    return float(val) if pd.notna(val) else 50.0

def build_technical_signals(close: pd.Series, ma20: float, ma60: float, low_52w: float):
    curr = float(close.iloc[-1])
    roll20 = close.rolling(20)
    m20_s = roll20.mean()
    s20_s = roll20.std()
    bb_mid = float(m20_s.iloc[-1]) if pd.notna(m20_s.iloc[-1]) else ma20
    bb_std = float(s20_s.iloc[-1]) if pd.notna(s20_s.iloc[-1]) else curr * 0.03
    bb_upper = bb_mid + 2.0 * bb_std
    bb_lower = max(bb_mid - 2.0 * bb_std, 0.0)

    z_score = ((curr - bb_mid) / bb_std) if bb_std > 1e-9 else 0.0
    stoch_rsi = compute_stoch_rsi(close)

    buy_1 = min(curr * 0.985, bb_lower * 1.015) if curr > bb_lower else curr * 0.99
    buy_2 = min(ma20 * 0.985, bb_lower)
    buy_3 = max(ma60 * 0.98, low_52w * 1.02)

    sell_1 = max(curr * 1.03, bb_mid * 1.02)
    sell_2 = max(bb_upper * 0.99, curr * 1.06)
    sell_3 = bb_upper * 1.03

    stop_ref = max(ma60 * 0.95, buy_3 * 0.96)

    if z_score <= -1.6 or stoch_rsi <= 22:
        signal_title = "과매도 눌림목 · 분할 매수 우위"
        signal_desc = "볼린저 하단/오실레이터 과매도권 근접. 1~2차 분할 매수 진입 및 반등 시 20일선·볼린저 중심선 목표 대응."
    elif z_score >= 1.8 or stoch_rsi >= 82:
        signal_title = "단기 과열 · 분할 익절 검토"
        signal_desc = "볼린저 상단 접근 및 단기 과열 신호. 추격 매수보다 보유 물량 일부 차익실현 및 트레일링 기준 상향 유리."
    else:
        signal_title = "추세·이평선 대응 구간"
        signal_desc = "20일선·60일선 지지/저항 확인 구간. 지지선 안착 시 분할 매수, 상단 밴드 접근 시 단계적 이익 실현."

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

@st.cache_data(ttl=1800)
def fetch_global_flows():
    """글로벌 섹터·지역 대표 ETF 9개를 일괄 다운로드하되 누락 시 개별 폴백"""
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

        last_p = float(cl.iloc[-1])
        m1_p = float(cl.iloc[-21])
        m3_p = float(cl.iloc[-63]) if len(cl) >= 63 else float(cl.iloc[0])
        ma20_p = float(cl.tail(20).mean())

        ret_1m = (last_p / m1_p - 1) * 100
        ret_3m = (last_p / m3_p - 1) * 100
        vs_ma20 = (last_p / ma20_p - 1) * 100

        if ret_1m >= 2.0 and vs_ma20 >= 0:
            flow_status = "자금 유입 우위"
        elif ret_1m <= -2.0 and vs_ma20 < 0:
            flow_status = "자금 유출·조정"
        else:
            flow_status = "중립·순환 관망"

        rows.append({
            "구분": grp,
            "ETF": label,
            "1개월 수익": f"{ret_1m:+.2f}%",
            "3개월 수익": f"{ret_3m:+.2f}%",
            "20일선 괴리": f"{vs_ma20:+.2f}%",
            "동향 판단": flow_status,
            "_sort": ret_1m,
        })

    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(by="_sort", ascending=False).drop(columns=["_sort"])

@st.cache_data(ttl=1800)
def fetch_korean_news_rss(query: str, limit: int = 5):
    try:
        url = f"https://news.google.com/rss/search?q={quote(query)}&hl=ko&gl=KR&ceid=KR:ko"
        res = requests.get(url, timeout=2.5)
        root = ET.fromstring(res.content)
        titles = []
        for item in root.findall(".//item")[:limit]:
            t = item.findtext("title")
            if t:
                titles.append(t)
        return titles
    except Exception:
        return []

@st.cache_data(ttl=300)
def fetch_real_market_data(ticker: str, display_query: str):
    tk = yf.Ticker(ticker)
    hist = tk.history(period="6mo")
    if hist.empty and ticker.endswith(".KS"):
        ticker = ticker.replace(".KS", ".KQ")
        tk = yf.Ticker(ticker)
        hist = tk.history(period="6mo")

    if hist.empty:
        return None

    try:
        info = tk.info or {}
    except Exception:
        info = {}

    close = hist["Close"]
    curr_price = float(close.iloc[-1])
    prev_price = float(close.iloc[-2]) if len(close) >= 2 else curr_price
    chg = curr_price - prev_price
    chg_pct = (chg / prev_price * 100) if prev_price else 0.0

    ma20_series = close.rolling(20).mean()
    ma60_series = close.rolling(60).mean()
    ma20 = float(ma20_series.iloc[-1]) if pd.notna(ma20_series.iloc[-1]) else float(close.mean())
    ma60 = float(ma60_series.iloc[-1]) if pd.notna(ma60_series.iloc[-1]) else float(close.mean())

    high_52w = float(info.get("fiftyTwoWeekHigh") or hist["High"].max())
    low_52w = float(info.get("fiftyTwoWeekLow") or hist["Low"].min())

    is_kr = ticker.endswith((".KS", ".KQ"))
    search_kw = display_query if is_kr else f"{ticker} stock"
    headlines = fetch_korean_news_rss(search_kw, limit=6)
    tech = build_technical_signals(close, ma20, ma60, low_52w)

    return {
        "ticker": ticker,
        "is_kr": is_kr,
        "name": display_query if is_kr else (info.get("shortName") or info.get("longName") or ticker),
        "sector": info.get("sector") or ("국내 주식 / KRX" if is_kr else "Global Equity"),
        "currency": "KRW" if is_kr else (info.get("currency") or "USD"),
        "price": curr_price,
        "chg": chg,
        "chg_pct": chg_pct,
        "ma20": ma20,
        "ma60": ma60,
        "ma20_series": ma20_series,
        "ma60_series": ma60_series,
        "high_52w": high_52w,
        "low_52w": low_52w,
        "volume": int(hist["Volume"].iloc[-1]),
        "per": info.get("trailingPE"),
        "forward_per": info.get("forwardPE"),
        "pbr": info.get("priceToBook"),
        "op_margin": info.get("operatingMargins"),
        "target_mean": info.get("targetMeanPrice"),
        "target_high": info.get("targetHighPrice"),
        "target_low": info.get("targetLowPrice"),
        "rec_key": info.get("recommendationKey"),
        "analyst_count": info.get("numberOfAnalystOpinions"),
        "inst_held": info.get("heldPercentInstitutions"),
        "short_ratio": info.get("shortRatio"),
        "hist": hist,
        "headlines": headlines[:6],
        "tech": tech,
    }

@st.cache_data(ttl=180)
def fetch_kis_full_data(ticker: str, app_key: str, app_secret: str):
    app_key = (app_key or "").strip()
    app_secret = (app_secret or "").strip()
    if not (app_key and app_secret and ticker.endswith((".KS", ".KQ"))):
        return None, None, None

    code = ticker.split(".")[0]
    base = "https://openapi.koreainvestment.com:9443"
    try:
        token_res = requests.post(
            f"{base}/oauth2/tokenP",
            json={"grant_type": "client_credentials", "appkey": app_key, "appsecret": app_secret},
            timeout=4
        ).json()
        access_token = token_res.get("access_token")
        if not access_token:
            return None, None, f"한투 토큰 발급 실패: {token_res.get('error_description', token_res)}"

        common_headers = {
            "content-type": "application/json; charset=utf-8",
            "authorization": f"Bearer {access_token}",
            "appkey": app_key,
            "appsecret": app_secret,
        }
        params = {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code}

        h_inv = {**common_headers, "tr_id": "FHKST01010900"}
        res_inv = requests.get(
            f"{base}/uapi/domestic-stock/v1/quotations/inquire-investor",
            headers=h_inv, params=params, timeout=4
        ).json()
        flow_list = res_inv.get("output", [])[:7]

        h_prc = {**common_headers, "tr_id": "FHKST01010100"}
        res_prc = requests.get(
            f"{base}/uapi/domestic-stock/v1/quotations/inquire-price",
            headers=h_prc, params=params, timeout=4
        ).json()
        price_out = res_prc.get("output", {})

        return flow_list, price_out, None
    except Exception as e:
        return None, None, f"한투 API 통신 오류: {e}"

@st.cache_data(ttl=1800)
def generate_ai_deep_dive(ticker: str, name: str, price: float, currency: str, chg_pct: float,
                          per, pbr, usdkrw, vix_snap: dict, tech: dict, headlines: tuple, horizon: str, gemini_key: str):
    gemini_key = (gemini_key or "").strip()
    if not gemini_key:
        return None, "Gemini API Key가 입력되지 않았습니다."

    kst_str = now_kst().strftime("%Y-%m-%d %H:%M KST")
    vix_val = vix_snap["VIX"]["val"] if (vix_snap and vix_snap.get("VIX")) else None
    us10y_val = vix_snap["US10Y"]["val"] if (vix_snap and vix_snap.get("US10Y")) else None

    prompt = f"""
    현재 기준 시각은 {kst_str}이다. '{name} ({ticker})' 종목을 분석해 줘. 투자 시계는 '{horizon}'이다.
    [시장·변동성·금리 데이터]
    - 현재가: {price:,.2f} {currency} (전일비 {chg_pct:+.2f}%)
    - VIX 지수: {vix_val}, 미국 10년물 국채금리: {us10y_val}%, 원/달러 환율: {usdkrw}
    - PER: {per}, PBR: {pbr}
    - Z-Score(20일): {tech.get('z_score'):.2f}, StochRSI(14,3,14): {tech.get('stoch_rsi'):.1f}
    - 볼린저밴드(20,2): 하단 {tech.get('bb_lower'):,.2f} / 중심 {tech.get('bb_mid'):,.2f} / 상단 {tech.get('bb_upper'):,.2f}
    - 최근 수집 뉴스: {list(headlines)}

    구글 검색을 활용해 아래 항목을 구체적이고 심층적으로 작성해 줘:
    1) VIX 및 미국/글로벌 채권금리·신용스프레드가 주식시장과 해당 종목에 미치는 영향
    2) 외국인이 미국·해외 주식시장에서 어느 지역과 업종에 돈을 넣고 빼는지
    3) 해외 주요 IB(골드만삭스, 모건스탠리, JP모건, UBS 등)의 최근 투자의견 변화, 목표주가 컨센서스, 밸류에이션·실적 근거, 기관 체크포인트
    4) 거시(Macro) 및 미시(Micro) 핵심 요점

    반드시 아래 JSON 형식으로만 한국어로 답변해 줘. 다른 텍스트나 마크다운은 쓰지 마.

    {{
      "total_score": 75,
      "stance_label": "분할 매수 유효",
      "scores": {{
        "flow": 76,
        "ib": 78,
        "macro": 68,
        "micro": 76
      }},
      "core_thesis": "핵심 상승 동력 2문장 요약",
      "key_risk": "핵심 경계 리스크 2문장 요약",
      "vix_bond_summary": "VIX 지수 수준과 미 국채금리/장단기 스프레드·크레딧 흐름이 위험자산 선호도에 미치는 영향 상세 해설 (3~4문장)",
      "flow_badge": "외국인 수급·업종 로테이션 핵심 요약",
      "foreign_flow_detail": "종목 수급뿐 아니라 외국인이 미국·해외 시장에서 어느 업종·지역에 자금을 넣고 빼는지 상세 해설 (4문장)",
      "ib_target_summary": "주요 해외 IB 평균 목표가, 투자의견 분포 및 최근 상향/하향 동향 요약",
      "ib_rating_shift": "최근 해외 IB 투자의견 및 목표가 리비전 변화 요약 (2~3문장)",
      "ib_valuation_driver": "해외 IB가 주목하는 밸류에이션 적정성과 실적/마진 핵심 동인 (3~4문장)",
      "ib_watchlist": "기관 투자자 관점에서 앞으로 확인할 핵심 촉매 및 리스크 변수 (2~3문장)",
      "macro_micro": "거시 환경(금리·환율·경기)과 미시 펀더멘털(실적·수요·경쟁력) 요약 (3~4문장)",
      "positive_news": ["긍정적 촉매 1", "긍정적 촉매 2", "긍정적 촉매 3"],
      "negative_news": ["부정적 리스크 1", "부정적 리스크 2", "부정적 리스크 3"],
      "scenarios": {{
        "bull": "강세 시나리오 조건 및 목표 구간",
        "base": "기본 시나리오 조건 및 대응 전략",
        "bear": "약세 시나리오 및 리스크 관리 기준"
      }}
    }}
    """

    client = genai.Client(
        api_key=gemini_key,
        http_options={"api_version": "v1beta"}
    )
    models_to_try = ["gemini-2.5-flash", "gemini-2.0-flash"]
    last_err = ""

    for model_name in models_to_try:
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        tools=[{"google_search": {}}],
                        temperature=0.2,
                    ),
                )
                raw_text = (resp.text or "").strip()
                match = re.search(r"\{.*\}", raw_text, re.DOTALL)
                if not match:
                    return None, f"AI 응답 파싱 실패: {raw_text[:200]}"
                parsed = json.loads(match.group(0))
                return parsed, None
            except Exception as e:
                last_err = str(e)
                if "503" in last_err or "UNAVAILABLE" in last_err:
                    time.sleep(1.2 * (attempt + 1))
                    continue
                break

    return None, f"Gemini API 호출 오류: {last_err}"

def build_price_chart(data: dict) -> go.Figure:
    hist = data["hist"]
    tech = data["tech"]
    fmt = ",.0f" if data["currency"] == "KRW" else ",.2f"
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=hist.index, y=tech["bb_upper_s"], name="볼린저 상단(+2σ)",
        line=dict(color="rgba(148, 163, 184, 0.55)", width=1.1, dash="dot"),
        hoverinfo="skip"
    ))
    fig.add_trace(go.Scatter(
        x=hist.index, y=tech["bb_lower_s"], name="볼린저 하단(-2σ)",
        line=dict(color="rgba(148, 163, 184, 0.55)", width=1.1, dash="dot"),
        fill="tonexty", fillcolor="rgba(148, 163, 184, 0.10)",
        hoverinfo="skip"
    ))
    fig.add_trace(go.Scatter(
        x=hist.index, y=hist["Close"], name="종가",
        line=dict(color="#4f46e5", width=2.4),
        hovertemplate=f"%{{x|%Y-%m-%d}}<br>종가: %{{y:{fmt}}} {data['
