from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
import re
from urllib.parse import quote
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
import yfinance as yf

from config import KST_TZ, REGION_ETFS, SECTOR_ETFS, UA_DESKTOP
from data_kr import fetch_naver_kr_fundamentals, fetch_naver_kr_history
from quant_engine import build_technical_signals
from utils import _http_get, _safe_float, _safe_json, _safe_signed_float, _sanitize_url, is_kr_market_closed, now_kst


@st.cache_data(ttl=180)
def fetch_vix_bonds_and_fx():
    sym_map = {"NQ": "NQ=F", "VIX": "^VIX", "US10Y": "^TNX", "US3M": "^IRX", "TLT": "TLT", "HYG": "HYG", "USDKRW": "USDKRW=X"}
    out = {k: None for k in sym_map}
    try:
        raw = yf.download(list(sym_map.values()), period="10d", interval="1d", group_by="ticker", threads=True, progress=False)
    except Exception:
        raw = None

    for k, sym in sym_map.items():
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
        if len(cl) < 1:
            try:
                h = yf.Ticker(sym).history(period="10d", interval="1d")
                if h is not None and not h.empty and "Close" in h.columns:
                    cl = h["Close"].dropna()
            except Exception:
                pass
        if len(cl) >= 1:
            last_v = float(cl.iloc[-1])
            prev_v = float(cl.iloc[-2]) if len(cl) >= 2 else last_v
            chg_v = last_v - prev_v
            out[k] = {"val": last_v, "chg": chg_v, "pct": (chg_v / prev_v * 100) if prev_v else 0.0}

    out["spread_10y_3m"] = (out["US10Y"]["val"] - out["US3M"]["val"]) if (out.get("US10Y") and out.get("US3M")) else None
    return out


@st.cache_data(ttl=180)
def fetch_vix_history(period: str = "6mo") -> pd.Series:
    try:
        h = yf.Ticker("^VIX").history(period=period, interval="1d")
        if h is not None and not h.empty and "Close" in h.columns:
            return h["Close"].dropna()
    except Exception:
        pass
    return pd.Series(dtype=float)


def _rating_from_score(score: int) -> tuple[str, str]:
    if score < 25:
        return "EXTREME FEAR", "#dc2626"
    if score < 45:
        return "FEAR", "#ea580c"
    if score <= 55:
        return "NEUTRAL", "#475569"
    if score <= 75:
        return "GREED", "#65a30d"
    return "EXTREME GREED", "#16a34a"


@st.cache_data(ttl=300)
def fetch_cnn_fear_and_greed(vix_val: float | None = None, vix_series: pd.Series | None = None) -> dict:
    hdrs = {
        "User-Agent": UA_DESKTOP, "Accept": "application/json, text/plain, */*",
        "Origin": "https://edition.cnn.com", "Referer": "https://edition.cnn.com/markets/fear-and-greed",
    }
    today_ny = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    for url in (
        f"https://production.dataviz.cnn.io/index/fearandgreed/graphdata/{today_ny}",
        "https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
    ):
        data = _safe_json(_http_get(url, headers=hdrs, timeout=4.0))
        if isinstance(data, dict):
            fg = data.get("fear_and_greed") or {}
            if isinstance(fg, dict) and fg.get("score") is not None:
                sc = max(0, min(100, int(round(float(fg["score"])))))
                _, col = _rating_from_score(sc)
                pc = fg.get("previous_close")
                return {"score": sc, "rating": str(fg.get("rating") or _rating_from_score(sc)[0]).upper(), "color": col, "prev_close": f"{float(pc):.0f}" if pc is not None else "-", "source": "CNN Business"}

    sc = 50
    if vix_val is not None:
        base = 100.0 - ((vix_val - 11.0) / 26.0) * 85.0
        if vix_series is not None and len(vix_series) >= 20:
            ma20 = float(vix_series.tail(20).mean())
            base += ((ma20 - vix_val) / max(ma20, 1.0)) * 25.0
        sc = int(max(0, min(100, round(base))))
    r_txt, col = _rating_from_score(sc)
    return {"score": sc, "rating": r_txt, "color": col, "prev_close": "-", "source": "VIX 추정 폴백"}


@st.cache_data(ttl=900)
def fetch_finnhub_recommendations(ticker: str, finnhub_key: str) -> list[dict]:
    k = (finnhub_key or "").strip()
    if not k or ticker.endswith((".KS", ".KQ")):
        return []
    data = _safe_json(_http_get(f"https://finnhub.io/api/v1/stock/recommendation?symbol={quote(ticker)}&token={quote(k)}", timeout=3.5))
    return [x for x in data[:6] if isinstance(x, dict)] if isinstance(data, list) else []


@st.cache_data(ttl=900)
def fetch_finnhub_price_target(ticker: str, finnhub_key: str) -> dict:
    k = (finnhub_key or "").strip()
    if not k or ticker.endswith((".KS", ".KQ")):
        return {}
    data = _safe_json(_http_get(f"https://finnhub.io/api/v1/stock/price-target?symbol={quote(ticker)}&token={quote(k)}", timeout=3.5))
    return data if isinstance(data, dict) else {}


@st.cache_data(ttl=86400)
def translate_en_to_ko(text: str) -> str:
    clean = (text or "").strip()
    if not clean or re.search(r"[가-힣]", clean):
        return clean
    data = _safe_json(
        _http_get(
            f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ko&dt=t&q={quote(clean)}",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=2.5,
        )
    )
    if isinstance(data, list) and data and isinstance(data[0], list):
        tr = "".join(str(c[0]) for c in data[0] if isinstance(c, list) and c and c[0]).strip()
        if tr:
            return tr
    return clean


def _format_kst_age(pub_dt: datetime, ref_dt: datetime) -> str:
    sec = max(0.0, (ref_dt - pub_dt).total_seconds())
    hrs = int(sec // 3600)
    if hrs < 1:
        return f"{pub_dt.strftime('%m-%d %H:%M')} ({max(1, int(sec // 60))}분 전)"
    if hrs < 24:
        return f"{pub_dt.strftime('%m-%d %H:%M')} ({hrs}시간 전)"
    return f"{pub_dt.strftime('%m-%d %H:%M')} ({int(sec // 86400)}일 전)"


@st.cache_data(ttl=900)
def fetch_google_news_rss_items(query: str, lang: str = "ko", limit: int = 16, max_age_days: int = 3) -> list[dict]:
    ref_dt = now_kst()
    cutoff = ref_dt - timedelta(days=max_age_days, hours=6)
    q_full = query if "when:" in query else f"{query} when:{max_age_days}d"
    url = (
        f"https://news.google.com/rss/search?q={quote(q_full)}&hl=ko&gl=KR&ceid=KR:ko"
        if lang == "ko"
        else f"https://news.google.com/rss/search?q={quote(q_full)}&hl=en-US&gl=US&ceid=US:en"
    )
    resp = _http_get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=3.0)
    if not resp or resp.status_code != 200 or not resp.content:
        return []
    try:
        root = ET.fromstring(resp.content)
    except Exception:
        return []
    out = []
    for item in root.findall(".//item"):
        t = (item.findtext("title") or "").strip()
        pr = (item.findtext("pubDate") or "").strip()
        lk = _sanitize_url(item.findtext("link") or "")
        if not t or not pr:
            continue
        try:
            pdt = parsedate_to_datetime(pr).astimezone(KST_TZ)
        except Exception:
            continue
        if pdt < cutoff or pdt > ref_dt + timedelta(hours=3):
            continue
        src_el = item.find("source")
        out.append({
            "title": t,
            "url": lk,
            "source": (src_el.text.strip() if (src_el is not None and src_el.text) else ("Google News KR" if lang == "ko" else "Google News US")),
            "is_foreign": lang != "ko",
            "pub_ts": pdt.timestamp(),
            "pub_date": _format_kst_age(pdt, ref_dt),
        })
        if len(out) >= limit:
            break
    return out


@st.cache_data(ttl=600)
def fetch_finnhub_news_items(ticker: str, finnhub_key: str, limit: int = 24, max_age_days: int = 3) -> list[dict]:
    k = (finnhub_key or "").strip()
    if not k or ticker.endswith((".KS", ".KQ")):
        return []
    ref_dt = now_kst()
    cutoff = ref_dt - timedelta(days=max_age_days, hours=6)
    data = _safe_json(
        _http_get(
            f"https://finnhub.io/api/v1/company-news?symbol={quote(ticker)}"
            f"&from={(ref_dt - timedelta(days=max_age_days + 1)).strftime('%Y-%m-%d')}"
            f"&to={ref_dt.strftime('%Y-%m-%d')}&token={quote(k)}",
            timeout=3.5,
        )
    )
    if not isinstance(data, list):
        return []
    out = []
    for item in data:
        if not isinstance(item, dict):
            continue
        hl = str(item.get("headline") or "").strip()
        ts = item.get("datetime")
        lk = _sanitize_url(str(item.get("url") or ""))
        if not hl or not ts:
            continue
        try:
            pdt = datetime.fromtimestamp(int(ts), KST_TZ)
        except Exception:
            continue
        if pdt < cutoff or pdt > ref_dt + timedelta(hours=3):
            continue
        out.append({
            "title": hl,
            "url": lk,
            "source": str(item.get("source") or "Finnhub").strip(),
            "is_foreign": not bool(re.search(r"[가-힣]", hl)),
            "pub_ts": pdt.timestamp(),
            "pub_date": _format_kst_age(pdt, ref_dt),
        })
        if len(out) >= limit:
            break
    return out


def collect_and_analyze_news(ticker: str, is_kr: bool, display_name: str, finnhub_key: str = "") -> dict:
    pos_kw = ["상승", "급등", "호재", "돌파", "신고가", "흑자", "실적 개선", "수주", "확대", "매수", "목표가 상향", "최대 실적", "성장", "반등", "강세", "기대감", "투자 유치", "배당", "자사주", "회복", "surge", "soar", "jump", "rally", "beat", "upgrade", "bullish", "record", "gain", "growth", "strong", "outperform", "boost", "expand", "profit", "buy", "optimism", "breakthrough", "deal", "rebound"]
    neg_kw = ["하락", "급락", "악재", "이탈", "신저가", "적자", "실적 부진", "감소", "축소", "리콜", "소송", "관세", "우려", "매도", "목표가 하향", "약세", "둔화", "리스크", "규제", "경고", "충격", "부담", "drop", "plunge", "fall", "miss", "downgrade", "bearish", "loss", "cut", "lawsuit", "tariff", "risk", "warn", "weak", "decline", "slump", "investigation", "probe", "delay", "sell", "pressure"]

    def _gather(days: int) -> list[dict]:
        tasks = []
        with ThreadPoolExecutor(max_workers=5) as ex:
            if is_kr:
                qb = (display_name or ticker.split(".")[0]).strip()
                for q_txt, lg, lim in [(f"{qb} 주가", "ko", 16), (f"{qb} 호재 실적 상승 수주", "ko", 14), (f"{qb} 악재 하락 우려 리스크", "ko", 14), (f"{qb} stock", "en", 8)]:
                    tasks.append(ex.submit(fetch_google_news_rss_items, q_txt, lg, lim, days))
            else:
                tasks.append(ex.submit(fetch_finnhub_news_items, ticker, finnhub_key, 24, days))
                for q_txt, lg, lim in [(f"{ticker} stock", "en", 16), (f"{ticker} stock surge growth upgrade", "en", 12), (f"{ticker} stock drop risk warning downgrade", "en", 12)]:
                    tasks.append(ex.submit(fetch_google_news_rss_items, q_txt, lg, lim, days))
                if display_name and re.search(r"[가-힣]", display_name):
                    tasks.append(ex.submit(fetch_google_news_rss_items, f"{display_name} 주가", "ko", 10, days))
            items = []
            for t in as_completed(tasks):
                try:
                    items.extend(t.result() or [])
                except Exception:
                    pass
        return items

    win = 3
    seen, deduped = set(), []
    for days_try in (3, 7):
        batch = _gather(days_try)
        if days_try == 7 and len(deduped) >= 16:
            break
        if days_try == 7:
            win = 7
        for it in sorted(batch, key=lambda x: x.get("pub_ts", 0), reverse=True):
            ct = re.sub(r"\s+-\s+[^-]+$", "", it["title"]).strip()
            ks = re.sub(r"\s+", " ", ct).lower()[:55]
            if ks and ks not in seen:
                seen.add(ks)
                deduped.append({**it, "title": ct})

    pos_b, neg_b, neu_b = [], [], []
    for it in deduped:
        low = it["title"].lower()
        ph = sum(1 for k in pos_kw if k in low)
        nh = sum(1 for k in neg_kw if k in low)
        cp = {**it, "p_hits": ph, "n_hits": nh}
        if ph > nh or (ph == nh and ph > 0):
            pos_b.append(cp)
        elif nh > ph:
            neg_b.append(cp)
        else:
            neu_b.append(cp)

    pos_b.sort(key=lambda x: (x["p_hits"], x.get("pub_ts", 0)), reverse=True)
    neg_b.sort(key=lambda x: (x["n_hits"], x.get("pub_ts", 0)), reverse=True)
    neu_b.sort(key=lambda x: x.get("pub_ts", 0), reverse=True)
    while len(pos_b) < 10 and neu_b:
        pos_b.append({**neu_b.pop(0), "fallback_tag": "최신 동향"})
    while len(neg_b) < 10 and neu_b:
        neg_b.append({**neu_b.pop(0), "fallback_tag": "체크 변수"})

    pos_f, neg_f = pos_b[:10], neg_b[:10]
    with ThreadPoolExecutor(max_workers=6) as ex:
        tr_map = {}
        for it in pos_f + neg_f:
            if it.get("is_foreign") and not re.search(r"[가-힣]", it["title"]):
                tr_map[id(it)] = ex.submit(translate_en_to_ko, it["title"])
        for it in pos_f + neg_f:
            fut = tr_map.get(id(it))
            if fut:
                try:
                    it["ko_title"] = fut.result()
                except Exception:
                    it["ko_title"] = it["title"]
            else:
                it["ko_title"] = it["title"]

    pc_n = sum(1 for x in pos_f if x.get("p_hits", 0) > 0)
    nc_n = sum(1 for x in neg_f if x.get("n_hits", 0) > 0)
    pw = sum(max(1, x.get("p_hits", 0)) for x in pos_f)
    nw = sum(max(1, x.get("n_hits", 0)) for x in neg_f)

    if pc_n > nc_n or (pc_n == nc_n and pw > nw + 1):
        dom = f"긍정(호재) 우세 · 최근 {win}일"
        sline = f"최근 {win}일 보도에서는 <b>긍정(호재) 요인이 주가에 더 우세</b>합니다 (호재 {pc_n}건 vs 악재 {nc_n}건). 반등 모멘텀과 실적·수급 개선 기대가 경계 요인을 앞서고 있습니다."
    elif nc_n > pc_n or (pc_n == nc_n and nw > pw + 1):
        dom = f"부정(악재) 우세 · 최근 {win}일"
        sline = f"최근 {win}일 보도에서는 <b>부정(악재·리스크) 요인이 주가에 더 우세</b>합니다 (악재 {nc_n}건 vs 호재 {pc_n}건). 가격·업황 경계감이 상단을 누르고 있어 지지선 확인 후 보수적 대응이 유리합니다."
    else:
        dom = f"호재 · 악재 혼조 · 최근 {win}일"
        sline = f"최근 {win}일 보도에서는 <b>호재와 악재 재료가 팽팽하게 맞서는 혼조 국면</b>입니다 (호재 {pc_n}건 vs 악재 {nc_n}건). 뉴스 추격보다 이평선·수급 확인 후 대응이 적절합니다."

    return {"pos": pos_f, "neg": neg_f, "dominant": dom, "summary_line": sline, "window_days": win}


@st.cache_data(ttl=900)
def fetch_global_ib_reports(ticker: str, display_name: str, is_kr: bool) -> list[dict]:
    if is_kr:
        combined = (
            fetch_google_news_rss_items(f'"{display_name}" (모건스탠리 OR 골드만삭스 OR JP모건 OR 씨티 OR UBS OR 노무라 OR CLSA OR 맥쿼리 OR BofA) when:30d', lang="ko", limit=8, max_age_days=30)
            + fetch_google_news_rss_items(f'"{display_name}" (Morgan Stanley OR Goldman Sachs OR JPMorgan OR Citi OR UBS OR Nomura OR CLSA OR Macquarie) when:30d', lang="en", limit=6, max_age_days=30)
        )
        if display_name:
            combined = [it for it in combined if display_name.lower() in (it.get("title") or "").lower()]
    else:
        combined = fetch_google_news_rss_items(
            f"{ticker} (Morgan Stanley OR Goldman Sachs OR JPMorgan OR Citi OR UBS OR Bank of America OR Barclays OR Jefferies OR Wedbush OR Bernstein) (price target OR rating OR upgrade OR downgrade) when:21d",
            lang="en", limit=10, max_age_days=21,
        )
    seen, out = set(), []
    for it in sorted(combined, key=lambda x: x.get("pub_ts", 0), reverse=True):
        ct = re.sub(r"\s+-\s+[^-]+$", "", it["title"]).strip()
        k = ct.lower()[:50]
        if k and k not in seen:
            seen.add(k)
            out.append({
                "매체/기관": it.get("source") or "Global IB",
                "해외 IB 컨센서스": translate_en_to_ko(ct) if it.get("is_foreign") else ct,
                "원문": ct if it.get("is_foreign") else "-",
                "시점": it.get("pub_date") or "-",
            })
        if len(out) >= 8:
            break
    return out


@st.cache_data(ttl=90)
def fetch_real_market_data(ticker: str, display_query: str, finnhub_key: str = ""):
    is_kr = ticker.endswith((".KS", ".KQ"))
    code = ticker.split(".")[0] if is_kr else ""
    tk = yf.Ticker(ticker)
    hist = pd.DataFrame()
    naver_fund = {}

    if is_kr and len(code) == 6 and code[0].isdigit():
        with ThreadPoolExecutor(max_workers=2) as ex:
            fh = ex.submit(fetch_naver_kr_history, code, 160)
            ff = ex.submit(fetch_naver_kr_fundamentals, code)
            hist = fh.result()
            naver_fund = ff.result()

    if hist.empty:
        try:
            hist = tk.history(period="6mo")
            if (hist is None or hist.empty) and ticker.endswith(".KS"):
                ticker = ticker.replace(".KS", ".KQ")
                tk = yf.Ticker(ticker)
                hist = tk.history(period="6mo")
        except Exception:
            hist = pd.DataFrame()

    if hist is None or hist.empty or "Close" not in hist.columns:
        return None
    hist = hist.dropna(subset=["Close"]).copy()
    if hist.empty:
        return None

    try:
        info = tk.info or {}
        if not isinstance(info, dict):
            info = {}
    except Exception:
        info = {}

    if not is_kr:
        if not info.get("targetMeanPrice"):
            fh_pt = fetch_finnhub_price_target(ticker, finnhub_key)
            if fh_pt:
                info.update({"targetMeanPrice": fh_pt.get("targetMean"), "targetHighPrice": fh_pt.get("targetHigh"), "targetLowPrice": fh_pt.get("targetLow")})
        if not info.get("recommendationKey"):
            recs = fetch_finnhub_recommendations(ticker, finnhub_key)
            if recs:
                r0 = recs[0]
                b = int(r0.get("strongBuy") or 0) + int(r0.get("buy") or 0)
                h = int(r0.get("hold") or 0)
                s = int(r0.get("sell") or 0) + int(r0.get("strongSell") or 0)
                if b + h + s > 0:
                    info["numberOfAnalystOpinions"] = b + h + s
                    info["recommendationKey"] = "BUY" if b >= max(h, s) else ("HOLD" if h >= s else "SELL")

    close = hist["Close"].astype(float)
    curr_price = float(close.iloc[-1])
    prev_price = float(close.iloc[-2]) if len(close) >= 2 else curr_price
    chg = curr_price - prev_price
    chg_pct = (chg / prev_price * 100) if prev_price else 0.0

    if is_kr and naver_fund.get("price"):
        curr_price = float(naver_fund["price"])
        if naver_fund.get("chg") is not None:
            chg = float(naver_fund["chg"])
        if naver_fund.get("chg_pct") is not None:
            chg_pct = float(naver_fund["chg_pct"])
        close.iloc[-1] = curr_price
        hist.loc[hist.index[-1], "Close"] = curr_price

    ma20_s = close.rolling(20, min_periods=1).mean()
    ma60_s = close.rolling(60, min_periods=1).mean()
    ma20, ma60 = float(ma20_s.iloc[-1]), float(ma60_s.iloc[-1])
    high_52w = float(_safe_float(naver_fund.get("high_52w")) or _safe_float(info.get("fiftyTwoWeekHigh")) or float(hist["High"].max() if "High" in hist.columns and not hist["High"].dropna().empty else curr_price))
    low_52w = float(_safe_float(naver_fund.get("low_52w")) or _safe_float(info.get("fiftyTwoWeekLow")) or float(hist["Low"].min() if "Low" in hist.columns and not hist["Low"].dropna().empty else curr_price))

    ext_est = None
    if not is_kr:
        kst_dt = now_kst()
        post_p, pre_p, reg_p = _safe_float(info.get("postMarketPrice")), _safe_float(info.get("preMarketPrice")), _safe_float(info.get("regularMarketPrice"))
        intra_last = None
        try:
            intra = tk.history(period="2d", interval="5m", prepost=True)
            if intra is not None and not intra.empty and "Close" in intra.columns:
                cl = intra["Close"].dropna()
                if len(cl) >= 1:
                    intra_last = float(cl.iloc[-1])
        except Exception:
            pass
        night = (kst_dt.hour >= 17) or (kst_dt.hour < 9)
        pairs = (
            [(pre_p, "해외 프리 추정"), (post_p, "해외 장후 추정"), (intra_last, "해외 실시간 추정")]
            if night
            else [(post_p, "애프터마켓 추정"), (pre_p, "프리마켓 추정"), (reg_p, "실시간 추정"), (intra_last, "장외 추정")]
        )
        cp, lbl = next(((p, l) for p, l in pairs if p and abs(p - curr_price) > 1e-6), (None, ""))
        if cp is not None and curr_price > 0:
            ext_est = {"label": lbl, "price": cp, "diff": cp - curr_price, "pct": ((cp - curr_price) / curr_price) * 100.0}

    resolved_name = (naver_fund.get("name") or display_query) if is_kr else (info.get("shortName") or info.get("longName") or ticker)
    q_name = naver_fund.get("name") or display_query or resolved_name

    with ThreadPoolExecutor(max_workers=2) as ex:
        f_news = ex.submit(collect_and_analyze_news, ticker, is_kr, q_name, finnhub_key)
        f_gib = ex.submit(fetch_global_ib_reports, ticker, q_name, is_kr)
        news_bundle = f_news.result()
        global_ib_reports = f_gib.result()

    return {
        "ticker": ticker, "is_kr": is_kr, "name": resolved_name,
        "sector": info.get("sector") or ("국내 주식 · KRX" if is_kr else "Global Equity"),
        "currency": "KRW" if is_kr else (info.get("currency") or "USD"),
        "price": curr_price, "chg": chg, "chg_pct": chg_pct, "ext_est": ext_est,
        "_info": info, "_naver_fund": naver_fund,
        "ma20": ma20, "ma60": ma60, "ma20_series": ma20_s, "ma60_series": ma60_s,
        "high_52w": high_52w, "low_52w": low_52w,
        "per": naver_fund.get("per") if is_kr and naver_fund.get("per") is not None else info.get("trailingPE"),
        "forward_per": naver_fund.get("est_per") if is_kr and naver_fund.get("est_per") is not None else info.get("forwardPE"),
        "pbr": naver_fund.get("pbr") if is_kr and naver_fund.get("pbr") is not None else info.get("priceToBook"),
        "target_mean": info.get("targetMeanPrice"),
        "hist": hist,
        "news_bundle": news_bundle,
        "global_ib_reports": global_ib_reports,
        "tech": build_technical_signals(close, ma20, ma60, low_52w, hist),
    }


def _sync_kr_market_price(market_data: dict, kis_price: dict | None, naver_fund: dict, kst_dt: datetime) -> str:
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
            market_data["chg_pct"] = kis_rate if kis_rate is not None else ((kis_chg / (kis_curr - kis_chg) * 100.0) if (kis_curr - kis_chg) > 0 else 0.0)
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
        market_data["hist"].loc[market_data["hist"].index[-1], "Close"] = market_data["price"]
        cs = market_data["hist"]["Close"].astype(float)
        market_data["ma20_series"] = cs.rolling(20, min_periods=1).mean()
        market_data["ma60_series"] = cs.rolling(60, min_periods=1).mean()
        market_data["ma20"] = float(market_data["ma20_series"].iloc[-1])
        market_data["ma60"] = float(market_data["ma60_series"].iloc[-1])
        market_data["tech"] = build_technical_signals(cs, market_data["ma20"], market_data["ma60"], market_data["low_52w"], market_data["hist"])

    if not closed:
        return '<span class="live-dot-badge">장중 실시간</span>'
    dt_lbl = f" ({market_data['hist'].index[-1].strftime('%m/%d')})" if not market_data["hist"].empty else ""
    return f'<span class="closed-badge">장마감 종가{dt_lbl}</span>'


@st.cache_data(ttl=1800)
def fetch_global_flows():
    all_map = {**SECTOR_ETFS, **REGION_ETFS}
    rows = []
    try:
        raw = yf.download(list(all_map.keys()), period="4mo", interval="1d", group_by="ticker", threads=True, progress=False)
    except Exception:
        raw = None
    for sym, lbl in all_map.items():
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
        if len(cl) < 22:
            try:
                h = yf.Ticker(sym).history(period="4mo", interval="1d")
                if h is not None and not h.empty and "Close" in h.columns:
                    cl = h["Close"].dropna()
            except Exception:
                pass
        if len(cl) < 22:
            continue
        lp, m1 = float(cl.iloc[-1]), float(cl.iloc[-21])
        m3 = float(cl.iloc[-63]) if len(cl) >= 63 else float(cl.iloc[0])
        ma20 = float(cl.tail(20).mean())
        r1 = ((lp / m1 - 1) * 100) if m1 > 0 else 0.0
        r3 = ((lp / m3 - 1) * 100) if m3 > 0 else 0.0
        gap = ((lp / ma20 - 1) * 100) if ma20 > 0 else 0.0
        status = "자금 유입 우위" if (r1 >= 2.0 and gap >= 0) else ("자금 유출·조정" if (r1 <= -2.0 and gap < 0) else "중립·순환 관망")
        rows.append({"구분": "업종(Sector)" if sym in SECTOR_ETFS else "지역(Region)", "ETF": lbl, "1개월 수익": f"{r1:+.2f}%", "3개월 수익": f"{r3:+.2f}%", "20일선 괴리": f"{gap:+.2f}%", "동향 판단": status, "_s": r1})
    return pd.DataFrame(rows).sort_values("_s", ascending=False).drop(columns=["_s"]) if rows else pd.DataFrame()
