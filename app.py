from styles import configure_page, inject_styles, _stat_tile_html, _base_bar_layout
from styles import _base_bar_layout
from styles import configure_page, inject_styles, _stat_tile_html
from concurrent.futures import ThreadPoolExecutor
import html
import inspect
import os
import re

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from charts import (
    build_cnn_fear_greed_html,
    build_price_chart,
    build_vix_chart,
)
from config import (
    TOUCH_CHART_CONFIG,
    ACCOUNT_PICKS_BY_KEY,
    ACCOUNT_POPULAR_ETFS_6M,
    KST_TZ,
    MONTHLY_DIVIDEND_TOP_7,
    REGION_ETFS,
    SECTOR_ETFS,
)
from data_global import (
    fetch_cnn_fear_and_greed,
    fetch_global_flows,
    fetch_vix_bonds_and_fx,
    fetch_vix_history,
    fetch_real_market_data,
)
from data_kr import (
    build_kr_consensus_bundle,
    fetch_kis_full_data,
    fetch_kospi200_futures,
    fetch_live_etf_names_map,
    fetch_snapshot_prices_map,
    rank_monthly_dividend_top7,
    resolve_ticker,
)
from quant_engine import (
    build_mid_long_term_view,
    compute_quant_scores,
    run_quant_screener,
)
from utils import (
    _fmt_num,
    _get_query_param_admin,
    _is_valid_num,
    _normalize_ymd,
    _safe_float,
    _safe_signed_float,
    _sanitize_url,
    get_secret_or_env,
    now_kst,
    is_kr_market_closed,
)
configure_page()
inject_styles()
# SKYLIT_BRIEF_MODE_TOGGLE
_, tog_col = st.columns([7.5, 2.5], vertical_alignment="center")
with tog_col:
    brief_mode = st.toggle(
        "VIP View",
        value=bool(st.session_state.get("skylit_brief_mode", False)),
        key="skylit_brief_mode",
        help="VIP 공유용 요약 화면",
    )
if brief_mode:
    st.caption("VIP View ON · 4-Factor 상세 숨김 및 하단 탭 요약")
st.set_page_config(
    page_title="Skylit Stock Intelligence · Quant v3.5",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _supports_width_param(fn) -> bool:
    try:
        return "width" in inspect.signature(fn).parameters
    except Exception:
        return False


_HAS_CHART_WIDTH = _supports_width_param(st.plotly_chart)
_HAS_DF_WIDTH = _supports_width_param(st.dataframe)
_HAS_BTN_WIDTH = _supports_width_param(st.button)


def _render_plotly(fig: go.Figure, config: dict, key: str):
    if _HAS_CHART_WIDTH:
        st.plotly_chart(fig, width="stretch", config=config, key=key)
    else:
        st.plotly_chart(fig, use_container_width=True, config=config, key=key)


def _render_df(df: pd.DataFrame, hide_index: bool = True):
    if df is None or df.empty:
        return
    if _HAS_DF_WIDTH:
        st.dataframe(df, width="stretch", hide_index=hide_index)
    else:
        st.dataframe(df, use_container_width=True, hide_index=hide_index)


def _render_primary_button(label: str, key: str | None = None) -> bool:
    kw = {"type": "primary"}
    if key is not None:
        kw["key"] = key
    if _HAS_BTN_WIDTH:
        kw["width"] = "stretch"
    else:
        kw["use_container_width"] = True
    return st.button(label, **kw)


def _render_pick5_box(title: str, picks: list[tuple[str, str]]):
    items_html = "".join(
        f"<li><b>{html.escape(name)}</b>: {html.escape(reason)}</li>"
        for name, reason in picks
    )
    st.markdown(
        f"<div class='pick5-card'><div class='pick5-title'>{html.escape(title)}</div>"
        f"<ul class='pick5-list'>{items_html}</ul></div>",
        unsafe_allow_html=True,
    )


def _sync_kr_market_price(market_data: dict, kis_price: dict | None, naver_fund: dict, kst_dt) -> str:
    if not market_data["is_kr"]:
        return ""
    closed = is_kr_market_closed(kst_dt, naver_fund)
    kis_curr = _safe_float(kis_price.get("stck_prpr")) if isinstance(kis_price, dict) else None
    kis_chg = _safe_signed_float(kis_price.get("prdy_vrss")) if isinstance(kis_price, dict) else None
    kis_rate = _safe_signed_float(kis_price.get("prdy_ctrt")) if isinstance(kis_price, dict) else None

    cl = market_data["hist"]["Close"].astype(float)
    last_c = float(cl.iloc[-1]) if len(cl) >= 1 else None
    prev_c = float(cl.iloc[-2]) if len(cl) >= 2 else last_c

    if kis_curr is not None:
        market_data["price"] = kis_curr
        if kis_chg is not None:
            market_data["chg"] = kis_chg
            base = kis_curr - kis_chg
            market_data["chg_pct"] = (
                kis_rate
                if kis_rate is not None
                else ((kis_chg / base * 100.0) if base > 0 else 0.0)
            )
        elif prev_c and prev_c > 0:
            market_data["chg"] = kis_curr - prev_c
            market_data["chg_pct"] = (market_data["chg"] / prev_c) * 100.0
    elif closed and last_c is not None:
        market_data["price"] = last_c
        if prev_c and prev_c > 0:
            market_data["chg"] = last_c - prev_c
            market_data["chg_pct"] = (market_data["chg"] / prev_c) * 100.0
    elif naver_fund.get("price") is not None:
        market_data["price"] = float(naver_fund["price"])
        if naver_fund.get("chg") is not None:
            market_data["chg"] = float(naver_fund["chg"])
        if naver_fund.get("chg_pct") is not None:
            market_data["chg_pct"] = float(naver_fund["chg_pct"])

    if not market_data["hist"].empty:
        from quant_engine import build_technical_signals

        market_data["hist"].loc[market_data["hist"].index[-1], "Close"] = market_data["price"]
        cs = market_data["hist"]["Close"].astype(float)
        market_data["ma20_series"] = cs.rolling(20, min_periods=1).mean()
        market_data["ma60_series"] = cs.rolling(60, min_periods=1).mean()
        market_data["ma20"] = float(market_data["ma20_series"].iloc[-1])
        market_data["ma60"] = float(market_data["ma60_series"].iloc[-1])
        market_data["tech"] = build_technical_signals(
            cs, market_data["ma20"], market_data["ma60"], market_data["low_52w"], market_data["hist"]
        )

    if not closed:
        return '<span class="live-dot-badge">장중 실시간</span>'
    dt_lbl = f" ({market_data['hist'].index[-1].strftime('%m/%d')})" if not market_data["hist"].empty else ""
    return f'<span class="closed-badge">장마감 종가{dt_lbl}</span>'



# ---------------- 비밀 키 & URL 기반 관리자 사이드바 ----------------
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
if nq_d:
    nq_cls = "nq-pill-pos" if nq_d["chg"] >= 0 else "nq-pill-neg"
    nq_badge = f'<span class="{nq_cls}">NQ=F {nq_d["val"]:,.2f} ({nq_d["pct"]:+.2f}%)</span>'
else:
    nq_badge = '<span class="meta-pill">NQ=F -</span>'

if k200_fut:
    k200_cls = "nq-pill-pos" if k200_fut["chg"] >= 0 else "nq-pill-neg"
    k200_badge = f'<span class="{k200_cls}">K200선물 {k200_fut["val"]:,.2f} ({k200_fut["pct"]:+.2f}%)</span>'
else:
    k200_badge = '<span class="meta-pill">K200선물 -</span>'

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
    user_query = st.text_input(
        "종목 검색",
        key="selected_query",
        label_visibility="collapsed",
        placeholder="한글 종목명·우선주·ETF 또는 티커 입력 (예: 삼성전자, 현대차2우B, 한미반도체, NVDA, SCHD)",
    )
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
            tm_txt = f" {n_tm}집계" if n_tm else ""
            frgn_qty, src_note = n_qty, f"KRX 잠정{tm_txt}"
        elif k_qty is not None and k_ymd == today_ymd:
            frgn_qty, src_note = k_qty, "KIS 잠정"
        elif k_intra is not None and abs(k_intra) > 0:
            frgn_qty, src_note = k_intra, "KIS 실시간추정"
    else:
        for q_v, d_v in [(n_qty, n_ymd), (k_qty, k_ymd)]:
            if q_v is not None and d_v == today_ymd:
                frgn_qty, src_note, is_final = q_v, f"{today_mmdd} 확정", True
                break
        if frgn_qty is None:
            for q_v, d_v in [(n_qty, n_ymd), (k_qty, k_ymd)]:
                if q_v is not None and len(d_v) == 8:
                    frgn_qty, src_note, is_final = q_v, f"{d_v[4:6]}/{d_v[6:8]} 확정·당일미반영", True
                    break

    if closed and is_final:
        badge_h = '<span class="closed-badge">장마감 확정</span>'
    elif closed:
        badge_h = '<span class="closed-badge">장마감</span>'
    else:
        badge_h = '<span class="live-dot-badge">장중 잠정</span>'

    if frgn_qty is not None:
        qi = int(round(frgn_qty))
        eok = (qi * market_data["price"]) / 1e8 if market_data["price"] > 0 else 0.0
        dir_txt = "순매수" if qi > 0 else ("순매도" if qi < 0 else "보합")
        sub_t = f"약 {eok:+,.0f}억 · {dir_txt} ({src_note})" if abs(eok) >= 1 else f"{dir_txt} ({src_note})"
        val_cls = "frgn-buy" if qi > 0 else ("frgn-sell" if qi < 0 else "")
        right_box_html = (
            f'<div class="ext-price-box"><div class="ext-price-lbl">{badge_h}<span>외국인 순매매</span></div>'
            f'<div class="ext-price-val {val_cls}">{qi:+,d}주</div><div class="ext-price-sub">{sub_t}</div></div>'
        )
    else:
        right_box_html = (
            f'<div class="ext-price-box"><div class="ext-price-lbl">{badge_h}<span>외국인 순매매</span></div>'
            f'<div class="ext-price-val" style="color:#64748b;">집계 대기</div>'
            f'<div class="ext-price-sub">09:30 첫 장중잠정 집계 전</div></div>'
        )
else:
    ext = market_data.get("ext_est")
    if ext:
        ext_cls = "ext-chg-pos" if ext["diff"] >= 0 else "ext-chg-neg"
        right_box_html = (
            f'<div class="ext-price-box"><div class="ext-price-lbl">{ext["label"]}</div>'
            f'<div><span class="ext-price-val">{ext["price"]:{fmt}}{unit}</span>'
            f'<span class="{ext_cls}">({ext["pct"]:+.2f}%)</span></div></div>'
        )
    else:
        right_box_html = ""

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
upside_str = (
    f" (컨센서스 목표가 여력 {((t_mean_active / market_data['price'] - 1) * 100):+.1f}%)"
    if (t_mean_active and market_data["price"] > 0)
    else ""
)
if tech["z_score"] <= -1.5 and total_score >= 65:
    cons_buy = f"1차({tech['buy_1']:{fmt}}{unit})·2차({tech['buy_2']:{fmt}}{unit}) 분할 매집 유리"
elif market_data["price"] >= market_data["ma20"]:
    cons_buy = f"추격 매수보다 20일선({market_data['ma20']:{fmt}}{unit}) 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 부근 눌림목 분할 접근"
else:
    cons_buy = f"반등 확인 후 20일선({market_data['ma20']:{fmt}}{unit}) 안착 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 지지 시 분할 매집"
cons_sell = (
    f"1차 익절 {tech['sell_1']:{fmt}}{unit}·2차 {tech['sell_2']:{fmt}}{unit} 단계적 비중 조절, "
    f"손절·관망 기준 {tech['stop_ref']:{fmt}}{unit} 이탈 시 리스크 관리{upside_str}"
)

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
    ib_lbl = "국내·IB 컨센" if market_data["is_kr"] else "해외IB 컨센"
    mini_items = [
        ("수급·변동성", "flow", q_scores["flow"], f"비중 {int(qw[0]*100)}%"),
        (ib_lbl, "ib", q_scores["ib"], f"비중 {int(qw[1]*100)}%"),
        ("거시(Macro)", "macro", q_scores["macro"], f"비중 {int(qw[2]*100)}%"),
        ("미시(Micro)", "micro", q_scores["micro"], f"비중 {int(qw[3]*100)}%"),
    ]
    mini_cols = st.columns(2) if False else st.columns(4)
for col_b, (lbl, fkey, sc, w_lbl) in zip(mini_cols, mini_items):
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
    r_col, t_col = st.columns([1.05, 1.95])
    with r_col:
        st.markdown(
            f'<div class="hero-card" style="text-align:center; display:flex; flex-direction:column; justify-content:center;">'
            f'<div style="font-size:0.82rem; font-weight:700; color:#475569; margin-bottom:10px;">퀀트 종합 매력도</div>'
            f'<div class="score-ring" style="background: conic-gradient(#4f46e5 {deg}deg, #e2e8f0 0deg);"><div class="score-ring-inner">'
            f'<div style="font-size:1.55rem; font-weight:800; color:#0f172a; line-height:1;">{total_score}</div>'
            f'<div style="font-size:0.7rem; color:#64748b; margin-top:2px;">/ 100점</div></div></div>'
            f'<div><span class="stance-pill">{stance_label}</span></div>'
            f'<div class="quant-badge-box">Quant v3.5 · 비중 {w_str}<br>최대견인: {top_drv[0]} ({top_drv[4]:+.1f}pt)</div></div>',
            unsafe_allow_html=True,
        )
    with t_col:
        st.markdown(
            f'<div class="hero-card">'
            f'<div class="thesis-pos"><div style="font-size:0.82rem; font-weight:800; color:#15803d; margin-bottom:4px;">핵심 상승 동력 (Quant Core Thesis)</div>'
            f'<div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{core_thesis}</div></div>'
            f'<div class="thesis-neg"><div style="font-size:0.82rem; font-weight:800; color:#b91c1c; margin-bottom:4px;">핵심 경계 리스크 (Quant Key Risk)</div>'
            f'<div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{key_risk}</div></div>'
            f'<div class="conservative-box"><div style="font-size:0.8rem; font-weight:800; color:#0f172a; margin-bottom:4px;">보수적 매수 · 매도 요약</div>'
            f'<div style="font-size:0.84rem; color:#1e293b; line-height:1.48;"><b>매수:</b> {cons_buy}<br><b>매도·방어:</b> {cons_sell}</div></div></div>',
            unsafe_allow_html=True,
        )

st.write("")
if not brief_mode:
    st.markdown(
        f'<div class="quant-audit-card">'
        f'<div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:8px;">'
        f'<div><span class="quant-nav-pill">QUANT v3.5 · FACTOR CONTRIBUTION</span>'
            f'<div class="quant-audit-heading-main" style="margin-top:6px;">4-Factor 퀀트 산출 및 팩터별 점수 기여도</div>'
        f'<div class="quant-audit-heading-sub">{html.escape(horizon)}</div></div>'
        f'<span style="font-size:0.76rem; color:#cbd5e1; font-family:\'JetBrains Mono\', monospace;">'
        f'기준(50점) + 순기여({quant_meta["total_net_from_50"]:+.1f}pt) = <b>{total_score}점</b> · ATR(14) {quant_meta["atr_pct"]:.2f}%</span></div>'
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
    f'<span>Z-Score {tech["z_score"]:+.2f}σ · StochRSI {tech["stoch_rsi"]:.1f} · ATR {tech["atr_pct"]:.2f}%</span>' if not brief_mode else ''
    f'</div></div></div>',
    unsafe_allow_html=True,
)
_render_plotly(build_price_chart(market_data, chart_height=350, show_trade_lines=True), config=TOUCH_CHART_CONFIG, key="top_daily_chart")

if brief_mode:
    st.caption("VIP View · 차트까지 표시 중 (상세 탭은 끄면 확인 가능)")
else:
    if "skylit_active_tab" not in st.session_state:
        st.session_state["skylit_active_tab"] = None
    tab_labels = ['글로벌 수급', '종목 수급', 'IB 컨센서스', '거시·미시', '뉴스', '매수·매도 전략', '추천 종목', '인기 ETF', '월배당 TOP 7']
    row1 = st.columns(5, gap="small")
    row2 = st.columns(4, gap="small")
    cols = list(row1) + list(row2)
    for col, lbl in zip(cols, tab_labels):
        is_sel = (st.session_state["skylit_active_tab"] == lbl)
        if col.button(lbl, key=f"tab_btn_{lbl}", use_container_width=True, type="primary" if is_sel else "secondary"):
            st.session_state["skylit_active_tab"] = None if is_sel else lbl
            st.rerun()
    active_tab = st.session_state["skylit_active_tab"]

    if active_tab == "글로벌 수급":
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

    elif active_tab == "종목 수급":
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
                    st.markdown(_stat_tile_html("5일 누적 외국인 순매수", f"{f_sum5:+,d}주", f"거래량 대비 {fr_r:+.2f}%" if fr_r is not None else "일별 합산", "플러스면 단기 외인 수급 유입 우위"), unsafe_allow_html=True)
                with c_m2:
                    st.markdown(_stat_tile_html("5일 누적 기관 순매수", f"{o_sum5:+,d}주", f"거래량 대비 {ir_r:+.2f}%" if ir_r is not None else "일별 합산", "외국인·기관 동반 순매수 시 추세 신뢰도 상승"), unsafe_allow_html=True)
                with c_m3:
                    st.markdown(_stat_tile_html("외국인 소진율", f"{frgn_rate:.2f}%" if _is_valid_num(frgn_rate) else "-", "KRX 공시 기준", "높을수록 외국인 수급 민감도 상승"), unsafe_allow_html=True)
                with c_m4:
                    st.markdown(_stat_tile_html("퀀트 수급 점수", f"{q_scores['flow']}점", f"중립대비 {n_ctr['flow']:+.1f}pt", quant_meta["flow_sub"]), unsafe_allow_html=True)
                st.write("")
                _render_df(df_f)
                fig_fl = go.Figure()
                fig_fl.add_trace(go.Bar(x=df_f["일자"], y=df_f["외국인 순매수(주)"], name="외국인 순매수(주)", marker_color="#4f46e5"))
                fig_fl.add_trace(go.Bar(x=df_f["일자"], y=df_f["기관 순매수(주)"], name="기관 순매수(주)", marker_color="#10b981"))
                fig_fl.update_layout(**_base_bar_layout(height=270, barmode="group"))
                _render_plotly(fig_fl, config=TOUCH_CHART_CONFIG, key="kr_flow_chart")
            else:
                st.info("현재 조회된 국내 수급 일별 데이터가 없습니다.")
        else:
            st.info("미국/해외 직상장 종목은 국내 KRX 투자자별(외인·기관) 순매매 집계가 제공되지 않습니다. 1번 탭의 글로벌 업종·지역 ETF 자금 순환과 3번 탭의 월스트리트 애널리스트 컨센서스를 참고하세요.")

    elif active_tab == "IB 컨센서스":
        st.markdown(f'<div class="sub-card"><span class="tag-chip">CONSENSUS & ANALYST RATINGS</span><div class="tab-banner-title">{market_data["name"]} 증권사 투자의견 · 목표주가 및 해외 IB 시각</div></div>', unsafe_allow_html=True)
        if market_data["is_kr"]:
            t_avg = kr_consensus.get("target_mean")
            t_hi = kr_consensus.get("target_high")
            t_lo = kr_consensus.get("target_low")
            cnts = kr_consensus.get("counts") or {}
            buy_n = int(cnts.get("강력매수") or 0) + int(cnts.get("매수") or 0)
            hold_n = int(cnts.get("중립/보유") or 0)
            sell_n = int(cnts.get("비중축소/매도") or 0)
            tot_n = max(1, buy_n + hold_n + sell_n)
            up_pct = ((t_avg / market_data["price"] - 1.0) * 100.0) if (t_avg and market_data["price"] > 0) else None

            cc1, cc2, cc3, cc4 = st.columns(4)
            with cc1:
                st.markdown(_stat_tile_html("종합 투자의견", str(kr_consensus.get("recomm_label") or "매수 우위"), f"집계 {kr_consensus.get('analyst_cnt', 0)}건", "매수·적극매수 비중이 높을수록 컨센서스 긍정적"), unsafe_allow_html=True)
            with cc2:
                st.markdown(_stat_tile_html("평균 목표주가", _fmt_num(t_avg, "원", ",.0f"), f"괴리 여력 {up_pct:+.1f}%" if up_pct is not None else "목표가 집계 중", "현재가 대비 상승 여력 참고 지표"), unsafe_allow_html=True)
            with cc3:
                st.markdown(_stat_tile_html("목표가 밴드 (최저~최고)", f"{_fmt_num(t_lo, '원', ',.0f')} ~ {_fmt_num(t_hi, '원', ',.0f')}", "리포트·컨센서스 기준", "증권사 간 목표가 편차 점검"), unsafe_allow_html=True)
            with cc4:
                st.markdown(_stat_tile_html("의견 분포 (매수/중립/축소)", f"{buy_n} / {hold_n} / {sell_n}", f"매수 비율 {buy_n / tot_n * 100:.0f}%", f"퀀트 컨센서스 {q_scores['ib']}점 ({n_ctr['ib']:+.1f}pt)"), unsafe_allow_html=True)

            st.write("")
            reps = kr_consensus.get("reports") or []
            if reps:
                _render_df(pd.DataFrame([{
                    "증권사": r.get("증권사", "-"),
                    "투자의견": r.get("투자의견", "-"),
                    "목표주가": _fmt_num(r.get("목표주가"), "원", ",.0f"),
                    "리포트 제목": r.get("리포트 제목", "-"),
                    "발행일": r.get("발행일", "-"),
                } for r in reps]))
            else:
                st.info("최근 등록된 국내 증권사 리포트 목록이 없습니다.")
        else:
            info = market_data.get("_info") or {}
            t_avg = _safe_float(info.get("targetMeanPrice"))
            t_hi = _safe_float(info.get("targetHighPrice"))
            t_lo = _safe_float(info.get("targetLowPrice"))
            rec_k = str(info.get("recommendationKey") or "N/A").upper()
            n_op = int(_safe_float(info.get("numberOfAnalystOpinions")) or 0)
            up_pct = ((t_avg / market_data["price"] - 1.0) * 100.0) if (t_avg and market_data["price"] > 0) else None
            cc1, cc2, cc3, cc4 = st.columns(4)
            with cc1:
                st.markdown(_stat_tile_html("월스트리트 컨센서스", rec_k, f"애널리스트 {n_op}명" if n_op > 0 else "컨센서스 요약", "BUY/STRONG_BUY 우위 시 긍정적"), unsafe_allow_html=True)
            with cc2:
                st.markdown(_stat_tile_html("평균 목표주가", _fmt_num(t_avg, unit, fmt), f"괴리 여력 {up_pct:+.1f}%" if up_pct is not None else "목표가 미제공", "현재가 대비 예상 상승/하락 여력"), unsafe_allow_html=True)
            with cc3:
                st.markdown(_stat_tile_html("목표가 레인지", f"{_fmt_num(t_lo, unit, fmt)} ~ {_fmt_num(t_hi, unit, fmt)}", "Low ~ High", "목표가 상·하단 폭 확인"), unsafe_allow_html=True)
            with cc4:
                st.markdown(_stat_tile_html("퀀트 컨센서스 점수", f"{q_scores['ib']}점", f"중립대비 {n_ctr['ib']:+.1f}pt", quant_meta["ib_sub"]), unsafe_allow_html=True)

        st.write("")
        st.markdown('<div class="sub-card"><span class="tag-chip">GLOBAL IB HEADLINES</span><div class="tab-banner-title">해외 IB · 글로벌 리서치 주요 코멘트</div></div>', unsafe_allow_html=True)
        gib_list = market_data.get("global_ib_reports") or []
        if gib_list:
            _render_df(pd.DataFrame(gib_list))
        else:
            st.info("최근 21~30일 내 수집된 해외 IB 코멘트가 없습니다.")

    elif active_tab == "거시·미시":
        st.markdown(f'<div class="sub-card"><span class="tag-chip">MACRO & MICRO FUNDAMENTALS</span><div class="tab-banner-title">{market_data["name"]} 거시 환경 및 밸류에이션(PER·PBR) 지표</div></div>', unsafe_allow_html=True)
        fx_d = vix_bonds.get("USDKRW")
        m_tiles = [
            ("원/달러 환율 (USDKRW=X)", f"{fx_d['val']:,.2f}원" if fx_d else "-", f"전일비 {fx_d['chg']:+.2f} ({fx_d['pct']:+.2f}%)" if fx_d else "조회 대기", "환율 상승 시 외국인 수급·수입비용 변수 점검"),
            ("미국 10년물 금리", f"{us10_d['val']:.2f}%" if us10_d else "-", f"10Y-3M {spr_val:+.2f}%p" if spr_val is not None else "국채 스프레드 확인", "금리 레벨 및 변동성이 성장주 멀티플에 영향"),
            ("PER / 추정 PER", f"{_fmt_num(per_val, '배', '.2f')} / {_fmt_num(fwd_per_val, '배', '.2f')}", "후행 / 추정 기준", "동종 업종 및 이익성장률 대비 적정성 점검"),
            ("PBR / 52주 위치", f"{_fmt_num(pbr_val, '배', '.2f')}", f"52주 최고 {_fmt_num(market_data['high_52w'], unit, fmt)} · 최저 {_fmt_num(market_data['low_52w'], unit, fmt)}", "자산가치 대비 할인·할증 수준 확인"),
        ]
        for c_box, (lbl, v_s, s_s, g_s) in zip(st.columns(4), m_tiles):
            with c_box:
                st.markdown(_stat_tile_html(lbl, v_s, s_s, g_s), unsafe_allow_html=True)
        st.write("")
        st.markdown(
            f'<div class="sub-card"><div style="font-size:0.92rem; font-weight:800; color:#0f172a; margin-bottom:6px;">퀀트 거시·미시 점수 해석</div>'
            f'<div style="font-size:0.85rem; color:#334155; line-height:1.55;">'
            f'• <b>거시·추세 ({q_scores["macro"]}점, 중립대비 {n_ctr["macro"]:+.1f}pt):</b> {quant_meta["macro_sub"]}<br>'
            f'• <b>미시 밸류 ({q_scores["micro"]}점, 중립대비 {n_ctr["micro"]:+.1f}pt):</b> {quant_meta["micro_sub"]}'
            f'</div></div>',
            unsafe_allow_html=True,
        )

    elif active_tab == "뉴스":
        nb = market_data.get("news_bundle") or {}
        st.markdown(
            f'<div class="news-verdict-box">'
            f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:6px;">'
            f'<span class="tag-chip" style="margin:0;">NEWS SENTIMENT · {market_data["name"]}</span>'
            f'<span style="font-size:0.82rem; font-weight:800; color:#3730a3;">{nb.get("dominant", "최근 뉴스 분석")}</span></div>'
            f'<div style="font-size:0.88rem; color:#1e293b; line-height:1.52;">{nb.get("summary_line", "")}</div></div>',
            unsafe_allow_html=True,
        )

        def _render_news_col(items: list[dict], kind: str):
            header_lbl = "긍정 · 호재 뉴스 TOP 10" if kind == "pos" else "부정 · 악재 및 리스크 뉴스 TOP 10"
            st.markdown(f"<div class='sub-card'><div style='font-size:0.95rem; font-weight:800; color:#0f172a; margin-bottom:10px;'>{header_lbl}</div>", unsafe_allow_html=True)
            if not items:
                st.info("표시할 뉴스가 없습니다.")
            for idx, it in enumerate(items[:10], 1):
                ko_t = html.escape(str(it.get("ko_title") or it.get("title") or ""))
                orig_t = str(it.get("title") or "")
                src_s = html.escape(str(it.get("source") or ""))
                dt_s = html.escape(str(it.get("pub_date") or ""))
                u_safe = _sanitize_url(str(it.get("url") or ""))
                if u_safe:
                    esc_u = html.escape(u_safe)
                    title_html = (
                        f"<a class='news-link' href='{esc_u}' target='_blank' rel='noopener noreferrer'>{idx}. {ko_t}</a>"
                        f"<a class='news-ext-pill' href='{esc_u}' target='_blank' rel='noopener noreferrer'>원문↗</a>"
                    )
                else:
                    title_html = f"{idx}. {ko_t}"
                orig_html = (
                    f"<div class='news-item-orig'>원문: {html.escape(orig_t)}</div>"
                    if (it.get("is_foreign") and orig_t and orig_t != it.get("ko_title"))
                    else ""
                )
                st.markdown(
                    f"<div class='news-item'><div class='news-item-title'>{title_html}</div>"
                    f"<div class='news-item-orig'>{src_s} · {dt_s}</div>{orig_html}</div>",
                    unsafe_allow_html=True,
                )
            st.markdown("</div>", unsafe_allow_html=True)

        nc1, nc2 = st.columns(2)
        with nc1:
            _render_news_col(nb.get("pos") or [], "pos")
        with nc2:
            _render_news_col(nb.get("neg") or [], "neg")

    elif active_tab == "매수·매도 전략":
        st.markdown(f'<div class="sub-card"><span class="tag-chip">TECHNICAL LEVELS & SCENARIOS</span><div class="tab-banner-title">{market_data["name"]} 기술적 매수·익절·손절 기준 및 시나리오</div></div>', unsafe_allow_html=True)
        st.markdown(f"<div class='sub-card' style='margin-bottom:12px;'><div style='font-size:0.95rem; font-weight:800; color:#0f172a;'>{tech['signal_title']}</div><div style='font-size:0.85rem; color:#334155; margin-top:4px;'>{tech['signal_desc']}</div></div>", unsafe_allow_html=True)

        t_cards = [
            ("tech-card-buy", "1차 분할 매수", f"{tech['buy_1']:{fmt}}{unit}", "단기 지지·눌림 진입"),
            ("tech-card-buy", "2차 분할 매수", f"{tech['buy_2']:{fmt}}{unit}", "20일선·볼린저 하단권"),
            ("tech-card-buy", "3차 분할 매수", f"{tech['buy_3']:{fmt}}{unit}", "60일선·중장기 지지권"),
            ("tech-card-sell", "1차 목표·익절", f"{tech['sell_1']:{fmt}}{unit}", "단기 반등·중심선 부근"),
            ("tech-card-sell", "2차 목표·익절", f"{tech['sell_2']:{fmt}}{unit}", "볼린저 상단(+2σ) 근접"),
            ("tech-card-sell", "3차 목표·익절", f"{tech['sell_3']:{fmt}}{unit}", "상단 돌파·과열 구간"),
            ("tech-card-stop", "손절·관망 기준", f"{tech['stop_ref']:{fmt}}{unit}", "지지 이탈 시 비중 축소"),
        ]
        for c_box, (cls_c, lbl_c, val_c, sub_c) in zip(st.columns(7), t_cards):
            with c_box:
                st.markdown(f"<div class='tech-target-card {cls_c}'><div class='tech-target-lbl'>{lbl_c}</div><div class='tech-target-val'>{val_c}</div><div class='tech-target-sub'>{sub_c}</div></div>", unsafe_allow_html=True)

        st.write("")
        _render_plotly(build_price_chart(market_data, chart_height=340, show_trade_lines=True), config=TOUCH_CHART_CONFIG, key="tab6_price_chart")

    elif active_tab == "추천 종목":
        st.markdown(
            '<div class="sub-card"><span class="tag-chip">QUANT SCREENER · 3M+ MID / LONG</span>'
            '<div class="tab-banner-title">퀀트 추천 종목 (3개월+ 중기·장기·균형 TOP 5)</div>'
            '<div style="font-size:0.84rem; color:#475569; margin-top:4px;">'
            '국내 유니버스는 <b>반도체·우주·방산·조선·자동차·로봇</b> 전략 섹터와 밸류·퀄리티·추세를 결합하고, '
            '미국 유니버스는 <b>60/120일 추세·ROE/이익성장·목표가 여력·밸류에이션</b>을 결합해 산출합니다.'
            '</div></div>',
            unsafe_allow_html=True,
        )

        sc_mkt_col, sc_btn_col = st.columns([2.2, 1.0])
        with sc_mkt_col:
            sc_market_choice = st.radio(
                "스크리너 시장 선택",
                ["국내 주식 (KR · 6대 전략섹터 가중)", "미국 주식 (US · 추세·퀄리티·목표가)"],
                horizontal=True,
                key="screener_market_choice",
            )
        with sc_btn_col:
            if st.button("퀀트 유니버스 재계산", key="refresh_screener_btn"):
                run_quant_screener.clear()

        mkt_code = "KR" if sc_market_choice.startswith("국내") else "US"
        with st.spinner("유니버스 20개 종목의 추세·밸류·목표가·섹터 팩터 계산 중..."):
            scr_rows = run_quant_screener(mkt_code)

        if not scr_rows:
            st.warning("스크리너 데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.")
        else:
            top_long = sorted(scr_rows, key=lambda x: (x["score_long"], x["score_blend"]), reverse=True)[:5]
            top_mid = sorted(scr_rows, key=lambda x: (x["score_mid"], x["score_blend"]), reverse=True)[:5]
            top_blend = sorted(scr_rows, key=lambda x: (x["score_blend"], x["score_long"]), reverse=True)[:5]

            def _fmt_scr_price(r: dict) -> str:
                return f"{r['price']:,.0f}원" if r["is_kr"] else f"${r['price']:,.2f}"

            def _render_rec_column(col_obj, title: str, badge_txt: str, items: list[dict], mode_key: str, card_cls: str):
                score_field = {"long": "score_long", "mid": "score_mid", "blend": "score_blend"}[mode_key]
                reason_field = {"long": "reason_long", "mid": "reason_mid", "blend": "reason_blend"}[mode_key]
                with col_obj:
                    st.markdown(
                        f"<div class='sub-card' style='padding:12px 15px; margin-bottom:10px;'>"
                        f"<span class='tag-chip' style='margin:0;'>{badge_txt}</span>"
                        f"<div style='font-size:0.98rem; font-weight:800; color:#0f172a; margin-top:5px;'>{title}</div></div>",
                        unsafe_allow_html=True,
                    )
                    for idx, it in enumerate(items, 1):
                        sc_v = it[score_field]
                        roe_s = f"ROE {it['roe']:.1f}%" if _is_valid_num(it["roe"]) else "ROE -"
                        per_s = f"PER {it['per']:.1f}x" if (_is_valid_num(it["per"]) and float(it["per"]) > 0) else "PER -"
                        up_s = f"여력 {it['upside']:+.1f}%" if _is_valid_num(it["upside"]) else f"60D {it['g60']:+.1f}%"
                        px_s = _fmt_scr_price(it)
                        st.markdown(
                            f"<div class='rec-card {card_cls}'>"
                            f"<div style='display:flex; justify-content:space-between; align-items:center; gap:6px;'>"
                            f"<div><span class='rec-rank-pill'>TOP {idx}</span>"
                            f"<strong style='font-size:0.94rem; color:#0f172a;'>{html.escape(it['name'])}</strong> "
                            f"<span style='font-size:0.74rem; color:#64748b; font-family:\"JetBrains Mono\",monospace;'>{html.escape(it['ticker'])}</span></div>"
                            f"<span class='rec-score-pill'>{sc_v}점</span></div>"
                            f"<div class='rec-metrics'>{px_s} ({it['chg_pct']:+.2f}%) · {html.escape(it['sector'])}<br>{roe_s} · {per_s} · {up_s}</div>"
                            f"<div class='rec-reason'>{html.escape(it[reason_field])}</div></div>",
                            unsafe_allow_html=True,
                        )
                        if st.button(f"{it['name']} 상세 분석 보기", key=f"sel_rec_{mkt_code}_{mode_key}_{it['ticker']}"):
                            st.session_state["_pending_selected_query"] = it["name"] if it["is_kr"] else it["ticker"]
                            st.rerun()

            c_l, c_m, c_b = st.columns(3)
            _render_rec_column(c_l, "장기 (1년+) 추천 TOP 5", "LONG-TERM 1Y+", top_long, "long", "rec-card-long")
            _render_rec_column(c_m, "중기 (3~6개월) 추천 TOP 5", "MID-TERM 3~6M", top_mid, "mid", "rec-card-mid")
            _render_rec_column(c_b, "중장기 균형 추천 TOP 5", "BALANCED 3M~1Y+", top_blend, "blend", "rec-card-blend")

            st.write("")
            st.markdown('<div class="sub-card"><div style="font-size:0.95rem; font-weight:800; color:#0f172a; margin-bottom:8px;">전체 유니버스 퀀트 스코어 비교표</div>', unsafe_allow_html=True)
            df_scr = pd.DataFrame([{
                "종목명": r["name"],
                "티커": r["ticker"],
                "섹터": r["sector"],
                "현재가": _fmt_scr_price(r),
                "장기(1Y+)": r["score_long"],
                "중기(3~6M)": r["score_mid"],
                "균형": r["score_blend"],
                "60일 괴리": f"{r['g60']:+.1f}%",
                "120일 괴리": f"{r['g120']:+.1f}%",
                "ROE": f"{r['roe']:.1f}%" if _is_valid_num(r["roe"]) else "-",
                "PER": f"{r['per']:.1f}x" if (_is_valid_num(r["per"]) and float(r["per"]) > 0) else "-",
                "목표가 여력": f"{r['upside']:+.1f}%" if _is_valid_num(r["upside"]) else "-",
            } for r in sorted(scr_rows, key=lambda x: x["score_blend"], reverse=True)])
            _render_df(df_scr)
            st.markdown("</div>", unsafe_allow_html=True)

    elif active_tab == "인기 ETF":
        st.markdown(
            '<div class="sub-card"><span class="tag-chip">ACCOUNT ETF GUIDE · 6M TREND</span>'
            '<div class="tab-banner-title">계좌별 핵심 추천 5개 및 인기 ETF TOP 10</div>'
            '<div style="font-size:0.84rem; color:#475569; margin-top:4px;">'
            '계좌 탭(<b>ISA · 연금저축 · IRP · 일반 증권 계좌</b>)을 누르면 해당 계좌의 <b>핵심 추천 5개</b>와 '
            '<b>인기 ETF 10개 리스트</b>가 함께 표시됩니다.'
            '</div></div>',
            unsafe_allow_html=True,
        )

        all_acct_syms = tuple(dict.fromkeys([
            *(t for picks in ACCOUNT_PICKS_BY_KEY.values() for t, _ in picks),
            *(item["ticker"] for blk in ACCOUNT_POPULAR_ETFS_6M for item in blk["popular_etfs"]),
        ]))
        with st.spinner("계좌별 ETF 시세·6개월 수익률 및 종목명 확인 중..."):
            acct_snap_map = fetch_snapshot_prices_map(all_acct_syms)
            live_etf_names = fetch_live_etf_names_map(all_acct_syms)

        acct_tabs = st.tabs(["ISA", "연금저축", "IRP", "일반 증권 계좌"])
        for atab, blk in zip(acct_tabs, ACCOUNT_POPULAR_ETFS_6M):
            with atab:
                akey = blk["account_key"]
                picks5 = ACCOUNT_PICKS_BY_KEY.get(akey, [])
                _render_pick5_box(f"{akey} 계좌 핵심 추천 TOP 5", picks5)

                st.markdown(
                    f"<div class='acct-card'><span class='acct-badge'>{html.escape(akey)} · TOP 10</span>"
                    f"<div style='font-size:1.0rem; font-weight:800; color:#0f172a;'>{html.escape(blk['account_title'])}</div>"
                    f"<div style='font-size:0.82rem; color:#3730a3; font-weight:600; margin-top:4px;'>세제·규정 포인트: {html.escape(blk['tax_benefit'])}</div>"
                    f"<div style='font-size:0.82rem; color:#475569; margin-top:4px;'>{html.escape(blk['strategy_note'])}</div></div>",
                    unsafe_allow_html=True,
                )

                rows_10 = []
                for rank_i, it in enumerate(blk["popular_etfs"], 1):
                    sym = it["ticker"]
                    sn = acct_snap_map.get(sym) or {}
                    px = sn.get("price")
                    c6m = sn.get("ret_6m_pct")
                    is_kr_etf = sn.get("is_kr", sym.endswith((".KS", ".KQ")))
                    px_str = f"{px:,.0f}원" if (px is not None and is_kr_etf) else (f"${px:,.2f}" if px is not None else "-")
                    c6m_str = f"{c6m:+.2f}%" if c6m is not None else "-"
                    disp_etf_name = live_etf_names.get(sym) or it["etf"]
                    rows_10.append({
                        "순위": f"{rank_i}위",
                        "ETF명": disp_etf_name,
                        "티커": sym,
                        "유형": it["category"],
                        "현재가": px_str,
                        "6개월 추이": c6m_str,
                        "선호 배경 및 활용 포인트": it["why"],
                    })
                _render_df(pd.DataFrame(rows_10))

    if active_tab == "월배당 TOP 7":
        st.markdown(
            '<div class="sub-card"><span class="tag-chip">MONTHLY DIVIDEND · YIELD & TOTAL RETURN</span>'
            '<div class="tab-banner-title">월배당 ETF TOP 7 (분배율 + 토탈리턴 TR 검토)</div>'
            '<div style="font-size:0.84rem; color:#475569; margin-top:4px;">'
            '단순 분배율만 보고 진입하면 기초자산 하락 시 원금 손실이 분배금을 앞설 수 있으므로, '
            '<b>분배율 수준</b>과 <b>토탈리턴(TR, 가격 변동+분배금 합산 총수익률)</b>을 함께 검토해 <b>TOP 7</b>으로 정리했습니다.'
            '</div></div>',
            unsafe_allow_html=True,
        )

        c_w1, c_w2, c_w3 = st.columns([1.3, 1.3, 1.0])
        with c_w1:
            tr_weight_pct = st.slider("토탈리턴(TR) 반영 비중 (%)", min_value=20, max_value=80, value=50, step=5, key="mdiv_tr_weight")
        with c_w2:
            st.markdown(
                f"<div class='stat-tile' style='padding:10px 14px;'>"
                f"<div class='stat-tile-lbl'>분배율 반영 비중</div>"
                f"<div class='stat-tile-val-sm'>{100 - tr_weight_pct}%</div>"
                f"<div class='stat-tile-sub'>TR {tr_weight_pct}% : 분배율 {100 - tr_weight_pct}%</div></div>",
                unsafe_allow_html=True,
            )
        with c_w3:
            if st.button("분배율·TR 재계산", key="refresh_mdiv_top7_btn"):
                st.cache_data.clear()

        weighted_items = [
            {
                **item,
                "tr_weight": tr_weight_pct / 100.0,
                "rate_weight": (100 - tr_weight_pct) / 100.0,
            }
            for item in MONTHLY_DIVIDEND_TOP_7
        ]

        with st.spinner("월배당 TOP 7 종목의 분배율 및 토탈리턴(TR) 검토 중..."):
            mdiv_top7 = rank_monthly_dividend_top7(weighted_items)
            mdiv_syms = tuple(x["ticker"] for x in mdiv_top7)
            mdiv_snap = fetch_snapshot_prices_map(mdiv_syms)
            mdiv_names = fetch_live_etf_names_map(mdiv_syms)

        for idx, item in enumerate(mdiv_top7, 1):
            sym = item["ticker"]
            sn = mdiv_snap.get(sym) or {}
            px = sn.get("price")
            px_str = f"{px:,.0f}원" if px is not None else "-"
            tr_val = item.get("actual_6m_tr_pct")
            tr_str = f"{tr_val:+.2f}%" if _is_valid_num(tr_val) else "집계 확인 필요"
            disp_mdiv_name = mdiv_names.get(sym) or item["name"]

            st.markdown(
                f"<div class='div-top-card'>"
                f"<div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;'>"
                f"<div><span class='rec-rank-pill'>TOP {idx}</span>"
                f"<strong style='font-size:0.96rem; color:#0f172a;'>{html.escape(disp_mdiv_name)}</strong> "
                f"<span style='font-size:0.75rem; color:#64748b; font-family:\"JetBrains Mono\",monospace;'>{html.escape(sym)}</span></div>"
                f"<div style='display:flex; align-items:center; gap:6px; flex-wrap:wrap;'>"
                f"<span class='div-rate-pill'>{html.escape(item['rate_label'])}</span>"
                f"<span class='tr-rate-pill'>6M TR {html.escape(tr_str)}</span>"
                f"<span class='rec-score-pill'>종합 {item['combo_score']}점</span></div></div>"
                f"<div class='rec-metrics'>현재가 {px_str} · {html.escape(item['strategy'])} · 검토: <b>{html.escape(item['verdict'])}</b> ({html.escape(item['tr_calc_mode'])})</div>"
                f"<div class='rec-reason'>{html.escape(item['note'])}</div></div>",
                unsafe_allow_html=True,
            )

        st.write("")
        st.markdown('<div class="sub-card"><div style="font-size:0.95rem; font-weight:800; color:#0f172a; margin-bottom:8px;">월배당 TOP 7 분배율 · TR 비교표</div>', unsafe_allow_html=True)
        df_mdiv7 = pd.DataFrame([{
            "순위": f"{i}위",
            "종목명": mdiv_names.get(it["ticker"]) or it["name"],
            "티커": it["ticker"],
            "분배율 수준": it["rate_label"],
            "6개월 TR": f"{it['actual_6m_tr_pct']:+.2f}%" if _is_valid_num(it["actual_6m_tr_pct"]) else "-",
            "TR 점수": it["tr_score"],
            "분배율 점수": it["rate_score"],
            "종합 점수": it["combo_score"],
            "검토 요약": it["verdict"],
        } for i, it in enumerate(mdiv_top7, 1)])
        _render_df(df_mdiv7)
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown(
        "<div style='text-align:center; color:#64748b; font-size:0.78rem; padding:14px 0 6px 0;'>"
        "※ 본 화면의 퀀트 점수·목표가·기술적 기준가·계좌별 ETF 및 월배당 TOP 7은 참고용 데이터이며, 실제 투자 판단과 책임은 투자자 본인에게 있습니다."
        "</div>",
        unsafe_allow_html=True,
    )
