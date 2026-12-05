import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="중장기 퀀트 스크리너 & ETF 전략",
    page_icon="📈",
    layout="wide",
)

# ---------------------------------------------------------
# 1. 한국 6대 전략 주도 섹터 & 테마 ETF 데이터
# ---------------------------------------------------------
KR_STRATEGIC_SECTORS = {
    "반도체": {
        "boost": 8.0,
        "growth_bias": True,
        "tag": "AI·HBM 슈퍼사이클",
        "outlook": "글로벌 빅테크 CapEx 확대 및 HBM·첨단 공정 수요 지속",
    },
    "우주": {
        "boost": 8.5,
        "growth_bias": True,
        "tag": "민간 우주·위성 초성장",
        "outlook": "발사체·위성 통신·국방 우주 인프라 확장 초기 고성장 구간",
    },
    "방산": {
        "boost": 7.5,
        "growth_bias": False,
        "tag": "글로벌 수주·가격전가력",
        "outlook": "지정학적 국방비 증액과 대규모 수주잔고 기반 이익 가시성",
    },
    "조선": {
        "boost": 7.0,
        "growth_bias": False,
        "tag": "고부가 선박 장기호황",
        "outlook": "친환경·LNG선 및 특수선 선가 유지와 도크 슬롯 장기 확보",
    },
    "자동차": {
        "boost": 5.5,
        "growth_bias": False,
        "tag": "SDV·로보틱스·밸류업",
        "outlook": "주주환원 정책 수혜와 자율주행·휴머노이드 로보틱스 확장성",
    },
    "로봇": {
        "boost": 8.5,
        "growth_bias": True,
        "tag": "피지컬 AI·휴머노이드",
        "outlook": "AI의 물리적 구현(휴머노이드·자동화) 확산에 따른 장기 성장",
    },
}

RECOMMENDED_ETFS = [
    {
        "theme": "AI 반도체 · HBM",
        "kr_etf": "ACE 글로벌반도체TOP4 Plus · TIGER 반도체TOP10",
        "us_etf": "SOXX · SMH",
        "trend": "상승 추세 우위 · 실적 상향 지속",
        "rationale": "AI 데이터센터 및 HBM 세대 전환에 따른 이익 성장률 최상위권 유지.",
    },
    {
        "theme": "방산 · 우주항공",
        "kr_etf": "PLUS K방산 · TIGER 우주방산",
        "us_etf": "ITA · ARKX",
        "trend": "구조적 성장 · 수주 모멘텀 견조",
        "rationale": "다극화 안보 환경 속 무기체계 수출 확대와 민간 우주 경제 성장 결합.",
    },
    {
        "theme": "조선 · 전력망",
        "kr_etf": "SOL 조선TOP3플러스 · KODEX AI전력핵심설비",
        "us_etf": "GRID · PAVE",
        "trend": "중장기 슈퍼사이클 · 병목 수혜",
        "rationale": "전력 인프라 노후화·AI 전력 수요 증가와 고부가 선박 발주 지속.",
    },
    {
        "theme": "로보틱스 · 피지컬 AI",
        "kr_etf": "KODEX 로봇액티브 · TIGER 글로벌AI&로보틱스INDXX",
        "us_etf": "BOTZ · ROBO",
        "trend": "고변동 성장 · 상용화 진입",
        "rationale": "산업용·휴머노이드 로봇 및 온디바이스 AI 확산에 따른 중장기 성장성.",
    },
    {
        "theme": "자동차 · 밸류업 배당",
        "kr_etf": "TIGER 현대차그룹+펀더멘털 · KODEX 코리아밸류업",
        "us_etf": "CARZ",
        "trend": "완만한 우상향 · 배당/환원 매력",
        "rationale": "주주환원 확대 기조와 미래 모빌리티·로보틱스 신사업 옵션 보유.",
    },
]


def build_universe_data(is_kr: bool) -> pd.DataFrame:
    if is_kr:
        rows = [
            {"ticker": "005930.KS", "name": "삼성전자", "sector": "반도체", "price": 64200, "chg": 1.42, "per": 11.8, "roe": 12.4, "opm": 15.2, "rev_g": 18.5, "upside": 34.0, "t60": 72, "t120": 70, "h52": 76, "flow": "+외국인·기관 순매수"},
            {"ticker": "000660.KS", "name": "SK하이닉스", "sector": "반도체", "price": 218000, "chg": 2.35, "per": 9.4, "roe": 24.6, "opm": 28.4, "rev_g": 42.0, "upside": 38.5, "t60": 86, "t120": 88, "h52": 91, "flow": "+기관·외국인 쌍끌이"},
            {"ticker": "012450.KS", "name": "한화에어로스페이스", "sector": "방산", "price": 385000, "chg": 1.85, "per": 16.5, "roe": 19.8, "opm": 14.1, "rev_g": 27.0, "upside": 29.0, "t60": 84, "t120": 85, "h52": 89, "flow": "+기관 수주 모멘텀"},
            {"ticker": "064350.KS", "name": "현대로템", "sector": "방산", "price": 74500, "chg": 0.95, "per": 18.2, "roe": 21.0, "opm": 13.5, "rev_g": 22.4, "upside": 26.0, "t60": 80, "t120": 82, "h52": 85, "flow": "+기관 매수 유입"},
            {"ticker": "047810.KS", "name": "한국항공우주", "sector": "우주", "price": 62800, "chg": 1.12, "per": 19.4, "roe": 14.2, "opm": 9.8, "rev_g": 16.0, "upside": 31.0, "t60": 74, "t120": 71, "h52": 78, "flow": "+방산·위성 관심"},
            {"ticker": "009540.KS", "name": "HD한국조선해양", "sector": "조선", "price": 212000, "chg": 1.68, "per": 11.2, "roe": 13.5, "opm": 11.6, "rev_g": 19.2, "upside": 32.0, "t60": 82, "t120": 84, "h52": 88, "flow": "+외국인·기관 순매수"},
            {"ticker": "042660.KS", "name": "한화오션", "sector": "조선", "price": 38900, "chg": -0.64, "per": 15.8, "roe": 15.1, "opm": 8.4, "rev_g": 24.5, "upside": 35.0, "t60": 75, "t120": 77, "h52": 80, "flow": "+중기 수주 기대"},
            {"ticker": "005380.KS", "name": "현대차", "sector": "자동차", "price": 248000, "chg": 0.81, "per": 6.4, "roe": 14.8, "opm": 10.2, "rev_g": 9.4, "upside": 41.0, "t60": 73, "t120": 75, "h52": 79, "flow": "+밸류업·로보틱스 주목"},
            {"ticker": "000270.KS", "name": "기아", "sector": "자동차", "price": 116500, "chg": 0.43, "per": 5.8, "roe": 19.2, "opm": 11.8, "rev_g": 8.8, "upside": 37.0, "t60": 71, "t120": 74, "h52": 77, "flow": "+배당·주주환원 강점"},
            {"ticker": "443060.KS", "name": "HD현대마린솔루션", "sector": "조선", "price": 154000, "chg": 1.25, "per": 22.1, "roe": 25.4, "opm": 18.9, "rev_g": 26.0, "upside": 24.0, "t60": 79, "t120": 81, "h52": 84, "flow": "+애프터마켓 고마진"},
            {"ticker": "454910.KS", "name": "두산로보틱스", "sector": "로봇", "price": 81200, "chg": 2.78, "per": 48.0, "roe": 5.5, "opm": 2.1, "rev_g": 35.0, "upside": 22.0, "t60": 78, "t120": 69, "h52": 76, "flow": "+피지컬 AI 테마 수급"},
            {"ticker": "105560.KS", "name": "KB금융", "sector": "금융·밸류업", "price": 94500, "chg": 0.53, "per": 7.2, "roe": 11.5, "opm": 24.0, "rev_g": 7.5, "upside": 28.0, "t60": 76, "t120": 79, "h52": 83, "flow": "+고배당·자사주 매입"},
        ]
    else:
        rows = [
            {"ticker": "NVDA", "name": "엔비디아 (NVDA)", "sector": "AI 반도체", "price": 148.50, "chg": 2.15, "per": 36.0, "roe": 68.0, "opm": 61.0, "rev_g": 65.0, "upside": 25.0, "t60": 92, "t120": 94, "h52": 96, "flow": "+기관·패시브 강세"},
            {"ticker": "AVGO", "name": "브로드컴 (AVGO)", "sector": "AI 반도체·네트워크", "price": 192.30, "chg": 1.48, "per": 31.0, "roe": 42.0, "opm": 41.0, "rev_g": 34.0, "upside": 22.0, "t60": 88, "t120": 90, "h52": 93, "flow": "+AI ASIC 수요 견조"},
            {"ticker": "MSFT", "name": "마이크로소프트 (MSFT)", "sector": "빅테크·클라우드AI", "price": 446.00, "chg": 0.72, "per": 30.5, "roe": 34.0, "opm": 44.5, "rev_g": 15.8, "upside": 21.0, "t60": 80, "t120": 82, "h52": 87, "flow": "+장기 기관 코어"},
            {"ticker": "GOOGL", "name": "알파벳 (GOOGL)", "sector": "빅테크·AI", "price": 186.40, "chg": 1.05, "per": 21.4, "roe": 29.5, "opm": 31.2, "rev_g": 14.2, "upside": 27.0, "t60": 82, "t120": 84, "h52": 88, "flow": "+밸류·AI 추세 균형"},
            {"ticker": "META", "name": "메타 (META)", "sector": "빅테크·AI광고", "price": 615.00, "chg": 1.62, "per": 24.2, "roe": 33.8, "opm": 39.4, "rev_g": 19.5, "upside": 24.0, "t60": 85, "t120": 87, "h52": 91, "flow": "+AI 효율화·이익 성장"},
            {"ticker": "TSM", "name": "TSMC (TSM)", "sector": "파운드리·반도체", "price": 204.80, "chg": 1.94, "per": 23.8, "roe": 28.4, "opm": 43.0, "rev_g": 32.0, "upside": 28.0, "t60": 89, "t120": 91, "h52": 94, "flow": "+선단공정 독점력"},
            {"ticker": "PLTR", "name": "팔란티어 (PLTR)", "sector": "엔터프라이즈AI", "price": 74.20, "chg": 3.10, "per": 68.0, "roe": 18.5, "opm": 22.0, "rev_g": 36.0, "upside": 14.0, "t60": 93, "t120": 92, "h52": 95, "flow": "+모멘텀·개인/기관 관심"},
            {"ticker": "ORCL", "name": "오라클 (ORCL)", "sector": "클라우드·AI인프라", "price": 178.60, "chg": -1.15, "per": 26.5, "roe": 55.0, "opm": 31.5, "rev_g": 12.0, "upside": 23.0, "t60": 77, "t120": 80, "h52": 84, "flow": "+OCI 백로그 주목"},
        ]

    df = pd.DataFrame(rows)

    # 팩터별 0~100 정규화 점수 산출
    df["quality_raw"] = np.clip(0.55 * np.minimum(df["roe"], 50) * 2 + 0.45 * np.minimum(df["opm"], 45) * (100 / 45), 0, 100)
    df["value_raw"] = np.clip(100 - (df["per"] - 5) * 1.4, 15, 95)
    df["upside_raw"] = np.clip(df["upside"] * 2.2, 10, 98)
    df["trend_raw"] = np.clip(0.45 * df["t60"] + 0.35 * df["t120"] + 0.20 * df["h52"], 0, 100)
    df["growth_raw"] = np.clip(df["rev_g"] * 2.1, 15, 98)

    if is_kr:
        boosts, tags, outlooks, totals, c_q, c_v, c_u, c_t = [], [], [], [], [], [], [], []
        for _, r in df.iterrows():
            sec = KR_STRATEGIC_SECTORS.get(
                r["sector"],
                {"boost": 0.0, "growth_bias": False, "tag": "일반 우량주", "outlook": "기본 펀더멘털 및 추세 점검 필요"},
            )
            q_val = 0.75 * r["quality_raw"] + 0.25 * r["growth_raw"] if sec["growth_bias"] else r["quality_raw"]
            if sec["growth_bias"]:
                w = (0.35, 0.15, 0.20, 0.30)
            else:
                w = (0.35, 0.30, 0.25, 0.10)

            q_c = round(q_val * w[0], 1)
            v_c = round(r["value_raw"] * w[1], 1)
            u_c = round(r["upside_raw"] * w[2], 1)
            t_c = round(r["trend_raw"] * w[3], 1)
            tot = min(100.0, round(q_c + v_c + u_c + t_c + sec["boost"], 1))

            boosts.append(sec["boost"])
            tags.append(sec["tag"])
            outlooks.append(sec["outlook"])
            totals.append(tot)
            c_q.append(q_c)
            c_v.append(v_c)
            c_u.append(u_c)
            c_t.append(t_c)

        df["sector_boost"] = boosts
        df["sector_tag"] = tags
        df["sector_outlook"] = outlooks
        df["score"] = totals
        df["c_quality"] = c_q
        df["c_value"] = c_v
        df["c_upside"] = c_u
        df["c_trend"] = c_t
    else:
        # 미국 빅테크·반도체: 추세·모멘텀(40%) + 퀄리티·성장(35%) + 상방여력(15%) + 밸류(10%)
        q_blend = 0.60 * df["quality_raw"] + 0.40 * df["growth_raw"]
        df["c_trend"] = np.round(df["trend_raw"] * 0.40, 1)
        df["c_quality"] = np.round(q_blend * 0.35, 1)
        df["c_upside"] = np.round(df["upside_raw"] * 0.15, 1)
        df["c_value"] = np.round(df["value_raw"] * 0.10, 1)
        df["score"] = np.round(df["c_trend"] + df["c_quality"] + df["c_upside"] + df["c_value"], 1)
        df["sector_boost"] = 0.0
        df["sector_tag"] = "빅테크·AI 추세 추종"
        df["sector_outlook"] = "글로벌 AI 설비투자 및 이익 성장 추세 반영"

    return df.sort_values("score", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------
# 2. 세션 상태 초기화 & 상단 종목 전환 핸들러
# ---------------------------------------------------------
if "selected_stock_name" not in st.session_state:
    st.session_state["selected_stock_name"] = "SK하이닉스"
if "selected_ticker" not in st.session_state:
    st.session_state["selected_ticker"] = "000660.KS"

if "_pending_selected_query" in st.session_state:
    pending = st.session_state.pop("_pending_selected_query")
    st.session_state["selected_stock_name"] = pending.get("name", st.session_state["selected_stock_name"])
    st.session_state["selected_ticker"] = pending.get("ticker", st.session_state["selected_ticker"])
    st.session_state["_jump_banner"] = st.session_state["selected_stock_name"]

# ---------------------------------------------------------
# 3. 상단 상세 진단 영역
# ---------------------------------------------------------
st.title("중장기 퀀트 스크리너 & 전략 ETF")

if "_jump_banner" in st.session_state:
    st.success(f"상단 진단 종목이 **'{st.session_state.pop('_jump_banner')}'** 기준으로 갱신되었습니다.")

top_col1, top_col2, top_col3 = st.columns([2, 1, 1])
with top_col1:
    st.subheader(f"상단 차트·수급 상세 진단: {st.session_state['selected_stock_name']}")
    st.caption(f"조회 티커: `{st.session_state['selected_ticker']}` · 3개월+ 중장기 추세·수급 체크")
with top_col2:
    st.metric("60일 / 120일 추세", "우상향 유지", "+추세 강도 양호")
with top_col3:
    st.metric("수급·모멘텀 상태", "주도 섹터 편입", "중장기 관찰 유효")

chart_df = pd.DataFrame(
    {
        "60일선": np.linspace(92, 106, 20) + np.sin(np.linspace(0, 4, 20)) * 1.5,
        "120일선": np.linspace(88, 102, 20),
    }
)
st.line_chart(chart_df, height=160)

st.divider()

# ---------------------------------------------------------
# 4. 4-Factor 퀀트 산출 헤더 (한 줄 내려서 깔끔하게 배치)
# ---------------------------------------------------------
st.markdown(
    """
    <div style="margin-top: 6px; margin-bottom: 10px; line-height: 1.45;">
        <div style="font-size: 1.25rem; font-weight: 800; color: #0F172A;">
            4-Factor 퀀트 산출 및 팩터별 점수 기여도
        </div>
        <div style="font-size: 0.92rem; font-weight: 600; color: #EA580C; margin-top: 2px;">
            장기 (1년+)
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

universe_choice = st.radio(
    "추천 유니버스 선택",
    options=["한국 우량주 유니버스 (KOSPI 핵심 · 6대 전략 섹터 반영)", "미국 대형주·ETF 유니버스 (빅테크·반도체 추세 반영)"],
    horizontal=True,
)
is_kr = universe_choice.startswith("한국")

if is_kr:
    st.markdown(
        """
        - **한국 우량주(1년+):** ROE·영업이익률·성장성(Quality) + 밸류(Value) + 목표가 여력(Upside) + 60·120일 추세(Trend)에 **반도체·우주·방산·조선·자동차·로봇** 6대 전략 섹터 요소(성장성 가중치·전략 보정)를 반영합니다.
        """
    )
else:
    st.markdown(
        """
        - **미국 대형주·빅테크(1년+):** 빅테크·AI 반도체의 추세를 놓치지 않도록 **추세·모멘텀(40%) + 퀄리티·매출성장(35%) + 상방여력(15%) + 밸류(10%)** 가중치를 적용합니다.
        """
    )

df_scored = build_universe_data(is_kr=is_kr)

# ---------------------------------------------------------
# 5. 추천 종목 TOP 5 카드 & 팩터 기여도
# ---------------------------------------------------------
st.subheader("중장기 퀀트 추천 TOP 5 (1년+)")

for idx, item in df_scored.head(5).iterrows():
    with st.container(border=True):
        c_left, c_right = st.columns([3, 1])
        with c_left:
            st.markdown(f"**#{idx + 1} {item['name']}** (`{item['sector']}` · *{item['sector_tag']}*)")
            price_fmt = f"{item['price']:,.0f}원" if is_kr else f"${item['price']:,.2f}"
            st.caption(
                f"현재가 {price_fmt} ({item['chg']:+.2f}%) · PER {item['per']:.1f}x · "
                f"ROE {item['roe']:.1f}% · 매출성장 {item['rev_g']:.1f}% · 목표여력 +{item['upside']:.1f}%"
            )
            st.write(f"전망 포인트: {item['sector_outlook']} ({item['flow']})")
        with c_right:
            st.metric("퀀트 종합점수", f"{item['score']:.1f}점")

        st.caption(
            f"팩터 기여도 → Quality: {item['c_quality']:.1f}점 | Value: {item['c_value']:.1f}점 | "
            f"Upside: {item['c_upside']:.1f}점 | Trend: {item['c_trend']:.1f}점"
            + (f" | 전략섹터 보정: +{item['sector_boost']:.1f}점" if is_kr and item["sector_boost"] > 0 else "")
        )

        if st.button(f"'{item['name']}' 상단 차트·수급 상세 진단", key=f"diag_{is_kr}_{item['ticker']}"):
            st.session_state["_pending_selected_query"] = {
                "name": item["name"],
                "ticker": item["ticker"],
            }
            st.rerun()

st.divider()

# ---------------------------------------------------------
# 6. 향후 추세·미래 성장성 기반 유망 ETF 추천
# ---------------------------------------------------------
st.subheader("향후 추세 및 미래 성장성 기반 유망 ETF 추천")
st.caption("단기 테마 급등락보다 향후 1~3년 산업 구조 성장과 수급 지속성이 뒷받침되는 핵심 테마 ETF 가이드입니다.")

etf_df = pd.DataFrame(RECOMMENDED_ETFS).rename(
    columns={
        "theme": "핵심 테마",
        "kr_etf": "국내 상장 ETF",
        "us_etf": "미국 상장 ETF",
        "trend": "향후 추세 방향",
        "rationale": "미래 성장성 및 선정 이유",
    }
)
st.dataframe(etf_df, use_container_width=True, hide_index=True)

st.info(
    "**포트폴리오 운용 가이드:** 실적과 수급이 이미 확인되는 **AI 반도체·방산·조선·전력망 ETF**를 코어(핵심)로 두고, "
    "상용화·성장 속도가 빠른 **로보틱스·우주항공 ETF 및 핵심 주도주**를 분할 접근하는 방식이 추세 추종과 리스크 관리 균형에 유리합니다."
)
