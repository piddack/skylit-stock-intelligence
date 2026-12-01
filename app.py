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
    page_title="Skylit Terminal · Stock Intelligence",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- 커스텀 퀀트 터미널 CSS ---
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    .stApp {
        background: radial-gradient(circle at top right, #111c33 0%, #090d16 55%, #070a10 100%);
        color: #e6edf7;
    }

    /* 사이드바 스타일 */
    section[data-testid="stSidebar"] {
        background-color: #0d1321;
        border-right: 1px solid rgba(148, 163, 184, 0.14);
    }

    /* 상단 헤더 배너 */
    .terminal-header {
        background: linear-gradient(135deg, rgba(20, 31, 56, 0.92), rgba(13, 20, 36, 0.92));
        border: 1px solid rgba(99, 179, 237, 0.22);
        border-radius: 16px;
        padding: 20px 24px;
        margin-bottom: 18px;
        box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
    }
    .terminal-title {
        font-size: 1.55rem;
        font-weight: 700;
        letter-spacing: -0.02em;
        color: #f8fafc;
        margin: 0;
    }
    .terminal-sub {
        font-size: 0.85rem;
        color: #94a3b8;
        margin-top: 4px;
        font-family: 'JetBrains Mono', monospace;
    }
    .badge-live {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(16, 185, 129, 0.14);
        color: #34d399;
        border: 1px solid rgba(52, 211, 153, 0.35);
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 600;
    }

    /* KPI 카드 */
    .kpi-card {
        background: rgba(17, 25, 43, 0.82);
        border: 1px solid rgba(148, 163, 184, 0.16);
        border-radius: 14px;
        padding: 16px 18px;
        transition: border-color 0.2s ease, transform 0.2s ease;
        height: 100%;
    }
    .kpi-card:hover {
        border-color: rgba(96, 165, 250, 0.45);
        transform: translateY(-1px);
    }
    .kpi-label {
        font-size: 0.78rem;
        color: #94a3b8;
        font-weight: 500;
        margin-bottom: 6px;
    }
    .kpi-value {
        font-size: 1.38rem;
        font-weight: 700;
        color: #f8fafc;
        font-family: 'JetBrains Mono', monospace;
        letter-spacing: -0.02em;
    }
    .kpi-delta-pos {
        font-size: 0.8rem;
        color: #34d399;
        font-weight: 600;
        margin-top: 6px;
        font-family: 'JetBrains Mono', monospace;
    }
    .kpi-delta-neg {
        font-size: 0.8rem;
        color: #f87171;
        font-weight: 600;
        margin-top: 6px;
        font-family: 'JetBrains Mono', monospace;
    }
    .kpi-delta-neu {
        font-size: 0.8rem;
        color: #94a3b8;
        margin-top: 6px;
    }

    /* 섹션 헤더 */
    .sec-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin: 26px 0 12px 0;
        padding-bottom: 8px;
        border-bottom: 1px solid rgba(148, 163, 184, 0.16);
    }
    .sec-title {
        font-size: 1.08rem;
        font-weight: 700;
        color: #f1f5f9;
        letter-spacing: -0.01em;
    }

    /* 인사이트 / 뉴스 카드 */
    .panel-box {
        background: rgba(17, 25, 43, 0.78);
        border: 1px solid rgba(148, 163, 184, 0.15);
        border-radius: 14px;
        padding: 18px 20px;
        line-height: 1.62;
        color: #dbe4f0;
        font-size: 0.92rem;
    }
    .news-pos-card {
        background: rgba(16, 185, 129, 0.08);
        border: 1px solid rgba(52, 211, 153, 0.25);
        border-radius: 14px;
        padding: 16px 18px;
    }
    .news-neg-card {
        background: rgba(239, 68, 68, 0.08);
        border: 1px solid rgba(248, 113, 113, 0.25);
        border-radius: 14px;
        padding: 16px 18px;
    }
    .scen-bull {
        background: linear-gradient(180deg, rgba(16, 185, 129, 0.14), rgba(15, 23, 42, 0.85));
        border: 1px solid rgba(52, 211, 153, 0.35);
        border-radius: 14px;
        padding: 16px 18px;
        height: 100%;
    }
    .scen-base {
        background: linear-gradient(180deg, rgba(59, 130, 246, 0.14), rgba(15, 23, 42, 0.85));
        border: 1px solid rgba(96, 165, 250, 0.35);
        border-radius: 14px;
        padding: 16px 18px;
        height: 100%;
    }
    .scen-bear {
        background: linear-gradient(180deg, rgba(245, 158, 11, 0.14), rgba(15, 23, 42, 0.85));
        border: 1px solid rgba(251, 191, 36, 0.35);
        border-radius: 14px;
        padding: 16px 18px;
        height: 100%;
    }

    /* 52주 레인지 바 */
    .range-track {
        width: 100%;
        height: 7px;
        background: rgba(148, 163, 184, 0.22);
        border-radius: 999px;
        position: relative;
        margin: 10px 0 6px 0;
    }
    .range-fill {
        height: 100%;
        background: linear-gradient(90deg, #38bdf8, #34d399);
        border-radius: 999px;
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

def kpi_card(label: str, value: str, delta: str = "", mode: str = "neu"):
    delta_cls = {
        "pos": "kpi-delta-pos",
        "neg": "kpi-delta-neg",
        "neu": "kpi-delta-neu"
    }.get(mode, "kpi-delta-neu")
    delta_html = f'<div class="{delta_cls}">{delta}</div>' if delta else ""
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
        {delta_html}
    </div>
    """, unsafe_allow_html=True)

def section_header(title: str, tag: str = ""):
    tag_html = f'<span class="badge-live">{tag}</span>' if tag else ""
    st.markdown(f"""
    <div class="sec-header">
        <div class="sec-title">{title}</div>
        {tag_html}
    </div>
    """, unsafe_allow_html=True)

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
        "ma20_series": ma20_series,
        "ma60_series": ma60_series,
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
                          per, pbr, usdkrw, headlines: tuple, horizon: str, gemini_key: str):
    gemini_key = (gemini_key or "").strip()
    if not gemini_key:
        return None, "Gemini API Key가 입력되지 않았습니다."

    try:
        client = genai.Client(
            api_key=gemini_key,
            http_options={"api_version": "v1beta"}
        )
        prompt = f"""
        오늘 날짜 기준으로 '{name} ({ticker})' 종목을 분석해 줘. 투자 시계는 '{horizon}'이다.
        [기본 시세]
        - 현재가: {price:,.2f} {currency} (전일비 {chg_pct:+.2f}%)
        - PER: {per}, PBR: {pbr}, 원/달러 환율: {usdkrw}
        - 최근 수집 뉴스: {list(headlines)}

        구글 검색을 활용해 최신 증권사/해외 IB(골드만삭스, 모건스탠리, JP모건, UBS 등) 목표주가 컨센서스와 최신 수급·실적 이슈를 반영한 뒤,
        반드시 아래 JSON 형식으로만 한국어로 답변해 줘. 다른 설명이나 마크다운은 붙이지 마.

        {{
          "ib_target_summary": "주요 해외 IB 및 증권사 평균 목표가 및 투자의견 요약",
          "ib_analysis": "해외 주요 IB(골드만삭스, 모건스탠리 등)의 최근 투자의견 변화, 목표가 상향/하향 근거, 밸류에이션 쟁점 상세 요약 (3~4문장)",
          "foreign_flow_detail": "외국인·기관 최근 수급 방향성, 패시브/액티브 자금 성격 및 환율·선물 연동성 상세 해설 (3~4문장)",
          "macro_micro": "거시 환경(금리·환율·업황)과 기업 핵심 펀더멘털(실적·마진·모멘텀) 요약 (3문장)",
          "positive_news": ["긍정적 촉매 1 (구체적 사실 기반)", "긍정적 촉매 2", "긍정적 촉매 3"],
          "negative_news": ["부정적 리스크 1 (구체적 사실 기반)", "부정적 리스크 2", "부정적 리스크 3"],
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
    fmt = ",.0f" if data["currency"] == "KRW" else ",.2f"
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=hist.index,
        y=hist["Close"],
        name="종가",
        line=dict(color="#38bdf8", width=2.4),
        fill="tozeroy",
        fillcolor="rgba(56, 189, 248, 0.08)",
        hovertemplate=f"%{{x|%Y-%m-%d}}<br>종가: %{{y:{fmt}}} {data['currency']}<extra></extra>"
    ))

    fig.add_trace(go.Scatter(
        x=hist.index,
        y=data["ma20_series"],
        name="20일선",
        line=dict(color="#f59e0b", width=1.4, dash="dash"),
        hovertemplate=f"20일선: %{{y:{fmt}}}<extra></extra>"
    ))

    fig.add_trace(go.Scatter(
        x=hist.index,
        y=data["ma60_series"],
        name="60일선",
        line=dict(color="#a78bfa", width=1.4, dash="dot"),
        hovertemplate=f"60일선: %{{y:{fmt}}}<extra></extra>"
    ))

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(17, 25, 43, 0.78)",
        plot_bgcolor="rgba(13, 20, 36, 0.65)",
        margin=dict(l=16, r=16, t=24, b=16),
        height=310,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            bgcolor="rgba(0,0,0,0)"
        ),
        xaxis=dict(showgrid=False, color="#94a3b8"),
        yaxis=dict(showgrid=True, gridcolor="rgba(148, 163, 184, 0.1)", color="#94a3b8"),
        hovermode="x unified"
    )
    return fig

default_gemini = get_secret_or_env("GEMINI_API_KEY")
default_kis_key = get_secret_or_env("KIS_APP_KEY")
default_kis_secret = get_secret_or_env("KIS_APP_SECRET")

with st.sidebar:
    st.markdown("### ⚙️ Terminal Config")
    if default_gemini and default_kis_key and default_kis_secret:
        st.success("Secrets 키 자동 연결됨")
    gemini_key = st.text_input("Gemini API Key", value=default_gemini, type="password")
    st.markdown("---")
    st.markdown("### 🇰🇷 KIS OpenAPI")
    st.caption("국내 종목 실시간 PER·PBR·소진율·일별 수급")
    kis_key = st.text_input("KIS APP KEY", value=default_kis_key, type="password")
    kis_secret = st.text_input("KIS APP SECRET", value=default_kis_secret, type="password")

st.markdown(f"""
<div class="terminal-header">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div>
            <div class="terminal-title">SKYLIT STOCK INTELLIGENCE</div>
            <div class="terminal-sub">QUANT · SUPPLY-DEMAND · GLOBAL IB · AI RESEARCH · {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} KST</div>
        </div>
        <div class="badge-live">● LIVE MARKET FEED</div>
    </div>
</div>
""", unsafe_allow_html=True)

col1, col2, col3 = st.columns([3.2, 1.4, 1.0])
with col1:
    user_query = st.text_input("종목명 또는 티커", value="SK하이닉스", label_visibility="collapsed", placeholder="예: 삼성전자, SK하이닉스, 005380, GOOGL, NVDA, QQQI")
with col2:
    horizon = st.selectbox("투자 시계", ["단기 (1~4주)", "중기 (1~6개월)", "장기 (1년+)"], label_visibility="collapsed")
with col3:
    run_btn = st.button("분석 실행", type="primary", use_container_width=True)

chk_cols = st.columns(6)
show_price = chk_cols[0].checkbox("시세·차트", value=True)
show_flow = chk_cols[1].checkbox("외국인·기관 수급", value=True)
show_ib = chk_cols[2].checkbox("해외 IB 분석", value=True)
show_fund = chk_cols[3].checkbox("거시·펀더멘털", value=True)
show_news = chk_cols[4].checkbox("긍/부정 뉴스", value=True)
show_scen = chk_cols[5].checkbox("시나리오 전망", value=True)

ticker = resolve_ticker(user_query)
with st.spinner(f"{user_query} ({ticker}) 데이터 수집 및 분석 중..."):
    market_data = fetch_real_market_data(ticker, user_query.strip())
    if not market_data:
        st.error(f"'{user_query}'({ticker}) 데이터를 찾지 못했습니다. 국내 6자리 코드(예: 000660) 또는 영문 티커(예: NVDA)를 입력해 주세요.")
        st.stop()

    kis_flow, kis_price, kis_err = fetch_kis_full_data(market_data["ticker"], kis_key, kis_secret)

    per_val = float(kis_price["per"]) if (kis_price and kis_price.get("per")) else market_data["per"]
    pbr_val = float(kis_price["pbr"]) if (kis_price and kis_price.get("pbr")) else market_data["pbr"]
    eps_val = kis_price.get("eps") if kis_price else None
    bps_val = kis_price.get("bps") if kis_price else None
    frgn_rate = kis_price.get("hts_frgn_ehrt") if kis_price else None

    ai_report, ai_err = generate_ai_deep_dive(
        market_data["ticker"], market_data["name"], market_data["price"], market_data["currency"],
        market_data["chg_pct"], per_val, pbr_val, market_data["usdkrw"],
        tuple(market_data["headlines"]), horizon, gemini_key
    )

if kis_err:
    st.warning(kis_err)
if ai_err and gemini_key:
    st.error(ai_err)

fmt = ",.0f" if market_data["currency"] == "KRW" else ",.2f"
curr = market_data["currency"]

# 1. 시세 · 추이 차트
if show_price:
    section_header(f"PRICE & TECHNICALS · {market_data['name']} ({market_data['ticker']})", horizon)
    c1, c2, c3, c4 = st.columns(4)
    mode_chg = "pos" if market_data["chg"] >= 0 else "neg"
    with c1:
        kpi_card("현재가", f"{market_data['price']:{fmt}} {curr}", f"{market_data['chg']:+{fmt}} ({market_data['chg_pct']:+.2f}%)", mode_chg)
    gap20 = (market_data["price"] / market_data["ma20"] - 1) * 100
    with c2:
        kpi_card("20일 이동평균선", f"{market_data['ma20']:{fmt}} {curr}", f"이격도 {gap20:+.2f}%", "pos" if gap20 >= 0 else "neg")

    span_52 = max(market_data["high_52w"] - market_data["low_52w"], 1e-9)
    pos_pct = min(max((market_data["price"] - market_data["low_52w"]) / span_52 * 100, 0), 100)
    with c3:
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">52주 위치 ({pos_pct:.0f}%)</div>
            <div class="kpi-value" style="font-size:1.08rem;">{market_data['low_52w']:{fmt}} ~ {market_data['high_52w']:{fmt}}</div>
            <div class="range-track"><div class="range-fill" style="width:{pos_pct:.1f}%;"></div></div>
        </div>
        """, unsafe_allow_html=True)

    with c4:
        fx_str = f"{market_data['usdkrw']:,.2f}원" if market_data["usdkrw"] else "조회 대기"
        kpi_card("USD / KRW 환율", fx_str, f"거래량 {market_data['volume']:,}", "neu")

    st.write("")
    st.plotly_chart(build_price_chart(market_data), use_container_width=True)

# 2. 외국인 · 기관 수급
if show_flow:
    section_header("FOREIGN & INSTITUTIONAL FLOW", "KIS / MARKET")
    c_left, c_right = st.columns([1.1, 1.2])
    with c_left:
        if kis_flow:
            if frgn_rate:
                st.caption(f"외국인 소진율: **{frgn_rate}%**")
            df_flow = pd.DataFrame(kis_flow)[["stck_bsop_date", "frgn_ntby_qty", "orgn_ntby_qty", "prsn_ntby_qty"]]
            df_flow.columns = ["일자", "외국인 순매수", "기관 순매수", "개인 순매수"]
            for col in ["외국인 순매수", "기관 순매수", "개인 순매수"]:
                df_flow[col] = pd.to_numeric(df_flow[col], errors="coerce").map(lambda x: f"{x:+,.0f}" if pd.notna(x) else "-")
            st.dataframe(df_flow, use_container_width=True, hide_index=True)
        else:
            inst_pct = f"{market_data['inst_held']*100:.1f}%" if market_data["inst_held"] else "집계 미제공"
            short_r = f"{market_data['short_ratio']:.2f}일" if market_data["short_ratio"] else "해당 없음"
            st.markdown(f"""
            <div class="panel-box">
                <strong>기관 보유 비중:</strong> {inst_pct}<br>
                <strong>공매도 커버 일수:</strong> {short_r}<br><br>
                <span style="color:#94a3b8; font-size:0.84rem;">국내 종목은 KIS OpenAPI 연동 시 일별 외국인·기관 순매수 수량이 표시됩니다.</span>
            </div>
            """, unsafe_allow_html=True)
    with c_right:
        flow_txt = ai_report.get("foreign_flow_detail", "") if ai_report else "Gemini API 키 연결 시 외국인·기관 수급 성격 및 환율·선물 연동 브리핑이 표시됩니다."
        st.markdown(f'<div class="panel-box">{flow_txt}</div>', unsafe_allow_html=True)

# 3. 해외 기관(IB) 분석
if show_ib:
    section_header("GLOBAL IB & STREET CONSENSUS", "IB RESEARCH")
    if market_data["target_mean"]:
        ib1, ib2, ib3 = st.columns(3)
        t_mean = market_data["target_mean"]
        upside = ((t_mean / market_data["price"]) - 1) * 100
        with ib1:
            kpi_card("평균 목표주가", f"{t_mean:{fmt}} {curr}", f"상승 여력 {upside:+.1f}%", "pos" if upside >= 0 else "neg")
        with ib2:
            kpi_card("컨센서스 의견", (market_data["rec_key"] or "N/A").upper(), f"참여 기관 {market_data['analyst_count'] or 0}곳", "neu")
        with ib3:
            hi_s = f"{market_data['target_high']:{fmt}}" if market_data["target_high"] else "-"
            lo_s = f"{market_data['target_low']:{fmt}}" if market_data["target_low"] else "-"
            kpi_card("목표가 상단 / 하단", hi_s, f"하단 {lo_s}", "neu")
        st.write("")
    elif ai_report and ai_report.get("ib_target_summary"):
        st.markdown(f'<div class="panel-box" style="margin-bottom:10px;"><strong>📌 컨센서스 요약:</strong> {ai_report["ib_target_summary"]}</div>', unsafe_allow_html=True)

    if ai_report and ai_report.get("ib_analysis"):
        st.markdown(f'<div class="panel-box">{ai_report["ib_analysis"]}</div>', unsafe_allow_html=True)

# 4. 거시 · 펀더멘털
if show_fund:
    section_header("MACRO & FUNDAMENTALS", "VALUATION")
    f1, f2, f3, f4 = st.columns(4)
    with f1:
        kpi_card("PER", f"{per_val:.2f}배" if per_val else "-", "주가수익비율", "neu")
    with f2:
        kpi_card("PBR", f"{pbr_val:.2f}배" if pbr_val else "-", "주가순자산비율", "neu")
    with f3:
        if market_data["is_kr"]:
            kpi_card("EPS", f"{int(float(eps_val)):,}원" if eps_val else "-", "주당순이익", "neu")
        else:
            kpi_card("Forward PER", f"{market_data['forward_per']:.2f}배" if market_data["forward_per"] else "-", "선행 주가수익비율", "neu")
    with f4:
        if market_data["is_kr"]:
            kpi_card("BPS", f"{int(float(bps_val)):,}원" if bps_val else "-", "주당순자산", "neu")
        else:
            kpi_card("영업이익률", f"{market_data['op_margin']*100:.1f}%" if market_data["op_margin"] else "-", "Operating Margin", "neu")

    if ai_report and ai_report.get("macro_micro"):
        st.write("")
        st.markdown(f'<div class="panel-box">{ai_report["macro_micro"]}</div>', unsafe_allow_html=True)

# 5. 긍정 / 부정 뉴스
if show_news:
    section_header("NEWS CATALYST & RISK SPLIT", "BULL / BEAR NEWS")
    n1, n2 = st.columns(2)
    with n1:
        if ai_report and ai_report.get("positive_news"):
            items_html = "".join(f"<li style='margin-bottom:6px;'>{x}</li>" for x in ai_report["positive_news"])
        else:
            items_html = "".join(f"<li style='margin-bottom:6px;'>{h}</li>" for h in market_data["headlines"][:4])
        st.markdown(f"""
        <div class="news-pos-card">
            <div style="font-weight:700; color:#34d399; margin-bottom:10px;">🟢 긍정적 뉴스 (호재 · 촉매)</div>
            <ul style="margin:0; padding-left:18px; color:#e2e8f0; font-size:0.9rem;">{items_html}</ul>
        </div>
        """, unsafe_allow_html=True)

    with n2:
        if ai_report and ai_report.get("negative_news"):
            neg_html = "".join(f"<li style='margin-bottom:6px;'>{x}</li>" for x in ai_report["negative_news"])
        else:
            neg_html = "<li style='color:#94a3b8;'>Gemini API 키 연결 시 수집된 뉴스를 호재/악재로 자동 분류합니다.</li>"
        st.markdown(f"""
        <div class="news-neg-card">
            <div style="font-weight:700; color:#f87171; margin-bottom:10px;">🔴 부정적 뉴스 (경계 · 리스크)</div>
            <ul style="margin:0; padding-left:18px; color:#e2e8f0; font-size:0.9rem;">{neg_html}</ul>
        </div>
        """, unsafe_allow_html=True)

# 6. 시나리오 전망
if show_scen:
    section_header("SCENARIO OUTLOOK", horizon)
    s1, s2, s3 = st.columns(3)
    bull_txt = ai_report["scenarios"].get("bull", "") if (ai_report and ai_report.get("scenarios")) else "외국인 순매수 유입 및 실적 가이던스 상향 시 20일선 상단 돌파 시도"
    base_txt = ai_report["scenarios"].get("base", "") if (ai_report and ai_report.get("scenarios")) else "환율·수급 소화 과정 속 주요 이동평균선 중심 박스권·분할 대응 구간"
    bear_txt = ai_report["scenarios"].get("bear", "") if (ai_report and ai_report.get("scenarios")) else "외국인 매도 확대 및 핵심 지지선 이탈 시 비중 축소·리스크 관리 우선"

    with s1:
        st.markdown(f'<div class="scen-bull"><div style="font-weight:700; color:#34d399; margin-bottom:8px;">▲ 강세 시나리오 (BULL)</div><div style="font-size:0.89rem; line-height:1.58; color:#e2e8f0;">{bull_txt}</div></div>', unsafe_allow_html=True)
    with s2:
        st.markdown(f'<div class="scen-base"><div style="font-weight:700; color:#60a5fa; margin-bottom:8px;">■ 기본 시나리오 (BASE)</div><div style="font-size:0.89rem; line-height:1.58; color:#e2e8f0;">{base_txt}</div></div>', unsafe_allow_html=True)
    with s3:
        st.markdown(f'<div class="scen-bear"><div style="font-weight:700; color:#fbbf24; margin-bottom:8px;">▼ 약세 시나리오 (BEAR)</div><div style="font-size:0.89rem; line-height:1.58; color:#e2e8f0;">{bear_txt}</div></div>', unsafe_allow_html=True)
