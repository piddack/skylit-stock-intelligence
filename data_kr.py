from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta
import hashlib
import json
import math
import os
import re
import threading
import time
from urllib.parse import quote, urljoin
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf

from config import STOCK_NAME_MAP, UA_DESKTOP, UA_MOBILE
from utils import (
    _decode_kr_html,
    _http_get,
    _is_valid_num,
    _normalize_ymd,
    _safe_float,
    _safe_json,
    _safe_signed_float,
    now_kst,
)

_KIS_TOKEN_LOCK = threading.Lock()


def _search_naver_domestic_ticker(query: str) -> str | None:
    q_clean = re.sub(r"우선주$", "우", query.strip())
    cands = [query.strip()] + ([q_clean] if q_clean != query.strip() else [])
    for cand in cands:
        resp = _http_get(
            f"https://ac.stock.naver.com/ac?q={quote(cand)}&target=stock",
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://finance.naver.com/"},
            timeout=3.0,
        )
        data = _safe_json(resp)
        if not isinstance(data, dict):
            continue
        items = [it for it in (data.get("items") or []) if isinstance(it, dict) and str(it.get("nationCode") or "KOR") == "KOR"]
        if not items:
            continue
        norm_cand = cand.lower().replace(" ", "")
        best = next(
            (it for it in items if str(it.get("name") or "").lower().replace(" ", "") == norm_cand),
            items[0],
        )
        code = str(best.get("code") or "").strip()
        if len(code) == 6:
            tcode = str(best.get("typeCode") or "").upper()
            return f"{code}{'.KQ' if ('KOSDAQ' in tcode or 'KQ' in tcode) else '.KS'}"
    return None


@st.cache_data(ttl=86400)
def resolve_ticker(raw_input: str) -> str:
    q = (raw_input or "").strip()
    if not q:
        return "005930.KS"
    low = q.lower().replace(" ", "")
    cmap = {k.lower().replace(" ", ""): v for k, v in STOCK_NAME_MAP.items()}
    if low in cmap:
        return cmap[low]
    if low.endswith("우선주") and (low[:-3] + "우") in cmap:
        return cmap[low[:-3] + "우"]
    if re.fullmatch(r"[0-9A-Za-z]{6}", q) and q[0].isdigit():
        return f"{q.upper()}.KS"
    if re.fullmatch(r"[A-Za-z0-9.\-^=]+", q):
        return q.upper()
    if re.search(r"[가-힣]", q):
        nsym = _search_naver_domestic_ticker(q)
        if nsym:
            return nsym
    resp = _http_get(
        f"https://query2.finance.yahoo.com/v1/finance/search?q={quote(q)}&quotesCount=6&newsCount=0",
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=3.0,
    )
    data = _safe_json(resp)
    if isinstance(data, dict):
        quotes = data.get("quotes") or []
        if quotes and isinstance(quotes[0], dict) and quotes[0].get("symbol"):
            return str(quotes[0]["symbol"])
    return q.upper()


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_live_etf_names_map(tickers: tuple[str, ...]) -> dict[str, str]:
    out: dict[str, str] = {}
    unique_syms = tuple(dict.fromkeys([t for t in tickers if t]))
    if not unique_syms:
        return out

    def _one_name(sym: str) -> tuple[str, str | None]:
        is_kr = sym.endswith((".KS", ".KQ"))
        code = sym.split(".")[0] if is_kr else ""
        if is_kr and len(code) == 6:
            hdrs = {"User-Agent": UA_MOBILE, "Referer": f"https://m.stock.naver.com/domestic/stock/{code}/total"}
            jb = _safe_json(_http_get(f"https://m.stock.naver.com/api/stock/{code}/basic", headers=hdrs, timeout=2.5))
            if isinstance(jb, dict):
                nm = str(jb.get("stockName") or "").strip()
                if nm:
                    return sym, nm
            html_txt = _decode_kr_html(
                _http_get(
                    f"https://finance.naver.com/item/main.naver?code={code}",
                    headers={"User-Agent": UA_DESKTOP, "Referer": f"https://finance.naver.com/item/main.naver?code={code}"},
                    timeout=2.5,
                )
            )
            if html_txt:
                m_t = re.search(r"<title>([^<:]+)\s*[:<]", html_txt)
                if m_t:
                    nm = m_t.group(1).strip()
                    if nm and "네이버 금융" not in nm:
                        return sym, nm
        try:
            tk = yf.Ticker(sym)
            inf = tk.info or {}
            if isinstance(inf, dict):
                nm = str(inf.get("shortName") or inf.get("longName") or "").strip()
                if nm:
                    return sym, nm
        except Exception:
            pass
        return sym, None

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_one_name, s) for s in unique_syms]
        for fut in as_completed(futs):
            try:
                s, nm = fut.result()
                if nm:
                    out[s] = nm
            except Exception:
                pass
    return out


@st.cache_data(ttl=180)
def fetch_naver_kr_history(code: str, count: int = 160) -> pd.DataFrame:
    resp = _http_get(
        f"https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count={count}&requestType=0",
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=3.5,
    )
    if not resp or resp.status_code != 200 or not resp.content:
        return pd.DataFrame()
    try:
        root = ET.fromstring(resp.content)
    except Exception:
        return pd.DataFrame()
    rows = []
    for item in root.findall(".//item"):
        parts = item.attrib.get("data", "").split("|")
        if len(parts) >= 6:
            dt = pd.to_datetime(parts[0], format="%Y%m%d", errors="coerce")
            c = _safe_float(parts[4])
            if pd.notna(dt) and c is not None:
                o = _safe_float(parts[1]) or c
                h = _safe_float(parts[2]) or c
                l = _safe_float(parts[3]) or c
                v = _safe_signed_float(parts[5]) or 0.0
                rows.append({"Date": dt, "Open": o, "High": h, "Low": l, "Close": c, "Volume": int(v)})
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).drop_duplicates(subset=["Date"]).set_index("Date").sort_index()


@st.cache_data(ttl=120)
def fetch_kospi200_futures() -> dict | None:
    hdrs = {"User-Agent": UA_MOBILE, "Referer": "https://m.stock.naver.com/"}
    for url in (
        "https://m.stock.naver.com/api/index/FUT/basic",
        "https://m.stock.naver.com/api/index/K200F/basic",
        "https://m.stock.naver.com/api/futures/kospi200/basic",
    ):
        d = _safe_json(_http_get(url, headers=hdrs, timeout=2.5))
        if isinstance(d, dict):
            val = _safe_float(d.get("closePrice") or d.get("nowVal") or d.get("currentPrice"))
            if val is not None:
                chg = _safe_signed_float(d.get("compareToPreviousClosePrice") or d.get("changeVal")) or 0.0
                pct = _safe_signed_float(d.get("fluctuationsRatio") or d.get("changeRate"))
                if pct is None:
                    prev = val - chg
                    pct = (chg / prev * 100.0) if prev > 0 else 0.0
                return {"val": val, "chg": chg, "pct": pct}
    return None


def _opinion_label_from_score(score: float | None) -> str:
    if not _is_valid_num(score):
        return "매수 우위"
    s = float(score)
    if s >= 4.5:
        return f"강력매수 ({s:.2f}/5)"
    if s >= 3.5:
        return f"매수 ({s:.2f}/5)"
    if s >= 2.5:
        return f"중립 ({s:.2f}/5)"
    return f"비중축소 ({s:.2f}/5)"


def _infer_opinion_from_text(txt: str) -> str:
    t = (txt or "").lower()
    if any(k in t for k in ["strong buy", "적극매수", "강력매수", "top pick"]):
        return "강력매수"
    if any(k in t for k in ["하향", "축소", "매도", "sell", "underperform", "reduce"]):
        return "비중축소/매도"
    if any(k in t for k in ["중립", "보유", "hold", "neutral", "market perform"]):
        return "중립/보유"
    return "매수"


def _extract_target_price_from_text(txt: str) -> float | None:
    s = txt or ""
    m_won = re.search(r"(?:목표\s*주가|목표가|목표치|tp|target)\s*[:\-]?\s*([0-9]{2,3}(?:,[0-9]{3})+)\s*원?", s, re.I)
    if m_won:
        v = _safe_float(m_won.group(1))
        if v and v >= 1000:
            return v
    m_man = re.search(r"(?:목표\s*주가|목표가|목표치|tp|target)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*만\s*원?", s, re.I)
    if m_man:
        v = _safe_float(m_man.group(1))
        if v:
            return v * 10000.0
    return None


def _parse_naver_pc_fundamentals_and_consensus(code: str) -> dict:
    out = {}
    html_txt = _decode_kr_html(
        _http_get(
            f"https://finance.naver.com/item/main.naver?code={code}",
            headers={"User-Agent": UA_DESKTOP, "Referer": f"https://finance.naver.com/item/main.naver?code={code}"},
            timeout=3.5,
        )
    )
    if not html_txt:
        return out
    for dom_id, (field_name, is_signed) in {
        "_per": ("per", False), "_cns_per": ("est_per", False), "_pbr": ("pbr", False),
        "_eps": ("eps", True), "_bps": ("bps", False), "_dvr": ("div_yield", False),
    }.items():
        m = re.search(rf'id=["\']{dom_id}["\'][^>]*>\s*([^<]+)<', html_txt, re.I)
        if m:
            val = _safe_signed_float(m.group(1)) if is_signed else _safe_float(m.group(1))
            if val is not None:
                out[field_name] = val
    m_op = re.search(r"투자의견\s*<[^>]*>.*?<em[^>]*>([0-9.]+)</em>", html_txt, re.S | re.I)
    if m_op:
        op_v = _safe_float(m_op.group(1))
        if op_v is not None:
            out["pc_recomm_mean"] = op_v
            out["kr_recomm_mean"] = op_v
            out["kr_recomm_label"] = _opinion_label_from_score(op_v)
    m_tp = re.search(r"목표주가\s*<[^>]*>.*?<em[^>]*>([0-9,]+)</em>", html_txt, re.S | re.I)
    if m_tp:
        tp_v = _safe_float(m_tp.group(1))
        if tp_v is not None:
            out["pc_target_mean"] = tp_v
            out["kr_target_mean"] = tp_v
    return out


def _normalize_trend_list(raw_list: list) -> list[dict]:
    cleaned = []
    if not isinstance(raw_list, list):
        return cleaned
    for r in raw_list:
        if not isinstance(r, dict):
            continue
        ymd = _normalize_ymd(r.get("bizdate") or r.get("date") or r.get("dt") or "")
        fq = _safe_signed_float(r.get("foreignerPureBuyQuant") if r.get("foreignerPureBuyQuant") is not None else r.get("frgnPureBuyQuant"))
        oq = _safe_signed_float(r.get("organPureBuyQuant") if r.get("organPureBuyQuant") is not None else r.get("orgnPureBuyQuant"))
        pq = _safe_signed_float(r.get("indiPureBuyQuant") if r.get("indiPureBuyQuant") is not None else r.get("prsnPureBuyQuant"))
        if len(ymd) == 8 and (fq is not None or oq is not None):
            cleaned.append({"bizdate": ymd, "foreignerPureBuyQuant": fq, "organPureBuyQuant": oq, "indiPureBuyQuant": pq})
    cleaned.sort(key=lambda x: x["bizdate"], reverse=True)
    return cleaned


def _fetch_naver_frgn_daily_rows(code: str) -> tuple[list[dict], str]:
    html_txt = _decode_kr_html(
        _http_get(
            f"https://finance.naver.com/item/frgn.naver?code={code}",
            headers={"User-Agent": UA_DESKTOP, "Referer": f"https://finance.naver.com/item/main.naver?code={code}"},
            timeout=3.0,
        )
    )
    if not html_txt:
        return [], ""
    m_t = re.search(r"(\d{1,2}:\d{2})\s*기준", html_txt)
    time_note = m_t.group(1) if m_t else ""
    rows = []
    for tr_inner in re.findall(r"<tr[^>]*>(.*?)</tr>", html_txt, re.S | re.I):
        m_dt = re.search(r"(\d{4}\.\d{2}\.\d{2})", tr_inner)
        if not m_dt:
            continue
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr_inner, re.S | re.I)
        if len(tds) >= 7:
            ov = _safe_signed_float(re.sub(r"<[^>]+>", "", tds[5]).strip())
            fv = _safe_signed_float(re.sub(r"<[^>]+>", "", tds[6]).strip())
            ymd = _normalize_ymd(m_dt.group(1))
            if fv is not None and len(ymd) == 8:
                rows.append({
                    "bizdate": ymd,
                    "foreignerPureBuyQuant": fv,
                    "organPureBuyQuant": ov,
                    "indiPureBuyQuant": -(fv + (ov or 0.0)) if ov is not None else None,
                })
                if len(rows) >= 10:
                    break
    rows.sort(key=lambda x: x["bizdate"], reverse=True)
    return rows, time_note


def _fetch_naver_research_reports(code: str) -> list[dict]:
    base_url = "https://finance.naver.com/research/"
    hdrs = {"User-Agent": UA_MOBILE, "Referer": f"https://finance.naver.com/item/main.naver?code={code}"}
    html_txt = _decode_kr_html(_http_get(f"{base_url}company_list.naver?searchType=itemCode&itemCode={code}&page=1", headers=hdrs, timeout=3.5))
    if not html_txt:
        return []
    entries = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html_txt, re.S | re.I):
        m_link = re.search(r'href=["\']([^"\']*company_read\.naver\?[^"\']*)["\'][^>]*>(.*?)</a>', tr, re.S | re.I)
        if not m_link:
            continue
        href, title_html = m_link.group(1), m_link.group(2)
        title_clean = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", title_html)).strip()
        row_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", tr)).strip()
        m_date = re.search(r"(\d{2,4}[./-]\d{1,2}[./-]\d{1,2})", row_text)
        tpos = row_text.find(title_clean) if title_clean else -1
        prefix = row_text[:tpos].strip() if tpos > 0 else ""
        ptoks = [t for t in re.split(r"\s+", prefix) if t and not t.isdigit()]
        if title_clean:
            entries.append({
                "증권사": ptoks[-1] if ptoks else "국내증권사",
                "리포트 제목": title_clean,
                "발행일": m_date.group(1) if m_date else "-",
                "detail_url": urljoin(base_url, href.replace("&amp;", "&")),
            })
        if len(entries) >= 12:
            break

    def _parse_detail(idx: int, e: dict) -> dict:
        tgt = _extract_target_price_from_text(e["리포트 제목"])
        opn = _infer_opinion_from_text(e["리포트 제목"])
        if idx < 6 and e.get("detail_url"):
            d_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _decode_kr_html(_http_get(e["detail_url"], headers=hdrs, timeout=2.2))))
            if d_text:
                if tgt is None:
                    m_tp = re.search(r"목표가\s*[:\s]*([1-9][0-9]{1,2}(?:,[0-9]{3})+)", d_text)
                    if m_tp:
                        tgt = _safe_float(m_tp.group(1))
                    else:
                        prices = [_safe_float(x) for x in re.findall(r"([1-9][0-9]{1,2}(?:,[0-9]{3})+)\s*원?", d_text)]
                        prices = [p for p in prices if p and p >= 1000]
                        if prices:
                            tgt = prices[0]
                m_op = re.search(r"투자의견\s*[:\s]*([가-힣A-Za-z/]+(?:\s*[가-힣A-Za-z/]+)?)", d_text)
                if m_op:
                    opn = _infer_opinion_from_text(m_op.group(1))
        return {"증권사": e["증권사"], "투자의견": opn, "목표주가": tgt, "리포트 제목": e["리포트 제목"], "발행일": e["발행일"]}

    if not entries:
        return []
    reports = [None] * len(entries)
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(_parse_detail, idx, e): idx for idx, e in enumerate(entries)}
        for fut in as_completed(futs):
            idx = futs[fut]
            try:
                reports[idx] = fut.result()
            except Exception:
                e = entries[idx]
                reports[idx] = {"증권사": e["증권사"], "투자의견": "매수", "목표주가": None, "리포트 제목": e["리포트 제목"], "발행일": e["발행일"]}
    return [r for r in reports if r is not None]


@st.cache_data(ttl=25)
def fetch_naver_kr_fundamentals(code: str) -> dict:
    out = {}
    hdrs = {"User-Agent": UA_MOBILE, "Referer": f"https://m.stock.naver.com/domestic/stock/{code}/total"}

    with ThreadPoolExecutor(max_workers=6) as ex:
        f_basic = ex.submit(lambda: _safe_json(_http_get(f"https://m.stock.naver.com/api/stock/{code}/basic", headers=hdrs, timeout=3.0)))
        f_integ = ex.submit(lambda: _safe_json(_http_get(f"https://m.stock.naver.com/api/stock/{code}/integration", headers=hdrs, timeout=3.0)))
        f_trend = ex.submit(lambda: _safe_json(_http_get(f"https://m.stock.naver.com/api/stock/{code}/trend?pageSize=10&page=1", headers=hdrs, timeout=3.0)))
        f_frgn = ex.submit(_fetch_naver_frgn_daily_rows, code)
        f_pc = ex.submit(_parse_naver_pc_fundamentals_and_consensus, code)
        f_reps = ex.submit(_fetch_naver_research_reports, code)

    jb = f_basic.result()
    if isinstance(jb, dict):
        out.update({
            "name": jb.get("stockName"),
            "price": _safe_float(jb.get("closePrice")),
            "chg": _safe_signed_float(jb.get("compareToPreviousClosePrice")),
            "chg_pct": _safe_signed_float(jb.get("fluctuationsRatio")),
            "market_status": jb.get("marketStatus"),
        })

    integ_trends = []
    ji = f_integ.result()
    if isinstance(ji, dict):
        kv = {}
        for item in (ji.get("totalInfos") or []):
            if not isinstance(item, dict):
                continue
            for k in (item.get("code"), item.get("key"), item.get("name")):
                if k:
                    kv[str(k).strip()] = item.get("value")
                    kv[str(k).strip().lower()] = item.get("value")
        out["per"] = _safe_float(kv.get("per"))
        out["est_per"] = _safe_float(kv.get("cnsper") or kv.get("추정per"))
        out["pbr"] = _safe_float(kv.get("pbr"))
        out["eps"] = _safe_signed_float(kv.get("eps"))
        out["bps"] = _safe_float(kv.get("bps"))
        out["div_yield"] = _safe_float(kv.get("dividendyieldratio") or kv.get("배당수익률"))
        out["frgn_rate"] = _safe_float(kv.get("foreignrate") or kv.get("외인소진율"))
        out["high_52w"] = _safe_float(kv.get("highpriceof52weeks") or kv.get("52주 최고"))
        out["low_52w"] = _safe_float(kv.get("lowpriceof52weeks") or kv.get("52주 최저"))
        integ_trends = _normalize_trend_list(ji.get("dealTrendInfos") or [])
        cons = ji.get("consensusInfo") or {}
        if isinstance(cons, dict) and cons:
            out["kr_target_mean"] = _safe_float(cons.get("priceTargetMean"))
            out["kr_target_high"] = _safe_float(cons.get("priceTargetHigh"))
            out["kr_target_low"] = _safe_float(cons.get("priceTargetLow"))
            out["kr_recomm_mean"] = _safe_float(cons.get("recommMean"))
            out["kr_recomm_label"] = cons.get("recommKey") or cons.get("opinion")
            cnt_num = _safe_float(cons.get("numberOfAnalystOpinions"))
            if cnt_num is not None:
                out["kr_analyst_cnt"] = int(cnt_num)

    mobile_trends = []
    p = f_trend.result()
    if p is not None:
        raw = p if isinstance(p, list) else (p.get("dealTrendInfos") or p.get("trends") or p.get("result") or []) if isinstance(p, dict) else []
        mobile_trends = _normalize_trend_list(raw)

    html_rows, html_time = f_frgn.result()
    cands = [lst for lst in (mobile_trends, html_rows, integ_trends) if lst]
    if cands:
        best = max(cands, key=lambda lst: (lst[0]["bizdate"], 1 if lst[0].get("indiPureBuyQuant") is not None else 0, len(lst)))
        out["naver_deal_trends"] = best[:7]
        if best[0].get("foreignerPureBuyQuant") is not None:
            out["naver_frgn_net"] = best[0]["foreignerPureBuyQuant"]
            out["naver_frgn_date"] = best[0]["bizdate"]
    if html_time:
        out["naver_frgn_time"] = html_time

    pc = f_pc.result()
    for k, v in pc.items():
        if out.get(k) is None and v is not None:
            out[k] = v

    reps = f_reps.result()
    if reps:
        out["kr_reports"] = reps
        out["kr_analyst_cnt"] = out.get("kr_analyst_cnt") or len(reps)
    return out


@st.cache_data(ttl=120, show_spinner=False)
def fetch_snapshot_prices_map(tickers: tuple[str, ...]) -> dict[str, dict]:
    out = {}
    unique_syms = tuple(dict.fromkeys([t for t in tickers if t]))
    if not unique_syms:
        return out

    try:
        raw = yf.download(list(unique_syms), period="7mo", interval="1d", group_by="ticker", threads=True, progress=False)
    except Exception:
        raw = None

    def _one(sym: str) -> dict:
        is_kr = sym.endswith((".KS", ".KQ"))
        price = None
        chg_pct = None
        ret_6m_pct = None

        cl = pd.Series(dtype=float)
        if raw is not None and not raw.empty:
            try:
                if isinstance(raw.columns, pd.MultiIndex):
                    if ("Close", sym) in raw.columns:
                        cl = raw[("Close", sym)].dropna()
                    elif (sym, "Close") in raw.columns:
                        cl = raw[(sym, "Close")].dropna()
                elif "Close" in raw.columns:
                    cl = raw["Close"].dropna()
            except Exception:
                cl = pd.Series(dtype=float)

        if len(cl) < 2 and is_kr and len(sym.split(".")[0]) == 6:
            nh = fetch_naver_kr_history(sym.split(".")[0], count=150)
            if not nh.empty and "Close" in nh.columns:
                cl = nh["Close"].dropna()

        if len(cl) < 1:
            try:
                h = yf.Ticker(sym).history(period="7mo", interval="1d")
                if h is not None and not h.empty and "Close" in h.columns:
                    cl = h["Close"].dropna()
            except Exception:
                pass

        if len(cl) >= 1:
            price = float(cl.iloc[-1])
            if len(cl) >= 2 and float(cl.iloc[-2]) > 0:
                chg_pct = (float(cl.iloc[-1]) / float(cl.iloc[-2]) - 1.0) * 100.0
            base_idx = max(0, len(cl) - 126)
            base_p = float(cl.iloc[base_idx])
            if base_p > 0:
                ret_6m_pct = (price / base_p - 1.0) * 100.0

        if is_kr and len(sym.split(".")[0]) == 6:
            nf = fetch_naver_kr_fundamentals(sym.split(".")[0])
            if nf.get("price") is not None:
                prev_for_6m = (price / (1.0 + ret_6m_pct / 100.0)) if (price and ret_6m_pct is not None and (1.0 + ret_6m_pct / 100.0) > 0) else None
                price = float(nf["price"])
                if nf.get("chg_pct") is not None:
                    chg_pct = _safe_signed_float(nf.get("chg_pct"))
                if prev_for_6m and prev_for_6m > 0:
                    ret_6m_pct = (price / prev_for_6m - 1.0) * 100.0

        return {"price": price, "chg_pct": chg_pct, "ret_6m_pct": ret_6m_pct, "is_kr": is_kr}

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(_one, s): s for s in unique_syms}
        for fut in as_completed(futs):
            s = futs[fut]
            try:
                out[s] = fut.result()
            except Exception:
                out[s] = {"price": None, "chg_pct": None, "ret_6m_pct": None, "is_kr": s.endswith((".KS", ".KQ"))}
    return out


@st.cache_data(ttl=3600, show_spinner=False)
def compute_6m_total_return_pct(ticker: str) -> float | None:
    if not ticker:
        return None
    try:
        end_dt = now_kst().date()
        start_dt = end_dt - timedelta(days=183)
        tk = yf.Ticker(ticker)
        hist = tk.history(
            start=start_dt.strftime("%Y-%m-%d"),
            end=(end_dt + timedelta(days=1)).strftime("%Y-%m-%d"),
            interval="1d",
            auto_adjust=False,
        )
        if hist is None or hist.empty or "Close" not in hist.columns:
            return None

        cl = hist["Close"].dropna()
        if len(cl) < 2:
            return None

        start_price = float(cl.iloc[0])
        end_price = float(cl.iloc[-1])
        if start_price <= 0:
            return None

        div_sum = 0.0
        if "Dividends" in hist.columns:
            divs = hist["Dividends"].dropna()
            if not divs.empty:
                div_sum = float(divs.sum())

        total_return_pct = ((end_price - start_price + div_sum) / start_price) * 100.0
        return round(total_return_pct, 2)
    except Exception:
        return None


def rank_monthly_dividend_top7(items: list[dict]) -> list[dict]:
    enriched = []
    for item in items:
        sym = item.get("ticker")
        calc_tr = compute_6m_total_return_pct(sym)
        manual_tr = item.get("manual_6m_tr_pct")
        final_tr = float(manual_tr) if _is_valid_num(manual_tr) else calc_tr

        rate_sc = float(item.get("rate_score") or 60.0)
        rw = float(item.get("rate_weight") or 0.50)
        tw = float(item.get("tr_weight") or 0.50)

        if _is_valid_num(final_tr):
            tr_sc = max(10.0, min(98.0, 55.0 + math.tanh(float(final_tr) / 25.0) * 40.0))
            tr_mode = "확인값" if _is_valid_num(manual_tr) else "자동산출(6M 가격+배당)"
        else:
            tr_sc = 52.0
            tr_mode = "추정중립(6M TR 집계대기)"

        combo_score = round(rate_sc * rw + tr_sc * tw, 1)
        enriched.append({
            **item,
            "actual_6m_tr_pct": final_tr,
            "tr_score": round(tr_sc, 1),
            "combo_score": combo_score,
            "tr_calc_mode": tr_mode,
        })

    enriched.sort(key=lambda x: (x["combo_score"], x["rate_score"]), reverse=True)
    return enriched[:7]


def _kis_token_cache_path(app_key: str) -> str:
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        base_dir = os.getcwd()
    cache_dir = os.path.join(base_dir, ".cache")
    os.makedirs(cache_dir, exist_ok=True)
    return os.path.join(cache_dir, f"kis_token_{hashlib.sha256(app_key.encode()).hexdigest()[:12]}.json")


def _get_kis_access_token(app_key: str, app_secret: str, force_refresh: bool = False) -> tuple[str | None, str | None]:
    app_key, app_secret = (app_key or "").strip(), (app_secret or "").strip()
    if not (app_key and app_secret):
        return None, None
    with _KIS_TOKEN_LOCK:
        now_ts = time.time()
        today_str = now_kst().strftime("%Y-%m-%d")
        mem = st.session_state.get("_kis_token_mem") or {}
        path = _kis_token_cache_path(app_key)

        entry = mem.get(app_key)
        if not entry and os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    entry = json.load(f)
            except Exception:
                entry = None

        if isinstance(entry, dict) and entry.get("access_token"):
            exp_ts = float(entry.get("expires_at") or 0)
            issued_day = str(entry.get("issued_date") or "")
            if exp_ts - now_ts > 600 and (not force_refresh or issued_day == today_str):
                mem[app_key] = entry
                st.session_state["_kis_token_mem"] = mem
                return str(entry["access_token"]).strip(), None
            if issued_day == today_str and exp_ts > now_ts:
                mem[app_key] = entry
                st.session_state["_kis_token_mem"] = mem
                return str(entry["access_token"]).strip(), None

        fail_map = st.session_state.get("_kis_token_fail_ts") or {}
        if now_ts - float(fail_map.get(app_key) or 0) < 120.0:
            return None, f"한투 토큰 발급 재시도 대기 중({int(120.0 - (now_ts - float(fail_map.get(app_key) or 0)))}초 남음)"

        try:
            resp = requests.post(
                "https://openapi.koreainvestment.com:9443/oauth2/tokenP",
                json={"grant_type": "client_credentials", "appkey": app_key, "appsecret": app_secret},
                timeout=3.0,
            )
            tok_res = resp.json() if resp.status_code == 200 else {}
            if isinstance(tok_res, dict) and tok_res.get("access_token"):
                tok = str(tok_res["access_token"]).strip()
                exp_at = now_ts + float(_safe_float(tok_res.get("expires_in")) or 86400.0)
                payload = {"access_token": tok, "expires_at": exp_at, "issued_date": today_str}
                mem[app_key] = payload
                st.session_state["_kis_token_mem"] = mem
                try:
                    with open(path, "w", encoding="utf-8") as f:
                        json.dump(payload, f)
                except Exception:
                    pass
                return tok, None
            fail_map[app_key] = now_ts
            st.session_state["_kis_token_fail_ts"] = fail_map
            err_desc = tok_res.get("error_description", tok_res) if isinstance(tok_res, dict) else f"HTTP {resp.status_code}"
            return None, f"한투 토큰 발급 실패: {err_desc}"
        except Exception as e:
            fail_map[app_key] = now_ts
            st.session_state["_kis_token_fail_ts"] = fail_map
            return None, f"한투 API 연결 시간초과: {e}"


def _kis_get_json(url: str, headers: dict, params: dict) -> dict:
    data = _safe_json(_http_get(url, headers=headers, params=params, timeout=2.5))
    return data if isinstance(data, dict) else {}


def _request_kis_quotations(code: str, token: str, app_key: str, app_secret: str):
    base = "https://openapi.koreainvestment.com:9443"
    hdrs = {"content-type": "application/json; charset=utf-8", "authorization": f"Bearer {token}", "appkey": app_key, "appsecret": app_secret}
    p = {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code}
    with ThreadPoolExecutor(max_workers=3) as ex:
        f_inv = ex.submit(_kis_get_json, f"{base}/uapi/domestic-stock/v1/quotations/inquire-investor", {**hdrs, "tr_id": "FHKST01010900"}, p)
        f_prc = ex.submit(_kis_get_json, f"{base}/uapi/domestic-stock/v1/quotations/inquire-price", {**hdrs, "tr_id": "FHKST01010100"}, p)
        f_opn = ex.submit(
            _kis_get_json,
            f"{base}/uapi/domestic-stock/v1/quotations/invest-opinion",
            {**hdrs, "tr_id": "FHKST663300C0", "custtype": "P"},
            {
                "FID_COND_MRKT_DIV_CODE": "J", "FID_COND_SCR_DIV_CODE": "16633", "FID_INPUT_ISCD": code,
                "FID_INPUT_DATE_1": (now_kst() - timedelta(days=180)).strftime("%Y%m%d"),
                "FID_INPUT_DATE_2": now_kst().strftime("%Y%m%d"),
            },
        )
    return f_inv.result(), f_prc.result(), f_opn.result()


@st.cache_data(ttl=25, show_spinner=False)
def fetch_kis_full_data(ticker: str, app_key: str, app_secret: str):
    app_key, app_secret = (app_key or "").strip(), (app_secret or "").strip()
    if not (app_key and app_secret and ticker.endswith((".KS", ".KQ"))):
        return None, None, None, None
    code = ticker.split(".")[0]
    tok, tok_err = _get_kis_access_token(app_key, app_secret, force_refresh=False)
    if not tok:
        return None, None, None, tok_err
    try:
        r_inv, r_prc, r_opn = _request_kis_quotations(code, tok, app_key, app_secret)
        msg_cd = str(r_prc.get("msg_cd") or r_inv.get("msg_cd") or "")
        msg1_all = f"{r_prc.get('msg1') or ''} {r_inv.get('msg1') or ''}"
        if "EGW00123" in msg_cd or "만료" in msg1_all:
            st.session_state.get("_kis_token_mem", {}).pop(app_key, None)
            p = _kis_token_cache_path(app_key)
            if os.path.exists(p):
                os.remove(p)
            tok, tok_err = _get_kis_access_token(app_key, app_secret, force_refresh=True)
            if not tok:
                return None, None, None, tok_err
            r_inv, r_prc, r_opn = _request_kis_quotations(code, tok, app_key, app_secret)
        inv_out = r_inv.get("output") if isinstance(r_inv.get("output"), list) else []
        prc_out = r_prc.get("output") if isinstance(r_prc.get("output"), dict) else {}
        opn_out = r_opn.get("output") if isinstance(r_opn.get("output"), list) else []
        return inv_out[:7], prc_out, opn_out, None
    except Exception as e:
        return None, None, None, f"한투 API 통신 오류: {e}"


def build_kr_consensus_bundle(naver_fund: dict, kis_opinions: list | None) -> dict:
    nf = naver_fund or {}
    reports = list(nf.get("kr_reports") or [])
    if kis_opinions and isinstance(kis_opinions, list):
        krows = []
        for it in kis_opinions[:15]:
            if isinstance(it, dict) and str(it.get("mbcr_name") or "").strip():
                firm = str(it.get("mbcr_name")).strip()
                opn = str(it.get("invt_opnn") or it.get("invt_opnn_cls_code") or "매수").strip()
                krows.append({"증권사": firm, "투자의견": opn, "목표주가": _safe_float(it.get("hts_goal_prc")), "리포트 제목": f"{firm} 투자의견 ({opn})", "발행일": str(it.get("stck_bsop_date") or "-")})
        if krows:
            reports = krows

    counts = {"강력매수": 0, "매수": 0, "중립/보유": 0, "비중축소/매도": 0}
    targets = []
    for r in reports:
        if not isinstance(r, dict):
            continue
        op_u = str(r.get("투자의견") or "").upper()
        if any(k in op_u for k in ["STRONG", "적극", "강력"]):
            counts["강력매수"] += 1
        elif any(k in op_u for k in ["BUY", "매수", "OUTPERFORM", "시장수익률상회"]):
            counts["매수"] += 1
        elif any(k in op_u for k in ["SELL", "매도", "UNDERPERFORM", "비중축소"]):
            counts["비중축소/매도"] += 1
        else:
            counts["중립/보유"] += 1
        tv = _safe_float(r.get("목표주가"))
        if tv is not None:
            targets.append(float(tv))

    rec_score = _safe_float(nf.get("kr_recomm_mean"))
    rec_lbl = nf.get("kr_recomm_label") or (_opinion_label_from_score(rec_score) if rec_score is not None else ("매수 우위" if (counts["강력매수"] + counts["매수"]) >= counts["비중축소/매도"] else "비중축소 우위"))
    return {
        "target_mean": float(np.mean(targets)) if targets else _safe_float(nf.get("kr_target_mean")),
        "target_high": float(np.max(targets)) if targets else _safe_float(nf.get("kr_target_high")),
        "target_low": float(np.min(targets)) if targets else _safe_float(nf.get("kr_target_low")),
        "recomm_label": rec_lbl,
        "analyst_cnt": len(reports) if reports else (nf.get("kr_analyst_cnt") or 0),
        "counts": counts,
        "reports": reports,
    }
