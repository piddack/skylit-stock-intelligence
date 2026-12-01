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
    """한국투자증권 OpenAPI로 국내주식 현재가 펀더멘털(PER/PBR/외국인소진율) + 투자자별 수급 동시 조회"""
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
    """Gemini API(v1beta + Google Search)로 최신 증권사/해외 IB 목표가·수급·뉴스 심층 분석"""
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

default_gemini = get_secret_or_env("GEMINI_API_KEY")
default_kis_key = get_secret_or_env("KIS_APP_KEY")
default_kis_secret = get_secret_or_env("KIS_APP_SECRET")

with st.sidebar:
    st.header("🔑 실시간 API 연동 설정")
    if default_gemini and default_kis_key and default_kis_secret:
        st.success("Secrets에서 API 키가 자동 로드되었습니다.")
    gemini_key = st.text_input("Gemini API Key (AI 심층 해설·뉴스 분류)", value=default_gemini, type="password")
    st.markdown("---")
    st.subheader("🇰🇷 KIS 한국투자증권 OpenAPI")
    st.caption("국내 종목의 실시간 PER·PBR·외국인 소진율과 일별 수급을 조회합니다.")
    kis_key = st.text_input("KIS APP KEY", value=default_kis_key, type="password")
    kis_secret = st.text_input("KIS APP SECRET", value=default_kis_secret, type="password")

st.title("📊 Skylit Stock Intelligence")
st.caption(f"실시간 시장 데이터 연동 · 기준 시각: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (KST)")

col1, col2, col3 = st.columns([3, 1.5, 1])
with col1:
    user_query = st.text_input("국내·해외 종목명 또는 티커 입력", value="SK하이닉스", placeholder="예: 삼성전자, SK하이닉스, 005380, GOOGL, NVDA, QQQI")
with col2:
    horizon = st.selectbox("투자 시계", ["단기 (1~4주)", "중기 (1~6개월)", "장기 (1년+)"])
with col3:
    st.write("")
    st.write("")
    run_btn = st.button("실시간 분석 실행", type="primary", use_container_width=True)

chk_cols = st.columns(6)
show_price = chk_cols[0].checkbox("현재 주가·추이", value=True)
show_flow = chk_cols[1].checkbox("외국인·기관 수급", value=True)
show_ib = chk_cols[2].checkbox("해외 기관 분석", value=True)
show_fund = chk_cols[3].checkbox("거시·펀더멘털", value=True)
show_news = chk_cols[4].checkbox("긍/부정 뉴스", value=True)
show_scen = chk_cols[5].checkbox("시나리오 전망", value=True)

ticker = resolve_ticker(user_query)
with st.spinner(f"{user_query} ({ticker}) 실시간 시세·수급·AI 리서치 분석 중..."):
    market_data = fetch_real_market_data(ticker, user_query.strip())
    if not market_data:
        st.error(f"'{user_query}'({ticker}) 데이터를 찾지 못했습니다. 국내 종목은 6자리 종목코드(예: 000660), 미국 종목은 영문 티커(예: NVDA)로 입력해 주세요.")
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

if show_price:
    st.markdown("---")
    m1, m2, m3, m4 = st.columns(4)
    fmt = ",.0f" if market_data["currency"] == "KRW" else ",.2f"
    m1.metric(
        f"{market_data['name']} ({market_data['ticker']})",
        f"{market_data['price']:{fmt}} {market_data['currency']}",
        f"{market_data['chg']:+{fmt}} ({market_data['chg_pct']:+.2f}%)"
    )
    m2.metric("20일 이동평균선", f"{market_data['ma20']:{fmt}} {market_data['currency']}", f"현재가 괴리 {(market_data['price']/market_data['ma20']-1)*100:+.2f}%")
    m3.metric("52주 최고 / 최저", f"{market_data['high_52w']:{fmt}}", f"최저 {market_data['low_52w']:{fmt}}")
    m4.metric("원/달러 환율 (USD/KRW)", f"{market_data['usdkrw']:,.2f}원" if market_data["usdkrw"] else "조회 대기", f"거래량 {market_data['volume']:,}")
    st.line_chart(market_data["hist"]["Close"], height=240)

if show_flow:
    st.markdown("### 🏦 외국인 · 기관 수급 분석")
    c_left, c_right = st.columns([1.1, 1.2])
    with c_left:
        if kis_flow:
            if frgn_rate:
                st.caption(f"현재 외국인 보유 지분율(소진율): **{frgn_rate}%**")
            df_flow = pd.DataFrame(kis_flow)[["stck_bsop_date", "frgn_ntby_qty", "orgn_ntby_qty", "prsn_ntby_qty"]]
            df_flow.columns = ["일자", "외국인 순매수(주)", "기관 순매수(주)", "개인 순매수(주)"]
            for col in ["외국인 순매수(주)", "기관 순매수(주)", "개인 순매수(주)"]:
                df_flow[col] = pd.to_numeric(df_flow[col], errors="coerce").map(lambda x: f"{x:+,.0f}" if pd.notna(x) else "-")
            st.dataframe(df_flow, use_container_width=True, hide_index=True)
        else:
            inst_pct = f"{market_data['inst_held']*100:.1f}%" if market_data["inst_held"] else "집계 미제공"
            short_r = f"{market_data['short_ratio']:.2f}일" if market_data["short_ratio"] else "해당 없음"
            st.info(f"**기관 보유 비중:** {inst_pct} | **공매도 커버 일수:** {short_r}\n\n국내 종목은 한투 OpenAPI 키 입력 시 일별 외국인·기관 순매수 표가 표시됩니다.")
    with c_right:
        if ai_report:
            st.success(ai_report.get("foreign_flow_detail", ""))
        else:
            st.info("좌측 사이드바에 유효한 Gemini API Key를 입력하면 외국인·기관 수급 성격과 환율·선물 연동 브리핑이 표시됩니다.")

if show_ib:
    st.markdown("### 🌐 해외 주요 기관(IB) · 월가 컨센서스 분석")
    if market_data["target_mean"]:
        ib1, ib2, ib3 = st.columns(3)
        fmt = ",.2f"
        t_mean = market_data["target_mean"]
        upside = ((t_mean / market_data["price"]) - 1) * 100
        ib1.metric("글로벌 애널리스트 평균 목표가", f"{t_mean:{fmt}} {market_data['currency']}", f"상승 여력 {upside:+.1f}%")
        ib2.metric("컨센서스 투자의견", (market_data["rec_key"] or "N/A").upper(), f"참여 기관 {market_data['analyst_count'] or 0}곳")
        ib3.metric("목표가 상단 / 하단 밴드", f"{market_data['target_high']:{fmt}}" if market_data["target_high"] else "-", f"하단 {market_data['target_low']:{fmt}}" if market_data["target_low"] else "-")
    elif ai_report and ai_report.get("ib_target_summary"):
        st.info(f"**📌 컨센서스 요약:** {ai_report['ib_target_summary']}")

    if ai_report:
        st.write(ai_report.get("ib_analysis", ""))

if show_fund:
    st.markdown("### 📐 거시(Macro) · 기업 펀더멘털(Micro)")
    f1, f2, f3, f4 = st.columns(4)
    f1.metric("PER", f"{per_val:.2f}배" if per_val else "-")
    f2.metric("PBR", f"{pbr_val:.2f}배" if pbr_val else "-")
    if market_data["is_kr"]:
        f3.metric("EPS (주당순이익)", f"{int(float(eps_val)):,}원" if eps_val else "-")
        f4.metric("BPS (주당순자산)", f"{int(float(bps_val)):,}원" if bps_val else "-")
    else:
        f3.metric("Forward PER", f"{market_data['forward_per']:.2f}배" if market_data["forward_per"] else "-")
        f4.metric("영업이익률(OPM)", f"{market_data['op_margin']*100:.1f}%" if market_data["op_margin"] else "-")

    if ai_report:
        st.write(ai_report.get("macro_micro", ""))

if show_news:
    st.markdown("### 📰 최근 뉴스 (긍정적 촉매 vs 부정적 리스크)")
    n1, n2 = st.columns(2)
    with n1:
        st.markdown("#### 🟢 긍정적 뉴스 (호재)")
        if ai_report and ai_report.get("positive_news"):
            for item in ai_report["positive_news"]:
                st.write(f"- {item}")
        else:
            for h in market_data["headlines"][:4]:
                st.write(f"- {h}")
    with n2:
        st.markdown("#### 🔴 부정적 뉴스 (경계 리스크)")
        if ai_report and ai_report.get("negative_news"):
            for item in ai_report["negative_news"]:
                st.write(f"- {item}")
        else:
            st.caption("Gemini API 키가 정상 연동되면 수집된 뉴스를 호재/악재로 자동 분류합니다.")

if show_scen:
    st.markdown("### 🎯 향후 3대 시나리오 전망")
    s1, s2, s3 = st.columns(3)
    if ai_report and ai_report.get("scenarios"):
        s1.success(f"**강세 (Bull)**\n\n{ai_report['scenarios'].get('bull', '')}")
        s2.info(f"**기본 (Base)**\n\n{ai_report['scenarios'].get('base', '')}")
        s3.warning(f"**약세 (Bear)**\n\n{ai_report['scenarios'].get('bear', '')}")
    else:
        s1.success("**강세 (Bull):** 외국인 순매수 유입 및 실적 가이던스 상향 시 20일선 상단 돌파")
        s2.info("**기본 (Base):** 환율·수급 소화 과정 속 20일·60일선 중심 분할 매집 구간")
        s3.warning("**약세 (Bear):** 외국인 매도 확대 및 60일선 이탈 시 비중 축소·리스크 관리")
