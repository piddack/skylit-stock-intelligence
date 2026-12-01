import os
import json
import requests
import pandas as pd
import yfinance as yf
import streamlit as st
from datetime import datetime
from google import genai

st.set_page_config(
    page_title="Skylit Stock Intelligence",
    page_icon="📊",
    layout="wide"
)

# 주요 국내 종목명 -> KRX 티커 자동 매핑 (그 외 종목은 6자리 코드 또는 영문 티커 직접 입력)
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

@st.cache_data(ttl=300)
def fetch_real_market_data(ticker: str):
    tk = yf.Ticker(ticker)
    hist = tk.history(period="6mo")
    if hist.empty and ticker.endswith(".KS"):
        ticker = ticker.replace(".KS", ".KQ")
        tk = yf.Ticker(ticker)
        hist = tk.history(period="6mo")

    if hist.empty:
        return None

    info = tk.info or {}
    close = hist["Close"]
    curr_price = float(close.iloc[-1])
    prev_price = float(close.iloc[-2]) if len(close) >= 2 else curr_price
    chg = curr_price - prev_price
    chg_pct = (chg / prev_price * 100) if prev_price else 0.0

    ma20 = float(close.tail(20).mean())
    ma60 = float(close.tail(60).mean())
    high_52w = float(info.get("fiftyTwoWeekHigh") or close.max())
    low_52w = float(info.get("fiftyTwoWeekLow") or close.min())

    # 실시간 원/달러 환율 조회
    fx_hist = yf.Ticker("USDKRW=X").history(period="5d")
    usdkrw = float(fx_hist["Close"].iloc[-1]) if not fx_hist.empty else None

    # 최신 뉴스 원문 수집
    raw_news = tk.news or []
    headlines = []
    for item in raw_news[:8]:
        content = item.get("content") or item
        title = content.get("title") or item.get("title")
        if title:
            headlines.append(title)

    return {
        "ticker": ticker,
        "name": info.get("shortName") or info.get("longName") or ticker,
        "currency": info.get("currency") or ("KRW" if ticker.endswith((".KS", ".KQ")) else "USD"),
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
        "headlines": headlines,
    }

def fetch_kis_investor_flow(ticker: str, app_key: str, app_secret: str):
    """한국투자증권 OpenAPI 연결 시 국내주식 투자자별(외국인/기관) 실제 수급 조회"""
    if not (app_key and app_secret and ticker.endswith((".KS", ".KQ"))):
        return None
    code = ticker.split(".")[0]
    base = "https://openapi.koreainvestment.com:9443"
    try:
        token_res = requests.post(
            f"{base}/oauth2/tokenP",
            json={"grant_type": "client_credentials", "appkey": app_key, "appsecret": app_secret},
            timeout=5
        ).json()
        access_token = token_res.get("access_token")
        if not access_token:
            return None

        headers = {
            "content-type": "application/json; charset=utf-8",
            "authorization": f"Bearer {access_token}",
            "appkey": app_key,
            "appsecret": app_secret,
            "tr_id": "FHKST01010900",
        }
        params = {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code}
        res = requests.get(
            f"{base}/uapi/domestic-stock/v1/quotations/inquire-investor",
            headers=headers,
            params=params,
            timeout=5
        ).json()
        return res.get("output", [])[:5]
    except Exception:
        return None

def generate_ai_deep_dive(data: dict, horizon: str, gemini_key: str):
    """실측 데이터를 바탕으로 외국인 수급 상세 해설, 해외 IB 분석, 긍/부정 뉴스 구조화"""
    if not gemini_key:
        return None
    try:
        client = genai.Client(api_key=gemini_key)
        prompt = f"""
        다음은 {data['name']} ({data['ticker']})의 실제 시장 데이터다. 투자 시계는 '{horizon}'이다.
        - 현재가: {data['price']} {data['currency']} (전일비 {data['chg_pct']:.2f}%)
        - 20일선: {data['ma20']:.2f}, 60일선: {data['ma60']:.2f}, 52주 범위: {data['low_52w']:.2f} ~ {data['high_52w']:.2f}
        - PER: {data['per']}, Forward PER: {data['forward_per']}, PBR: {data['pbr']}, 영업이익률: {data['op_margin']}
        - 글로벌 애널리스트 평균 목표가: {data['target_mean']} (의견: {data['rec_key']}, 참여 기관 수: {data['analyst_count']})
        - 기관 보유 비중: {data['inst_held']}, 공매도 비율: {data['short_ratio']}
        - 원/달러 환율: {data['usdkrw']}
        - 최근 뉴스 헤드라인: {data['headlines']}

        아래 JSON 형식으로만 정확히 응답하라:
        {{
          "foreign_flow_detail": "KOSPI 외국인 수급 성격(패시브/액티브), 환율·선물 연동성, 기관 공조 관점 상세 해설 (3~4문장)",
          "ib_analysis": "해외 주요 IB 및 월가 애널리스트 컨센서스(목표가 여력, 밸류에이션 핵심 쟁점) 요약 (3~4문장)",
          "macro_micro": "거시 환경(금리·환율)과 기업 펀더멘털 핵심 요약 (3문장)",
          "positive_news": ["긍정적 촉매 1", "긍정적 촉매 2", "긍정적 촉매 3"],
          "negative_news": ["부정적 리스크 1", "부정적 리스크 2", "부정적 리스크 3"],
          "scenarios": {{
            "bull": "강세 시나리오 조건 및 대응",
            "base": "기본 시나리오 조건 및 대응",
            "bear": "약세 시나리오 및 무효화 기준"
          }}
        }}
        """
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = resp.text.strip().removeprefix("```json").removesuffix("```").strip()
        return json.loads(text)
    except Exception:
        return None

# --- 사이드바: 실데이터 API 키 설정 (Secrets 또는 직접 입력) ---
with st.sidebar:
    st.header("🔑 실시간 API 연동 설정")
    gemini_key = st.text_input("Gemini API Key (AI 심층 해설·뉴스 분류)", value=os.getenv("GEMINI_API_KEY", ""), type="password")
    st.markdown("---")
    st.subheader("🇰🇷 KIS 한국투자증권 OpenAPI (선택)")
    st.caption("입력 시 KOSPI 외국인·기관 일별 순매수 수량을 직접 조회합니다.")
    kis_key = st.text_input("KIS APP KEY", value=os.getenv("KIS_APP_KEY", ""), type="password")
    kis_secret = st.text_input("KIS APP SECRET", value=os.getenv("KIS_APP_SECRET", ""), type="password")

# --- 메인 상단 검색 & 필터 ---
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

# 6대 분석 항목 체크박스
chk_cols = st.columns(6)
show_price = chk_cols[0].checkbox("현재 주가·추이", value=True)
show_flow = chk_cols[1].checkbox("외국인·기관 수급", value=True)
show_ib = chk_cols[2].checkbox("해외 기관 분석", value=True)
show_fund = chk_cols[3].checkbox("거시·펀더멘털", value=True)
show_news = chk_cols[4].checkbox("긍/부정 뉴스", value=True)
show_scen = chk_cols[5].checkbox("시나리오 전망", value=True)

ticker = resolve_ticker(user_query)
with st.spinner(f"{ticker} 실제 시장 데이터 조회 중..."):
    market_data = fetch_real_market_data(ticker)

if not market_data:
    st.error(f"'{user_query}'({ticker}) 데이터를 찾지 못했습니다. 국내 종목은 6자리 종목코드(예: 000660), 미국 종목은 영문 티커(예: NVDA)로 입력해 주세요.")
    st.stop()

kis_flow = fetch_kis_investor_flow(market_data["ticker"], kis_key, kis_secret)
ai_report = generate_ai_deep_dive(market_data, horizon, gemini_key)

# 1. 현재 주가 · 추이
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

# 2. 외국인 · 기관 수급 상세
if show_flow:
    st.markdown("### 🏦 외국인 · 기관 수급 분석")
    c_left, c_right = st.columns([1, 1.3])
    with c_left:
        if kis_flow:
            df_flow = pd.DataFrame(kis_flow)[["stck_bsop_date", "frgn_ntby_qty", "orgn_ntby_qty", "prsn_ntby_qty"]]
            df_flow.columns = ["일자", "외국인 순매수", "기관 순매수", "개인 순매수"]
            st.dataframe(df_flow, use_container_width=True, hide_index=True)
        else:
            inst_pct = f"{market_data['inst_held']*100:.1f}%" if market_data["inst_held"] else "집계 미제공"
            short_r = f"{market_data['short_ratio']:.2f}일" if market_data["short_ratio"] else "해당 없음"
            st.info(f"**기관 보유 비중:** {inst_pct} | **공매도 커버 일수:** {short_r}\n\n좌측 사이드바에 한국투자증권 OpenAPI 키를 입력하면 KOSPI 외국인·기관 일별 순매수 수량이 표로 실시간 연동됩니다.")
    with c_right:
        if ai_report:
            st.success(ai_report["foreign_flow_detail"])
        else:
            st.write("• **수급 체크포인트:** KOSPI 대형주는 외국인 비차익 프로그램 매매와 원/달러 환율 방향성이 단기 추세를 결정합니다. 좌측에 Gemini API 키를 입력하면 종목별 수급 상세 브리핑이 자동 생성됩니다.")

# 3. 해외 기관(IB) 분석
if show_ib:
    st.markdown("### 🌐 해외 주요 기관(IB) · 월가 컨센서스 분석")
    ib1, ib2, ib3 = st.columns(3)
    fmt = ",.0f" if market_data["currency"] == "KRW" else ",.2f"
    t_mean = market_data["target_mean"]
    upside = ((t_mean / market_data["price"]) - 1) * 100 if t_mean else None
    ib1.metric("글로벌 애널리스트 평균 목표가", f"{t_mean:{fmt}} {market_data['currency']}" if t_mean else "집계 데이터 없음", f"상승 여력 {upside:+.1f}%" if upside is not None else None)
    ib2.metric("컨센서스 투자의견", (market_data["rec_key"] or "N/A").upper(), f"참여 기관 {market_data['analyst_count'] or 0}곳")
    ib3.metric("목표가 상단 / 하단 밴드", f"{market_data['target_high']:{fmt}}" if market_data["target_high"] else "-", f"하단 {market_data['target_low']:{fmt}}" if market_data["target_low"] else "-")

    if ai_report:
        st.write(ai_report["ib_analysis"])

# 4. 거시 · 기업 펀더멘털
if show_fund:
    st.markdown("### 📐 거시(Macro) · 기업 펀더멘털(Micro)")
    f1, f2, f3, f4 = st.columns(4)
    f1.metric("Trailing PER", f"{market_data['per']:.2f}배" if market_data["per"] else "-")
    f2.metric("Forward PER", f"{market_data['forward_per']:.2f}배" if market_data["forward_per"] else "-")
    f3.metric("PBR", f"{market_data['pbr']:.2f}배" if market_data["pbr"] else "-")
    f4.metric("영업이익률(OPM)", f"{market_data['op_margin']*100:.1f}%" if market_data["op_margin"] else "-")
    if ai_report:
        st.write(ai_report["macro_micro"])

# 5. 긍정적 뉴스 vs 부정적 뉴스
if show_news:
    st.markdown("### 📰 최근 뉴스 (긍정적 촉매 vs 부정적 리스크)")
    n1, n2 = st.columns(2)
    with n1:
        st.markdown("#### 🟢 긍정적 뉴스 (호재)")
        if ai_report:
            for item in ai_report["positive_news"]:
                st.write(f"- {item}")
        else:
            for h in market_data["headlines"][:4]:
                st.write(f"- {h}")
    with n2:
        st.markdown("#### 🔴 부정적 뉴스 (경계 리스크)")
        if ai_report:
            for item in ai_report["negative_news"]:
                st.write(f"- {item}")
        else:
            st.caption("Gemini API 키를 입력하면 수집된 뉴스 헤드라인을 호재/악재로 자동 분류해 줍니다.")

# 6. 시나리오 전망
if show_scen:
    st.markdown("### 🎯 향후 3대 시나리오 전망")
    s1, s2, s3 = st.columns(3)
    if ai_report:
        s1.success(f"**강세 (Bull)**\n\n{ai_report['scenarios']['bull']}")
        s2.info(f"**기본 (Base)**\n\n{ai_report['scenarios']['base']}")
        s3.warning(f"**약세 (Bear)**\n\n{ai_report['scenarios']['bear']}")
    else:
        s1.success("**강세 (Bull):** 외국인 순매수 유입 및 실적 가이던스 상향 시 20일선 상단 돌파")
        s2.info("**기본 (Base):** 환율·수급 소화 과정 속 20일·60일선 중심 분할 매집 구간")
        s3.warning("**약세 (Bear):** 외국인 매도 확대 및 60일선 이탈 시 비중 축소·리스크 관리")
