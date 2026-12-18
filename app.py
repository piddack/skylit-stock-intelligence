from concurrent.futures import ThreadPoolExecutor
import html
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from charts import build_cnn_fear_greed_html, build_price_chart, build_vix_chart
from config import ACCOUNT_PICKS_BY_KEY, ACCOUNT_POPULAR_ETFS_6M, MONTHLY_DIVIDEND_TOP_7, TOUCH_CHART_CONFIG
from data_global import (
    _sync_kr_market_price,
    fetch_cnn_fear_and_greed,
    fetch_global_flows,
    fetch_real_market_data,
    fetch_vix_bonds_and_fx,
    fetch_vix_history,
)
from data_kr import (
    build_kr_consensus_bundle,
    compute_6m_total_return_pct,
    fetch_kis_full_data,
    fetch_kospi200_futures,
    fetch_live_etf_names_map,
    fetch_snapshot_prices_map,
    rank_monthly_dividend_top7,
    resolve_ticker,
)
from quant_engine import (
    _fetch_screener_ticker_meta,
    build_mid_long_term_view,
    compute_quant_scores,
    run_quant_screener,
)
from styles import (
    _base_bar_layout,
    _render_df,
    _render_pick5_box,
    _render_plotly,
    _render_primary_button,
    _stat_tile_html,
    configure_page,
    inject_styles,
)
from utils import _fmt_num, _get_query_param_admin, _is_valid_num, _normalize_ymd, _safe_float, _safe_signed_float, _sanitize_url, get_secret_or_env, is_kr_market_closed, now_kst

configure_page()
inject_styles()

secret_finnhub = get_secret_or_env("FINNHUB_API_KEY")
secret_kis_key = get_secret_or_env("KIS_APP_KEY")
secret_kis_secret = get_secret_or_env("KIS_APP_SECRET")
admin_pin_expected = get_secret_or_env("ADMIN_PIN")

finnhub_key = st.session_state.get("_override_finnhub", secret_finnhub)
kis_key = st.session_state.get("_override_kis_key", secret_kis_key)
kis_secret = st.session_state.get("_override_kis_secret", secret_kis_secret)

qp_admin = _get_query_param_admin()
is_admin_by_url = bool(admin_pin_expected and qp_admin == admin_pin_expected)

if is_admin_by_url:
    with st.sidebar:
        st.markdown("### 관리자 모드 (URL 인증)")
        st.success("Secrets 자동 연결됨")
        finnhub_key = st.text_input("Finnhub API Key", value=finnhub_key, type="password")
        kis_key = st.text_input("KIS APP KEY", value=kis_key, type="password")
        kis_secret = st.text_input("KIS APP SECRET", value=kis_secret, type="password")
        st.session_state["_override_finnhub"] = finnhub_key
        st.session_state["_override_kis_key"] = kis_key
        st.session_state["_override_kis_secret"] = kis_secret

kst_now_dt = now_kst()
kst_now = kst_now_dt.strftime("%Y-%m-%d %H:%M:%S (KST)")

with ThreadPoolExecutor(max_workers=2) as ex:
    f_vb = ex.submit(fetch_vix_bonds_and_fx)
    f_k2 = ex.submit(fetch_kospi200_futures)
    vix_bonds = f_vb.result()
    k200_fut = f_k2.result()

nq_d = vix_bonds.get("NQ")
nq_badge = f'<span class="{"nq-pill-pos" if nq_d["chg"] >= 0 else "nq-pill-neg"}">NQ=F {nq_d["val"]:,.2f} ({nq_d["pct"]:+.2f}%)</span>' if nq_d else '<span class="meta-pill">NQ=F -</span>'
k200_badge = f'<span class="{"nq-pill-pos" if k200_fut["chg"] >= 0 else "nq-pill-neg"}">K200선물 {k200_fut["val"]:,.2f} ({k200_fut["pct"]:+.2f}%)</span>' if k200_fut else '<span class="meta-pill">K200선물 -</span>'

st.markdown(
    f'<div class="top-nav"><div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">'
    f'<span class="brand-title">Skylit Stock Intelligence</span>'
    f'<span class="quant-nav-pill">QUANT ENGINE v3.5 · 3M+ MID/LONG</span>'
    f'<span class="live-pill">KIS · FINNHUB · NAVER</span></div>'
    f'<div class="meta-group">{nq_badge}{k200_badge}<div class="meta-pill">기준: {kst_now}</div></div></div>',
    unsafe_allow_html=True,
)

if "_pending_selected_query" in st.session_state:
    st.session_state["selected_query"] = st.session_state.pop("_pending_selected_query")

if "selected_query" not in st.session_state:
    st.session_state["selected_query"] = "삼성전자"

s1, s2, s3 = st.columns([3.4, 1.3, 1.2])
with s1:
    user_query = st.text_input("종목 검색", key="selected_query", label_visibility="collapsed", placeholder="한글 종목명·우선주·ETF 또는 티커 입력 (예: 삼성전자, 현대차2우B, 한미반도체, NVDA, SCHD)")
with s2:
    horizon = st.selectbox("투자 시계 (3개월 이상)", ["중기 (3~6개월)", "장기 (1년+)"], index=1, label_visibility="collapsed")
with s3:
    quick_btn = _render_primary_button("빠른 시세 조회", key="quick_lookup_btn")

if quick_btn:
    st.cache_data.clear()

ticker = resolve_ticker(user_query)
with st.spinner("실시간 시세·수급 정규화·중장기 팩터 기여도 분석 중..."):
    market_data = fetch_real_market_data(ticker, user_query.strip(), finnhub_key)

if not market_data:
    st.error(f"'{user_query}'({ticker}) 데이터를 찾지 못했습니다. 정확한 한글 종목명이나 6자리 종목코드 또는 티커를 입력해 주세요.")
    st.stop()

kis_flow, kis_price, kis_opinions, kis_err = fetch_kis_full_data(market_data["ticker"], kis_key, kis_secret)
naver_fund = market_data.get("_naver_fund") or {}
price_session_badge = _sync_kr_market_price(market_data, kis_price, naver_fund, kst_now_dt)
tech = market_data["tech"]
kr_consensus = build_kr_consensus_bundle(naver_fund, kis_opinions) if market_data["is_kr"] else {}

fmt = ",.0f" if market_data["currency"] == "KRW" else ",.2f"
unit = "원" if market_data["currency"] == "KRW" else f" {market_data['currency']}"
chg_cls = "chg-badge-pos" if market_data["chg"] >= 0 else "chg-badge-neg"

if market_data["is_kr"]:
    closed = is_kr_market_closed(kst_now_dt, naver_fund)
    today_ymd, today_mmdd = kst_now_dt.strftime("%Y%m%d"), kst_now_dt.strftime("%m/%d")
    k_qty = _safe_signed_float(kis_flow[0].get("frgn_ntby_qty")) if (kis_flow and isinstance(kis_flow[0], dict)) else None
    k_ymd = _normalize_ymd(kis_flow[0].get("stck_bsop_date")) if (kis_flow and isinstance(kis_flow[0], dict)) else ""
    n_qty = _safe_signed_float(naver_fund.get("naver_frgn_net"))
    n_ymd = _normalize_ymd(naver_fund.get("naver_frgn_date"))
    n_tm = str(naver_fund.get("naver_frgn_time") or "").strip()
    k_intra = _safe_signed_float(kis_price.get("frgn_ntby_qty")) if isinstance(kis_price, dict) else None

    frgn_qty, src_note, is_final = None, "", False
    if not closed:
        if n_qty is not None and n_ymd == today_ymd:
            frgn_qty, src_note = n_qty, f"KRX 잠정{f' {n_tm}집계' if n_tm else ''}"
        elif k_qty is not None and k_ymd == today_ymd:
            frgn_qty, src_note = k_qty, "KIS 잠정"
        elif k_intra is not None and abs(k_intra) > 0:
            frgn_qty, src_note = k_intra, "KIS 실시간추정"
    else:
        for q_v, d_v, s_lbl in [(n_qty, n_ymd, "NAVER"), (k_qty, k_ymd, "KIS")]:
            if q_v is not None and d_v == today_ymd:
                frgn_qty, src_note, is_final = q_v, f"{today_mmdd} 확정", True
                break
        if frgn_qty is None:
            for q_v, d_v in [(n_qty, n_ymd), (k_qty, k_ymd)]:
                if q_v is not None and len(d_v) == 8:
                    frgn_qty, src_note, is_final = q_v, f"{d_v[4:6]}/{d_v[6:8]} 확정·당일미반영", True
                    break

    badge_h = '<span class="closed-badge">장마감 확정</span>' if (closed and is_final) else ('<span class="closed-badge">장마감</span>' if closed else '<span class="live-dot-badge">장중 잠정</span>')
    if frgn_qty is not None:
        qi = int(round(frgn_qty))
        eok = (qi * market_data["price"]) / 1e8 if market_data["price"] > 0 else 0.0
        sub_t = f"약 {eok:+,.0f}억 · {'순매수' if qi > 0 else ('순매도' if qi < 0 else '보합')} ({src_note})" if abs(eok) >= 1 else f"{'순매수' if qi > 0 else ('순매도' if qi < 0 else '보합')} ({src_note})"
        right_box_html = f'<div class="ext-price-box"><div class="ext-price-lbl">{badge_h}<span>외국인 순매매</span></div><div class="ext-price-val {"frgn-buy" if qi > 0 else ("frgn-sell" if qi < 0 else "")}">{qi:+,d}주</div><div class="ext-price-sub">{sub_t}</div></div>'
    else:
        right_box_html = f'<div class="ext-price-box"><div class="ext-price-lbl">{badge_h}<span>외국인 순매매</span></div><div class="ext-price-val" style="color:#64748b;">집계 대기</div><div class="ext-price-sub">09:30 첫 장중잠정 집계 전</div></div>'
else:
    ext = market_data.get("ext_est")
    right_box_html = f'<div class="ext-price-box"><div class="ext-price-lbl">{ext["label"]}</div><div><span class="ext-price-val">{ext["price"]:{fmt}}{unit}</span><span class="{"ext-chg-pos" if ext["diff"] >= 0 else "ext-chg-neg"}">({ext["pct"]:+.2f}%)</span></div></div>' if ext else ""

per_val = (_safe_float(kis_price.get("per")) if isinstance(kis_price, dict) else None) or naver_fund.get("per") or market_data.get("per")
fwd_per_val = naver_fund.get("est_per") or market_data.get("forward_per") or per_val
pbr_val = (_safe_float(kis_price.get("pbr")) if isinstance(kis_price, dict) else None) or naver_fund.get("pbr") or market_data.get("pbr")
frgn_rate = (_safe_float(kis_price.get("hts_frgn_ehrt")) if isinstance(kis_price, dict) else None) or naver_fund.get("frgn_rate")

q_scores, total_score, stance_label, core_thesis, key_risk, quant_meta = compute_quant_scores(
    market_data, vix_bonds, kis_flow, fwd_per_val, pbr_val, horizon, None, kr_consensus, frgn_rate
)
qw = quant_meta["weights"]
w_str = f"{int(qw[0]*100)}/{int(qw[1]*100)}/{int(qw[2]*100)}/{int(qw[3]*100)}"
w_pts = quant_meta["weighted_pts"]
n_ctr = quant_meta["net_contrib"]
top_drv = quant_meta["top_driver"]
ml_view = build_mid_long_term_view(market_data, q_scores, total_score, quant_meta, fmt, unit)

t_mean_active = kr_consensus.get("target_mean") if market_data["is_kr"] else market_data.get("target_mean")
upside_str = f" (컨센서스 목표가 여력 {((t_mean_active / market_data['price'] - 1) * 100):+.1f}%)" if (t_mean_active and market_data["price"] > 0) else ""
cons_buy = f"1차({tech['buy_1']:{fmt}}{unit})·2차({tech['buy_2']:{fmt}}{unit}) 분할 매집 유리" if (tech["z_score"] <= -1.5 and total_score >= 65) else (f"추격 매수보다 20일선({market_data['ma20']:{fmt}}{unit}) 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 부근 눌림목 분할 접근" if market_data["price"] >= market_data["ma20"] else f"반등 확인 후 20일선({market_data['ma20']:{fmt}}{unit}) 안착 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 지지 시 분할 매집")
cons_sell = f"1차 익절 {tech['sell_1']:{fmt}}{unit}·2차 {tech['sell_2']:{fmt}}{unit} 단계적 비중 조절, 손절·관망 기준 {tech['stop_ref']:{fmt}}{unit} 이탈 시 리스크 관리{upside_str}"

mkt_tag = market_data["ticker"].split(".")[-1] if "." in market_data["ticker"] else "US"
h_left, h_right = st.columns([1.05, 1.35])
with h_left:
    st.markdown(
        f'<div class="hero-card"><div style="display:flex; align-items:center; flex-wrap:wrap; gap:4px;">'
        f'<span class="tag-chip" style="margin:0;">{mkt_tag} · {market_data["currency"]}</span>'
        f'<span class="tag-chip tag-quant" style="margin:0;">QUANT v3.5</span>'
        f'<span class="tag-chip tag-gray" style="margin:0;">{market_data["sector"]}</span>'
        f'{price_session_badge}</div>'
        f'<div class="stock-name">{market_data["name"]}<span class="stock-ticker">{market_data["ticker"]}</span></div>'
        f'<div class="price-row"><div class="price-main-group"><span class="price-big">{market_data["price"]:{fmt}}{unit}</span>'
        f'<span class="{chg_cls}">{market_data["chg"]:+{fmt}}{unit} ({market_data["chg_pct"]:+.2f}%)</span></div>{right_box_html}</div></div>',
        unsafe_allow_html=True,
    )
    st.write("")
    mini_items = [
        ("수급·변동성", "flow", q_scores["flow"], f"비중 {int(qw[0]*100)}%"),
        ("국내·IB 컨센" if market_data["is_kr"] else "해외IB 컨센", "ib", q_scores["ib"], f"비중 {int(qw[1]*100)}%"),
        ("거시(Macro)", "macro", q_scores["macro"], f"비중 {int(qw[2]*100)}%"),
        ("미시(Micro)", "micro", q_scores["micro"], f"비중 {int(qw[3]*100)}%"),
    ]
    for col_b, (lbl, fkey, sc, w_lbl) in zip(st.columns(4), mini_items):
        nc_val = n_ctr[fkey]
        wp_val = w_pts[fkey]
        c_cls = "contrib-pos" if nc_val > 0 else ("contrib-neg" if nc_val < 0 else "contrib-neu")
        with col_b:
            st.markdown(
                f'<div class="mini-score"><div class="mini-score-top"><span>{lbl}</span><span style="color:#4f46e5;">{sc}</span></div>'
                f'<div class="mini-score-sub"><span>{w_lbl}({wp_val:.1f}점)</span><span class="{c_cls}">{nc_val:+.1f}pt</span></div>'
                f'<div class="mini-bar-bg"><div class="mini-bar-fill" style="width:{sc}%;"></div></div></div>',
                unsafe_allow_html=True,
            )

with h_right:
    deg = int(max(0, min(100, total_score)) * 3.6)
    r_col, t_col = st.columns([0.85, 2.15])
    with r_col:
        st.markdown(
            f'<div class="hero-card" style="text-align:center; display:flex; flex-direction:column; justify-content:center;">'
            f'<div style="font-size:0.82rem; font-weight:700; color:#475569; margin-bottom:10px;">퀀트 종합 매력도</div>'
            f'<div class="score-ring" style="background: conic-gradient(#4f46e5 {deg}deg, #e2e8f0 0deg);"><div class="score-ring-inner">'
            f'<div style="font-size:1.55rem; font-weight:800; color:#0f172a; line-height:1;">{total_score}</div><div style="font-size:0.7rem; color:#64748b; margin-top:2px;">/ 100점</div></div></div>'
            f'<div><span class="stance-pill">{stance_label}</span></div>'
            f'<div class="quant-badge-box">Quant v3.5 · 비중 {w_str}<br>최대견인: {top_drv[0]} ({top_drv[4]:+.1f}pt)</div></div>',
            unsafe_allow_html=True,
        )
    with t_col:
        st.markdown(
            f'<div class="hero-card">'
            f'<div class="thesis-pos"><div style="font-size:0.82rem; font-weight:800; color:#15803d; margin-bottom:4px;">핵심 상승 동력 (Quant Core Thesis)</div><div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{core_thesis}</div></div>'
            f'<div class="thesis-neg"><div style="font-size:0.82rem; font-weight:800; color:#b91c1c; margin-bottom:4px;">핵심 경계 리스크 (Quant Key Risk)</div><div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{key_risk}</div></div>'
            f'<div class="conservative-box"><div style="font-size:0.8rem; font-weight:800; color:#0f172a; margin-bottom:4px;">보수적 매수 · 매도 요약</div><div style="font-size:0.84rem; color:#1e293b; line-height:1.48;"><b>매수:</b> {cons_buy}<br><b>매도·방어:</b> {cons_sell}</div></div></div>',
            unsafe_allow_html=True,
        )

st.write("")
st.markdown(
    f'<div class="quant-audit-card">'
    f'<div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:8px;">'
    f'<div><span class="quant-nav-pill">QUANT v3.5 · FACTOR CONTRIBUTION</span>'
    f'<div class="quant-audit-heading-main" style="margin-top:6px;">4-Factor 퀀트 산출 및 팩터별 점수 기여도</div>'
    f'<div class="quant-audit-heading-sub">{html.escape(horizon)}</div></div>'
    f'<span style="font-size:0.76rem; color:#cbd5e1; font-family:\'JetBrains Mono\', monospace;">기준(50점) + 순기여({quant_meta["total_net_from_50"]:+.1f}pt) = <b>{total_score}점</b> · ATR(14) {quant_meta["atr_pct"]:.2f}%</span></div>'
    f'<div class="quant-audit-grid">'
    f'<div class="quant-audit-item"><div class="quant-audit-title"><span>① 수급·변동성 (tanh 정규화)</span><span>{q_scores["flow"]}점</span></div>'
    f'<div class="quant-audit-contrib"><span>가중 {int(qw[0]*100)}% → <b>{w_pts["flow"]:.1f}점</b></span><span>중립대비 <b>{n_ctr["flow"]:+.1f}pt</b></span></div>'
    f'<div class="quant-audit-metric">{quant_meta["flow_sub"]}</div>'
    f'<div class="quant-audit-desc">5일 거래량 대비 외인·기관 순매수 비율(%), 연속 매수일수, Z-Score({tech["z_score"]:+.2f}σ) 및 VIX 결합 정규화</div></div>'
    f'<div class="quant-audit-item"><div class="quant-audit-title"><span>② 컨센서스 (기대수익률 스케일)</span><span>{q_scores["ib"]}점</span></div>'
    f'<div class="quant-audit-contrib"><span>가중 {int(qw[1]*100)}% → <b>{w_pts["ib"]:.1f}점</b></span><span>중립대비 <b>{n_ctr["ib"]:+.1f}pt</b></span></div>'
    f'<div class="quant-audit-metric">{quant_meta["ib_sub"]}</div>'
    f'<div class="quant-audit-desc">목표가 괴리율(±22% 기준 tanh 연속 함수) 및 애널리스트 매수·강력매수 비중 가중 결합</div></div>'
    f'<div class="quant-audit-item"><div class="quant-audit-title"><span>③ 거시·ATR 보정 추세</span><span>{q_scores["macro"]}점</span></div>'
    f'<div class="quant-audit-contrib"><span>가중 {int(qw[2]*100)}% → <b>{w_pts["macro"]:.1f}점</b></span><span>중립대비 <b>{n_ctr["macro"]:+.1f}pt</b></span></div>'
    f'<div class="quant-audit-metric">{quant_meta["macro_sub"]}</div>'
    f'<div class="quant-audit-desc">미 10년물 국채금리 편차, 10Y-3M 스프레드, 60일 이격도를 종목 고유 변동성(ATR)으로 표준화</div></div>'
    f'<div class="quant-audit-item"><div class="quant-audit-title"><span>④ 미시 밸류 (이익수익률·로그PBR)</span><span>{q_scores["micro"]}점</span></div>'
    f'<div class="quant-audit-contrib"><span>가중 {int(qw[3]*100)}% → <b>{w_pts["micro"]:.1f}점</b></span><span>중립대비 <b>{n_ctr["micro"]:+.1f}pt</b></span></div>'
    f'<div class="quant-audit-metric">{quant_meta["micro_sub"]}</div>'
    f'<div class="quant-audit-desc">PER 역수(이익수익률 E/P) 및 PBR 로그 스케일 정규화로 극단치 왜곡 방지</div></div>'
    f'</div></div>',
    unsafe_allow_html=True,
)

st.markdown(
    f'<div class="mid-long-card">'
    f'<div class="mid-long-header">'
    f'<div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">'
    f'<span class="mid-long-badge">중장기 관점 의견 (3~6개월 · 1년+)</span>'
    f'<strong style="font-size:0.98rem; color:#0f172a;">{market_data["name"]} 퀀트 분석 기반 중장기 전략</strong></div>'
    f'<div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">'
    f'<span class="mid-long-tag">중장기 지수 {ml_view["long_score"]}점</span>'
    f'<span class="tag-chip" style="margin:0;">{ml_view["badge"]}</span></div></div>'
    f'<div style="font-size:0.88rem; color:#1e293b; line-height:1.55;">{ml_view["lead"]}</div>'
    f'<div class="mid-long-grid">'
    f'<div class="mid-long-box"><div class="mid-long-box-title">중기 추세 · 목표가·밸류 여력</div><div class="mid-long-box-body">{ml_view["trend_desc"]}</div></div>'
    f'<div class="mid-long-box"><div class="mid-long-box-title">수급 지속성 · 금리·변동성 환경</div><div class="mid-long-box-body">{ml_view["macro_desc"]}</div></div>'
    f'<div class="mid-long-box"><div class="mid-long-box-title">중장기(3~6M / 1Y+) 대응 방향</div><div class="mid-long-box-body">{ml_view["plan_desc"]}</div></div>'
    f'</div></div>',
    unsafe_allow_html=True,
)

st.markdown(
    f'<div class="sub-card" style="padding:16px 20px; margin-bottom:10px;"><div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:10px;">'
    f'<div><span class="tag-chip">DAILY CHART &amp; INDICATORS</span><div class="tab-banner-title">{market_data["name"]} ({market_data["ticker"]}) 일간 차트 · 이평선·볼린저·타점</div></div>'
    f'<div class="chart-meta-stack">'
    f'<span>20일선 {market_data["ma20"]:{fmt}}{unit} · 60일선 {market_data["ma60"]:{fmt}}{unit}</span>'
    f'<span>Z-Score {tech["z_score"]:+.2f}σ · StochRSI {tech["stoch_rsi"]:.1f} · ATR {tech["atr_pct"]:.2f}%</span>'
    f'</div></div></div>',
    unsafe_allow_html=True,
)
_render_plotly(build_price_chart(market_data, chart_height=350, show_trade_lines=True), config=TOUCH_CHART_CONFIG, key="top_daily_chart")

tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9 = st.tabs([
    "1. VIX · 채권 & 글로벌 수급",
    "2. 종목 수급 (외국인·기관)",
    "3. 국내증권 · 해외IB 컨센서스",
    "4. 거시·미시 지표",
    "5. 최근 뉴스 (호재 vs 악재)",
    "6. 기술적 매수·매도 & 시나리오",
    "7. 퀀트 추천 종목 (3개월+ 중장기)",
    "8. 계좌별 인기 ETF (최근 6개월)",
    "9. 월배당 TOP 7 (분배율·TR)",
])

with tab1:
    st.markdown('<div class="sub-card"><span class="tag-chip">SENTIMENT · VOLATILITY & BONDS</span><div class="tab-banner-title">나스닥 100 선물, CNN 공포·탐욕 지수, VIX 및 주요 채권 지표</div></div>', unsafe_allow_html=True)
    vix_series = fetch_vix_history("6mo")
    cnn_fg = fetch_cnn_fear_and_greed(vix_bonds["VIX"]["val"] if vix_bonds.get("VIX") else None, vix_series)
    df_global = fetch_global_flows()

    vix_d, us10_d, us3m_d, tlt_d, hyg_d, spr_val = (vix_bonds.get(k) for k in ("VIX", "US10Y", "US3M", "TLT", "HYG", "spread_10y_3m"))
    tiles = [
        ("나스닥 100 선물 (NQ=F)", f"{nq_d['val']:,.2f}" if nq_d else "-", f"전일비 {nq_d['chg']:+.2f} ({nq_d['pct']:+.2f}%)" if nq_d else "조회 대기", "해외 야간·기술주 선행 온도 참고 지표"),
        ("CBOE VIX 지수", f"{vix_d['val']:.2f}" if vix_d else "-", f"전일비 {vix_d['chg']:+.2f} ({vix_d['pct']:+.2f}%)" if vix_d else "조회 대기", "20 미만 안정, 20~30 경계, 30 이상 공포 구간"),
        ("미국 10년물 국채금리", f"{us10_d['val']:.2f}%" if us10_d else "-", f"전일비 {us10_d['chg']:+.2f}%p" if us10_d else "조회 대기", "장기 할인율·성장주 밸류에이션 기준 금리"),
        ("미 10Y-3M 금리차", f"{spr_val:+.2f}%p" if spr_val is not None else "-", f"3개월물 {us3m_d['val']:.2f}%" if us3m_d else "단기금리 대기", "플러스 전환/확대 시 경기·유동성 국면 점검"),
        ("미 장기국채 ETF (TLT)", f"${tlt_d['val']:.2f}" if tlt_d else "-", f"전일비 {tlt_d['pct']:+.2f}%" if tlt_d else "조회 대기", "금리 하락·안전선호 유입 시 반등, 금리 상승 시 하락"),
        ("미 하이일드 채권 (HYG)", f"${hyg_d['val']:.2f}" if hyg_d else "-", f"전일비 {hyg_d['pct']:+.2f}%" if hyg_d else "조회 대기", "신용스프레드 안정 여부 확인 (하락 시 신용 경계)"),
    ]
    for c_box, (lbl, v_s, s_s, g_s) in zip(st.columns(6), tiles):
        with c_box:
            st.markdown(_stat_tile_html(lbl, v_s, s_s, g_s), unsafe_allow_html=True)
    st.write("")
    gl, gr = st.columns([1.05, 1.55])
    with gl:
        st.markdown(build_cnn_fear_greed_html(cnn_fg), unsafe_allow_html=True)
    with gr:
        _render_plotly(build_vix_chart(vix_series), config=TOUCH_CHART_CONFIG, key="vix_chart")

    st.write("")
    st.markdown('<div class="sub-card"><span class="tag-chip">GLOBAL SECTOR & REGION FLOWS</span><div class="tab-banner-title">글로벌 업종·지역 ETF 자금 순환 및 상대 강도</div></div>', unsafe_allow_html=True)
    if not df_global.empty:
        _render_df(df_global)
        fig_f = go.Figure()
        fig_f.add_trace(go.Bar(x=df_global["ETF"], y=[float(str(x).replace("%", "")) for x in df_global["1개월 수익"]], name="1개월 수익률(%)", marker_color="#4f46e5"))
        fig_f.add_trace(go.Bar(x=df_global["ETF"], y=[float(str(x).replace("%", "")) for x in df_global["3개월 수익"]], name="3개월 수익률(%)", marker_color="#0ea5e9"))
        fig_f.update_layout(**_base_bar_layout(height=270, barmode="group"))
        _render_plotly(fig_f, config=TOUCH_CHART_CONFIG, key="global_flow_bar")
    else:
        st.info("글로벌 업종·지역 ETF 데이터를 불러오지 못했습니다.")

with tab2:
    st.markdown(f'<div class="sub-card"><span class="tag-chip">INVESTOR FLOWS</span><div class="tab-banner-title">{market_data["name"]} 외국인·기관 순매매 동향 및 5일 거래량 대비 수급 강도</div></div>', unsafe_allow_html=True)
    if market_data["is_kr"]:
        if kis_err:
            st.caption(f"KIS 시세 연동 안내: {kis_err} (NAVER·KRX 수급 데이터 병행 표시)")
        nt_list = naver_fund.get("naver_deal_trends") or []
        f_rows = []
        if kis_flow:
            for r in kis_flow[:7]:
                if isinstance(r, dict):
                    fq = _safe_signed_float(r.get("frgn_ntby_qty"))
                    oq = _safe_signed_float(r.get("orgn_ntby_qty"))
                    pq = _safe_signed_float(r.get("prsn_ntby_qty"))
                    if fq is not None or oq is not None:
                        f_rows.append({"일자": str(r.get("stck_bsop_date") or "-"), "외국인 순매수(주)": int(round(fq or 0)), "기관 순매수(주)": int(round(oq or 0)), "개인 순매수(주)": int(round(pq or 0)) if pq is not None else 0})
        if not f_rows and nt_list:
            for r in nt_list[:7]:
                if isinstance(r, dict):
                    fq = _safe_signed_float(r.get("foreignerPureBuyQuant") or r.get("frgnPureBuyQuant"))
                    oq = _safe_signed_float(r.get("organPureBuyQuant") or r.get("orgnPureBuyQuant"))
                    pq = _safe_signed_float(r.get("indiPureBuyQuant") or r.get("prsnPureBuyQuant"))
                    f_rows.append({"일자": str(r.get("bizdate") or "-"), "외국인 순매수(주)": int(round(fq or 0)), "기관 순매수(주)": int(round(oq or 0)), "개인 순매수(주)": int(round(pq or 0)) if pq is not None else 0})
        if f_rows:
            df_f = pd.DataFrame(f_rows)
            f_sum5 = int(df_f["외국인 순매수(주)"].head(5).sum())
            o_sum5 = int(df_f["기관 순매수(주)"].head(5).sum())
            fr_r = quant_meta.get("frgn_vol_ratio_pct")
            ir_r = quant_meta.get("inst_vol_ratio_pct")
            c_m1, c_m2, c_m3, c_m4 = st.columns(4)
            with c_m1:
                st.markdown(_stat_tile_html("외국인 5일 누적", f"{f_sum5:+,d}주", f"거래량 대비 {fr_r:+.2f}%" if fr_r is not None else "집계 기준", "5일 평균 거래량 대비 순매수 강도"), unsafe_allow_html=True)
            with c_m2:
                st.markdown(_stat_tile_html("기관 5일 누적", f"{o_sum5:+,d}주", f"거래량 대비 {ir_r:+.2f}%" if ir_r is not None else "집계 기준", "연기금·투신 등 기관 누적 수급"), unsafe_allow_html=True)
            with c_m3:
                st.markdown(_stat_tile_html("외국인 소진율", _fmt_num(frgn_rate, "%"), "NAVER/KIS 기준", "높을수록 외인 수급 탄력 민감"), unsafe_allow_html=True)
            with c_m4:
                st.markdown(_stat_tile_html("수급·변동성 점수", f"{q_scores['flow']}점", f"중립대비 {n_ctr['flow']:+.1f}pt", quant_meta["flow_sub"]), unsafe_allow_html=True)
            st.write("")
            _render_df(df_f)
            fig_fl = go.Figure()
            fig_fl.add_trace(go.Bar(x=df_f["일자"], y=df_f["외국인 순매수(주)"], name="외국인", marker_color="#4f46e5"))
            fig_fl.add_trace(go.Bar(x=df_f["일자"], y=df_f["기관 순매수(주)"], name="기관", marker_color="#0ea5e9"))
            fig_fl.update_layout(**_base_bar_layout(height=270, barmode="group"))
            _render_plotly(fig_fl, config=TOUCH_CHART_CONFIG, key="kr_flow_bar")
        else:
            st.info("일별 외국인·기관 순매매 데이터가 아직 집계되지 않았습니다.")
    else:
        st.info("미국·글로벌 종목은 거래소별 실시간 투자자 주체 수급 대신 상대거래량(Vol Ratio), VIX 및 뉴스·IB 플로우를 반영합니다.")

with tab3:
    st.markdown(f'<div class="sub-card"><span class="tag-chip">CONSENSUS & IB RESEARCH</span><div class="tab-banner-title">{market_data["name"]} 국내 증권사·해외 IB 컨센서스 및 목표주가</div></div>', unsafe_allow_html=True)
    if market_data["is_kr"]:
        t_m, t_h, t_l = kr_consensus.get("target_mean"), kr_consensus.get("target_high"), kr_consensus.get("target_low")
        up_m = ((float(t_m) / market_data["price"] - 1.0) * 100.0) if (_is_valid_num(t_m) and market_data["price"] > 0) else None
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown(_stat_tile_html("컨센서스 의견", str(kr_consensus.get("recomm_label") or "매수 우위"), f"집계 {kr_consensus.get('analyst_cnt') or 0}건", "국내 리서치·KIS 의견 기준"), unsafe_allow_html=True)
        with c2:
            st.markdown(_stat_tile_html("평균 목표주가", f"{float(t_m):,.0f}원" if _is_valid_num(t_m) else "-", f"괴리 여력 {up_m:+.1f}%" if up_m is not None else "목표가 미집계", "현재가 대비 중장기 기대 여력"), unsafe_allow_html=True)
        with c3:
            st.markdown(_stat_tile_html("목표가 밴드", f"{float(t_l):,.0f}~{float(t_h):,.0f}원" if (_is_valid_num(t_l) and _is_valid_num(t_h)) else "-", "최저~최고 범위", "증권사 간 시각 편차 확인"), unsafe_allow_html=True)
        with c4:
            st.markdown(_stat_tile_html("컨센서스 점수", f"{q_scores['ib']}점", f"중립대비 {n_ctr['ib']:+.1f}pt", quant_meta["ib_sub"]), unsafe_allow_html=True)
        st.write("")
        reps = kr_consensus.get("reports") or []
        if reps:
            df_r = pd.DataFrame(reps)
            if "목표주가" in df_r.columns:
                df_r["목표주가"] = df_r["목표주가"].apply(lambda x: f"{float(x):,.0f}원" if _is_valid_num(x) else "-")
            _render_df(df_r)
    else:
        info = market_data.get("_info") or {}
        t_m = _safe_float(info.get("targetMeanPrice"))
        up_m = ((float(t_m) / market_data["price"] - 1.0) * 100.0) if (_is_valid_num(t_m) and market_data["price"] > 0) else None
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown(_stat_tile_html("투자의견", str(info.get("recommendationKey") or "N/A").upper(), f"애널리스트 {info.get('numberOfAnalystOpinions') or '-'}명", "Finnhub·Yahoo 기준"), unsafe_allow_html=True)
        with c2:
            st.markdown(_stat_tile_html("평균 목표가", f"${float(t_m):,.2f}" if _is_valid_num(t_m) else "-", f"괴리 여력 {up_m:+.1f}%" if up_m is not None else "목표가 미집계", "현재가 대비 기대 여력"), unsafe_allow_html=True)
        with c3:
            th, tl = _safe_float(info.get("targetHighPrice")), _safe_float(info.get("targetLowPrice"))
            st.markdown(_stat_tile_html("목표가 레인지", f"${tl:,.2f}~${th:,.2f}" if (_is_valid_num(tl) and _is_valid_num(th)) else "-", "최저~최고", "해외 IB 목표가 분포"), unsafe_allow_html=True)
        with c4:
            st.markdown(_stat_tile_html("컨센서스 점수", f"{q_scores['ib']}점", f"중립대비 {n_ctr['ib']:+.1f}pt", quant_meta["ib_sub"]), unsafe_allow_html=True)

    st.write("")
    gib = market_data.get("global_ib_reports") or []
    st.markdown('<div class="sub-card"><span class="tag-chip">GLOBAL IB NEWS</span><div class="tab-banner-title">해외 IB 코멘트·리포트 요약</div></div>', unsafe_allow_html=True)
    if gib:
        _render_df(pd.DataFrame(gib))
    else:
        st.info("최근 21~30일 내 수집된 해외 IB 코멘트가 없습니다.")

with tab4:
    st.markdown(f'<div class="sub-card"><span class="tag-chip">MACRO & MICRO METRICS</span><div class="tab-banner-title">{market_data["name"]} 밸류에이션·추세·거시 지표</div></div>', unsafe_allow_html=True)
    m_tiles = [
        ("PER (후행)", _fmt_num(per_val, "x", ",.1f"), "이익 대비 주가 수준", "업종 평균·추정 PER과 비교"),
        ("추정/선행 PER", _fmt_num(fwd_per_val, "x", ",.1f"), "이익수익률(E/P) 산출 기준", "낮을수록 밸류 매력 우위"),
        ("PBR", _fmt_num(pbr_val, "x", ",.2f"), "순자산 대비 주가 수준", "ROE 대비 적정성 점검"),
        ("52주 최고·최저", f"{market_data['high_52w']:{fmt}} / {market_data['low_52w']:{fmt}}", unit, "현재 위치 및 이격 확인"),
        ("60일선 괴리율", f"{quant_meta['g60_pct']:+.2f}%", f"ATR보정 {quant_meta['norm_trend_60']:+.2f}σ", "중기 추세 유지 여부"),
        ("미 10년물 / VIX", f"{quant_meta['y10']:.2f}% / {quant_meta['vix_val']:.1f}", f"거시 {q_scores['macro']} · 미시 {q_scores['micro']}", "금리·변동성 환경"),
    ]
    for c_box, (lbl, v_s, s_s, g_s) in zip(st.columns(6), m_tiles):
        with c_box:
            st.markdown(_stat_tile_html(lbl, v_s, s_s, g_s), unsafe_allow_html=True)

with tab5:
    nb = market_data.get("news_bundle") or {}
    st.markdown(f'<div class="news-verdict-box"><div style="font-size:0.78rem; font-weight:800; color:#4338ca;">뉴스 온도 요약 · {html.escape(str(nb.get("dominant") or "혼조"))}</div><div style="font-size:0.9rem; color:#0f172a; margin-top:4px;">{nb.get("summary_line") or ""}</div></div>', unsafe_allow_html=True)
    nl, nr = st.columns(2)
    for col_n, bucket_key, heading in [(nl, "pos", "긍정 · 호재 재료 TOP 10"), (nr, "neg", "부정 · 악재 및 경계 재료 TOP 10")]:
        with col_n:
            st.markdown(f'<div class="sub-card"><div class="tab-banner-title" style="margin-top:0;">{heading}</div>', unsafe_allow_html=True)
            items = nb.get(bucket_key) or []
            if not items:
                st.info("표시할 뉴스가 없습니다.")
            for it in items:
                ko_t = html.escape(str(it.get("ko_title") or it.get("title") or ""))
                orig_t = html.escape(str(it.get("title") or ""))
                src_t = html.escape(str(it.get("source") or ""))
                dt_t = html.escape(str(it.get("pub_date") or ""))
                safe_u = _sanitize_url(it.get("url") or "")
                title_h = f'<a class="news-link" href="{safe_u}" target="_blank" rel="noopener noreferrer">{ko_t}</a><a class="news-ext-pill" href="{safe_u}" target="_blank" rel="noopener noreferrer">원문</a>' if safe_u else ko_t
                orig_h = f'<div class="news-item-orig">{orig_t}</div>' if (orig_t and orig_t != ko_t) else ""
                st.markdown(f'<div class="news-item"><div class="news-item-title">{title_h}</div>{orig_h}<div class="news-item-orig">{src_t} · {dt_t}</div></div>', unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)

with tab6:
    st.markdown(f'<div class="sub-card"><span class="tag-chip">TECHNICAL SCENARIOS</span><div class="tab-banner-title">{tech["signal_title"]}</div><div style="font-size:0.86rem; color:#334155; margin-top:6px;">{tech["signal_desc"]}</div></div>', unsafe_allow_html=True)
    t_cols = st.columns(7)
    levels = [
        ("1차 매수", tech["buy_1"], "볼린저 하단·단기 지지", "tech-card-buy"),
        ("2차 매수", tech["buy_2"], "20일선 눌림목", "tech-card-buy"),
        ("3차 매수", tech["buy_3"], "60일선·방어 지지", "tech-card-buy"),
        ("1차 익절", tech["sell_1"], "단기 반등 목표", "tech-card-sell"),
        ("2차 익절", tech["sell_2"], "볼린저 상단 근접", "tech-card-sell"),
        ("3차 익절", tech["sell_3"], "추세 확장 목표", "tech-card-sell"),
        ("손절·관망", tech["stop_ref"], "추세 훼손 기준", "tech-card-stop"),
    ]
    for c_t, (lbl, val, sub, cls) in zip(t_cols, levels):
        with c_t:
            st.markdown(f'<div class="tech-target-card {cls}"><div class="tech-target-lbl">{lbl}</div><div class="tech-target-val">{val:{fmt}}{unit}</div><div class="tech-target-sub">{sub}</div></div>', unsafe_allow_html=True)

with tab7:
    st.markdown('<div class="sub-card"><span class="tag-chip">QUANT SCREENER · 3M+</span><div class="tab-banner-title">퀀트 유니버스 스크리너 (국내 20종목 · 미국 20종목)</div><div style="font-size:0.84rem; color:#475569; margin-top:4px;">6대 전략 섹터 가중치, ROE·영업이익률, 밸류에이션 및 60·120일 추세를 반영해 중장기·블렌드 점수를 산출합니다.</div></div>', unsafe_allow_html=True)
    sc_l, sc_r, sc_b = st.columns([1.2, 1.2, 1.0])
    with sc_l:
        mkt_choice = st.radio("시장 선택", ["국내 (KR 20)", "미국 (US 20)"], horizontal=True, key="screener_mkt_choice")
    with sc_r:
        rank_axis = st.selectbox("정렬 기준", ["중장기 블렌드(60L+40M)", "장기 퀄리티·가치", "중기 추세·모멘텀"], key="screener_axis_choice")
    with sc_b:
        if st.button("퀀트 유니버스 재계산", key="refresh_screener_btn"):
            run_quant_screener.clear()
            _fetch_screener_ticker_meta.clear()
            st.rerun()

    mkt_key = "KR" if mkt_choice.startswith("국내") else "US"
    with st.spinner("유니버스 퀀트 점수 계산 중..."):
        rows_sc = run_quant_screener(mkt_key)

    if rows_sc:
        sort_key = "score_blend" if rank_axis.startswith("중장기") else ("score_long" if rank_axis.startswith("장기") else "score_mid")
        reason_key = "reason_blend" if rank_axis.startswith("중장기") else ("reason_long" if rank_axis.startswith("장기") else "reason_mid")
        card_cls = "rec-card-blend" if rank_axis.startswith("중장기") else ("rec-card-long" if rank_axis.startswith("장기") else "rec-card-mid")
        ranked = sorted(rows_sc, key=lambda x: (x[sort_key], x["score_long"], x["score_mid"]), reverse=True)

        top_picks = [(f"{r['name']} ({r['ticker']})", r[reason_key]) for r in ranked[:5]]
        _render_pick5_box(f"{mkt_choice} · {rank_axis} TOP 5 요약", top_picks)

        for idx, r in enumerate(ranked[:10], start=1):
            p_fmt = ",.0f" if r["is_kr"] else ",.2f"
            p_unit = "원" if r["is_kr"] else " USD"
            st.markdown(
                f'<div class="rec-card {card_cls}"><div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">'
                f'<div><span class="rec-rank-pill">#{idx}</span><strong style="font-size:1.0rem; color:#0f172a;">{html.escape(r["name"])}</strong> <span style="color:#64748b; font-size:0.82rem;">{html.escape(r["ticker"])} · {html.escape(r["sector"])}</span></div>'
                f'<span class="rec-score-pill">점수 {r[sort_key]}점 (장기 {r["score_long"]} · 중기 {r["score_mid"]})</span></div>'
                f'<div class="rec-metrics">현재가 {r["price"]:{p_fmt}}{p_unit} ({r["chg_pct"]:+.2f}%) · 60D {r["g60"]:+.1f}% · 120D {r["g120"]:+.1f}%'
                f'{" · PER " + f"{r[\"per\"]:.1f}x" if _is_valid_num(r["per"]) else ""}'
                f'{" · ROE " + f"{r[\"roe\"]:.1f}%" if _is_valid_num(r["roe"]) else ""}'
                f'{" · 목표여력 " + f"{r[\"upside\"]:+.1f}%" if _is_valid_num(r["upside"]) else ""}</div>'
                f'<div class="rec-reason">{html.escape(r[reason_key])}</div></div>',
                unsafe_allow_html=True,
            )

        pick_labels = [f"{r['name']} ({r['ticker']})" for r in ranked]
        sel_pick = st.selectbox("추천 종목 바로 조회", pick_labels, key="screener_jump_select")
        if st.button("선택 종목 메인 대시보드에서 열기", key="screener_jump_btn"):
            chosen = ranked[pick_labels.index(sel_pick)]
            st.session_state["_pending_selected_query"] = chosen["name"]
            st.rerun()
    else:
        st.info("스크리너 데이터를 불러오지 못했습니다.")

with tab8:
    st.markdown('<div class="sub-card"><span class="tag-chip">ACCOUNT ETFs · 6M</span><div class="tab-banner-title">계좌별 인기 ETF (ISA · 연금저축 · IRP · 일반증권)</div></div>', unsafe_allow_html=True)
    acct_names = [a["account_key"] for a in ACCOUNT_POPULAR_ETFS_6M]
    acct_sel = st.radio("계좌 선택", acct_names, horizontal=True, key="acct_tab_radio")
    acct_obj = next((a for a in ACCOUNT_POPULAR_ETFS_6M if a["account_key"] == acct_sel), ACCOUNT_POPULAR_ETFS_6M[0])

    _render_pick5_box(f"{acct_sel} 계좌 핵심 추천 5선", ACCOUNT_PICKS_BY_KEY.get(acct_sel, []))
    st.markdown(f'<div class="sub-card"><div style="font-size:0.86rem; color:#1e293b;"><b>세제 혜택:</b> {html.escape(acct_obj["tax_benefit"])}<br><b>운용 팁:</b> {html.escape(acct_obj["strategy_note"])}</div></div>', unsafe_allow_html=True)

    syms_acct = tuple(e["ticker"] for e in acct_obj["popular_etfs"])
    with st.spinner("계좌별 ETF 실시간 시세·6개월 수익률 집계 중..."):
        snap_map = fetch_snapshot_prices_map(syms_acct)
        live_names = fetch_live_etf_names_map(syms_acct)

    acct_rows = []
    for i, e in enumerate(acct_obj["popular_etfs"], start=1):
        sym = e["ticker"]
        sn = snap_map.get(sym) or {}
        pr = sn.get("price")
        is_kr_e = sn.get("is_kr", sym.endswith((".KS", ".KQ")))
        p_str = f"{pr:,.0f}원" if (_is_valid_num(pr) and is_kr_e) else (f"${pr:,.2f}" if _is_valid_num(pr) else "-")
        chg_s = f"{sn['chg_pct']:+.2f}%" if _is_valid_num(sn.get("chg_pct")) else "-"
        r6_s = f"{sn['ret_6m_pct']:+.1f}%" if _is_valid_num(sn.get("ret_6m_pct")) else "-"
        acct_rows.append({
            "순위": i,
            "ETF명": live_names.get(sym) or e["etf"],
            "티커": sym,
            "분류": e["category"],
            "현재가": p_str,
            "일간": chg_s,
            "6M 수익": r6_s,
            "편입 이유": e["why"],
        })
    _render_df(pd.DataFrame(acct_rows))

with tab9:
    st.markdown('<div class="sub-card"><span class="tag-chip">MONTHLY DIVIDEND · TR</span><div class="tab-banner-title">월배당 TOP 7 (분배율 + 6개월 토탈리턴 종합 랭킹)</div><div style="font-size:0.84rem; color:#475569; margin-top:4px;">명목 분배율뿐 아니라 6개월 가격 변동과 배당을 합산한 토탈리턴(TR)을 함께 반영합니다.</div></div>', unsafe_allow_html=True)
    if st.button("분배율·TR 재계산", key="refresh_div_tr_btn"):
        compute_6m_total_return_pct.clear()
        fetch_snapshot_prices_map.clear()
        fetch_live_etf_names_map.clear()
        st.rerun()

    with st.spinner("월배당 TOP 7 6개월 TR 및 시세 집계 중..."):
        ranked_div = rank_monthly_dividend_top7(MONTHLY_DIVIDEND_TOP_7)
        div_syms = tuple(x["ticker"] for x in ranked_div)
        div_snap = fetch_snapshot_prices_map(div_syms)
        div_names = fetch_live_etf_names_map(div_syms)

    for rank_i, item in enumerate(ranked_div, start=1):
        sym = item["ticker"]
        nm = div_names.get(sym) or item["name"]
        sn = div_snap.get(sym) or {}
        pr = sn.get("price")
        pr_str = f"{pr:,.0f}원" if _is_valid_num(pr) else "-"
        tr_val = item.get("actual_6m_tr_pct")
        tr_str = f"{tr_val:+.2f}%" if _is_valid_num(tr_val) else "집계대기"
        card_cls = "tr-top-card" if rank_i <= 2 else "div-top-card"
        st.markdown(
            f'<div class="rec-card {card_cls}"><div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">'
            f'<div><span class="rec-rank-pill">#{rank_i}</span><strong style="font-size:1.0rem; color:#0f172a;">{html.escape(nm)}</strong> <span style="color:#64748b; font-size:0.82rem;">{html.escape(sym)} · {html.escape(item["strategy"])}</span></div>'
            f'<div style="display:flex; gap:6px; flex-wrap:wrap;"><span class="div-rate-pill">{html.escape(item["rate_label"])}</span><span class="tr-rate-pill">6M TR {tr_str} · 종합 {item["combo_score"]}점</span></div></div>'
            f'<div class="rec-metrics">현재가 {pr_str} · 판정: {html.escape(item["verdict"])} ({html.escape(item["tr_calc_mode"])})</div>'
            f'<div class="rec-reason">{html.escape(item["note"])}</div></div>',
            unsafe_allow_html=True,
        )
