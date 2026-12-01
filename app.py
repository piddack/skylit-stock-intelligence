import os
import re
import json
import xml.etree.ElementTree as ET
import requests
import pandas as pd
import yfinance as yf
import streamlit as st
from datetime import datetime
from urllib.parse import quote
from google import genai
from google.genai import types

st.set_page_config(
    page_title="Skylit Stock Intelligence",
    page_icon="📊",
    layout="wide"
)

def get_secret_or_env(key_name: str) -> str:
    """Streamlit Secrets -> 환경변수 순서로 API 키 조회"""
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
    "기아": "000270.KS",
    "naver": "035420.KS",
    "네이버": "035420.KS",
    "카카오": "035720.KS",
    "lg에너지솔루션": "373220.KS",
    "셀트리온": "068270.KS",
    "kb금융": "105560.KS",
    "신한지주": "055550.KS",
    "kodex 200타겟위클리커버드콜": "498400.KS",
}

def resolve_ticker(raw_input: str) -> str:
    q = raw_input.strip()
    low = q.lower()
    if low in KR_NAME_MAP:
        return KR_NAME_MAP[low]
    if q.isdigit() and len(q) == 6:
        return f"{q}.KS"
    return q.upper()

def fetch_korean_news_rss(query: str, limit: int = 8):
    """구글 뉴스 한국어 RSS에서 최신 기사 제목 수집"""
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

    ma20 = float(close.tail(20).mean())
    ma60 = float(close.tail(60).mean())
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

    return {
        "ticker": ticker,
        "is_kr": is_kr,
        "name": display_query if is_kr else (info.get("shortName") or info.get("longName") or ticker),
        "currency": "KRW" if is_kr else (info.get("currency") or "USD"),
        "price": curr_price,
        "chg": chg,
        "chg_pct": chg_pct,
        "ma20": ma20,
        "ma60": ma60,
        "high_52w": high_52w,
        "low_52w": low_52w,
        "volume": int(hist["Volume"].iloc[-1]),
        "per": info.get("trailingPE"),
        "forward_per": info.get("forwardPE"),
        "pbr": info.get("priceToBook"),
        "roe": info.get("returnOnEquity"),
        "op_margin": info.get("operatingMargins"),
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
    }

@st.cache_data(ttl=180)
def fetch_kis_full_data(ticker: str, app_key: str, app_secret: str):
    """한국투자증권 OpenAPI로 국내
