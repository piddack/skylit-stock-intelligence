from concurrent.futures import ThreadPoolExecutor, as_completed
import math
import re

import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

from config import KR_STRATEGIC_SECTOR_CONFIG, SCREENER_UNIVERSE_KR, SCREENER_UNIVERSE_US, UA_DESKTOP, UA_MOBILE
from data_kr import fetch_naver_kr_history
from utils import _decode_kr_html, _http_get, _is_valid_num, _safe_float, _safe_json, _safe_signed_float


def compute_stoch_rsi(close: pd.Series, rsi_len=14, stoch_len=14, smooth_k=3) -> float:
    cl = close.dropna()
    if len(cl) < 5:
        return 50.0
    delta = cl.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / rsi_len, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / rsi_len, adjust=False).mean()
    rsi = (100 - (100 / (1 + gain / loss.replace(0, np.nan)))).fillna(50.0)
    r_min, r_max = rsi.rolling(stoch_len, min_periods=2).min(), rsi.rolling(stoch_len, min_periods=2).max()
    stoch = ((rsi - r_min) / (r_max - r_min).replace(0, np.nan)) * 100.0
    val = stoch.rolling(smooth_k, min_periods=1).mean().iloc[-1]
    return float(val) if _is_valid_num(val) else 50.0


def build_technical_signals(close: pd.Series, ma20: float, ma60: float, low_52w: float, hist_df: pd.DataFrame | None = None):
    cl = close.dropna()
    curr = float(cl.iloc[-1])
    ma20 = float(ma20) if (_is_valid_num(ma20) and float(ma20) > 0) else float(cl.tail(20).mean())
    ma60 = float(ma60) if (_is_valid_num(ma60) and float(ma60) > 0) else float(cl.tail(60).mean())
    low_52w = float(low_52w) if (_is_valid_num(low_52w) and float(low_52w) > 0) else float(cl.min())

    roll20 = cl.rolling(20, min_periods=2)
    m20_s = roll20.mean().fillna(ma20)
    s20_s = roll20.std(ddof=0).fillna(curr * 0.025)
    bb_mid = float(m20_s.iloc[-1])
    bb_std = float(s20_s.iloc[-1]) if float(s20_s.iloc[-1]) > 0 else curr * 0.025
    z_score = ((curr - bb_mid) / bb_std) if bb_std > 1e-9 else 0.0
    stoch_rsi = compute_stoch_rsi(cl)

    atr14 = curr * 0.025
    vol_ratio = 1.0
    if hist_df is not None and not hist_df.empty and {"High", "Low", "Close"}.issubset(hist_df.columns):
        h_s = hist_df["High"].astype(float)
        l_s = hist_df["Low"].astype(float)
        c_prev = hist_df["Close"].astype(float).shift(1)
        tr = pd.concat([(h_s - l_s).abs(), (h_s - c_prev).abs(), (l_s - c_prev).abs()], axis=1).max(axis=1)
        atr_val = float(tr.rolling(14, min_periods=1).mean().iloc[-1])
        if _is_valid_num(atr_val) and atr_val > 0:
            atr14 = atr_val
        if "Volume" in hist_df.columns:
            v_s = hist_df["Volume"].astype(float)
            v20 = float(v_s.tail(20).mean())
            v_last = float(v_s.iloc[-1])
            if v20 > 0 and v_last > 0:
                vol_ratio = v_last / v20

    atr_pct = (atr14 / curr * 100.0) if curr > 0 else 2.5

    buy_1 = min(curr * 0.985, max(bb_mid - 2.0 * bb_std, 0.0) * 1.015) if curr > max(bb_mid - 2.0 * bb_std, 0.0) else curr * 0.985
    buy_2 = min(ma20 * 0.985, max(bb_mid - 2.0 * bb_std, 0.0))
    raw_buy3 = min(ma60 * 0.98, max(bb_mid - 2.0 * bb_std, 0.0) * 0.96)
    buy_3 = max(raw_buy3, low_52w * 1.01) if low_52w < buy_2 else buy_2 * 0.96

    sell_1 = max(curr * 1.03, bb_mid * 1.02)
    sell_2 = max((bb_mid + 2.0 * bb_std) * 0.99, curr * 1.06)
    sell_3 = (bb_mid + 2.0 * bb_std) * 1.03
    stop_ref = min(min(ma60 * 0.95, buy_3 * 0.96), curr * 0.93)

    if z_score <= -1.6 or stoch_rsi <= 22:
        sig_t, sig_d = ("과매도 눌림목 · 분할 매집 우위", "볼린저 하단 및 오실레이터 과매도권 근접 구간입니다. 중장기 관점의 1~2차 분할 매수로 접근하기 유리합니다.")
    elif z_score >= 1.8 or stoch_rsi >= 82:
        sig_t, sig_d = ("단기 과열 · 추격 자제 및 비중 조절", "볼린저 상단 접근 및 단기 과열 신호 구간입니다. 추격 매수보다 눌림목 대기 또는 일부 차익실현이 유리합니다.")
    else:
        sig_t, sig_d = ("중장기 추세·지지 확인 구간", "20일선·60일선 지지와 펀더멘털을 점검하는 구간입니다. 지지선 안착 시 분할 매집, 상단 밴드 접근 시 단계적 대응을 권고합니다.")

    return {
        "bb_upper": bb_mid + 2.0 * bb_std, "bb_mid": bb_mid, "bb_lower": max(bb_mid - 2.0 * bb_std, 0.0),
        "bb_upper_s": m20_s + 2.0 * s20_s, "bb_lower_s": m20_s - 2.0 * s20_s,
        "z_score": z_score, "stoch_rsi": stoch_rsi,
        "atr14": atr14, "atr_pct": atr_pct, "vol_ratio": vol_ratio,
        "buy_1": buy_1, "buy_2": buy_2, "buy_3": buy_3,
        "sell_1": sell_1, "sell_2": sell_2, "sell_3": sell_3, "stop_ref": stop_ref,
        "signal_title": sig_t, "signal_desc": sig_d,
    }


def compute_quant_scores(
    market_data: dict,
    vix_bonds: dict,
    kis_flow: list | None,
    per_val: float | None,
    pbr_val: float | None,
    horizon: str,
    fh_recs: list | None = None,
    kr_consensus: dict | None = None,
    frgn_rate: float | None = None,
):
    tech = market_data["tech"]
    hist = market_data.get("hist")
    price = float(market_data["price"])
    ma20 = float(market_data["ma20"])
    ma60 = float(market_data["ma60"])
    chg_pct = float(market_data["chg_pct"])
    z_val = float(tech["z_score"])
    srsi_val = float(tech["stoch_rsi"])
    atr_pct = float(tech.get("atr_pct") or 2.5)
    vol_ratio = float(tech.get("vol_ratio") or 1.0)
    is_kr = bool(market_data.get("is_kr"))

    clamp = lambda x: int(max(15, min(95, round(x))))

    flow_sc = 55.0
    vix_d = (vix_bonds or {}).get("VIX")
    vix_val = float(vix_d["val"]) if (vix_d and vix_d.get("val") is not None) else 18.0
    flow_sc += max(-10.0, min(10.0, (18.5 - vix_val) * 0.85))
    flow_sc += max(-8.0, min(8.0, -z_val * 3.2))
    flow_sc += max(-6.0, min(6.0, (50.0 - srsi_val) * 0.14))

    avg_vol_5d = 0.0
    if hist is not None and not hist.empty and "Volume" in hist.columns:
        vols = hist["Volume"].astype(float).tail(5)
        pos_vols = vols[vols > 0]
        if not pos_vols.empty:
            avg_vol_5d = float(pos_vols.mean())

    frgn_5d_list, inst_5d_list = [], []
    if kis_flow:
        for r in kis_flow[:5]:
            if isinstance(r, dict):
                fq = _safe_signed_float(r.get("frgn_ntby_qty"))
                oq = _safe_signed_float(r.get("orgn_ntby_qty"))
                if fq is not None:
                    frgn_5d_list.append(fq)
                if oq is not None:
                    inst_5d_list.append(oq)
    else:
        nt = (market_data.get("_naver_fund") or {}).get("naver_deal_trends") or []
        for r in nt[:5]:
            if isinstance(r, dict):
                fq = _safe_signed_float(r.get("foreignerPureBuyQuant") or r.get("frgnPureBuyQuant"))
                oq = _safe_signed_float(r.get("organPureBuyQuant") or r.get("orgnPureBuyQuant"))
                if fq is not None:
                    frgn_5d_list.append(fq)
                if oq is not None:
                    inst_5d_list.append(oq)

    frgn_vol_ratio_pct = None
    inst_vol_ratio_pct = None
    frgn_buy_days = sum(1 for x in frgn_5d_list if x > 0)
    flow_detail_txt = "해외·거래량 기반 수급 추정"

    if frgn_5d_list:
        f_sum = sum(frgn_5d_list)
        o_sum = sum(inst_5d_list) if inst_5d_list else 0.0
        n_days = max(1, len(frgn_5d_list))
        if avg_vol_5d > 0:
            frgn_vol_ratio_pct = (f_sum / (avg_vol_5d * n_days)) * 100.0
            inst_vol_ratio_pct = (o_sum / (avg_vol_5d * n_days)) * 100.0
            f_norm = math.tanh(frgn_vol_ratio_pct / 2.2) * 14.0
            i_norm = math.tanh(inst_vol_ratio_pct / 2.5) * 7.0
            streak_norm = ((frgn_buy_days / n_days) - 0.5) * 6.0
            ownership_mult = 1.15 if (_is_valid_num(frgn_rate) and float(frgn_rate) >= 20.0) else 1.0
            flow_sc += (f_norm * ownership_mult) + i_norm + streak_norm
            flow_detail_txt = f"외인5D 비중 {frgn_vol_ratio_pct:+.2f}% ({frgn_buy_days}/{n_days}일) · 기관 {inst_vol_ratio_pct:+.2f}%"
        else:
            flow_sc += 8.0 if f_sum > 0 else (-7.0 if f_sum < 0 else 0.0)
            flow_detail_txt = f"외인5D {f_sum:+,.0f}주 ({frgn_buy_days}/{n_days}일 순매수)"
    else:
        vol_z = math.tanh((vol_ratio - 1.0) * 1.5) * (4.0 if chg_pct >= 0 else -4.0)
        flow_sc += vol_z
        flow_detail_txt = f"상대거래량 {vol_ratio:.2f}x · VIX {vix_val:.1f}"

    ib_sc = 58.0
    upside_pct = None
    buy_ratio_pct = None
    analyst_n = 0

    if fh_recs:
        r0 = fh_recs[0]
        sb, b = int(r0.get("strongBuy") or 0), int(r0.get("buy") or 0)
        h = int(r0.get("hold") or 0)
        s, ss = int(r0.get("sell") or 0), int(r0.get("strongSell") or 0)
        analyst_n = sb + b + h + s + ss
        if analyst_n > 0:
            buy_ratio_pct = ((sb * 1.15 + b * 1.0 - s * 1.0 - ss * 1.15) / analyst_n) * 100.0
            ib_sc += max(-12.0, min(14.0, (buy_ratio_pct - 40.0) * 0.22))
    elif kr_consensus and kr_consensus.get("counts"):
        cnts = kr_consensus["counts"]
        sb, b = int(cnts.get("강력매수") or 0), int(cnts.get("매수") or 0)
        h = int(cnts.get("중립/보유") or 0)
        s = int(cnts.get("비중축소/매도") or 0)
        analyst_n = sb + b + h + s
        if analyst_n > 0:
            buy_ratio_pct = ((sb * 1.15 + b * 1.0 - s * 1.1) / analyst_n) * 100.0
            ib_sc += max(-12.0, min(14.0, (buy_ratio_pct - 40.0) * 0.22))

    t_mean = (kr_consensus or {}).get("target_mean") or market_data.get("target_mean")
    if t_mean and price > 0:
        upside_pct = (float(t_mean) / price - 1.0) * 100.0
        ib_sc += math.tanh(upside_pct / 22.0) * 15.0

    ib_detail_txt = (
        f"목표가 여력 {upside_pct:+.1f}%" if upside_pct is not None else "목표가 미집계"
    ) + (f" · 매수의견 {buy_ratio_pct:.0f}%({analyst_n}건)" if buy_ratio_pct is not None else "")

    macro_sc = 62.0
    y10 = float(vix_bonds["US10Y"]["val"]) if ((vix_bonds or {}).get("US10Y") and vix_bonds["US10Y"].get("val") is not None) else 4.2
    spr_10_3 = (vix_bonds or {}).get("spread_10y_3m")
    macro_sc += max(-9.0, min(9.0, (4.15 - y10) * 8.0))
    if _is_valid_num(spr_10_3):
        macro_sc += max(-5.0, min(5.0, float(spr_10_3) * 3.5))

    g60_pct = ((price / ma60 - 1.0) * 100.0) if ma60 > 0 else 0.0
    norm_trend_60 = g60_pct / max(atr_pct * 2.2, 2.0)
    macro_sc += math.tanh(norm_trend_60) * (15.0 if not is_kr else 12.0)
    macro_detail_txt = f"US10Y {y10:.2f}% · ATR보정 60D추세 {norm_trend_60:+.2f}σ"

    micro_sc = 62.0
    micro_parts = []
    if _is_valid_num(per_val) and float(per_val) > 0:
        pv = float(per_val)
        earnings_yield = 100.0 / pv
        ey_scale = 9.0 if not is_kr else 14.0
        micro_sc += math.tanh((earnings_yield - (4.2 if not is_kr else 6.5)) / 5.5) * ey_scale
        micro_parts.append(f"PER {pv:.1f}x(E/P {earnings_yield:.1f}%)")
    if _is_valid_num(pbr_val) and float(pbr_val) > 0:
        bv = float(pbr_val)
        pbr_ref = 4.5 if not is_kr else 1.5
        pbr_scale = 4.5 if not is_kr else 7.5
        micro_sc += max(-10.0, min(12.0, -math.log(bv / pbr_ref) * pbr_scale))
        micro_parts.append(f"PBR {bv:.2f}x")
    micro_detail_txt = " · ".join(micro_parts) if micro_parts else "밸류에이션 중립(ETF/우선주 등)"

    sc = {"flow": clamp(flow_sc), "ib": clamp(ib_sc), "macro": clamp(macro_sc), "micro": clamp(micro_sc)}

    if is_kr:
        w_map = {"중기": (0.25, 0.25, 0.25, 0.25), "장기": (0.15, 0.30, 0.20, 0.35)}
    else:
        w_map = {"중기": (0.20, 0.25, 0.35, 0.20), "장기": (0.15, 0.25, 0.35, 0.25)}
    w = w_map.get(horizon[:2], (0.15, 0.30, 0.20, 0.35))

    keys_order = ("flow", "ib", "macro", "micro")
    labels_order = ("수급·변동성", "컨센서스", "거시·추세", "미시 밸류")
    weighted_pts = {k: round(sc[k] * w[i], 1) for i, k in enumerate(keys_order)}
    net_contrib = {k: round((sc[k] - 50) * w[i], 1) for i, k in enumerate(keys_order)}
    raw_total = sum(sc[k] * w[i] for i, k in enumerate(keys_order))
    total = clamp(raw_total)
    total_net_from_50 = round(total - 50.0, 1)

    ranked_factors = sorted(
        [(labels_order[i], keys_order[i], sc[keys_order[i]], weighted_pts[keys_order[i]], net_contrib[keys_order[i]]) for i in range(4)],
        key=lambda x: x[4],
        reverse=True,
    )
    top_driver = ranked_factors[0]

    stance = (
        "중장기 적극 매집 우위" if total >= 76
        else ("중장기 분할 매수 · 눌림목 유효" if total >= 65
        else ("중립 · 추세·지지 확인" if total >= 52
        else "보수적 관망 · 비중 조절"))
    )

    quant_meta = {
        "weights": w, "weighted_pts": weighted_pts, "net_contrib": net_contrib,
        "total_net_from_50": total_net_from_50, "top_driver": top_driver,
        "flow_sub": flow_detail_txt, "ib_sub": ib_detail_txt,
        "macro_sub": macro_detail_txt, "micro_sub": micro_detail_txt,
        "frgn_vol_ratio_pct": frgn_vol_ratio_pct, "inst_vol_ratio_pct": inst_vol_ratio_pct,
        "atr_pct": atr_pct, "vol_ratio": vol_ratio, "upside_pct": upside_pct,
        "g60_pct": g60_pct, "norm_trend_60": norm_trend_60, "y10": y10, "vix_val": vix_val,
    }

    stop_str = f"{tech['stop_ref']:,.0f}원" if market_data.get("is_kr") else f"${tech['stop_ref']:,.2f}"
    g20 = (price / ma20 - 1) * 100 if ma20 > 0 else 0.0

    pos = [
        f"단기({g20:+.1f}%)와 중기({g60_pct:+.1f}%) 추세선 위에 모두 올라서며 변동성 보정 추세 강도({norm_trend_60:+.2f}σ)가 양호합니다."
        if (g20 >= 0 and g60_pct >= 0)
        else (f"단기 추세선(20일선)을 {g20:.1f}% 웃돌며 최근 조정을 딛고 반등 흐름에 올라탔습니다." if g20 >= 0 else "단기 낙폭 확대로 중장기 분할 매집 매력이 커진 가격대입니다.")
    ]
    if frgn_vol_ratio_pct is not None and frgn_vol_ratio_pct > 0.4:
        pos.append(f"최근 5일 거래량 대비 외국인 순매수 비중이 {frgn_vol_ratio_pct:+.2f}%로 실질 수급 유입 강도가 뒷받침됩니다.")
    elif sc["micro"] >= 72 and sc["ib"] >= 72:
        pos.append("이익수익률(E/P) 기반 저평가 매력과 증권가 목표가 여력이 동시에 확보되어 있습니다.")
    elif sc["macro"] >= 72 and not is_kr:
        pos.append("글로벌 AI·빅테크 추세와 모멘텀 점수가 견조해 중장기 추세 추종 관점이 유효합니다.")
    elif sc["micro"] >= 72:
        pos.append("밸류에이션 정규화 점수가 높아 하방 경직성과 저점 반발 매수세가 유입되기 좋은 구간입니다.")
    else:
        pos.append(f"Quant v3.5 종합 {total}점(최대 견인: {top_driver[0]} {top_driver[4]:+.1f}pt)으로 '{stance}' 관점의 분할 대응이 유효합니다.")

    neg = [
        f"단기 과열 신호(Z-Score {z_val:+.2f}σ, StochRSI {srsi_val:.0f})가 포착되어 일시적 숨고르기 매물이 출회될 수 있습니다."
        if (srsi_val >= 80 or z_val >= 1.6)
        else (f"일일 변동률({chg_pct:+.1f}%)이 평균 일변동폭(ATR {atr_pct:.1f}%) 대비 크게 확대되어 추격 매수보다 눌림목 확인이 유리합니다." if abs(chg_pct) >= atr_pct * 1.4 else "뚜렷한 방향성 탐색 구간으로 장중 변동폭 확대에 유의해야 합니다.")
    ]
    if frgn_vol_ratio_pct is not None and frgn_vol_ratio_pct < -0.4:
        neg.append(f"최근 5일 거래량 대비 외국인 순매도 비중({frgn_vol_ratio_pct:+.2f}%)이 출회 중이므로 수급 진정 확인 후 접근해야 합니다.")
    else:
        neg.append(f"돌발 악재로 핵심 지지선({stop_str})이 무너지면 추세 전환 위험이 커지므로 비중 관리가 필요합니다.")

    return sc, total, stance, " ".join(pos), " ".join(neg), quant_meta


def build_mid_long_term_view(market_data: dict, q_scores: dict, total_score: int, quant_meta: dict, fmt: str, unit: str) -> dict:
    tech = market_data["tech"]
    ma60 = float(market_data["ma60"])
    g60 = float(quant_meta.get("g60_pct") or 0.0)
    norm_60 = float(quant_meta.get("norm_trend_60") or 0.0)
    upside = quant_meta.get("upside_pct")
    frgn_r = quant_meta.get("frgn_vol_ratio_pct")
    inst_r = quant_meta.get("inst_vol_ratio_pct")
    y10 = float(quant_meta.get("y10") or 4.2)
    vix_v = float(quant_meta.get("vix_val") or 18.0)

    if market_data.get("is_kr"):
        long_composite = int(round(q_scores["ib"] * 0.35 + q_scores["micro"] * 0.35 + q_scores["macro"] * 0.15 + q_scores["flow"] * 0.15))
    else:
        long_composite = int(round(q_scores["macro"] * 0.35 + q_scores["ib"] * 0.25 + q_scores["micro"] * 0.20 + q_scores["flow"] * 0.20))

    if long_composite >= 72 and g60 >= -3.0:
        stance_badge = "중장기 비중 확대·적립 유효"
    elif long_composite >= 58 or (q_scores["micro"] >= 70 and g60 < -5.0):
        stance_badge = "중장기 분할 매집·눌림 활용"
    elif g60 < -10.0 and q_scores["ib"] < 55:
        stance_badge = "중장기 추세 회복 확인 우선"
    else:
        stance_badge = "중장기 균형 비중·선별 접근"

    trend_desc = (
        f"60일선 대비 괴리율은 <b>{g60:+.1f}%</b> (ATR 보정 <b>{norm_60:+.2f}σ</b>)이며, "
        f"컨센서스 <b>{q_scores['ib']}점</b> · 미시 밸류 <b>{q_scores['micro']}점</b>입니다. "
    )
    if upside is not None:
        trend_desc += f"평균 목표가 대비 괴리 여력은 <b>{upside:+.1f}%</b>로 "
        trend_desc += "중장기 리레이팅·상방 여력이 열려 있는 편입니다." if upside >= 10 else ("목표가 수준에 근접해 있어 실적·이익 성장 확인이 중요합니다." if upside >= -3 else "현재가가 목표가를 상회 중이므로 추격보다 실적 상향 여부를 점검해야 합니다.")
    else:
        trend_desc += "밸류에이션·추세 균형을 기준으로 중장기 적립 페이스를 조절하는 구간입니다."

    macro_desc = f"거시·추세 점수는 <b>{q_scores['macro']}점</b>(미 10년물 <b>{y10:.2f}%</b>, VIX <b>{vix_v:.1f}</b>), 수급 점수는 <b>{q_scores['flow']}점</b>입니다. "
    if frgn_r is not None:
        inst_part = f", 기관 {inst_r:+.2f}%" if inst_r is not None else ""
        macro_desc += f"최근 5일 거래량 대비 외인 순매수 비중(<b>{frgn_r:+.2f}%</b>{inst_part})이 중기 추세의 지속성을 가늠하는 핵심 지표입니다."
    else:
        macro_desc += "금리 변동성과 변동성 지수(VIX) 안정 여부가 중장기 멀티플(PER/PBR)에 영향을 줍니다."

    m60_str = f"{ma60:{fmt}}{unit}"
    buy2_str = f"{tech['buy_2']:{fmt}}{unit}"
    stop_str = f"{tech['stop_ref']:{fmt}}{unit}"
    plan_desc = (
        f"• <b>3~6개월(중기):</b> 60일선(<b>{m60_str}</b>) 지지 여부와 2차 매수가(<b>{buy2_str}</b>) 부근 분할 매수를 병행하고, "
        f"과열 구간 도달 시 일부 차익실현으로 현금·비중을 탄력 운용하세요.<br>"
        f"• <b>1년 이상(장기):</b> 밸류에이션·실적 훼손이 없는 한 단기 노이즈에 일희일비하기보다 분할 적립 관점을 유지하되, "
        f"핵심 방어선(<b>{stop_str}</b>) 이탈 시에는 리스크 관리 규칙을 우선 적용하세요."
    )

    top_drv = quant_meta["top_driver"]
    summary_lead = (
        f"종합 <b>{total_score}점</b>(중립 50점 대비 <b>{quant_meta['total_net_from_50']:+.1f}pt</b> · 최대 견인 <b>{top_drv[0]} {top_drv[4]:+.1f}pt</b>) · "
        f"중장기 가중 기준 <b>{long_composite}점</b>입니다. 현재 60일 추세(<b>{g60:+.1f}%</b>)와 펀더멘털·수급 지표를 함께 볼 때 "
        f"<b>'{stance_badge}'</b> 관점이 적합합니다."
    )

    return {"badge": stance_badge, "long_score": long_composite, "lead": summary_lead, "trend_desc": trend_desc, "macro_desc": macro_desc, "plan_desc": plan_desc}


@st.cache_data(ttl=3600, show_spinner=False)
def _fetch_screener_ticker_meta(ticker: str) -> dict:
    is_kr = ticker.endswith((".KS", ".KQ"))
    meta = {
        "per": None, "pbr": None, "roe": None, "op_margin": None,
        "rev_growth": None, "earn_growth": None, "div_yield": None,
        "target_mean": None, "upside_pct": None,
    }
    if is_kr:
        code = ticker.split(".")[0]
        hdrs_m = {"User-Agent": UA_MOBILE, "Referer": f"https://m.stock.naver.com/domestic/stock/{code}/total"}
        hdrs_d = {"User-Agent": UA_DESKTOP, "Referer": f"https://finance.naver.com/item/main.naver?code={code}"}
        with ThreadPoolExecutor(max_workers=2) as ex:
            f_ji = ex.submit(lambda: _safe_json(_http_get(f"https://m.stock.naver.com/api/stock/{code}/integration", headers=hdrs_m, timeout=2.8)))
            f_ht = ex.submit(lambda: _decode_kr_html(_http_get(f"https://finance.naver.com/item/main.naver?code={code}", headers=hdrs_d, timeout=3.0)))
            ji = f_ji.result()
            html_txt = f_ht.result()

        if isinstance(ji, dict):
            kv = {}
            for item in (ji.get("totalInfos") or []):
                if isinstance(item, dict):
                    for k in (item.get("code"), item.get("key"), item.get("name")):
                        if k:
                            kv[str(k).strip().lower()] = item.get("value")
            meta["per"] = _safe_float(kv.get("cnsper") or kv.get("per"))
            meta["pbr"] = _safe_float(kv.get("pbr"))
            meta["div_yield"] = _safe_float(kv.get("dividendyieldratio") or kv.get("배당수익률"))
            cons = ji.get("consensusInfo") or {}
            if isinstance(cons, dict):
                meta["target_mean"] = _safe_float(cons.get("priceTargetMean"))

        if html_txt:
            m_tp = re.search(r"목표주가\s*<[^>]*>.*?<em[^>]*>([0-9,]+)</em>", html_txt, re.S | re.I)
            if m_tp and meta["target_mean"] is None:
                meta["target_mean"] = _safe_float(m_tp.group(1))
            m_roe = re.search(r"ROE[^<]*</th>.*?<td[^>]*>\s*([\-0-9.]+)", html_txt, re.S | re.I)
            if m_roe:
                meta["roe"] = _safe_signed_float(m_roe.group(1))
            m_opm = re.search(r"영업이익률[^<]*</th>.*?<td[^>]*>\s*([\-0-9.]+)", html_txt, re.S | re.I)
            if m_opm:
                meta["op_margin"] = _safe_signed_float(m_opm.group(1))
    else:
        try:
            inf = yf.Ticker(ticker).info or {}
            if isinstance(inf, dict):
                meta["per"] = _safe_float(inf.get("forwardPE") or inf.get("trailingPE"))
                meta["pbr"] = _safe_float(inf.get("priceToBook"))
                roe_raw = _safe_signed_float(inf.get("returnOnEquity"))
                if roe_raw is not None:
                    meta["roe"] = roe_raw * 100.0 if abs(roe_raw) <= 2.5 else roe_raw
                opm_raw = _safe_signed_float(inf.get("operatingMargins"))
                if opm_raw is not None:
                    meta["op_margin"] = opm_raw * 100.0 if abs(opm_raw) <= 1.5 else opm_raw
                eg_raw = _safe_signed_float(inf.get("earningsGrowth") or inf.get("revenueGrowth"))
                if eg_raw is not None:
                    meta["earn_growth"] = eg_raw * 100.0 if abs(eg_raw) <= 3.0 else eg_raw
                dy_raw = _safe_float(inf.get("dividendYield") or inf.get("trailingAnnualDividendYield"))
                if dy_raw is not None:
                    meta["div_yield"] = dy_raw * 100.0 if dy_raw < 0.25 else dy_raw
                meta["target_mean"] = _safe_float(inf.get("targetMeanPrice"))
        except Exception:
            pass
    return meta


@st.cache_data(ttl=1800, show_spinner=False)
def run_quant_screener(market_group: str = "KR") -> list[dict]:
    universe = SCREENER_UNIVERSE_KR if market_group == "KR" else SCREENER_UNIVERSE_US
    symbols = [u[0] for u in universe]
    try:
        raw = yf.download(symbols, period="1y", interval="1d", group_by="ticker", threads=True, progress=False)
    except Exception:
        raw = None

    def _extract_series(sym: str) -> tuple[pd.Series, pd.Series]:
        cl = pd.Series(dtype=float)
        vol = pd.Series(dtype=float)
        if raw is not None and not raw.empty:
            try:
                if isinstance(raw.columns, pd.MultiIndex):
                    if ("Close", sym) in raw.columns:
                        cl = raw[("Close", sym)].dropna()
                    elif (sym, "Close") in raw.columns:
                        cl = raw[(sym, "Close")].dropna()
                    if ("Volume", sym) in raw.columns:
                        vol = raw[("Volume", sym)].dropna()
                    elif (sym, "Volume") in raw.columns:
                        vol = raw[(sym, "Volume")].dropna()
                elif "Close" in raw.columns:
                    cl = raw["Close"].dropna()
            except Exception:
                cl = pd.Series(dtype=float)
        if len(cl) < 25 and sym.endswith((".KS", ".KQ")):
            nh = fetch_naver_kr_history(sym.split(".")[0], count=240)
            if not nh.empty:
                cl = nh["Close"].dropna()
                vol = nh["Volume"].dropna()
        return cl, vol

    price_map: dict[str, tuple[pd.Series, pd.Series]] = {}
    meta_map: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        f_prices = {ex.submit(_extract_series, sym): sym for sym in symbols}
        f_metas = {ex.submit(_fetch_screener_ticker_meta, sym): sym for sym in symbols}
        for fut in as_completed(f_prices):
            sym = f_prices[fut]
            try:
                price_map[sym] = fut.result()
            except Exception:
                price_map[sym] = (pd.Series(dtype=float), pd.Series(dtype=float))
        for fut in as_completed(f_metas):
            sym = f_metas[fut]
            try:
                meta_map[sym] = fut.result() or {}
            except Exception:
                meta_map[sym] = {}

    clamp = lambda x: int(max(20, min(97, round(x))))
    results = []

    for sym, disp_name, sector_lbl in universe:
        cl, _ = price_map.get(sym, (pd.Series(dtype=float), pd.Series(dtype=float)))
        if len(cl) < 25:
            continue

        price = float(cl.iloc[-1])
        if price <= 0 or not math.isfinite(price):
            continue
        prev_p = float(cl.iloc[-2]) if len(cl) >= 2 else price
        chg_pct = ((price / prev_p - 1.0) * 100.0) if prev_p > 0 else 0.0
        ma20 = float(cl.tail(20).mean())
        ma60 = float(cl.tail(60).mean())
        ma120 = float(cl.tail(120).mean()) if len(cl) >= 120 else ma60
        high_250 = float(cl.tail(250).max()) if len(cl) >= 20 else price
        near_high_pct = ((price / high_250) * 100.0) if high_250 > 0 else 80.0

        g20 = (price / ma20 - 1.0) * 100.0 if ma20 > 0 else 0.0
        g60 = (price / ma60 - 1.0) * 100.0 if ma60 > 0 else 0.0
        g120 = (price / ma120 - 1.0) * 100.0 if ma120 > 0 else 0.0

        meta = meta_map.get(sym) or {}
        per, pbr, roe, opm, eg, div_y, t_mean = (
            meta.get("per"), meta.get("pbr"), meta.get("roe"),
            meta.get("op_margin"), meta.get("earn_growth"), meta.get("div_yield"), meta.get("target_mean"),
        )
        upside = ((t_mean / price - 1.0) * 100.0) if (t_mean and price > 0) else None

        is_kr_sym = sym.endswith((".KS", ".KQ"))
        sec_cfg = KR_STRATEGIC_SECTOR_CONFIG.get(sector_lbl) if is_kr_sym else None

        qual_sc = 58.0
        if _is_valid_num(roe):
            qual_sc += math.tanh((float(roe) - 10.0) / 10.0) * 18.0
        if _is_valid_num(opm):
            qual_sc += math.tanh((float(opm) - 10.0) / 12.0) * 12.0
        if _is_valid_num(eg):
            qual_sc += math.tanh(float(eg) / 18.0) * 14.0

        trend_mom_sc = 55.0 + math.tanh(g60 / 10.0) * 14.0 + math.tanh(g120 / 16.0) * 14.0 + max(-10.0, min(12.0, (near_high_pct - 85.0) * 0.8))

        val_sc = 58.0
        if _is_valid_num(per) and float(per) > 0:
            ey = 100.0 / float(per)
            val_sc += math.tanh((ey - (6.0 if is_kr_sym else 4.0)) / 5.5) * (16.0 if is_kr_sym else 9.0)
        if _is_valid_num(pbr) and float(pbr) > 0:
            val_sc += max(-10.0 if is_kr_sym else -7.0, min(12.0 if is_kr_sym else 9.0, -math.log(float(pbr) / (1.5 if is_kr_sym else 4.5)) * (7.0 if is_kr_sym else 4.0)))
        if _is_valid_num(div_y) and float(div_y) > 0:
            val_sc += min(8.0 if is_kr_sym else 4.0, float(div_y) * (1.8 if is_kr_sym else 0.9))

        ib_sc = 58.0 + (math.tanh(upside / 22.0) * 20.0 if upside is not None else 0.0)

        if is_kr_sym:
            sec_boost = float(sec_cfg["boost"]) if sec_cfg else 0.0
            gw = float(sec_cfg["growth_weight"]) if sec_cfg else 0.0
            q_eff = qual_sc * (1.0 + gw * 0.25) + trend_mom_sc * (gw * 0.25)
            mid_raw = 56.0 + math.tanh(g60 / 9.0) * 14.0 + (ib_sc - 58.0) * 0.55 + (q_eff - 58.0) * 0.35 + (val_sc - 58.0) * 0.30 + sec_boost * 0.65
            long_raw = q_eff * 0.35 + val_sc * 0.28 + ib_sc * 0.22 + trend_mom_sc * 0.15 + sec_boost
        else:
            mid_raw = 56.0 + math.tanh(g60 / 8.5) * 16.0 + (trend_mom_sc - 55.0) * 0.50 + (ib_sc - 58.0) * 0.50 + (qual_sc - 58.0) * 0.35 + (val_sc - 58.0) * 0.15
            long_raw = trend_mom_sc * 0.35 + qual_sc * 0.30 + ib_sc * 0.20 + val_sc * 0.15

        sc_mid, sc_long = clamp(mid_raw), clamp(long_raw)
        sc_blend = clamp(sc_long * 0.60 + sc_mid * 0.40)

        reasons_long = [p for p in [
            f"6대 전략섹터({sector_lbl}·{sec_cfg['tag']})" if sec_cfg else "",
            f"ROE {float(roe):.1f}%" if _is_valid_num(roe) and float(roe) >= 12.0 else "",
            f"영업이익률 {float(opm):.1f}%" if _is_valid_num(opm) and float(opm) >= 12.0 else "",
            f"PER {float(per):.1f}배" if is_kr_sym and _is_valid_num(per) and float(per) <= 15.0 else "",
            f"목표가 여력 {upside:+.1f}%" if upside is not None and upside >= 12.0 else "",
            f"60D {g60:+.1f}% · 120D {g120:+.1f}%" if (g120 >= 0 or g60 >= 0) else "",
        ] if p] or [f"60일선({g60:+.1f}%)·펀더멘털 균형 양호"]

        reasons_mid = [p for p in [
            f"{sector_lbl} 주도 섹터" if sec_cfg else "",
            f"60일 추세선({g60:+.1f}%) 우위" if g60 >= 2.0 else "",
            f"목표가 괴리 {upside:+.1f}%" if upside is not None and upside >= 10.0 else "",
            f"52주 고점 근접({near_high_pct:.0f}%)" if not is_kr_sym and near_high_pct >= 92.0 else "",
        ] if p] or [f"중기 추세({g60:+.1f}%) 및 수급 안정 구간"]

        reasons_blend = [p for p in [
            f"{sector_lbl} 전략" if sec_cfg else "",
            f"여력 {upside:+.1f}%" if upside is not None and upside >= 10.0 else "",
            f"ROE {float(roe):.1f}%" if _is_valid_num(roe) and float(roe) >= 10.0 else "",
            f"60D {g60:+.1f}% · 120D {g120:+.1f}%" if (g60 >= 0 or g120 >= 0) else "",
        ] if p] or ["장기 퀄리티와 중기 추세 균형 상위"]

        results.append({
            "ticker": sym, "name": disp_name, "sector": sector_lbl, "is_kr": is_kr_sym,
            "price": price, "chg_pct": chg_pct, "per": per, "pbr": pbr, "roe": roe,
            "op_margin": opm, "div_yield": div_y, "upside": upside, "g20": g20, "g60": g60, "g120": g120,
            "score_mid": sc_mid, "score_long": sc_long, "score_blend": sc_blend,
            "reason_mid": " · ".join(reasons_mid[:3]), "reason_long": " · ".join(reasons_long[:3]), "reason_blend": " · ".join(reasons_blend[:3]),
        })
    return results
