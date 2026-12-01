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
        오늘 날짜({datetime.now().strftime('%Y-%m-%d')}) 기준으로 '{name} ({ticker})' 종목을 분석해 줘. 투자 시계는 '{horizon}'이다.
        [시장 데이터]
        - 현재가: {price:,.2f} {currency} (전일비 {chg_pct:+.2f}%)
        - PER: {per}, PBR: {pbr}, 원/달러 환율: {usdkrw}
        - 최근 수집 뉴스: {list(headlines)}

        구글 검색을 활용해 최신 증권사/해외 IB(골드만삭스, 모건스탠리, JP모건, UBS 등) 목표주가 컨센서스와 수급·실적 이슈를 반영한 뒤,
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
          "flow_badge": "외국인 수급·프로그램 동향 한 줄 요약",
          "foreign_flow_detail": "외국인·기관 최근 수급 성격(패시브/액티브), 환율·선물 연동성 상세 해설 (3~4문장)",
          "ib_target_summary": "주요 해외 IB 및 증권사 평균 목표가 및 투자의견 요약",
          "ib_analysis": "해외 주요 IB의 최근 투자의견·목표가 변화 및 밸류에이션 핵심 쟁점 (3~4문장)",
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
    fmt = ",.0f" if data["currency"] == "KRW" else ",.2f"
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=hist.index, y=hist["Close"], name="종가",
        line=dict(color="#4f46e5", width=2.4),
        fill="tozeroy", fillcolor="rgba(79, 70, 229, 0.08)",
        hovertemplate=f"%{{x|%Y-%m-%d}}<br>종가: %{{y:{fmt}}} {data['currency']}<extra></extra>"
    ))
    fig.add_trace(go.Scatter(
        x=hist.index, y=data["ma20_series"], name="20일선",
        line=dict(color="#f59e0b", width=1.5, dash="dash")
    ))
    fig.add_trace(go.Scatter(
        x=hist.index, y=data["ma60_series"], name="60일선",
        line=dict(color="#10b981", width=1.5, dash="dot")
    ))
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=24, b=12),
        height=320,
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

# 상단 내비게이션 바
st.markdown(f"""
<div class="top-nav">
    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
        <span class="brand-title">📊 Skylit Stock Intelligence</span>
        <span class="live-pill">● LIVE RESEARCH</span>
        <span style="font-size:0.78rem; color:#94a3b8;">KOSPI 외국인·기관 수급 · 해외 IB 리포트 · 긍/부정 뉴스 · 3대 시나리오</span>
    </div>
    <div class="meta-pill">기준: {datetime.now().strftime('%Y-%m-%d %H:%M')} (KST)</div>
</div>
""", unsafe_allow_html=True)

# 검색 & 시계 컨트롤 바
s1, s2, s3 = st.columns([3.4, 1.4, 1.0])
with s1:
    user_query = st.text_input("종목 검색", value="삼성전자", label_visibility="collapsed", placeholder="종목명 또는 티커 입력 (예: 삼성전자, SK하이닉스, NVDA, GOOGL)")
with s2:
    horizon = st.selectbox("투자 시계", ["단기 (1~4주)", "중기 (1~6개월)", "장기 (1년+)"], label_visibility="collapsed")
with s3:
    st.button("실시간 분석 실행", type="primary", use_container_width=True)

ticker = resolve_ticker(user_query)
with st.spinner(f"{user_query} ({ticker}) 실시간 리서치 데이터 생성 중..."):
    market_data = fetch_real_market_data(ticker, user_query.strip())
    if not market_data:
        st.error(f"'{user_query}'({ticker}) 데이터를 찾지 못했습니다.")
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
unit = "원" if market_data["currency"] == "KRW" else f" {market_data['currency']}"
chg_cls = "chg-badge-pos" if market_data["chg"] >= 0 else "chg-badge-neg"

scores = (ai_report or {}).get("scores", {"flow": 75, "ib": 75, "macro": 70, "micro": 75})
total_score = int((ai_report or {}).get("total_score", 74))
stance_label = (ai_report or {}).get("stance_label", "분할 매수 유효")
core_thesis = (ai_report or {}).get("core_thesis", "주요 이동평균선 지지 여부와 외국인 수급 방향성을 함께 점검해야 하는 구간입니다.")
key_risk = (ai_report or {}).get("key_risk", "원/달러 환율 변동성과 글로벌 매크로 지표 변화에 따른 단기 변동성 확대에 유의하세요.")

# 상단 2단 요약 카드 (좌: 종목 시세 & 4대 미니게이지 / 우: 종합 매력도 & 핵심 동력/리스크)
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

# 5개 메인 탭
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "1. 외국인·기관 수급 (상세)",
    "2. 해외 기관 분석 (Global IB)",
    "3. 거시·미시 & 주가 추이",
    "4. 최근 뉴스 (호재 vs 악재)",
    "5. 시나리오 & 분할 매수"
])

with tab1:
    flow_badge = (ai_report or {}).get("flow_badge", "외국인·기관 수급 동향 점검")
    st.markdown(f"""
    <div class="sub-card">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:14px;">
            <div>
                <span class="tag-chip">FLOW CORE</span>
                <strong style="font-size:1.05rem;">외국인 · 기관 수급 심층 분석 및 상세 해설</strong>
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
            st.info(f"**기관 보유 비중:** {inst_pct}  |  **공매도 커버 일수:** {short_r}\n\n사이드바에 KIS OpenAPI 키를 연결하면 국내 종목 일별 외국인·기관 순매수 표가 표시됩니다.")

    with c_r:
        flow_detail = (ai_report or {}).get("foreign_flow_detail", "Gemini API 키 연결 시 외국인·기관 수급 성격 및 환율·선물 연동 브리핑이 제공됩니다.")
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>수급 상세 해설</div><div style='font-size:0.92rem; line-height:1.65; color:#1e293b; margin-top:8px;'>{flow_detail}</div></div>", unsafe_allow_html=True)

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
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>PER</div><div class='stat-tile-val'>{per_val:.2f}배</div><div class='stat-tile-sub'>주가수익비율</div></div>" if per_val else "<div class='stat-tile'><div class='stat-tile-lbl'>PER</div><div class='stat-tile-val'>-</div></div>", unsafe_allow_html=True)
    with m2:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>PBR</div><div class='stat-tile-val'>{pbr_val:.2f}배</div><div class='stat-tile-sub'>주가순자산비율</div></div>" if pbr_val else "<div class='stat-tile'><div class='stat-tile-lbl'>PBR</div><div class='stat-tile-val'>-</div></div>", unsafe_allow_html=True)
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
    sc = (ai_report or {}).get("scenarios", {})
    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(f"<div class='thesis-pos' style='height:100%; padding:18px;'><div style='font-weight:800; color:#15803d; margin-bottom:8px;'>▲ 강세 시나리오 (BULL)</div><div style='font-size:0.9rem; line-height:1.6;'>{sc.get('bull', '외국인 순매수 유입 및 실적 가이던스 상향 시 상단 돌파')}</div></div>", unsafe_allow_html=True)
    with s2:
        st.markdown(f"<div class='stat-tile' style='height:100%; background:#eff6ff; border-color:#bfdbfe; padding:18px;'><div style='font-weight:800; color:#1d4ed8; margin-bottom:8px;'>■ 기본 시나리오 (BASE)</div><div style='font-size:0.9rem; line-height:1.6; color:#0f172a;'>{sc.get('base', '환율·수급 소화 과정 속 주요 이평선 중심 분할 매집 대응')}</div></div>", unsafe_allow_html=True)
    with s3:
        st.markdown(f"<div class='thesis-neg' style='height:100%; padding:18px;'><div style='font-weight:800; color:#b91c1c; margin-bottom:8px;'>▼ 약세 시나리오 (BEAR)</div><div style='font-size:0.9rem; line-height:1.6;'>{sc.get('bear', '외국인 매도 확대 및 핵심 지지선 이탈 시 비중 축소')}</div></div>", unsafe_allow_html=True)

    st.write("")
    st.markdown('<div class="sub-card"><strong style="font-size:1rem;">🧮 3분할 매수 가격대 계산기</strong>', unsafe_allow_html=True)
    b1, b2, b3 = st.columns(3)
    p_now = market_data["price"]
    t1_p = p_now * 0.97
    t2_p = p_now * 0.93
    t3_p = p_now * 0.88
    with b1:
        st.metric("1차 진입 (30%)", f"{t1_p:{fmt}}{unit}", "-3.0% 조정 시")
    with b2:
        st.metric("2차 진입 (35%)", f"{t2_p:{fmt}}{unit}", "-7.0% 조정 시")
    with b3:
        st.metric("3차 진입 (35%)", f"{t3_p:{fmt}}{unit}", "-12.0% 조정 시")
    st.markdown("</div>", unsafe_allow_html=True)
