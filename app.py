import os
import re
import json
import xml.etree.ElementTree as ET
import requests
import numpy as np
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

STOCK_NAME_MAP = {
    # 국내 주요 종목 & ETF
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
    # 미국 주요 종목 & ETF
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

@st.cache_data(ttl=86400)
def resolve_ticker(raw_input: str, gemini_key: str = "") -> str:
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

    # 1차 자동 검색: Yahoo Finance Search API
    try:
        search_url = f"https://query2.finance.yahoo.com/v1/finance/search?q={quote(q)}&quotesCount=5&newsCount=0"
        res = requests.get(search_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=4).json()
        quotes = res.get("quotes", [])
        if quotes:
            return quotes[0]["symbol"]
    except Exception:
        pass

    # 2차 자동 검색: Gemini API로 어떤 한글 종목명이든 정확한 야후 파이낸스 티커 변환
    if gemini_key:
        try:
            client = genai.Client(api_key=gemini_key, http_options={"api_version": "v1beta"})
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"한국 투자자가 검색한 종목명 '{q}'의 Yahoo Finance 티커 심볼 하나만 정확히 출력해 줘. 예: 아마존->AMZN, 삼성전자->005930.KS, 에코프로->086520.KQ. 다른 말이나 설명 없이 티커 문자열만 출력해.",
                config=types.GenerateContentConfig(temperature=0.0),
            )
            cand = (resp.text or "").strip().split()[0].strip("`'\".,")
            if re.fullmatch(r"[A-Za-z0-9.\-^=]+", cand):
                return cand.upper()
        except Exception:
            pass

    return q.upper()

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

@st.cache_data(ttl=600)
def fetch_global_flows():
    rows = []
    all_map = {**SECTOR_ETFS, **REGION_ETFS}
    for sym, label in all_map.items():
        grp = "업종(Sector)" if sym in SECTOR_ETFS else "지역(Region)"
        try:
            h = yf.Ticker(sym).history(period="4mo")
            if h.empty or len(h) < 22:
                continue
            cl = h["Close"]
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
        except Exception:
            continue

    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(by="_sort", ascending=False).drop(columns=["_sort"])

def fetch_korean_news_rss(query: str, limit: int = 8):
    try:
        url = f"https://news.google.com/rss/search?q={quote(query)}&hl=ko&gl=KR&ceid=KR:ko"
        res = requests.get(url, timeout=5)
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

    fx_hist = yf.Ticker("USDKRW=X").history(period="5d")
    usdkrw = float(fx_hist["Close"].iloc[-1]) if not fx_hist.empty else None

    is_kr = ticker.endswith((".KS", ".KQ"))
    search_kw = display_query if is_kr else f"{ticker} stock"
    kr_headlines = fetch_korean_news_rss(search_kw, limit=8)

    raw_news = tk.news or []
    en_headlines = []
    for item in raw_news[:6]:
        content = item.get("content") or item
        title = content.get("title") or item.get("title")
        if title:
            en_headlines.append(title)

    headlines = (kr_headlines + en_headlines) if is_kr else (en_headlines + kr_headlines)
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
        "target_mean": info.get("targetMeanPrice"),
        "target_high": info.get("targetHighPrice"),
        "target_low": info.get("targetLowPrice"),
        "rec_key": info.get("recommendationKey"),
        "analyst_count": info.get("numberOfAnalystOpinions"),
        "inst_held": info.get("heldPercentInstitutions"),
        "short_ratio": info.get("shortRatio"),
        "hist": hist,
        "usdkrw": usdkrw,
        "headlines": headlines[:10],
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
            timeout=6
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
            headers=h_inv, params=params, timeout=6
        ).json()
        flow_list = res_inv.get("output", [])[:7]

        h_prc = {**common_headers, "tr_id": "FHKST01010100"}
        res_prc = requests.get(
            f"{base}/uapi/domestic-stock/v1/quotations/inquire-price",
            headers=h_prc, params=params, timeout=6
        ).json()
        price_out = res_prc.get("output", {})

        return flow_list, price_out, None
    except Exception as e:
        return None, None, f"한투 API 통신 오류: {e}"

@st.cache_data(ttl=600)
def generate_ai_deep_dive(ticker: str, name: str, price: float, currency: str, chg_pct: float,
                          per, pbr, usdkrw, tech: dict, headlines: tuple, horizon: str, gemini_key: str):
    gemini_key = (gemini_key or "").strip()
    if not gemini_key:
        return None, "Gemini API Key가 입력되지 않았습니다."

    try:
        client = genai.Client(
            api_key=gemini_key,
            http_options={"api_version": "v1beta"}
        )
        prompt = f"""
        오늘 날짜({datetime.now().strftime('%Y-%m-%d')}) 기준으로 '{name} ({ticker})' 종목을 분석해 줘. 투자 시계는 '{horizon}'이다.
        [시장 & 기술적 데이터]
        - 현재가: {price:,.2f} {currency} (전일비 {chg_pct:+.2f}%)
        - PER: {per}, PBR: {pbr}, 원/달러 환율: {usdkrw}
        - Z-Score(20일): {tech.get('z_score'):.2f}, StochRSI(14,3,14): {tech.get('stoch_rsi'):.1f}
        - 볼린저밴드(20,2): 하단 {tech.get('bb_lower'):,.2f} / 중심 {tech.get('bb_mid'):,.2f} / 상단 {tech.get('bb_upper'):,.2f}
        - 최근 수집 뉴스: {list(headlines)}

        구글 검색을 활용해 최신 증권사/해외 IB 목표주가 컨센서스, 그리고 최근 외국인이 미국 및 해외 주식시장(지역·업종별 ETF/펀드 흐름)에서 어느 업종·지역에 돈을 넣고 빼는지까지 반영해 줘.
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
          "flow_badge": "외국인 수급·업종 로테이션 핵심 요약",
          "foreign_flow_detail": "종목 외국인·기관 수급뿐 아니라, 최근 외국인이 미국·해외 주식시장에서 어느 업종(테크·금융·헬스케어·에너지·산업재 등)과 지역에 자금을 넣고 빼는지까지 상세 해설 (4문장)",
          "ib_target_summary": "주요 해외 IB 및 증권사 평균 목표가 및 투자의견 요약",
          "ib_analysis": "해외 주요 IB의 최근 투자의견·목표가 변화 및 글로벌 자금 이동 맥락에서의 밸류에이션 핵심 쟁점 (3~4문장)",
          "macro_micro": "거시 환경(금리·환율·업황)과 기업 펀더멘털 요약 (3~4문장)",
          "positive_news": ["긍정적 촉매 1", "긍정적 촉매 2", "긍정적 촉매 3"],
          "negative_news": ["부정적 리스크 1", "부정적 리스크 2", "부정적 리스크 3"],
          "scenarios": {{
            "bull": "강세 시나리오 조건 및 목표 구간",
            "base": "기본 시나리오 조건 및 대응 전략",
            "bear": "약세 시나리오 및 리스크 관리 기준"
          }}
        }}
        """
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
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
        return None, f"Gemini API 호출 오류: {e}"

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
        hovertemplate=f"%{{x|%Y-%m-%d}}<br>종가: %{{y:{fmt}}} {data['currency']}<extra></extra>"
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

st.markdown(f"""
<div class="top-nav">
    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
        <span class="brand-title">📊 Skylit Stock Intelligence</span>
        <span class="live-pill">● LIVE QUANT & FLOW</span>
        <span style="font-size:0.78rem; color:#94a3b8;">외국인·글로벌 업종 수급 · 해외 IB · 기술적 매수/매도 밴드 · 3대 시나리오</span>
    </div>
    <div class="meta-pill">기준: {datetime.now().strftime('%Y-%m-%d %H:%M')} (KST)</div>
</div>
""", unsafe_allow_html=True)

s1, s2, s3 = st.columns([3.4, 1.4, 1.0])
with s1:
    user_query = st.text_input("종목 검색", value="삼성전자", label_visibility="collapsed", placeholder="한글 종목명 또는 티커 입력 (예: 삼성전자, 아마존, 엔비디아, NVDA, 005380)")
with s2:
    horizon = st.selectbox("투자 시계", ["단기 (1~4주)", "중기 (1~6개월)", "장기 (1년+)"], label_visibility="collapsed")
with s3:
    st.button("실시간 분석 실행", type="primary", use_container_width=True)

ticker = resolve_ticker(user_query, gemini_key)
with st.spinner(f"{user_query} ({ticker}) 시세·기술적 타점·글로벌 수급 분석 중..."):
    market_data = fetch_real_market_data(ticker, user_query.strip())
    if not market_data:
        st.error(f"'{user_query}'({ticker}) 데이터를 찾지 못했습니다. 정확한 종목명 또는 영문 티커(예: AMZN, NVDA, 005930)를 입력해 주세요.")
        st.stop()

    kis_flow, kis_price, kis_err = fetch_kis_full_data(market_data["ticker"], kis_key, kis_secret)
    per_val = float(kis_price["per"]) if (kis_price and kis_price.get("per")) else market_data["per"]
    pbr_val = float(kis_price["pbr"]) if (kis_price and kis_price.get("pbr")) else market_data["pbr"]
    eps_val = kis_price.get("eps") if kis_price else None
    bps_val = kis_price.get("bps") if kis_price else None
    frgn_rate = kis_price.get("hts_frgn_ehrt") if kis_price else None

    tech = market_data["tech"]
    ai_report, ai_err = generate_ai_deep_dive(
        market_data["ticker"], market_data["name"], market_data["price"], market_data["currency"],
        market_data["chg_pct"], per_val, pbr_val, market_data["usdkrw"],
        tech, tuple(market_data["headlines"]), horizon, gemini_key
    )
    df_global = fetch_global_flows()

if kis_err:
    st.warning(kis_err)
if ai_err and gemini_key:
    st.error(ai_err)

fmt = ",.0f" if market_data["currency"] == "KRW" else ",.2f"
unit = "원" if market_data["currency"] == "KRW" else f" {market_data['currency']}"
chg_cls = "chg-badge-pos" if market_data["chg"] >= 0 else "chg-badge-neg"

scores = (ai_report or {}).get("scores", {"flow": 75, "ib": 75, "macro": 70, "micro": 75})
total_score = int((ai_report or {}).get("total_score", 74))
stance_label = (ai_report or {}).get("stance_label", tech["signal_title"])
core_thesis = (ai_report or {}).get("core_thesis", tech["signal_desc"])
key_risk = (ai_report or {}).get("key_risk", f"Z-Score {tech['z_score']:+.2f}, StochRSI {tech['stoch_rsi']:.1f} 기준 핵심 지지/저항 이탈 여부에 유의하세요.")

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
        <div style="margin: 8px 0 18px 0;">
            <span class="price-big">{market_data['price']:{fmt}}{unit}</span>
            <span class="{chg_cls}">{market_data['chg']:+{fmt}}{unit} ({market_data['chg_pct']:+.2f}%)</span>
        </div>
    """, unsafe_allow_html=True)

    g1, g2, g3, g4 = st.columns(4)
    mini_items = [
        (g1, "외국인·수급", scores.get("flow", 75)),
        (g2, "해외IB 컨센", scores.get("ib", 75)),
        (g3, "거시(Macro)", scores.get("macro", 70)),
        (g4, "미시(Micro)", scores.get("micro", 75)),
    ]
    for col_box, lbl, sc in mini_items:
        sc_clamped = max(10, min(100, int(sc)))
        with col_box:
            st.markdown(f"""
            <div class="mini-score">
                <div class="mini-score-top"><span>{lbl}</span><span style="color:#4f46e5;">{sc_clamped}</span></div>
                <div class="mini-bar-bg"><div class="mini-bar-fill" style="width:{sc_clamped}%;"></div></div>
            </div>
            """, unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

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
                <div style="font-size:0.88rem; color:#1e293b; line-height:1.52;">{core_thesis}</div>
            </div>
            <div class="thesis-neg">
                <div style="font-size:0.82rem; font-weight:800; color:#b91c1c; margin-bottom:4px;">▼ 핵심 경계 리스크 (Key Risk)</div>
                <div style="font-size:0.88rem; color:#1e293b; line-height:1.52;">{key_risk}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

st.write("")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "1. 외국인·글로벌 업종 수급",
    "2. 해외 기관 분석 (Global IB)",
    "3. 거시·미시 & 주가 추이",
    "4. 최근 뉴스 (호재 vs 악재)",
    "5. 기술적 매수/매도 & 시나리오"
])

with tab1:
    flow_badge = (ai_report or {}).get("flow_badge", "외국인 수급·업종 순환 점검")
    st.markdown(f"""
    <div class="sub-card">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:14px;">
            <div>
                <span class="tag-chip">FLOW & ROTATION</span>
                <strong style="font-size:1.05rem;">종목 수급 + 미국·해외 외국인 업종/지역 자금 동향</strong>
            </div>
            <span class="tag-chip tag-gray">{flow_badge}</span>
        </div>
    """, unsafe_allow_html=True)

    c_l, c_r = st.columns([1.1, 1.3])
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
            st.info(f"**기관 보유 비중:** {inst_pct}  |  **공매도 커버 일수:** {short_r}")

    with c_r:
        flow_detail = (ai_report or {}).get("foreign_flow_detail", "Gemini API 키 연결 시 미국·해외 외국인 자금의 업종·지역 유출입 상세 해설이 표시됩니다.")
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>외국인 자금 & 업종 유출입 해설</div><div style='font-size:0.9rem; line-height:1.65; color:#1e293b; margin-top:8px;'>{flow_detail}</div></div>", unsafe_allow_html=True)

    st.write("")
    st.markdown("**🌍 미국 섹터 & 글로벌 지역 대표 ETF 자금 강도 (1개월 수익률 정렬)**")
    if not df_global.empty:
        st.dataframe(df_global, use_container_width=True, hide_index=True)
    else:
        st.caption("글로벌 ETF 지표를 불러오는 중입니다.")

    st.markdown("</div>", unsafe_allow_html=True)

with tab2:
    st.markdown('<div class="sub-card"><strong style="font-size:1.05rem;">🌐 해외 주요 기관(IB) & 월가 컨센서스 분석</strong></div>', unsafe_allow_html=True)
    if market_data["target_mean"]:
        ib1, ib2, ib3 = st.columns(3)
        t_mean = market_data["target_mean"]
        upside = ((t_mean / market_data["price"]) - 1) * 100
        with ib1:
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>평균 목표주가</div><div class='stat-tile-val'>{t_mean:{fmt}}{unit}</div><div class='stat-tile-sub'>상승 여력 {upside:+.1f}%</div></div>", unsafe_allow_html=True)
        with ib2:
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>컨센서스 투자의견</div><div class='stat-tile-val'>{(market_data['rec_key'] or 'N/A').upper()}</div><div class='stat-tile-sub'>참여 기관 {market_data['analyst_count'] or 0}곳</div></div>", unsafe_allow_html=True)
        with ib3:
            hi_s = f"{market_data['target_high']:{fmt}}{unit}" if market_data["target_high"] else "-"
            lo_s = f"{market_data['target_low']:{fmt}}{unit}" if market_data["target_low"] else "-"
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>목표가 상단 / 하단</div><div class='stat-tile-val'>{hi_s}</div><div class='stat-tile-sub'>하단 {lo_s}</div></div>", unsafe_allow_html=True)
        st.write("")
    elif ai_report and ai_report.get("ib_target_summary"):
        st.info(f"**📌 컨센서스 요약:** {ai_report['ib_target_summary']}")

    ib_txt = (ai_report or {}).get("ib_analysis", "Gemini API 키 연결 시 글로벌 IB 리포트 핵심 요약이 표시됩니다.")
    st.markdown(f"<div class='sub-card' style='line-height:1.65; color:#1e293b;'>{ib_txt}</div>", unsafe_allow_html=True)

with tab3:
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>PER / PBR</div><div class='stat-tile-val'>{per_val:.1f}배 / {pbr_val:.2f}배</div><div class='stat-tile-sub'>밸류에이션 지표</div></div>" if (per_val and pbr_val) else "<div class='stat-tile'><div class='stat-tile-lbl'>PER / PBR</div><div class='stat-tile-val'>-</div></div>", unsafe_allow_html=True)
    with m2:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>Z-Score (20일) / StochRSI</div><div class='stat-tile-val'>{tech['z_score']:+.2f}σ / {tech['stoch_rsi']:.1f}</div><div class='stat-tile-sub'>변동성·오실레이터 위치</div></div>", unsafe_allow_html=True)
    with m3:
        fx_val = f"{market_data['usdkrw']:,.2f}원" if market_data["usdkrw"] else "-"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>USD / KRW 환율</div><div class='stat-tile-val'>{fx_val}</div><div class='stat-tile-sub'>20일선 {market_data['ma20']:{fmt}}{unit}</div></div>", unsafe_allow_html=True)
    with m4:
        sub_m4 = f"EPS {int(float(eps_val)):,}원" if (market_data["is_kr"] and eps_val) else f"52주 최고 {market_data['high_52w']:{fmt}}{unit}"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>52주 최저</div><div class='stat-tile-val'>{market_data['low_52w']:{fmt}}{unit}</div><div class='stat-tile-sub'>{sub_m4}</div></div>", unsafe_allow_html=True)

    st.write("")
    st.markdown('<div class="sub-card">', unsafe_allow_html=True)
    st.plotly_chart(build_price_chart(market_data), use_container_width=True)
    macro_txt = (ai_report or {}).get("macro_micro", "")
    if macro_txt:
        st.markdown(f"<div style='font-size:0.92rem; line-height:1.65; color:#1e293b; margin-top:8px;'>{macro_txt}</div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

with tab4:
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
        neg_items = (ai_report or {}).get("negative_news") or ["Gemini API 키 연결 시 수집된 뉴스를 부정 리스크 항목으로 자동 분류합니다."]
        li_neg = "".join(f"<li style='margin-bottom:8px;'>{x}</li>" for x in neg_items)
        st.markdown(f"""
        <div class="thesis-neg" style="padding:18px 20px;">
            <div style="font-weight:800; color:#b91c1c; margin-bottom:10px;">🔴 부정적 뉴스 (경계 · 리스크)</div>
            <ul style="margin:0; padding-left:18px; color:#0f172a; font-size:0.9rem;">{li_neg}</ul>
        </div>
        """, unsafe_allow_html=True)

with tab5:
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
