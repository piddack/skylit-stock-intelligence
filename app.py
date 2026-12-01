import os
import re
import json
import math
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

    .price-row {
        display: flex;
        align-items: flex-end;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 12px;
        margin: 10px 0 6px 0;
    }
    .price-main-group {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
    }
    .price-big {
        font-size: 2.35rem;
        font-weight: 800;
        color: #0f172a;
        font-family: 'JetBrains Mono', monospace;
        letter-spacing: -0.03em;
        line-height: 1.05;
    }
    .ext-price-box {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 6px 10px;
        text-align: right;
        line-height: 1.25;
    }
    .ext-price-lbl {
        font-size: 0.68rem;
        font-weight: 700;
        color: #64748b;
        letter-spacing: 0.02em;
    }
    .ext-price-val {
        font-size: 0.92rem;
        font-weight: 800;
        color: #0f172a;
        font-family: 'JetBrains Mono', monospace;
    }
    .ext-chg-pos {
        font-size: 0.75rem;
        font-weight: 700;
        color: #15803d;
        font-family: 'JetBrains Mono', monospace;
        margin-left: 4px;
    }
    .ext-chg-neg {
        font-size: 0.75rem;
        font-weight: 700;
        color: #b91c1c;
        font-family: 'JetBrains Mono', monospace;
        margin-left: 4px;
    }

    .chg-badge-pos {
        display: inline-block;
        background: #dcfce7;
        color: #15803d;
        font-weight: 700;
        font-size: 0.92rem;
        padding: 4px 10px;
        border-radius: 999px;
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
    # 국내 주요 종목 및 ETF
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

    # 스페이스X & 나스닥/S&P 500 주요 기업
    "스페이스엑스": "SPCX",
    "스페이스x": "SPCX",
    "spacex": "SPCX",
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
    "페이스북": "META",
    "브로드컴": "AVGO",
    "넷플릭스": "NFLX",
    "팔란티어": "PLTR",
    "amd": "AMD",
    "고급마이크로디바이스": "AMD",
    "tsmc": "TSM",
    "아이온큐": "IONQ",
    "일라이릴리": "LLY",
    "엘리릴리": "LLY",
    "버크셔해서웨이": "BRK-B",
    "버크셔": "BRK-B",
    "코스트코": "COST",
    "스타벅스": "SBUX",
    "쿠팡": "CPNG",
    "제이피모건": "JPM",
    "jp모건": "JPM",
    "엑슨모빌": "XOM",
    "유나이티드헬스": "UNH",
    "비자": "V",
    "프록터앤갬블": "PG",
    "p&g": "PG",
    "마스터카드": "MA",
    "존슨앤존슨": "JNJ",
    "홈디포": "HD",
    "머크": "MRK",
    "애브비": "ABBV",
    "월마트": "WMT",
    "뱅크오브아메리카": "BAC",
    "셰브론": "CVX",
    "쉐브론": "CVX",
    "코카콜라": "KO",
    "어도비": "ADBE",
    "퀄컴": "QCOM",
    "세일즈포스": "CRM",
    "펩시코": "PEP",
    "펩시": "PEP",
    "오라클": "ORCL",
    "써모피셔": "TMO",
    "린데": "LIN",
    "웰스파고": "WFC",
    "어플라이드머티어리얼즈": "AMAT",
    "어플라이드": "AMAT",
    "액센츄어": "ACN",
    "시스코": "CSCO",
    "맥도날드": "MCD",
    "월트디즈니": "DIS",
    "디즈니": "DIS",
    "애보트": "ABT",
    "ge에어로스페이스": "GE",
    "일반전기": "GE",
    "텍사스인스트루먼트": "TXN",
    "인튜이트": "INTU",
    "버라이즌": "VZ",
    "다나허": "DHR",
    "암젠": "AMGN",
    "캐터필러": "CAT",
    "ibm": "IBM",
    "화이자": "PFE",
    "필립모리스": "PM",
    "마이크론": "MU",
    "서비스나우": "NOW",
    "인튜이티브서지컬": "ISRG",
    "컴캐스트": "CMCSA",
    "넥스트라에너지": "NEE",
    "우버": "UBER",
    "골드만삭스": "GS",
    "s&p글로벌": "SPGI",
    "rtx": "RTX",
    "레이시온": "RTX",
    "하니웰": "HON",
    "유니온퍼시픽": "UNP",
    "램리서치": "LRCX",
    "부킹홀딩스": "BKNG",
    "부킹": "BKNG",
    "at&t": "T",
    "인텔": "INTC",
    "아메리칸익스프레스": "AXP",
    "아멕스": "AXP",
    "로우스": "LOW",
    "코노코필립스": "COP",
    "이튼": "ETN",
    "tjx": "TJX",
    "엘레번스헬스": "ELV",
    "프로그레시브": "PGR",
    "버텍스파마슈티컬스": "VRTX",
    "버텍스": "VRTX",
    "모건스탠리": "MS",
    "나이키": "NKE",
    "스트라이커": "SYK",
    "아날로그디바이스": "ADI",
    "씨티그룹": "C",
    "씨티": "C",
    "보스턴사이언티픽": "BSX",
    "리제네론": "REGN",
    "블랙록": "BLK",
    "kla": "KLAC",
    "찰스슈왑": "SCHW",
    "메드트로닉": "MDT",
    "처브": "CB",
    "마쉬맥레넌": "MMC",
    "팔로알토네트웍스": "PANW",
    "팔로알토": "PANW",
    "adp": "ADP",
    "보잉": "BA",
    "프롤로지스": "PLD",
    "록히드마틴": "LMT",
    "ups": "UPS",
    "디어": "DE",
    "존디어": "DE",
    "시그나": "CI",
    "시놉시스": "SNPS",
    "t모바일": "TMUS",
    "아메리칸타워": "AMT",
    "몬델리즈": "MDLZ",
    "블랙스톤": "BX",
    "치폴레": "CMG",
    "길리어드사이언스": "GILD",
    "길리어드": "GILD",
    "크라우드스트라이크": "CRWD",
    "파이서브": "FI",
    "케이던스": "CDNS",
    "서던컴퍼니": "SO",
    "브리스톨마이어스스퀴브": "BMY",
    "bms": "BMY",
    "아리스타네트웍스": "ANET",
    "아리스타": "ANET",
    "암페놀": "APH",
    "콜게이트팜올리브": "CL",
    "인터컨티넨탈익스체인지": "ICE",
    "알트리아": "MO",
    "조에티스": "ZTS",
    "맥케슨": "MCK",
    "cvs헬스": "CVS",
    "cvs": "CVS",
    "듀크에너지": "DUK",
    "웨이스트매니지먼트": "WM",
    "트레인테크놀로지스": "TT",
    "트레인": "TT",
    "트랜스다임": "TDG",
    "이퀴닉스": "EQIX",
    "kkr": "KKR",
    "프리포트맥모란": "FCX",
    "셔윈윌리엄스": "SHW",
    "eog리소시스": "EOG",
    "cme그룹": "CME",
    "nxp반도체": "NXPI",
    "nxp": "NXPI",
    "벡톤디킨슨": "BDX",
    "컨스털레이션에너지": "CEG",
    "타겟": "TGT",
    "제너럴다이내믹스": "GD",
    "무디스": "MCO",
    "에어비앤비": "ABNB",
    "hca헬스케어": "HCA",
    "hca": "HCA",
    "일리노이툴웍스": "ITW",
    "csx": "CSX",
    "슐럼버거": "SLB",
    "파커하니핀": "PH",
    "에이온": "AON",
    "모토로라솔루션스": "MSI",
    "오라일리": "ORLY",
    "페이팔": "PYPL",
    "이콜랩": "ECL",
    "us뱅코프": "USB",
    "에머슨일렉트릭": "EMR",
    "에머슨": "EMR",
    "신타스": "CTAS",
    "웰타워": "WELL",
    "pnc금융": "PNC",
    "마라톤페트롤리엄": "MPC",
    "에어프로덕츠": "APD",
    "노스롭그루먼": "NOC",
    "로퍼테크놀로지스": "ROP",
    "필립스66": "PSX",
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

def _safe_float(val):
    if val is None:
        return None
    try:
        s = str(val).replace(",", "").strip()
        if not s or s.lower() in ("nan", "none", "null", "-"):
            return None
        f = float(s)
        return f if math.isfinite(f) and f > 0 else None
    except Exception:
        return None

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

    cand_price = None
    label = "시간외 추정"

    if is_evening_or_night:
        if pre_p is not None and abs(pre_p - regular_price) > 1e-6:
            cand_price, label = pre_p, "해외 프리 추정"
        elif post_p is not None and abs(post_p - regular_price) > 1e-6:
            cand_price, label = post_p, "해외 장후 추정"
        elif intraday_last is not None and abs(intraday_last - regular_price) > 1e-6:
            cand_price, label = intraday_last, "해외 실시간 추정"
    else:
        if post_p is not None and abs(post_p - regular_price) > 1e-6:
            cand_price, label = post_p, "애프터마켓 추정"
        elif pre_p is not None and abs(pre_p - regular_price) > 1e-6:
            cand_price, label = pre_p, "프리마켓 추정"
        elif reg_m_p is not None and abs(reg_m_p - regular_price) > 1e-6:
            cand_price, label = reg_m_p, "실시간 추정"
        elif intraday_last is not None and abs(intraday_last - regular_price) > 1e-6:
            cand_price, label = intraday_last, "장외 추정"

    if cand_price is None or regular_price <= 0:
        return None

    diff = cand_price - regular_price
    pct = (diff / regular_price) * 100.0
    return {
        "label": label,
        "price": cand_price,
        "diff": diff,
        "pct": pct,
    }

def _extract_kr_extended_estimate(tk: yf.Ticker, info: dict, kis_price: dict | None, regular_price: float, kst_dt: datetime):
    """
    국내 종목(.KS, .KQ)의 시간외·장마감 후·저녁 시간대 추정가 추출.
    1) KIS 응답의 시간외 단일가/예상체결가/현재가 필드 우선 확인
    2) 값이 없거나 종가와 같을 때 15:30 이후~저녁·야간 시간대에는 야후 최근 분봉/장외가 또는 장후 추정치를 보완
    """
    if regular_price <= 0:
        return None

    if kis_price:
        candidate_keys = [
            ("ovtm_untp_prpr", "시간외 단일가"),
            ("antc_cntg_prpr", "예상 체결가"),
            ("stck_prpr", "KIS 실시간/장후가"),
        ]
        for k, lbl in candidate_keys:
            v = _safe_float(kis_price.get(k))
            if v is not None and abs(v - regular_price) >= 1.0:
                diff = v - regular_price
                pct = (diff / regular_price) * 100.0
                return {
                    "label": lbl,
                    "price": v,
                    "diff": diff,
                    "pct": pct,
                }

    # 15:30 정규장 마감 이후 ~ 익일 09:00 전까지 최근 분봉/호가 기준 추정가 확인
    after_kr_regular = (kst_dt.hour > 15) or (kst_dt.hour == 15 and kst_dt.minute >= 30) or (kst_dt.hour < 9)
    if after_kr_regular:
        yf_cands = [
            (_safe_float((info or {}).get("postMarketPrice")), "장후 추정"),
            (_safe_float((info or {}).get("regularMarketPrice")), "실시간 추정"),
        ]
        try:
            intra = tk.history(period="2d", interval="5m", prepost=True)
            if intra is not None and not intra.empty and "Close" in intra.columns:
                cl = intra["Close"].dropna()
                if len(cl) >= 1:
                    yf_cands.append((float(cl.iloc[-1]), "장후·시간외 추정"))
        except Exception:
            pass

        for v, lbl in yf_cands:
            if v is not None and abs(v - regular_price) >= 1.0:
                diff = v - regular_price
                pct = (diff / regular_price) * 100.0
                return {
                    "label": lbl,
                    "price": v,
                    "diff": diff,
                    "pct": pct,
                }

    return None

@st.cache_data(ttl=180)
def fetch_vix_bonds_and_fx():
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
    url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.cnn.com/markets/fear-and-greed",
    }
    try:
        resp = requests.get(url, headers=headers, timeout=4.0)
        if resp.status_code == 200:
            data = resp.json()
            fg = data.get("fear_and_greed") or {}
            raw_score = fg.get("score")
            if raw_score is not None:
                score = int(round(float(raw_score)))
                score = max(0, min(100, score))
                rating_raw = str(fg.get("rating") or "").strip().upper()
                if not rating_raw:
                    rating_raw, _ = _rating_from_score(score)
                _, color = _rating_from_score(score)
                prev_close = fg.get("previous_close")
                prev_str = f"{float(prev_close):.0f}" if prev_close is not None else "-"
                return {
                    "score": score,
                    "rating": rating_raw,
                    "color": color,
                    "prev_close": prev_str,
                    "source": "CNN Business",
                }
    except Exception:
        pass

    if vix_val is not None:
        base_score = 100.0 - ((vix_val - 11.0) / 26.0) * 85.0
        if vix_series is not None and len(vix_series) >= 20:
            ma20 = float(vix_series.tail(20).mean())
            base_score += ((ma20 - vix_val) / max(ma20, 1.0)) * 25.0
        score = int(max(0, min(100, round(base_score))))
    else:
        score = 50
    rating_txt, color = _rating_from_score(score)
    return {
        "score": score,
        "rating": rating_txt,
        "color": color,
        "prev_close": "-",
        "source": "VIX 추정 폴백",
    }

def _polar_xy(cx: float, cy: float, r: float, score: float) -> tuple[float, float]:
    deg = 180.0 - (max(0.0, min(100.0, score)) / 100.0) * 180.0
    rad = math.radians(deg)
    return cx + r * math.cos(rad), cy - r * math.sin(rad)

def _arc_segment_path(cx: float, cy: float, r: float, s0: float, s1: float) -> str:
    x0, y0 = _polar_xy(cx, cy, r, s0)
    x1, y1 = _polar_xy(cx, cy, r, s1)
    sweep_deg = abs((s1 - s0) / 100.0 * 180.0)
    large_arc = 1 if sweep_deg > 180.0 else 0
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
        (0.0, 24.4, "#ef4444", "EXTREME\nFEAR"),
        (25.6, 44.4, "#f97316", "FEAR"),
        (45.6, 54.4, "#cbd5e1", "NEUTRAL"),
        (55.6, 74.4, "#84cc16", "GREED"),
        (75.6, 100.0, "#22c55e", "EXTREME\nGREED"),
    ]

    paths_svg = []
    for a, b, col, _lbl in segments:
        active_boost = ""
        if (a <= score <= b + 1.0) or (a - 1.0 <= score <= b):
            active_boost = " filter='drop-shadow(0px 2px 5px rgba(15,23,42,0.22))'"
        d = _arc_segment_path(cx, cy, r, a, b)
        paths_svg.append(
            f"<path d='{d}' fill='none' stroke='{col}' stroke-width='26' stroke-linecap='butt'{active_boost}/>"
        )

    nx, ny = _polar_xy(cx, cy, r - 12.0, float(score))

    tick_labels = []
    for t_val in [0, 25, 50, 75, 100]:
        tx, ty = _polar_xy(cx, cy, r + 24.0, float(t_val))
        tick_labels.append(
            f"<text x='{tx:.1f}' y='{ty + 4:.1f}' text-anchor='middle' "
            f"font-size='11' font-weight='700' fill='#64748b'>{t_val}</text>"
        )

    return f"""
    <div style="background:#ffffff; border:1px solid #e2e8f0; border-radius:14px; padding:14px 16px; text-align:center;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:2px;">
            <span style="font-size:0.9rem; font-weight:800; color:#0f172a;">CNN Fear &amp; Greed Index</span>
            <span style="font-size:0.72rem; font-weight:700; color:#4f46e5; background:#eef2ff; padding:2px 8px; border-radius:999px;">{source_lbl}</span>
        </div>
        <div style="margin-top:6px;">
            <span style="font-size:0.78rem; font-weight:700; color:#64748b; letter-spacing:0.04em;">{rating}</span>
        </div>
        <div style="font-size:2.05rem; font-weight:800; color:#0f172a; line-height:1.1; font-family:'JetBrains Mono', monospace; margin:2px 0 4px 0;">
            {score}
        </div>
        <svg viewBox="0 0 380 215" style="width:100%; max-width:350px; height:auto; margin:0 auto; display:block;">
            {''.join(paths_svg)}
            {''.join(tick_labels)}
            <text x="42" y="196" text-anchor="start" font-size="10" font-weight="800" fill="#dc2626">EXTREME FEAR</text>
            <text x="338" y="196" text-anchor="end" font-size="10" font-weight="800" fill="#16a34a">EXTREME GREED</text>
            <line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="#0f172a" stroke-width="4.5" stroke-linecap="round"/>
            <circle cx="{cx}" cy="{cy}" r="9" fill="{color}" stroke="#0f172a" stroke-width="2.5"/>
        </svg>
        <div style="font-size:0.76rem; color:#64748b; border-top:1px solid #f1f5f9; padding-top:8px; margin-top:4px; display:flex; justify-content:space-between;">
            <span>Previous close</span>
            <strong style="color:#0f172a; font-family:'JetBrains Mono', monospace;">{prev_close}</strong>
        </div>
    </div>
    """

def build_vix_chart(vix_series: pd.Series) -> go.Figure:
    fig = go.Figure()
    if vix_series is not None and not vix_series.empty:
        ma20_vix = vix_series.rolling(20).mean()
        fig.add_trace(go.Scatter(
            x=vix_series.index,
            y=vix_series,
            name="CBOE VIX",
            line=dict(color="#dc2626", width=2.3),
            fill="tozeroy",
            fillcolor="rgba(220, 38, 38, 0.08)",
            hovertemplate="%{x|%Y-%m-%d}<br>VIX: %{y:.2f}<extra></extra>"
        ))
        fig.add_trace(go.Scatter(
            x=vix_series.index,
            y=ma20_vix,
            name="VIX 20일선",
            line=dict(color="#4f46e5", width=1.4, dash="dash"),
            hovertemplate="%{x|%Y-%m-%d}<br>20일 평균: %{y:.2f}<extra></extra>"
        ))
        fig.add_hline(y=20, line_dash="dot", line_color="#d97706", annotation_text="경계(20)", annotation_position="top left")
        fig.add_hline(y=30, line_dash="dot", line_color="#991b1b", annotation_text="공포(30)", annotation_position="top left")

    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=24, b=12),
        height=300,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0"),
        hovermode="x unified"
    )
    return fig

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

def _clamp_score(val: float) -> int:
    return int(max(15, min(95, round(val))))

def compute_quant_scores(market_data: dict, vix_bonds: dict, kis_flow, per_val, pbr_val, horizon: str) -> tuple[dict, int, str, str, str]:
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
        if v_val < 16:
            flow_sc += 5.0
        elif v_val < 20:
            flow_sc += 2.0
        elif v_val >= 30:
            flow_sc -= 8.0
        elif v_val >= 22:
            flow_sc -= 4.0

    if z_val <= -1.5:
        flow_sc += 5.0
    elif z_val >= 1.8:
        flow_sc -= 5.0

    if srsi_val <= 20:
        flow_sc += 4.0
    elif srsi_val >= 80:
        flow_sc -= 4.0

    if kis_flow:
        frgn_sum = 0.0
        for row in kis_flow[:5]:
            try:
                frgn_sum += float(str(row.get("frgn_ntby_qty", "0")).replace(",", ""))
            except Exception:
                pass
        if frgn_sum > 0:
            flow_sc += 6.0
        elif frgn_sum < 0:
            flow_sc -= 5.0
    elif market_data.get("inst_held"):
        inst_pct = float(market_data["inst_held"]) * 100
        if inst_pct >= 65:
            flow_sc += 3.0
        elif inst_pct < 25:
            flow_sc -= 2.0

    ib_sc = 72.0
    target_mean = market_data.get("target_mean")
    if target_mean and price > 0:
        upside = (float(target_mean) / price - 1.0) * 100.0
        if upside >= 25:
            ib_sc += 11.0
        elif upside >= 12:
            ib_sc += 6.0
        elif upside >= 0:
            ib_sc += 2.0
        elif upside <= -15:
            ib_sc -= 9.0
        else:
            ib_sc -= 4.0

    rec_key = str(market_data.get("rec_key") or "").lower()
    if "strong_buy" in rec_key:
        ib_sc += 6.0
    elif "buy" in rec_key:
        ib_sc += 4.0
    elif "underperform" in rec_key or "sell" in rec_key:
        ib_sc -= 7.0

    macro_sc = 70.0
    us10_obj = vix_bonds.get("US10Y") if vix_bonds else None
    if us10_obj and us10_obj.get("val") is not None:
        y10 = float(us10_obj["val"])
        if y10 <= 3.8:
            macro_sc += 4.0
        elif y10 >= 4.7:
            macro_sc -= 5.0

    fx_obj = vix_bonds.get("USDKRW") if vix_bonds else None
    if fx_obj and fx_obj.get("val") is not None:
        fx_v = float(fx_obj["val"])
        if market_data.get("is_kr"):
            if fx_v >= 1420:
                macro_sc -= 3.0
            elif fx_v <= 1320:
                macro_sc += 4.0
        else:
            if fx_v >= 1420:
                macro_sc -= 2.0

    if ma60 > 0:
        gap60 = (price / ma60 - 1.0) * 100.0
        if gap60 >= 5.0:
            macro_sc += 5.0
        elif gap60 >= 0:
            macro_sc += 2.0
        elif gap60 <= -10.0:
            macro_sc -= 5.0
        else:
            macro_sc -= 2.0

    micro_sc = 72.0
    if per_val is not None:
        try:
            p_v = float(per_val)
            if 0 < p_v <= 10:
                micro_sc += 7.0
            elif 10 < p_v <= 20:
                micro_sc += 4.0
            elif 20 < p_v <= 35:
                micro_sc += 0.0
            elif p_v > 50:
                micro_sc -= 6.0
            elif p_v > 35:
                micro_sc -= 3.0
        except Exception:
            pass

    if pbr_val is not None:
        try:
            b_v = float(pbr_val)
            if 0 < b_v < 1.0:
                micro_sc += 5.0
            elif b_v <= 2.5:
                micro_sc += 2.0
            elif b_v > 8.0:
                micro_sc -= 4.0
        except Exception:
            pass

    if market_data.get("op_margin") is not None:
        opm = float(market_data["op_margin"]) * 100.0
        if opm >= 20:
            micro_sc += 6.0
        elif opm >= 10:
            micro_sc += 3.0
        elif opm < 0:
            micro_sc -= 6.0

    if ma20 > 0:
        gap20 = (price / ma20 - 1.0) * 100.0
        if gap20 >= 2.0:
            micro_sc += 3.0
        elif gap20 <= -6.0:
            micro_sc -= 3.0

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

    if total_score >= 78:
        stance = "적극 분할 매수 우위"
    elif total_score >= 68:
        stance = "분할 매수 · 눌림목 유효"
    elif total_score >= 55:
        stance = "중립 · 추세·지지 확인"
    else:
        stance = "보수적 관망 · 비중 조절"

    gap20_txt = f"{(price / ma20 - 1) * 100:+.1f}%" if ma20 > 0 else "N/A"
    gap60_txt = f"{(price / ma60 - 1) * 100:+.1f}%" if ma60 > 0 else "N/A"
    thesis = (
        f"{market_data['name']}은(는) 20일선 대비 {gap20_txt}, 60일선 대비 {gap60_txt} 위치에 있으며 "
        f"미시·수급 퀀트 지표(미시 {scores['micro']}점, 수급·변동성 {scores['flow']}점) 기준으로 {stance} 흐름을 보입니다."
    )
    risk = (
        f"현재 Z-Score {z_val:+.2f}σ, StochRSI {srsi_val:.1f}, 전일비 {chg_pct:+.2f}% 수준으로 "
        f"단기 변동성 확대 및 핵심 지지선({tech['stop_ref']:,.2f}) 이탈 여부에 유의해야 합니다."
    )
    return scores, total_score, stance, thesis, risk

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

@st.cache_data(ttl=180)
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
    kst_dt = now_kst()
    ext_est = None if is_kr else _fetch_us_extended_estimate(tk, info, curr_price, kst_dt)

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
        "ext_est": ext_est,
        "_info": info,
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

@st.cache_data(ttl=3600)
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
    models_to_try = ["gemini-3.8-flash", "gemini-2.5-flash"]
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
    hover_tpl = "%{x|%Y-%m-%d}<br>종가: %{y:" + fmt + "} " + data["currency"] + "<extra></extra>"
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
        hovertemplate=hover_tpl
    ))
    fig.add_trace(go.Scatter(
        x=hist.index, y=data["ma20_series"], name="20일선",
        line=dict(color="#f59e0b", width=1.5, dash="dash")
    ))
    fig.add_trace(go.Scatter(
        x=hist.index, y=data["ma60_series"], name="60일선",
        line=dict(color="#10b981", width=1.5, dash="dashdot")
    ))

    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=24, b=12),
        height=330,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0"),
        hovermode="x unified"
    )
    return fig

default_gemini = get_secret_or_env("GEMINI_API_KEY")
default_kis_key = get_secret_or_env("KIS_APP_KEY")
default_kis_secret = get_secret_or_env("KIS_APP_SECRET")

with st.sidebar:
    st.markdown("### 🔑 API 키 설정")
    if default_gemini and default_kis_key and default_kis_secret:
        st.success("Secrets 키가 자동 연결되었습니다.")
    gemini_key = st.text_input("Gemini API Key", value=default_gemini, type="password")
    kis_key = st.text_input("KIS APP KEY", value=default_kis_key, type="password")
    kis_secret = st.text_input("KIS APP SECRET", value=default_kis_secret, type="password")

kst_now_dt = now_kst()
kst_now = kst_now_dt.strftime("%Y-%m-%d %H:%M:%S (KST)")

st.markdown(f"""
<div class="top-nav">
    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
        <span class="brand-title">📊 Skylit Stock Intelligence</span>
        <span class="live-pill">● LIVE QUANT & MACRO</span>
        <span style="font-size:0.78rem; color:#94a3b8;">CNN 공포탐욕·VIX·채권·글로벌 수급 · 해외 IB 상세 · 거시/미시 지표 · 기술적 매수/매도</span>
    </div>
    <div class="meta-pill">기준: {kst_now}</div>
</div>
""", unsafe_allow_html=True)

s1, s2, s3, s4 = st.columns([3.0, 1.3, 1.0, 1.2])
with s1:
    user_query = st.text_input("종목 검색", value="삼성전자", label_visibility="collapsed", placeholder="한글 종목명 또는 티커 입력 (예: 삼성전자, 스페이스엑스, SPCX, 엔비디아, NVDA)")
with s2:
    horizon = st.selectbox("투자 시계", ["단기 (1~4주)", "중기 (1~6개월)", "장기 (1년+)"], label_visibility="collapsed")
with s3:
    st.button("빠른 시세 조회", type="primary", use_container_width=True)
with s4:
    run_ai_btn = st.button("AI 심층 리포트", use_container_width=True)

ticker = resolve_ticker(user_query)

with st.spinner("실시간 시세·CNN 공포탐욕·VIX·채권·수급 지표 불러오는 중..."):
    market_data = fetch_real_market_data(ticker, user_query.strip())
    if not market_data:
        st.error(f"'{user_query}'({ticker}) 데이터를 찾지 못했습니다. 정확한 종목명 또는 영문 티커(예: SPCX, AMZN, NVDA, 005930)를 입력해 주세요.")
        st.stop()

    vix_bonds = fetch_vix_bonds_and_fx()
    vix_series = fetch_vix_history("6mo")
    vix_now_num = vix_bonds["VIX"]["val"] if vix_bonds.get("VIX") else None
    cnn_fg = fetch_cnn_fear_and_greed(vix_now_num, vix_series)
    usdkrw = vix_bonds["USDKRW"]["val"] if vix_bonds.get("USDKRW") else None
    kis_flow, kis_price, kis_err = fetch_kis_full_data(market_data["ticker"], kis_key, kis_secret)
    df_global = fetch_global_flows()

ext_est = market_data.get("ext_est")
if market_data["is_kr"]:
    ext_est = _extract_kr_extended_estimate(
        yf.Ticker(market_data["ticker"]),
        market_data.get("_info") or {},
        kis_price,
        market_data["price"],
        kst_now_dt,
    )

per_val = float(kis_price["per"]) if (kis_price and kis_price.get("per")) else market_data["per"]
pbr_val = float(kis_price["pbr"]) if (kis_price and kis_price.get("pbr")) else market_data["pbr"]
eps_val = kis_price.get("eps") if kis_price else None
frgn_rate = kis_price.get("hts_frgn_ehrt") if kis_price else None
tech = market_data["tech"]

ai_cache_key = f"{market_data['ticker']}_{horizon}"
if "ai_reports" not in st.session_state:
    st.session_state["ai_reports"] = {}

if run_ai_btn and gemini_key:
    with st.spinner("Gemini 해외 IB·글로벌 수급 심층 리포트 생성 중..."):
        rep, err = generate_ai_deep_dive(
            market_data["ticker"], market_data["name"], market_data["price"], market_data["currency"],
            market_data["chg_pct"], per_val, pbr_val, usdkrw,
            vix_bonds, tech, tuple(market_data["headlines"]), horizon, gemini_key
        )
        if err:
            st.error(err)
        elif rep:
            st.session_state["ai_reports"][ai_cache_key] = rep

ai_report = st.session_state["ai_reports"].get(ai_cache_key)

if kis_err:
    st.warning(kis_err)

fmt = ",.0f" if market_data["currency"] == "KRW" else ",.2f"
unit = "원" if market_data["currency"] == "KRW" else f" {market_data['currency']}"
chg_cls = "chg-badge-pos" if market_data["chg"] >= 0 else "chg-badge-neg"

ext_html = ""
if ext_est:
    ext_cls = "ext-chg-pos" if ext_est["diff"] >= 0 else "ext-chg-neg"
    ext_html = f"""
    <div class="ext-price-box">
        <div class="ext-price-lbl">{ext_est['label']}</div>
        <div>
            <span class="ext-price-val">{ext_est['price']:{fmt}}{unit}</span>
            <span class="{ext_cls}">({ext_est['pct']:+.2f}%)</span>
        </div>
    </div>
    """

q_scores, q_total, q_stance, q_thesis, q_risk = compute_quant_scores(
    market_data, vix_bonds, kis_flow, per_val, pbr_val, horizon
)

scores = (ai_report or {}).get("scores", q_scores)
total_score = int((ai_report or {}).get("total_score", q_total))
stance_label = (ai_report or {}).get("stance_label", q_stance)
core_thesis = (ai_report or {}).get("core_thesis", q_thesis)
key_risk = (ai_report or {}).get("key_risk", q_risk)

upside_pct = ((market_data["target_mean"] / market_data["price"] - 1) * 100) if market_data.get("target_mean") else None
if tech["z_score"] <= -1.5 and total_score >= 65:
    cons_buy = f"1차({tech['buy_1']:{fmt}}{unit})·2차({tech['buy_2']:{fmt}}{unit}) 분할 매수 유리"
elif market_data["price"] >= market_data["ma20"]:
    cons_buy = f"추격 매수보다 20일선({market_data['ma20']:{fmt}}{unit}) 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 부근 눌림목 분할 접근"
else:
    cons_buy = f"반등 확인 후 20일선({market_data['ma20']:{fmt}}{unit}) 안착 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 지지 시 소액 분할"

upside_note = f" (컨센서스 목표가 여력 {upside_pct:+.1f}%)" if upside_pct is not None else ""
cons_sell = f"1차 익절 {tech['sell_1']:{fmt}}{unit}·2차 {tech['sell_2']:{fmt}}{unit} 단계적 차익실현, 손절·관망 기준 {tech['stop_ref']:{fmt}}{unit} 이탈 시 비중 축소{upside_note}"

h_left, h_right = st.columns([1.05, 1.35])
with h_left:
    st.markdown(f"""
    <div class="hero-card">
        <div>
            <span class="tag-chip">{market_data['ticker'].split('.')[-1] if '.' in market_data['ticker'] else 'US'} · {market_data['currency']}</span>
            <span class="tag-chip tag-gray">{market_data['sector']}</span>
            <span class="tag-chip tag-gray">{horizon}</span>
        </div>
        <div class="stock-name">{market_data['name']}<span class="stock-ticker">{market_data['ticker']}</span></div>
        <div class="price-row">
            <div class="price-main-group">
                <span class="price-big">{market_data['price']:{fmt}}{unit}</span>
                <span class="{chg_cls}">{market_data['chg']:+{fmt}}{unit} ({market_data['chg_pct']:+.2f}%)</span>
            </div>
            {ext_html}
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.write("")
    g1, g2, g3, g4 = st.columns(4)
    for col_box, lbl, sc in [
        (g1, "수급·변동성", scores.get("flow", q_scores["flow"])),
        (g2, "해외IB 컨센", scores.get("ib", q_scores["ib"])),
        (g3, "거시(Macro)", scores.get("macro", q_scores["macro"])),
        (g4, "미시(Micro)", scores.get("micro", q_scores["micro"])),
    ]:
        sc_clamped = max(10, min(100, int(sc)))
        with col_box:
            st.markdown(f"""
            <div class="mini-score">
                <div class="mini-score-top"><span>{lbl}</span><span style="color:#4f46e5;">{sc_clamped}</span></div>
                <div class="mini-bar-bg"><div class="mini-bar-fill" style="width:{sc_clamped}%;"></div></div>
            </div>
            """, unsafe_allow_html=True)

with h_right:
    deg = int(max(0, min(100, total_score)) * 3.6)
    r_col, t_col = st.columns([0.85, 2.15])
    with r_col:
        st.markdown(f"""
        <div class="hero-card" style="text-align:center; display:flex; flex-direction:column; justify-content:center;">
            <div style="font-size:0.82rem; font-weight:700; color:#475569; margin-bottom:10px;">종합 투자 매력도</div>
            <div class="score-ring" style="background: conic-gradient(#4f46e5 {deg}deg, #e2e8f0 0deg);">
                <div class="score-ring-inner">
                    <div style="font-size:1.55rem; font-weight:800; color:#0f172a; line-height:1;">{total_score}</div>
                    <div style="font-size:0.7rem; color:#64748b; margin-top:2px;">/ 100점</div>
                </div>
            </div>
            <div><span class="stance-pill">{stance_label}</span></div>
        </div>
        """, unsafe_allow_html=True)
    with t_col:
        st.markdown(f"""
        <div class="hero-card">
            <div class="thesis-pos">
                <div style="font-size:0.82rem; font-weight:800; color:#15803d; margin-bottom:4px;">▲ 핵심 상승 동력 (Core Thesis)</div>
                <div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{core_thesis}</div>
            </div>
            <div class="thesis-neg">
                <div style="font-size:0.82rem; font-weight:800; color:#b91c1c; margin-bottom:4px;">▼ 핵심 경계 리스크 (Key Risk)</div>
                <div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{key_risk}</div>
            </div>
            <div class="conservative-box">
                <div style="font-size:0.8rem; font-weight:800; color:#0f172a; margin-bottom:4px;">🛡️ 보수적 매수 · 매도 요약</div>
                <div style="font-size:0.84rem; color:#1e293b; line-height:1.48;">
                    <b>매수:</b> {cons_buy}<br>
                    <b>매도·방어:</b> {cons_sell}
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

st.write("")

if not ai_report and gemini_key:
    st.caption("💡 종목별 퀀트 점수·시세·수급·채권·기술적 타점은 즉시 계산됩니다. 상세 해외 IB·글로벌 자금 해설이 필요하면 **AI 심층 리포트** 버튼을 누르세요.")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "1. VIX · 채권 & 글로벌 수급",
    "2. 종목 수급 (외국인·기관)",
    "3. 해외 기관 분석 (상세)",
    "4. 거시·미시 지표 상세",
    "5. 최근 뉴스 (호재 vs 악재)",
    "6. 기술적 매수/매도 & 시나리오"
])

with tab1:
    vix_d = vix_bonds.get("VIX")
    us10_d = vix_bonds.get("US10Y")
    us3m_d = vix_bonds.get("US3M")
    tlt_d = vix_bonds.get("TLT")
    hyg_d = vix_bonds.get("HYG")
    spr_val = vix_bonds.get("spread_10y_3m")

    st.markdown('<div class="sub-card"><span class="tag-chip">SENTIMENT · VOLATILITY & BONDS</span><strong style="font-size:1.05rem;">CNN 공포·탐욕 지수, VIX 및 주요 채권 지표</strong></div>', unsafe_allow_html=True)

    b1, b2, b3, b4, b5 = st.columns(5)
    with b1:
        v_txt = f"{vix_d['val']:.2f}" if vix_d else "-"
        v_sub = f"전일비 {vix_d['chg']:+.2f} ({vix_d['pct']:+.2f}%)" if vix_d else "조회 대기"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>CBOE VIX 지수</div><div class='stat-tile-val'>{v_txt}</div><div class='stat-tile-sub'>{v_sub}</div><div class='stat-tile-guide'>20 미만 안정, 20~30 경계, 30 이상 공포 구간</div></div>", unsafe_allow_html=True)
    with b2:
        y10_txt = f"{us10_d['val']:.2f}%" if us10_d else "-"
        y10_sub = f"전일비 {us10_d['chg']:+.2f}%p" if us10_d else "조회 대기"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>미국 10년물 국채금리</div><div class='stat-tile-val'>{y10_txt}</div><div class='stat-tile-sub'>{y10_sub}</div><div class='stat-tile-guide'>장기 할인율·성장주 밸류에이션 기준 금리</div></div>", unsafe_allow_html=True)
    with b3:
        spr_txt = f"{spr_val:+.2f}%p" if spr_val is not None else "-"
        s3m_txt = f"3개월물 {us3m_d['val']:.2f}%" if us3m_d else "단기금리 대기"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>미 10Y-3M 금리차</div><div class='stat-tile-val'>{spr_txt}</div><div class='stat-tile-sub'>{s3m_txt}</div><div class='stat-tile-guide'>플러스 전환/확대 시 경기·유동성 국면 점검</div></div>", unsafe_allow_html=True)
    with b4:
        tlt_txt = f"${tlt_d['val']:.2f}" if tlt_d else "-"
        tlt_sub = f"전일비 {tlt_d['pct']:+.2f}%" if tlt_d else "조회 대기"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>미 장기국채 ETF (TLT)</div><div class='stat-tile-val'>{tlt_txt}</div><div class='stat-tile-sub'>{tlt_sub}</div><div class='stat-tile-guide'>금리 하락·안전선호 유입 시 반등, 금리 상승 시 하락</div></div>", unsafe_allow_html=True)
    with b5:
        hyg_txt = f"${hyg_d['val']:.2f}" if hyg_d else "-"
        hyg_sub = f"전일비 {hyg_d['pct']:+.2f}%" if hyg_d else "조회 대기"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>미 하이일드 채권 (HYG)</div><div class='stat-tile-val'>{hyg_txt}</div><div class='stat-tile-sub'>{hyg_sub}</div><div class='stat-tile-guide'>신용스프레드 안정 여부 확인 (하락 시 신용 경계)</div></div>", unsafe_allow_html=True)

    st.write("")

    cnn_html = build_cnn_fear_greed_html(cnn_fg)

    st.markdown('<div class="sub-card"><div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;"><strong style="font-size:1.02rem;">🎯 CNN Fear &amp; Greed 게이지 &amp; CBOE VIX 추이</strong><span class="tag-chip tag-gray">0 극단공포 ~ 100 극단탐욕</span></div>', unsafe_allow_html=True)
    g_left, g_right = st.columns([1.05, 1.55])
    with g_left:
        st.markdown(cnn_html, unsafe_allow_html=True)
    with g_right:
        st.plotly_chart(build_vix_chart(vix_series), use_container_width=True)
    st.markdown('</div>', unsafe_allow_html=True)

    vix_comment = (ai_report or {}).get("vix_bond_summary", "상단 [AI 심층 리포트] 버튼을 누르면 VIX 및 미국 채권금리·신용스프레드가 위험자산과 해당 종목에 미치는 상세 해설이 생성됩니다.")
    st.markdown(f"<div class='sub-card' style='line-height:1.65; color:#1e293b;'><strong>📌 VIX · 채권 시장 해석:</strong><br>{vix_comment}</div>", unsafe_allow_html=True)

    flow_badge = (ai_report or {}).get("flow_badge", "외국인 업종·지역 로테이션")
    flow_detail = (ai_report or {}).get("foreign_flow_detail", "상단 [AI 심층 리포트] 버튼을 누르면 외국인이 미국·해외 시장에서 어느 업종과 지역에 자금을 넣고 빼는지 상세 해설이 생성됩니다.")
    st.markdown(f"<div class='sub-card'><div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;'><strong style='font-size:1.02rem;'>🌍 미국 · 해외 외국인 업종/지역 자금 동향</strong><span class='tag-chip tag-gray'>{flow_badge}</span></div><div style='font-size:0.9rem; line-height:1.62; color:#1e293b; margin-bottom:14px;'>{flow_detail}</div>", unsafe_allow_html=True)
    if not df_global.empty:
        st.dataframe(df_global, use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)

with tab2:
    st.markdown('<div class="sub-card"><strong style="font-size:1.05rem;">🏦 종목 수급 (외국인 · 기관 · 개인)</strong></div>', unsafe_allow_html=True)
    c_l, c_r = st.columns([1.15, 1.25])
    with c_l:
        if kis_flow:
            if frgn_rate:
                st.caption(f"외국인 보유 지분율(소진율): **{frgn_rate}%**")
            df_flow = pd.DataFrame(kis_flow)[["stck_bsop_date", "frgn_ntby_qty", "orgn_ntby_qty", "prsn_ntby_qty"]]
            df_flow.columns = ["일자", "외국인 순매수", "기관 순매수", "개인 순매수"]
            for col in ["외국인 순매수", "기관 순매수", "개인 순매수"]:
                df_flow[col] = pd.to_numeric(df_flow[col], errors="coerce").map(lambda x: f"{x:+,.0f}" if pd.notna(x) else "-")
            st.dataframe(df_flow, use_container_width=True, hide_index=True)
        else:
            inst_pct = f"{market_data['inst_held']*100:.1f}%" if market_data["inst_held"] else "집계 미제공"
            short_r = f"{market_data['short_ratio']:.2f}일" if market_data["short_ratio"] else "해당 없음"
            st.info(f"**기관 보유 비중:** {inst_pct}  |  **공매도 커버 일수:** {short_r}\n\n국내 종목은 KIS OpenAPI 연동 시 일별 외국인·기관 순매수 표가 표시됩니다.")
    with c_r:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>수급 해석 포인트</div><div style='font-size:0.9rem; line-height:1.65; color:#1e293b; margin-top:8px;'>{flow_detail}</div></div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

with tab3:
    st.markdown('<div class="sub-card"><strong style="font-size:1.05rem;">🌐 해외 주요 기관(IB) 심층 리포트 분석</strong></div>', unsafe_allow_html=True)
    if market_data["target_mean"]:
        ib1, ib2, ib3 = st.columns(3)
        t_mean = market_data["target_mean"]
        upside = ((t_mean / market_data["price"]) - 1) * 100
        with ib1:
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>평균 목표주가</div><div class='stat-tile-val'>{t_mean:{fmt}}{unit}</div><div class='stat-tile-sub'>현재가 대비 여력 {upside:+.1f}%</div><div class='stat-tile-guide'>애널리스트 컨센서스 기준 기대 수익·조정 여력</div></div>", unsafe_allow_html=True)
        with ib2:
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>컨센서스 투자의견</div><div class='stat-tile-val'>{(market_data['rec_key'] or 'N/A').upper()}</div><div class='stat-tile-sub'>참여 기관 {market_data['analyst_count'] or 0}곳</div><div class='stat-tile-guide'>매수(Buy) 비중 및 기관 커버리지 두께 확인</div></div>", unsafe_allow_html=True)
        with ib3:
            hi_s = f"{market_data['target_high']:{fmt}}{unit}" if market_data["target_high"] else "-"
            lo_s = f"{market_data['target_low']:{fmt}}{unit}" if market_data["target_low"] else "-"
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>목표가 상단 / 하단</div><div class='stat-tile-val'>{hi_s}</div><div class='stat-tile-sub'>하단 {lo_s}</div><div class='stat-tile-guide'>낙관적 리레이팅 상단과 보수적 하단 밴드</div></div>", unsafe_allow_html=True)
        st.write("")
    elif ai_report and ai_report.get("ib_target_summary"):
        st.info(f"**📌 IB 목표가 요약:** {ai_report['ib_target_summary']}")

    ib_shift = (ai_report or {}).get("ib_rating_shift", "")
    ib_val = (ai_report or {}).get("ib_valuation_driver", "")
    ib_watch = (ai_report or {}).get("ib_watchlist", "")

    if ib_shift or ib_val or ib_watch:
        d1, d2, d3 = st.columns(3)
        with d1:
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>투자의견 · 목표가 변화</div><div style='font-size:0.89rem; line-height:1.6; color:#1e293b; margin-top:8px;'>{ib_shift}</div></div>", unsafe_allow_html=True)
        with d2:
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>밸류에이션 · 실적 논거</div><div style='font-size:0.89rem; line-height:1.6; color:#1e293b; margin-top:8px;'>{ib_val}</div></div>", unsafe_allow_html=True)
        with d3:
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>기관 체크포인트</div><div style='font-size:0.89rem; line-height:1.6; color:#1e293b; margin-top:8px;'>{ib_watch}</div></div>", unsafe_allow_html=True)
    else:
        st.info("상단 **AI 심층 리포트** 버튼을 누르면 해외 IB의 투자의견 변화, 밸류에이션 논거, 기관 체크포인트가 상세히 생성됩니다.")
    st.markdown("</div>", unsafe_allow_html=True)

with tab4:
    st.markdown('<div class="sub-card"><strong style="font-size:1.05rem;">📐 거시(Macro) · 미시(Micro) 핵심 지표 및 해석 가이드</strong></div>', unsafe_allow_html=True)

    def _badge_html(label: str, tone: str = "neutral") -> str:
        palette = {
            "pos": ("#dcfce7", "#15803d"),
            "neg": ("#fee2e2", "#b91c1c"),
            "warn": ("#fef3c7", "#b45309"),
            "neutral": ("#e0e7ff", "#3730a3"),
        }
        bg, fg = palette.get(tone, palette["neutral"])
        return (
            f"<span style='display:inline-block; background:{bg}; color:{fg}; "
            f"font-size:0.72rem; font-weight:700; padding:2px 8px; border-radius:999px; "
            f"margin-left:6px; vertical-align:middle;'>{label}</span>"
        )

    sec_name = market_data["sector"]
    room_txt = (
        f"컨센서스 목표가 기준 추가 상승 여력 약 {upside_pct:+.1f}%"
        if upside_pct is not None
        else f"단기 저항선({tech['sell_1']:{fmt}}{unit}) 및 상단 밴드({tech['bb_upper']:{fmt}}{unit}) 돌파 여부가 관건"
    )

    if per_val is None:
        per_str, per_badge = "-", _badge_html("데이터 없음", "warn")
        per_guide = f"<b>{sec_name} 내 위치·여력:</b> 이익 배수 미집계. 실적 안정성과 {room_txt}을 함께 확인하세요."
    elif per_val <= 12:
        per_str, per_badge = f"{per_val:.2f}배", _badge_html("저평가 매력", "pos")
        per_guide = f"<b>저평가·여력:</b> {sec_name} 내 이익 대비 부담이 낮은 구간입니다. 실적 유지 시 멀티플 리레이팅 및 {room_txt} 기대."
    elif per_val <= 25:
        per_str, per_badge = f"{per_val:.2f}배", _badge_html("적정·중립", "neutral")
        per_guide = f"<b>적정·여력:</b> {sec_name} 평균 수준에 가까운 균형 구간으로, 추가 상승 여력은 이익 성장률에 달려 있습니다({room_txt})."
    else:
        per_str, per_badge = f"{per_val:.2f}배", _badge_html("고배수·성장 기대", "warn")
        per_guide = f"<b>고평가 경계·여력:</b> {sec_name} 대비 성장 기대가 선반영된 높은 배수입니다. 실적 둔화 시 밸류에이션 압축 주의({room_txt})."

    if pbr_val is None:
        pbr_str, pbr_badge = "-", _badge_html("데이터 없음", "warn")
        pbr_guide = f"<b>{sec_name} 내 위치·여력:</b> 순자산 배수 미집계. ROE와 {room_txt}을 함께 보세요."
    elif pbr_val < 1.0:
        pbr_str, pbr_badge = f"{pbr_val:.2f}배", _badge_html("장부가 하회·저평가", "pos")
        pbr_guide = f"<b>저평가·여력:</b> 청산·장부가치 아래 거래되는 {sec_name} 저PBR 구간으로, ROE 개선 시 하방 지지와 1배 복귀 여력이 있습니다."
    elif pbr_val <= 2.5:
        pbr_str, pbr_badge = f"{pbr_val:.2f}배", _badge_html("보통·균형", "neutral")
        pbr_guide = f"<b>보통·여력:</b> {sec_name} 내 무난한 자산가치 수준이며, 자본효율성(ROE) 개선 여부에 따라 추가 상승 여지가 열립니다."
    else:
        pbr_str, pbr_badge = f"{pbr_val:.2f}배", _badge_html("고PBR·프리미엄", "warn")
        pbr_guide = f"<b>고평가·프리미엄:</b> {sec_name} 내 고ROE·브랜드 프리미엄이 반영된 높은 수준으로, 마진 방어력이 유지되어야 추가 상승이 가능합니다."

    z_val = tech["z_score"]
    if z_val <= -1.5:
        z_badge = _badge_html("과매도·반등 후보", "pos")
    elif z_val >= 1.5:
        z_badge = _badge_html("단기 과열 경계", "neg")
    else:
        z_badge = _badge_html("평균 회귀 구간", "neutral")

    srsi_val = tech["stoch_rsi"]
    if srsi_val <= 20:
        srsi_badge = _badge_html("침체·저점 탐색", "pos")
    elif srsi_val >= 80:
        srsi_badge = _badge_html("과열·속도 조절", "neg")
    else:
        srsi_badge = _badge_html("중립·모멘텀 확인", "neutral")

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(f"""
        <div class='stat-tile'>
            <div class='stat-tile-lbl'>PER (주가수익비율){per_badge}</div>
            <div class='stat-tile-val'>{per_str}</div>
            <div class='stat-tile-sub'>현재 이익 대비 주가 배수</div>
            <div class='stat-tile-guide'>{per_guide}</div>
        </div>
        """, unsafe_allow_html=True)
    with m2:
        st.markdown(f"""
        <div class='stat-tile'>
            <div class='stat-tile-lbl'>PBR (주가순자산비율){pbr_badge}</div>
            <div class='stat-tile-val'>{pbr_str}</div>
            <div class='stat-tile-sub'>장부가치 대비 주가 수준</div>
            <div class='stat-tile-guide'>{pbr_guide}</div>
        </div>
        """, unsafe_allow_html=True)
    with m3:
        st.markdown(f"""
        <div class='stat-tile'>
            <div class='stat-tile-lbl'>Z-Score (20일 종가){z_badge}</div>
            <div class='stat-tile-val'>{z_val:+.2f}σ</div>
            <div class='stat-tile-sub'>20일 평균 대비 표준편차 위치</div>
            <div class='stat-tile-guide'><b>해석:</b> -1.5σ 이하는 과매도 반등 후보, +1.5σ 이상은 단기 과열·차익실현 압력 구간입니다.</div>
        </div>
        """, unsafe_allow_html=True)
    with m4:
        st.markdown(f"""
        <div class='stat-tile'>
            <div class='stat-tile-lbl'>StochRSI (14, 3, 14){srsi_badge}</div>
            <div class='stat-tile-val'>{srsi_val:.1f}</div>
            <div class='stat-tile-sub'>0~100 모멘텀 과열/침체 지표</div>
            <div class='stat-tile-guide'><b>해석:</b> 20 이하 침체권에서 반등 전환, 80 이상 과열권에서 상승 탄력 둔화를 점검합니다.</div>
        </div>
        """, unsafe_allow_html=True)

    st.write("")

    if usdkrw is None:
        fx_str, fx_badge = "-", _badge_html("조회 대기", "neutral")
    elif usdkrw >= 1400:
        fx_str, fx_badge = f"{usdkrw:,.2f}원", _badge_html("고환율 부담·수출 우위", "warn")
    elif usdkrw >= 1330:
        fx_str, fx_badge = f"{usdkrw:,.2f}원", _badge_html("중립·변동성 주시", "neutral")
    else:
        fx_str, fx_badge = f"{usdkrw:,.2f}원", _badge_html("환율 안정·수급 우호", "pos")

    gap20 = (market_data["price"] / market_data["ma20"] - 1) * 100
    ma20_badge = _badge_html("20일선 상회·지지", "pos") if gap20 >= 0 else _badge_html("20일선 하회·저항", "neg")

    gap60 = (market_data["price"] / market_data["ma60"] - 1) * 100
    ma60_badge = _badge_html("중기 상승 추세", "pos") if gap60 >= 0 else _badge_html("중기 조정·회복 필요", "neg")

    if market_data["is_kr"] and eps_val:
        sub_val = f"{int(float(eps_val)):,}원"
        sub_lbl = "EPS (주당순이익)"
        sub_badge = _badge_html("이익 체력 확인", "neutral")
        sub_gd = f"<b>{sec_name} 내 위치·여력:</b> 한 주당 순이익 수준으로, 이익 증가세 확인 시 {room_txt}."
    elif market_data.get("op_margin"):
        opm_pct = market_data["op_margin"] * 100
        sub_val = f"{opm_pct:.1f}%"
        sub_lbl = "영업이익률 (OPM)"
        if opm_pct >= 15:
            sub_badge = _badge_html("고수익·우량 마진", "pos")
        elif opm_pct >= 5:
            sub_badge = _badge_html("보통 마진", "neutral")
        else:
            sub_badge = _badge_html("저마진·원가 압박", "warn")
        sub_gd = f"<b>{sec_name} 내 위치·여력:</b> 매출 대비 영업이익률로, 마진 방어력이 강할수록 {room_txt}."
    else:
        high_pos_pct = (market_data["price"] / market_data["high_52w"] - 1) * 100 if market_data["high_52w"] else 0.0
        sub_val = f"{market_data['high_52w']:{fmt}}{unit}"
        sub_lbl = "52주 최고가"
        if high_pos_pct >= -5:
            sub_badge = _badge_html("고점 근접·돌파/차익", "warn")
        elif high_pos_pct <= -25:
            sub_badge = _badge_html("고점 대비 깊은 조정", "neutral")
        else:
            sub_badge = _badge_html("연간 레인지 중간", "neutral")
        sub_gd = f"<b>{sec_name} 내 위치·여력:</b> 52주 고점 대비 {high_pos_pct:+.1f}% 위치(저점 {market_data['low_52w']:{fmt}}{unit})이며, {room_txt}."

    m5, m6, m7, m8 = st.columns(4)
    with m5:
        st.markdown(f"""
        <div class='stat-tile'>
            <div class='stat-tile-lbl'>USD / KRW 환율{fx_badge}</div>
            <div class='stat-tile-val'>{fx_str}</div>
            <div class='stat-tile-sub'>외국인 수급·환차익 변수</div>
            <div class='stat-tile-guide'><b>해석:</b> 원화 약세 시 외국인 수급 부담이 생길 수 있으나 수출주 원화 환산 매출에는 유리할 수 있습니다.</div>
        </div>
        """, unsafe_allow_html=True)
    with m6:
        st.markdown(f"""
        <div class='stat-tile'>
            <div class='stat-tile-lbl'>20일 이평선 & 이격{ma20_badge}</div>
            <div class='stat-tile-val'>{market_data['ma20']:{fmt}}{unit}</div>
            <div class='stat-tile-sub'>현재가 이격도 {gap20:+.2f}%</div>
            <div class='stat-tile-guide'><b>해석:</b> 단기(약 1개월) 추세선으로, 지지선 안착 여부와 단기 과열·눌림목 위치를 가늠합니다.</div>
        </div>
        """, unsafe_allow_html=True)
    with m7:
        st.markdown(f"""
        <div class='stat-tile'>
            <div class='stat-tile-lbl'>60일 이평선 & 이격{ma60_badge}</div>
            <div class='stat-tile-val'>{market_data['ma60']:{fmt}}{unit}</div>
            <div class='stat-tile-sub'>현재가 이격도 {gap60:+.2f}%</div>
            <div class='stat-tile-guide'><b>해석:</b> 중기(약 3개월) 추세선으로, 중기 방향성과 핵심 리스크 관리 기준선을 잡을 때 봅니다.</div>
        </div>
        """, unsafe_allow_html=True)
    with m8:
        st.markdown(f"""
        <div class='stat-tile'>
            <div class='stat-tile-lbl'>{sub_lbl}{sub_badge}</div>
            <div class='stat-tile-val'>{sub_val}</div>
            <div class='stat-tile-sub'>52주 범위 {market_data['low_52w']:{fmt}} ~ {market_data['high_52w']:{fmt}}</div>
            <div class='stat-tile-guide'>{sub_gd}</div>
        </div>
        """, unsafe_allow_html=True)

    st.write("")
    st.plotly_chart(build_price_chart(market_data), use_container_width=True)
    macro_txt = (ai_report or {}).get("macro_micro", "")
    if macro_txt:
        st.markdown(f"<div style='font-size:0.92rem; line-height:1.65; color:#1e293b; margin-top:8px;'><strong>📌 거시·미시 종합 코멘트:</strong> {macro_txt}</div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

with tab5:
    n1, n2 = st.columns(2)
    with n1:
        pos_items = (ai_report or {}).get("positive_news") or market_data["headlines"][:4]
        li_pos = "".join(f"<li style='margin-bottom:8px;'>{x}</li>" for x in pos_items)
        st.markdown(f"""
        <div class="thesis-pos" style="padding:18px 20px;">
            <div style="font-weight:800; color:#15803d; margin-bottom:10px;">🟢 긍정적 뉴스 (호재 · 촉매)</div>
            <ul style="margin:0; padding-left:18px; color:#0f172a; font-size:0.9rem;">{li_pos}</ul>
        </div>
        """, unsafe_allow_html=True)
    with n2:
        neg_items = (ai_report or {}).get("negative_news") or ["상단 [AI 심층 리포트] 버튼을 누르면 수집된 뉴스를 호재/악재로 분류합니다."]
        li_neg = "".join(f"<li style='margin-bottom:8px;'>{x}</li>" for x in neg_items)
        st.markdown(f"""
        <div class="thesis-neg" style="padding:18px 20px;">
            <div style="font-weight:800; color:#b91c1c; margin-bottom:10px;">🔴 부정적 뉴스 (경계 · 리스크)</div>
            <ul style="margin:0; padding-left:18px; color:#0f172a; font-size:0.9rem;">{li_neg}</ul>
        </div>
        """, unsafe_allow_html=True)

with tab6:
    st.markdown(f"""
    <div class="sub-card">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
            <div>
                <span class="tag-chip">TECHNICAL LEVELS</span>
                <strong style="font-size:1.05rem;">기술적 매수 · 매도 포인트 ({tech['signal_title']})</strong>
            </div>
            <span class="tag-chip tag-gray">Z-Score {tech['z_score']:+.2f} · StochRSI {tech['stoch_rsi']:.1f}</span>
        </div>
        <div style="font-size:0.88rem; color:#475569; margin-bottom:14px;">{tech['signal_desc']}</div>
    """, unsafe_allow_html=True)

    t_b1, t_b2, t_b3, t_s1, t_s2, t_stop = st.columns(6)
    with t_b1:
        st.metric("1차 매수 (30%)", f"{tech['buy_1']:{fmt}}{unit}", "단기 지지/하단")
    with t_b2:
        st.metric("2차 매수 (35%)", f"{tech['buy_2']:{fmt}}{unit}", "20일선/밴드 하단")
    with t_b3:
        st.metric("3차 매수 (35%)", f"{tech['buy_3']:{fmt}}{unit}", "60일선/심층 지지")
    with t_s1:
        st.metric("1차 매도·익절", f"{tech['sell_1']:{fmt}}{unit}", "중심선/단기 저항")
    with t_s2:
        st.metric("2차 매도·익절", f"{tech['sell_2']:{fmt}}{unit}", "볼린저 상단 접근")
    with t_stop:
        st.metric("손절·관망 기준", f"{tech['stop_ref']:{fmt}}{unit}", "지지 이탈 시 점검")

    st.markdown("</div>", unsafe_allow_html=True)

    sc = (ai_report or {}).get("scenarios", {})
    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(f"<div class='thesis-pos' style='height:100%; padding:18px;'><div style='font-weight:800; color:#15803d; margin-bottom:8px;'>▲ 강세 시나리오 (BULL)</div><div style='font-size:0.9rem; line-height:1.6;'>{sc.get('bull', '외국인 순매수 유입 및 실적 가이던스 상향 시 상단 돌파')}</div></div>", unsafe_allow_html=True)
    with s2:
        st.markdown(f"<div class='stat-tile' style='height:100%; background:#eff6ff; border-color:#bfdbfe; padding:18px;'><div style='font-weight:800; color:#1d4ed8; margin-bottom:8px;'>■ 기본 시나리오 (BASE)</div><div style='font-size:0.9rem; line-height:1.6; color:#0f172a;'>{sc.get('base', '환율·수급 소화 과정 속 주요 이평선 중심 분할 매집 대응')}</div></div>", unsafe_allow_html=True)
    with s3:
        st.markdown(f"<div class='thesis-neg' style='height:100%; padding:18px;'><div style='font-weight:800; color:#b91c1c; margin-bottom:8px;'>▼ 약세 시나리오 (BEAR)</div><div style='font-size:0.9rem; line-height:1.6;'>{sc.get('bear', '외국인 매도 확대 및 핵심 지지선 이탈 시 비중 축소')}</div></div>", unsafe_allow_html=True)
