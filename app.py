import os
import re
import math
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf

st.set_page_config(
    page_title="Skylit Stock Intelligence",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }
.stApp { background: linear-gradient(180deg, #f3f6fb 0%, #eef2f8 100%); color: #0f172a; }
.top-nav { background: #0f172a; color: #f8fafc; border-radius: 14px; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin-bottom: 16px; box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12); }
.brand-title { font-size: 1.15rem; font-weight: 800; letter-spacing: -0.02em; color: #ffffff; }
.live-pill { background: rgba(16, 185, 129, 0.18); color: #34d399; border: 1px solid rgba(52, 211, 153, 0.4); font-size: 0.72rem; font-weight: 700; padding: 3px 9px; border-radius: 999px; }
.meta-pill { background: rgba(255, 255, 255, 0.08); color: #cbd5e1; font-size: 0.78rem; padding: 5px 12px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.hero-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 18px; padding: 22px 24px; box-shadow: 0 6px 20px rgba(15, 23, 42, 0.05); height: 100%; }
.tag-chip { display: inline-block; font-size: 0.75rem; font-weight: 600; padding: 3px 9px; border-radius: 6px; background: #eef2ff; color: #4338ca; margin-right: 6px; }
.tag-gray { background: #f1f5f9; color: #475569; }
.stock-name { font-size: 1.85rem; font-weight: 800; color: #0f172a; margin: 8px 0 2px 0; letter-spacing: -0.03em; }
.stock-ticker { font-size: 0.95rem; color: #64748b; font-weight: 600; font-family: 'JetBrains Mono', monospace; margin-left: 6px; }
.price-row { display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin: 10px 0 6px 0; }
.price-main-group { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.price-big { font-size: 2.35rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; letter-spacing: -0.03em; line-height: 1.05; }
.ext-price-box { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 6px 10px; text-align: right; line-height: 1.25; }
.ext-price-lbl { font-size: 0.68rem; font-weight: 700; color: #64748b; letter-spacing: 0.02em; }
.ext-price-val { font-size: 0.92rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; }
.ext-chg-pos { font-size: 0.75rem; font-weight: 700; color: #15803d; font-family: 'JetBrains Mono', monospace; margin-left: 4px; }
.ext-chg-neg { font-size: 0.75rem; font-weight: 700; color: #b91c1c; font-family: 'JetBrains Mono', monospace; margin-left: 4px; }
.chg-badge-pos { display: inline-block; background: #dcfce7; color: #15803d; font-weight: 700; font-size: 0.92rem; padding: 4px 10px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.chg-badge-neg { display: inline-block; background: #fee2e2; color: #b91c1c; font-weight: 700; font-size: 0.92rem; padding: 4px 10px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.mini-score { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 9px 10px; }
.mini-score-top { display: flex; justify-content: space-between; font-size: 0.76rem; font-weight: 700; color: #334155; margin-bottom: 6px; }
.mini-bar-bg { height: 5px; background: #e2e8f0; border-radius: 999px; overflow: hidden; }
.mini-bar-fill { height: 100%; background: #4f46e5; border-radius: 999px; }
.score-ring { width: 104px; height: 104px; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center; margin: 0 auto; }
.score-ring-inner { width: 82px; height: 82px; border-radius: 50%; background: #ffffff; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.stance-pill { background: #eef2ff; color: #4338ca; font-weight: 700; font-size: 0.78rem; padding: 5px 12px; border-radius: 999px; display: inline-block; margin-top: 10px; }
.thesis-pos { background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 12px; padding: 12px 14px; margin-bottom: 10px; }
.thesis-neg { background: #fef2f2; border: 1px solid #fecaca; border-radius: 12px; padding: 12px 14px; }
.conservative-box { background: #f8fafc; border: 1px solid #cbd5e1; border-left: 4px solid #334155; border-radius: 12px; padding: 12px 14px; margin-top: 10px; }
button[data-baseweb="tab"] { font-weight: 700 !important; font-size: 0.88rem !important; padding: 10px 14px !important; border-radius: 10px !important; }
button[data-baseweb="tab"][aria-selected="true"] { background-color: #4f46e5 !important; color: #ffffff !important; }
.sub-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 16px 20px; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04); margin-bottom: 14px; }
.stat-tile { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 14px 16px; height: 100%; }
.stat-tile-lbl { font-size: 0.76rem; color: #64748b; font-weight: 600; }
.stat-tile-val { font-size: 1.25rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; margin-top: 4px; }
.stat-tile-sub { font-size: 0.78rem; color: #475569; margin-top: 4px; }
.stat-tile-guide { font-size: 0.8rem; color: #334155; background: #ffffff; border-top: 1px dashed #cbd5e1; padding-top: 8px; margin-top: 10px; line-height: 1.5; }
.news-item { background: #ffffff; border: 1px solid rgba(15, 23, 42, 0.08); border-radius: 10px; padding: 10px 12px; margin-bottom: 9px; line-height: 1.48; }
.news-item-title { font-size: 0.89rem; font-weight: 700; color: #0f172a; }
.news-item-orig { font-size: 0.76rem; color: #64748b; margin-top: 3px; }
.news-verdict-box { background: linear-gradient(135deg, #f8fafc 0%, #eef2ff 100%); border: 1px solid #c7d2fe; border-left: 5px solid #4f46e5; border-radius: 14px; padding: 14px 18px; margin-bottom: 14px; }
</style>
""",
    unsafe_allow_html=True,
)


def now_kst() -> datetime:
    return datetime.now(ZoneInfo("Asia/Seoul"))


def get_secret_or_env(key_name: str) -> str:
    try:
        if key_name in st.secrets:
            val = str(st.secrets[key_name]).strip()
            if val:
                return val
    except Exception:
        pass
    return str(os.getenv(key_name, "")).strip()


STOCK_NAME_MAP = {
    "삼성전자": "005930.KS",
    "sk하이닉스": "000660.KS",
    "하이닉스": "000660.KS",
    "현대차": "005380.KS",
    "현대자동차": "005380.KS",
    "기아": "000270.KS",
    "naver": "035420.KS",
    "네이버": "035420.KS",
    "카카오": "035720.KS",
    "lg에너지솔루션": "373220.KS",
    "셀트리온": "068270.KS",
    "kb금융": "105560.KS",
    "신한지주": "055550.KS",
    "포스코홀딩스": "005490.KS",
    "삼성바이오로직스": "207940.KS",
    "한화에어로스페이스": "012450.KS",
    "두산에너빌리티": "034020.KS",
    "kodex 200타겟위클리커버드콜": "498400.KS",
    "tiger 미국나스닥100타겟데일리커버드콜": "486290.KS",
    "tiger 미국나스닥100레버리지": "418660.KS",
    "아마존": "AMZN",
    "아마존닷컴": "AMZN",
    "애플": "AAPL",
    "엔비디아": "NVDA",
    "테슬라": "TSLA",
    "마이크로소프트": "MSFT",
    "마소": "MSFT",
    "구글": "GOOGL",
    "알파벳": "GOOGL",
    "알파벳a": "GOOGL",
    "알파벳c": "GOOG",
    "메타": "META",
    "메타플랫폼즈": "META",
    "브로드컴": "AVGO",
    "넷플릭스": "NFLX",
    "팔란티어": "PLTR",
    "amd": "AMD",
    "tsmc": "TSM",
    "아이온큐": "IONQ",
    "일라이릴리": "LLY",
    "버크셔해서웨이": "BRK-B",
    "코스트코": "COST",
    "쿠팡": "CPNG",
    "제이피모건": "JPM",
    "엑슨모빌": "XOM",
    "유나이티드헬스": "UNH",
    "비자": "V",
    "마스터카드": "MA",
    "존슨앤존슨": "JNJ",
    "홈디포": "HD",
    "머크": "MRK",
    "월마트": "WMT",
    "오라클": "ORCL",
    "마이크론": "MU",
    "서비스나우": "NOW",
    "우버": "UBER",
    "골드만삭스": "GS",
    "인텔": "INTC",
    "아메리칸익스프레스": "AXP",
    "모건스탠리": "MS",
    "나이키": "NKE",
    "팔로알토네트웍스": "PANW",
    "보잉": "BA",
    "록히드마틴": "LMT",
    "크라우드스트라이크": "CRWD",
    "아리스타네트웍스": "ANET",
    "페이팔": "PYPL",
}

SECTOR_ETFS = {
    "XLK": "미국 테크(XLK)",
    "XLF": "미국 금융(XLF)",
    "XLV": "미국 헬스케어(XLV)",
    "XLE": "미국 에너지(XLE)",
    "XLI": "미국 산업재(XLI)",
}

REGION_ETFS = {
    "SPY": "미국 S&P500(SPY)",
    "EEM": "신흥국 EM(EEM)",
    "EWJ": "일본(EWJ)",
    "EZU": "유로존(EZU)",
}


def _extract_close_series(df: pd.DataFrame, sym: str) -> pd.Series:
    if df is None or df.empty:
        return pd.Series(dtype=float)
    if isinstance(df.columns, pd.MultiIndex):
        if ("Close", sym) in df.columns:
            return df[("Close", sym)].dropna()
        if sym in df.columns.get_level_values(0):
            sub = df[sym]
            if isinstance(sub, pd.DataFrame) and "Close" in sub.columns:
                return sub["Close"].dropna()
        if sym in df.columns.get_level_values(-1):
            sub = df.xs(sym, axis=1, level=-1)
            if isinstance(sub, pd.DataFrame) and "Close" in sub.columns:
                return sub["Close"].dropna()
            if isinstance(sub, pd.Series):
                return sub.dropna()
    if "Close" in df.columns:
        return df["Close"].dropna()
    return pd.Series(dtype=float)


@st.cache_data(ttl=86400)
def resolve_ticker(raw_input: str) -> str:
    q = raw_input.strip()
    if not q:
        return "005930.KS"

    low = q.lower().replace(" ", "")
    compact_map = {k.lower().replace(" ", ""): v for k, v in STOCK_NAME_MAP.items()}
    if low in compact_map:
        return compact_map[low]

    if q.isdigit() and len(q) == 6:
        return f"{q}.KS"

    if re.fullmatch(r"[A-Za-z0-9.\-^=]+", q):
        return q.upper()

    try:
        search_url = f"https://query2.finance.yahoo.com/v1/finance/search?q={quote(q)}&quotesCount=5&newsCount=0"
        res = requests.get(search_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=2.5).json()
        quotes = res.get("quotes", [])
        if quotes:
            return quotes[0]["symbol"]
    except Exception:
        pass

    return q.upper()


def _safe_float(val):
    if val is None:
        return None
    try:
        s = re.sub(r"[^0-9.\-]", "", str(val).replace(",", "").strip())
        if not s or s in (".", "-", "-."):
            return None
        f = float(s)
        return f if math.isfinite(f) and f > 0 else None
    except Exception:
        return None


def _safe_signed_float(val):
    if val is None:
        return None
    try:
        s = re.sub(r"[^0-9.\-]", "", str(val).replace(",", "").strip())
        if not s or s in (".", "-", "-."):
            return None
        f = float(s)
        return f if math.isfinite(f) else None
    except Exception:
        return None


def _is_valid_num(val) -> bool:
    if val is None:
        return False
    try:
        return math.isfinite(float(val))
    except Exception:
        return False


def _find_first_num_by_keys(obj, target_keys: set[str], signed: bool = False):
    parser = _safe_signed_float if signed else _safe_float
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).strip().lower() in target_keys:
                num = parser(v)
                if num is not None:
                    return num
        for v in obj.values():
            found = _find_first_num_by_keys(v, target_keys, signed=signed)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_first_num_by_keys(item, target_keys, signed=signed)
            if found is not None:
                return found
    return None


def extract_kis_fundamentals(kis_price: dict | None) -> dict:
    if not isinstance(kis_price, dict) or not kis_price:
        return {
            "per": None,
            "pbr": None,
            "eps": None,
            "bps": None,
            "frgn_rate": None,
        }

    per = _safe_float(kis_price.get("per")) or _safe_float(kis_price.get("perr"))
    pbr = _safe_float(kis_price.get("pbr")) or _safe_float(kis_price.get("pbrr"))
    eps = _safe_signed_float(kis_price.get("eps"))
    bps = _safe_float(kis_price.get("bps"))
    frgn_rate = _safe_float(kis_price.get("hts_frgn_ehrt"))

    return {
        "per": per,
        "pbr": pbr,
        "eps": eps,
        "bps": bps,
        "frgn_rate": frgn_rate,
    }


def _pick_metric_with_source(
    is_kr: bool,
    kis_val,
    naver_val,
    other_val=None,
) -> tuple[float | None, str]:
    if is_kr:
        if _is_valid_num(kis_val):
            return float(kis_val), "KIS"
        if _is_valid_num(naver_val):
            return float(naver_val), "NAVER"
        return None, "미제공"
    if _is_valid_num(other_val):
        return float(other_val), "YF"
    return None, "미제공"


def _pick_forward_per_with_source(
    is_kr: bool,
    naver_est_per,
    yf_forward_per,
    fallback_per=None,
    fallback_src: str = "현재 PER",
) -> tuple[float | None, str]:
    if is_kr:
        if _is_valid_num(naver_est_per):
            return float(naver_est_per), "NAVER 추정"
        if _is_valid_num(yf_forward_per):
            return float(yf_forward_per), "YF Forward"
        if _is_valid_num(fallback_per):
            return float(fallback_per), f"{fallback_src} 폴백"
        return None, "미제공"

    if _is_valid_num(yf_forward_per):
        return float(yf_forward_per), "YF Forward"
    if _is_valid_num(fallback_per):
        return float(fallback_per), f"{fallback_src} 폴백"
    return None, "미제공"


def format_kis_metric_box(kis_price: dict | None, kis_err: str | None) -> str:
    if kis_err:
        return (
            f"<div class='sub-card' style='border-left:4px solid #dc2626;'>"
            f"<strong>🏦 한국투자증권(KIS) Open API 지표</strong> — "
            f"<span style='color:#b91c1c; font-weight:700;'>{kis_err}</span>"
            f"</div>"
        )
    if not kis_price:
        return (
            f"<div class='sub-card' style='border-left:4px solid #f59e0b;'>"
            f"<strong>🏦 한국투자증권(KIS) Open API 지표</strong> — "
            f"<span style='color:#475569;'>KIS 시세 응답이 비어 있습니다. (API 키·장중/장후 응답 확인 필요)</span>"
            f"</div>"
        )

    kf = extract_kis_fundamentals(kis_price)
    k_per = f"{kf['per']:.2f}배" if kf["per"] is not None else "-"
    k_pbr = f"{kf['pbr']:.2f}배" if kf["pbr"] is not None else "-"
    k_eps = f"{int(round(kf['eps'])):,}원" if kf["eps"] is not None else "-"
    k_bps = f"{int(round(kf['bps'])):,}원" if kf["bps"] is not None else "-"
    k_frgn = f"{kf['frgn_rate']:.2f}%" if kf["frgn_rate"] is not None else "-"

    return (
        f"<div class='sub-card' style='border-left:4px solid #4f46e5;'>"
        f"<div style='font-weight:800; color:#0f172a; margin-bottom:8px;'>"
        f"🏦 한국투자증권(KIS) Open API 직접 조회 지표 (inquire-price)"
        f"</div>"
        f"<div style='display:flex; flex-wrap:wrap; gap:16px; font-size:0.9rem; color:#1e293b; font-family:\"JetBrains Mono\", monospace;'>"
        f"<span><b>KIS PER:</b> {k_per}</span>"
        f"<span><b>KIS PBR:</b> {k_pbr}</span>"
        f"<span><b>KIS EPS:</b> {k_eps}</span>"
        f"<span><b>KIS BPS:</b> {k_bps}</span>"
        f"<span><b>외인소진율:</b> {k_frgn}</span>"
        f"</div>"
        f"</div>"
    )


@st.cache_data(ttl=180)
def fetch_naver_kr_history(code: str, count: int = 160) -> pd.DataFrame:
    try:
        url = f"https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count={count}&requestType=0"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=4.0)
        if resp.status_code != 200:
            return pd.DataFrame()
        root = ET.fromstring(resp.content)
        rows = []
        for item in root.findall(".//item"):
            raw = item.attrib.get("data", "")
            parts = raw.split("|")
            if len(parts) >= 6:
                dt = pd.to_datetime(parts[0], format="%Y%m%d", errors="coerce")
                o = _safe_float(parts[1])
                h = _safe_float(parts[2])
                l = _safe_float(parts[3])
                c = _safe_float(parts[4])
                v = _safe_signed_float(parts[5]) or 0.0
                if pd.notna(dt) and c is not None:
                    rows.append(
                        {
                            "Date": dt,
                            "Open": o if o is not None else c,
                            "High": h if h is not None else c,
                            "Low": l if l is not None else c,
                            "Close": c,
                            "Volume": int(v),
                        }
                    )
        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame(rows).drop_duplicates(subset=["Date"]).set_index("Date").sort_index()
        return df
    except Exception:
        return pd.DataFrame()


def _parse_naver_pc_fundamentals(code: str) -> dict:
    out = {}
    try:
        url = f"https://finance.naver.com/item/main.naver?code={code}"
        resp = requests.get(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                ),
                "Referer": url,
            },
            timeout=4.0,
        )
        if resp.status_code != 200:
            return out
        html = resp.text

        id_map = {
            "_per": ("per", False),
            "_cns_per": ("est_per", False),
            "_pbr": ("pbr", False),
            "_eps": ("eps", True),
            "_bps": ("bps", False),
            "_dvr": ("div_yield", False),
        }
        for dom_id, (field_name, is_signed) in id_map.items():
            m = re.search(rf'id=["\']{dom_id}["\'][^>]*>\s*([^<]+)<', html, flags=re.IGNORECASE)
            if m:
                val = _safe_signed_float(m.group(1)) if is_signed else _safe_float(m.group(1))
                if val is not None:
                    out[field_name] = val
    except Exception:
        pass
    return out


def _extract_naver_consensus(ji: dict) -> dict:
    out = {
        "kr_target_mean": None,
        "kr_target_high": None,
        "kr_target_low": None,
        "kr_recomm_mean": None,
        "kr_recomm_label": None,
        "kr_analyst_cnt": None,
        "kr_reports": [],
    }
    if not isinstance(ji, dict):
        return out

    cons = ji.get("consensusInfo") or ji.get("consensus") or {}
    if isinstance(cons, dict) and cons:
        out["kr_target_mean"] = _safe_float(
            cons.get("priceTargetMean") or cons.get("targetPriceMean") or cons.get("targetMean")
        )
        out["kr_target_high"] = _safe_float(
            cons.get("priceTargetHigh") or cons.get("targetPriceHigh") or cons.get("targetHigh")
        )
        out["kr_target_low"] = _safe_float(
            cons.get("priceTargetLow") or cons.get("targetPriceLow") or cons.get("targetLow")
        )
        out["kr_recomm_mean"] = _safe_float(
            cons.get("recommMean") or cons.get("recommendationMean") or cons.get("score")
        )
        lbl = cons.get("recommKey") or cons.get("recommendationKey") or cons.get("opinion")
        if lbl:
            out["kr_recomm_label"] = str(lbl).strip()
        cnt = cons.get("numberOfAnalystOpinions") or cons.get("analystCount") or cons.get("totalCount")
        if cnt is not None:
            num_cnt = _safe_float(cnt)
            if num_cnt is not None:
                out["kr_analyst_cnt"] = int(num_cnt)

    reports = []
    raw_list = (
        ji.get("researchList")
        or ji.get("reportList")
        or ji.get("investOpinionList")
        or (cons.get("reportList") if isinstance(cons, dict) else None)
        or []
    )
    if isinstance(raw_list, list):
        for r in raw_list[:12]:
            if not isinstance(r, dict):
                continue
            firm = str(
                r.get("brokerName")
                or r.get("증권사")
                or r.get("companyName")
                or r.get("source")
                or "-"
            ).strip()
            opn = str(
                r.get("investmentOpinion")
                or r.get("opinion")
                or r.get("invtOpnn")
                or "매수"
            ).strip()
            tgt = _safe_float(
                r.get("targetPrice")
                or r.get("goalPrice")
                or r.get("목표주가")
            )
            title = str(
                r.get("title")
                or r.get("reportTitle")
                or r.get("subject")
                or f"{firm} 리포트"
            ).strip()
            dt = str(
                r.get("writingDate")
                or r.get("date")
                or r.get("regDate")
                or "-"
            ).strip()
            if firm != "-" or tgt is not None:
                reports.append(
                    {
                        "증권사": firm,
                        "투자의견": opn,
                        "목표주가": tgt,
                        "리포트 제목": title,
                        "발행일": dt,
                    }
                )
    out["kr_reports"] = reports
    return out


@st.cache_data(ttl=120)
def fetch_naver_kr_fundamentals(code: str) -> dict:
    out = {}
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
        ),
        "Referer": f"https://m.stock.naver.com/domestic/stock/{code}/total",
    }
    try:
        r_basic = requests.get(f"https://m.stock.naver.com/api/stock/{code}/basic", headers=headers, timeout=3.5)
        if r_basic.status_code == 200:
            jb = r_basic.json()
            out["name"] = jb.get("stockName")
            out["price"] = _safe_float(jb.get("closePrice"))
            out["chg"] = _safe_signed_float(jb.get("compareToPreviousClosePrice"))
            out["chg_pct"] = _safe_signed_float(jb.get("fluctuationsRatio"))
            over = jb.get("overMarketPriceInfo") or {}
            if over:
                out["over_price"] = _safe_float(over.get("overPrice"))
                out["over_chg"] = _safe_signed_float(over.get("compareToPreviousClosePrice"))
                out["over_pct"] = _safe_signed_float(over.get("fluctuationsRatio"))
                out["over_status"] = str(over.get("overMarketStatus") or "")
    except Exception:
        pass

    try:
        r_integ = requests.get(f"https://m.stock.naver.com/api/stock/{code}/integration", headers=headers, timeout=3.5)
        if r_integ.status_code == 200:
            ji = r_integ.json()
            infos = ji.get("totalInfos") or []
            kv = {}
            for item in infos:
                k = str(item.get("code") or item.get("key") or "").strip()
                v = item.get("value")
                if k:
                    kv[k] = v
                    kv[k.lower()] = v
                lbl = str(item.get("name") or "").strip()
                if lbl:
                    kv[lbl] = v

            out["per"] = _safe_float(kv.get("per") or kv.get("PER"))
            out["est_per"] = _safe_float(kv.get("cnsper") or kv.get("cnsPer") or kv.get("추정PER"))
            out["pbr"] = _safe_float(kv.get("pbr") or kv.get("PBR"))
            out["eps"] = _safe_signed_float(kv.get("eps") or kv.get("EPS"))
            out["bps"] = _safe_float(kv.get("bps") or kv.get("BPS"))
            out["div_yield"] = _safe_float(kv.get("dividendyieldratio") or kv.get("dividendYieldRatio") or kv.get("배당수익률"))
            out["frgn_rate"] = _safe_float(kv.get("foreignrate") or kv.get("foreignRate") or kv.get("외인소진율"))
            out["high_52w"] = _safe_float(kv.get("highpriceof52weeks") or kv.get("highPriceOf52Weeks") or kv.get("52주 최고"))
            out["low_52w"] = _safe_float(kv.get("lowpriceof52weeks") or kv.get("lowPriceOf52Weeks") or kv.get("52주 최저"))

            if out.get("per") is None:
                out["per"] = _find_first_num_by_keys(ji, {"per", "trailingper"})
            if out.get("est_per") is None:
                out["est_per"] = _find_first_num_by_keys(ji, {"cnsper", "forwardper", "estper", "추정per"})
            if out.get("pbr") is None:
                out["pbr"] = _find_first_num_by_keys(ji, {"pbr", "pricetobook"})
            if out.get("eps") is None:
                out["eps"] = _find_first_num_by_keys(ji, {"eps"}, signed=True)
            if out.get("bps") is None:
                out["bps"] = _find_first_num_by_keys(ji, {"bps"})

            out.update(_extract_naver_consensus(ji))
    except Exception:
        pass

    if out.get("per") is None or out.get("pbr") is None or out.get("est_per") is None:
        pc_data = _parse_naver_pc_fundamentals(code)
        for k, v in pc_data.items():
            if out.get(k) is None and v is not None:
                out[k] = v

    return out


def _fetch_us_extended_estimate(tk: yf.Ticker, info: dict, regular_price: float, kst_dt: datetime):
    post_p = _safe_float(info.get("postMarketPrice"))
    pre_p = _safe_float(info.get("preMarketPrice"))
    reg_m_p = _safe_float(info.get("regularMarketPrice"))

    intraday_last = None
    try:
        intra = tk.history(period="2d", interval="5m", prepost=True)
        if intra is not None and not intra.empty and "Close" in intra.columns:
            cl = intra["Close"].dropna()
            if len(cl) >= 1:
                intraday_last = float(cl.iloc[-1])
    except Exception:
        intraday_last = None

    is_evening_or_night = (kst_dt.hour >= 17) or (kst_dt.hour < 9)
    cand_price = None
    label = "시간외 추정"

    if is_evening_or_night:
        if pre_p is not None and abs(pre_p - regular_price) > 1e-6:
            cand_price, label = pre_p, "해외 프리 추정"
        elif post_p is not None and abs(post_p - regular_price) > 1e-6:
            cand_price, label = post_p, "해외 장후 추정"
        elif intraday_last is not None and abs(intraday_last - regular_price) > 1e-6:
            cand_price, label = intraday_last, "해외 실시간 추정"
    else:
        if post_p is not None and abs(post_p - regular_price) > 1e-6:
            cand_price, label = post_p, "애프터마켓 추정"
        elif pre_p is not None and abs(pre_p - regular_price) > 1e-6:
            cand_price, label = pre_p, "프리마켓 추정"
        elif reg_m_p is not None and abs(reg_m_p - regular_price) > 1e-6:
            cand_price, label = reg_m_p, "실시간 추정"
        elif intraday_last is not None and abs(intraday_last - regular_price) > 1e-6:
            cand_price, label = intraday_last, "장외 추정"

    if cand_price is None or regular_price <= 0:
        return None

    diff = cand_price - regular_price
    pct = (diff / regular_price) * 100.0
    return {"label": label, "price": cand_price, "diff": diff, "pct": pct}


def _extract_kr_extended_estimate(
    kis_price: dict | None,
    naver_fund: dict | None,
    regular_price: float,
):
    if regular_price <= 0:
        return None

    if naver_fund and naver_fund.get("over_price"):
        ov_p = float(naver_fund["over_price"])
        if abs(ov_p - regular_price) >= 1.0:
            diff = ov_p - regular_price
            pct = (diff / regular_price) * 100.0
            return {"label": "NXT·시간외 시세", "price": ov_p, "diff": diff, "pct": pct}

    if kis_price:
        for k, lbl in [
            ("ovtm_untp_prpr", "시간외 단일가"),
            ("antc_cntg_prpr", "예상 체결가"),
            ("stck_prpr", "KIS 장후/시간외가"),
        ]:
            v = _safe_float(kis_price.get(k))
            if v is not None and abs(v - regular_price) >= 1.0:
                diff = v - regular_price
                pct = (diff / regular_price) * 100.0
                return {"label": lbl, "price": v, "diff": diff, "pct": pct}

    return None


@st.cache_data(ttl=180)
def fetch_vix_bonds_and_fx():
    sym_map = {
        "VIX": "^VIX",
        "US10Y": "^TNX",
        "US3M": "^IRX",
        "TLT": "TLT",
        "HYG": "HYG",
        "USDKRW": "USDKRW=X",
    }
    out = {k: None for k in sym_map}

    for key, sym in sym_map.items():
        try:
            h = yf.Ticker(sym).history(period="10d", interval="1d")
            if h is not None and not h.empty and "Close" in h.columns:
                cl = h["Close"].dropna()
                if len(cl) >= 1:
                    last_v = float(cl.iloc[-1])
                    prev_v = float(cl.iloc[-2]) if len(cl) >= 2 else last_v
                    chg_v = last_v - prev_v
                    pct_v = (chg_v / prev_v * 100) if prev_v else 0.0
                    out[key] = {"val": last_v, "chg": chg_v, "pct": pct_v}
        except Exception:
            out[key] = None

    out["spread_10y_3m"] = (
        out["US10Y"]["val"] - out["US3M"]["val"]
        if (out.get("US10Y") and out.get("US3M"))
        else None
    )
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
    url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.cnn.com/markets/fear-and-greed",
    }
    try:
        resp = requests.get(url, headers=headers, timeout=4.0)
        if resp.status_code == 200:
            data = resp.json()
            fg = data.get("fear_and_greed") or {}
            raw_score = fg.get("score")
            if raw_score is not None:
                score = max(0, min(100, int(round(float(raw_score)))))
                rating_raw = str(fg.get("rating") or "").strip().upper()
                if not rating_raw:
                    rating_raw, _ = _rating_from_score(score)
                _, color = _rating_from_score(score)
                prev_close = fg.get("previous_close")
                prev_str = f"{float(prev_close):.0f}" if prev_close is not None else "-"
                return {
                    "score": score,
                    "rating": rating_raw,
                    "color": color,
                    "prev_close": prev_str,
                    "source": "CNN Business",
                }
    except Exception:
        pass

    if vix_val is not None:
        base_score = 100.0 - ((vix_val - 11.0) / 26.0) * 85.0
        if vix_series is not None and len(vix_series) >= 20:
            ma20 = float(vix_series.tail(20).mean())
            base_score += ((ma20 - vix_val) / max(ma20, 1.0)) * 25.0
        score = int(max(0, min(100, round(base_score))))
    else:
        score = 50
    rating_txt, color = _rating_from_score(score)
    return {
        "score": score,
        "rating": rating_txt,
        "color": color,
        "prev_close": "-",
        "source": "VIX 추정 폴백",
    }


def _polar_xy(cx: float, cy: float, r: float, score: float) -> tuple[float, float]:
    deg = 180.0 - (max(0.0, min(100.0, score)) / 100.0) * 180.0
    rad = math.radians(deg)
    return cx + r * math.cos(rad), cy - r * math.sin(rad)


def _arc_segment_path(cx: float, cy: float, r: float, s0: float, s1: float) -> str:
    x0, y0 = _polar_xy(cx, cy, r, s0)
    x1, y1 = _polar_xy(cx, cy, r, s1)
    sweep_deg = abs((s1 - s0) / 100.0 * 180.0)
    large_arc = 1 if sweep_deg > 180.0 else 0
    sweep_flag = 1 if s1 >= s0 else 0
    return f"M {x0:.2f} {y0:.2f} A {r:.2f} {r:.2f} 0 {large_arc} {sweep_flag} {x1:.2f} {y1:.2f}"


def build_cnn_fear_greed_html(fg_data: dict) -> str:
    score = int(fg_data.get("score", 50))
    rating = str(fg_data.get("rating", "NEUTRAL")).upper()
    color = fg_data.get("color", "#475569")
    prev_close = fg_data.get("prev_close", "-")
    source_lbl = fg_data.get("source", "CNN Business")

    cx, cy, r = 190.0, 168.0, 122.0
    segments = [
        (0.0, 24.4, "#ef4444"),
        (25.6, 44.4, "#f97316"),
        (45.6, 54.4, "#cbd5e1"),
        (55.6, 74.4, "#84cc16"),
        (75.6, 100.0, "#22c55e"),
    ]

    paths_svg = []
    for a, b, col in segments:
        active_boost = ""
        if (a <= score <= b + 1.0) or (a - 1.0 <= score <= b):
            active_boost = " filter='drop-shadow(0px 2px 5px rgba(15,23,42,0.22))'"
        d = _arc_segment_path(cx, cy, r, a, b)
        paths_svg.append(
            f"<path d='{d}' fill='none' stroke='{col}' stroke-width='26' stroke-linecap='butt'{active_boost}/>"
        )

    nx, ny = _polar_xy(cx, cy, r - 12.0, float(score))
    tick_labels = []
    for t_val in [0, 25, 50, 75, 100]:
        tx, ty = _polar_xy(cx, cy, r + 24.0, float(t_val))
        tick_labels.append(
            f"<text x='{tx:.1f}' y='{ty + 4:.1f}' text-anchor='middle' "
            f"font-size='11' font-weight='700' fill='#64748b'>{t_val}</text>"
        )

    return (
        f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-radius:14px; padding:14px 16px; text-align:center;">'
        f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:2px;">'
        f'<span style="font-size:0.9rem; font-weight:800; color:#0f172a;">CNN Fear &amp; Greed Index</span>'
        f'<span style="font-size:0.72rem; font-weight:700; color:#4f46e5; background:#eef2ff; padding:2px 8px; border-radius:999px;">{source_lbl}</span>'
        f'</div>'
        f'<div style="margin-top:6px;"><span style="font-size:0.78rem; font-weight:700; color:#64748b; letter-spacing:0.04em;">{rating}</span></div>'
        f'<div style="font-size:2.05rem; font-weight:800; color:#0f172a; line-height:1.1; font-family:\'JetBrains Mono\', monospace; margin:2px 0 4px 0;">{score}</div>'
        f'<svg viewBox="0 0 380 215" style="width:100%; max-width:350px; height:auto; margin:0 auto; display:block;">'
        f'{"".join(paths_svg)}{"".join(tick_labels)}'
        f'<text x="42" y="196" text-anchor="start" font-size="10" font-weight="800" fill="#dc2626">EXTREME FEAR</text>'
        f'<text x="338" y="196" text-anchor="end" font-size="10" font-weight="800" fill="#16a34a">EXTREME GREED</text>'
        f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="#0f172a" stroke-width="4.5" stroke-linecap="round"/>'
        f'<circle cx="{cx}" cy="{cy}" r="9" fill="{color}" stroke="#0f172a" stroke-width="2.5"/>'
        f'</svg>'
        f'<div style="font-size:0.76rem; color:#64748b; border-top:1px solid #f1f5f9; padding-top:8px; margin-top:4px; display:flex; justify-content:space-between;">'
        f'<span>Previous close</span>'
        f'<strong style="color:#0f172a; font-family:\'JetBrains Mono\', monospace;">{prev_close}</strong>'
        f'</div>'
        f'</div>'
    )


def build_vix_chart(vix_series: pd.Series) -> go.Figure:
    fig = go.Figure()
    if vix_series is not None and not vix_series.empty:
        ma20_vix = vix_series.rolling(20, min_periods=1).mean()
        fig.add_trace(
            go.Scatter(
                x=vix_series.index,
                y=vix_series,
                name="CBOE VIX",
                line=dict(color="#dc2626", width=2.3),
                fill="tozeroy",
                fillcolor="rgba(220, 38, 38, 0.08)",
                hovertemplate="%{x|%Y-%m-%d}<br>VIX: %{y:.2f}<extra></extra>",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=vix_series.index,
                y=ma20_vix,
                name="VIX 20일선",
                line=dict(color="#4f46e5", width=1.4, dash="dash"),
                hovertemplate="%{x|%Y-%m-%d}<br>20일 평균: %{y:.2f}<extra></extra>",
            )
        )
        fig.add_hline(y=20, line_dash="dot", line_color="#d97706", annotation_text="경계(20)", annotation_position="top left")
        fig.add_hline(y=30, line_dash="dot", line_color="#991b1b", annotation_text="공포(30)", annotation_position="top left")

    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=24, b=12),
        height=300,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0"),
        hovermode="x unified",
    )
    return fig


def compute_stoch_rsi(close: pd.Series, rsi_len=14, stoch_len=14, smooth_k=3) -> float:
    cl = close.dropna()
    if len(cl) < 5:
        return 50.0
    delta = cl.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / rsi_len, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / rsi_len, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    rsi = rsi.fillna(50.0)
    r_min = rsi.rolling(stoch_len, min_periods=2).min()
    r_max = rsi.rolling(stoch_len, min_periods=2).max()
    denom = (r_max - r_min).replace(0, np.nan)
    stoch = ((rsi - r_min) / denom) * 100.0
    k_line = stoch.rolling(smooth_k, min_periods=1).mean()
    val = k_line.iloc[-1]
    return float(val) if _is_valid_num(val) else 50.0


def build_technical_signals(close: pd.Series, ma20: float, ma60: float, low_52w: float):
    cl = close.dropna()
    curr = float(cl.iloc[-1])
    if not _is_valid_num(ma20) or ma20 <= 0:
        ma20 = float(cl.tail(20).mean()) if len(cl) >= 1 else curr
    if not _is_valid_num(ma60) or ma60 <= 0:
        ma60 = float(cl.tail(60).mean()) if len(cl) >= 1 else curr
    if not _is_valid_num(low_52w) or low_52w <= 0:
        low_52w = float(cl.min()) if len(cl) >= 1 else curr * 0.85

    roll20 = cl.rolling(20, min_periods=2)
    m20_s = roll20.mean().fillna(ma20)
    s20_s = roll20.std(ddof=0).fillna(curr * 0.025)

    bb_mid = float(m20_s.iloc[-1]) if _is_valid_num(m20_s.iloc[-1]) else ma20
    bb_std = float(s20_s.iloc[-1]) if _is_valid_num(s20_s.iloc[-1]) and float(s20_s.iloc[-1]) > 0 else curr * 0.025
    bb_upper = bb_mid + 2.0 * bb_std
    bb_lower = max(bb_mid - 2.0 * bb_std, 0.0)

    z_score = ((curr - bb_mid) / bb_std) if bb_std > 1e-9 else 0.0
    if not _is_valid_num(z_score):
        z_score = 0.0
    stoch_rsi = compute_stoch_rsi(cl)

    buy_1 = min(curr * 0.985, bb_lower * 1.015) if curr > bb_lower else curr * 0.985
    buy_2 = min(ma20 * 0.985, bb_lower)
    raw_buy3 = min(ma60 * 0.98, bb_lower * 0.96)
    buy_3 = max(raw_buy3, low_52w * 1.01) if low_52w < buy_2 else buy_2 * 0.96

    sell_1 = max(curr * 1.03, bb_mid * 1.02)
    sell_2 = max(bb_upper * 0.99, curr * 1.06)
    sell_3 = bb_upper * 1.03

    support_candidate = min(ma60 * 0.95, buy_3 * 0.96)
    stop_ref = min(support_candidate, curr * 0.93)

    if z_score <= -1.6 or stoch_rsi <= 22:
        signal_title = "과매도 눌림목 · 분할 매수 우위"
        signal_desc = "볼린저 하단/오실레이터 과매도권 근접. 1~2차 분할 매수 진입 및 반등 시 20일선·볼린저 중심선 목표 대응."
    elif z_score >= 1.8 or stoch_rsi >= 82:
        signal_title = "단기 과열 · 분할 익절 검토"
        signal_desc = "볼린저 상단 접근 및 단기 과열 신호. 추격 매수보다 보유 물량 일부 차익실현 및 트레일링 기준 상향 유리."
    else:
        signal_title = "추세·이평선 대응 구간"
        signal_desc = "20일선·60일선 지지/저항 확인 구간. 지지선 안착 시 분할 매수, 상단 밴드 접근 시 단계적 이익 실현."

    return {
        "bb_upper": bb_upper,
        "bb_mid": bb_mid,
        "bb_lower": bb_lower,
        "bb_upper_s": m20_s + 2.0 * s20_s,
        "bb_lower_s": m20_s - 2.0 * s20_s,
        "z_score": z_score,
        "stoch_rsi": stoch_rsi,
        "buy_1": buy_1,
        "buy_2": buy_2,
        "buy_3": buy_3,
        "sell_1": sell_1,
        "sell_2": sell_2,
        "sell_3": sell_3,
        "stop_ref": stop_ref,
        "signal_title": signal_title,
        "signal_desc": signal_desc,
    }


def _clamp_score(val: float) -> int:
    return int(max(15, min(95, round(val))))


@st.cache_data(ttl=900)
def fetch_finnhub_recommendations(ticker: str, finnhub_key: str) -> list[dict]:
    api_key = (finnhub_key or "").strip()
    if not api_key or ticker.endswith((".KS", ".KQ")):
        return []
    try:
        url = f"https://finnhub.io/api/v1/stock/recommendation?symbol={quote(ticker)}&token={quote(api_key)}"
        resp = requests.get(url, timeout=4.0)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and data:
                return data[:6]
    except Exception:
        pass
    return []


def compute_quant_scores(
    market_data: dict,
    vix_bonds: dict,
    kis_flow,
    per_val,
    pbr_val,
    horizon: str,
    fh_recs: list[dict] | None = None,
    kr_consensus: dict | None = None,
) -> tuple[dict, int, str, str, str]:
    tech = market_data["tech"]
    price = float(market_data["price"])
    ma20 = float(market_data["ma20"])
    ma60 = float(market_data["ma60"])
    chg_pct = float(market_data["chg_pct"])
    z_val = float(tech["z_score"])
    srsi_val = float(tech["stoch_rsi"])

    flow_sc = 72.0
    vix_obj = vix_bonds.get("VIX") if vix_bonds else None
    if vix_obj and vix_obj.get("val") is not None:
        v_val = float(vix_obj["val"])
        if v_val < 16:
            flow_sc += 5.0
        elif v_val < 20:
            flow_sc += 2.0
        elif v_val >= 30:
            flow_sc -= 8.0
        elif v_val >= 22:
            flow_sc -= 4.0

    if z_val <= -1.5:
        flow_sc += 5.0
    elif z_val >= 1.8:
        flow_sc -= 5.0

    if srsi_val <= 20:
        flow_sc += 4.0
    elif srsi_val >= 80:
        flow_sc -= 4.0

    if kis_flow:
        frgn_sum = 0.0
        for row in kis_flow[:5]:
            try:
                frgn_sum += float(str(row.get("frgn_ntby_qty", "0")).replace(",", ""))
            except Exception:
                pass
        if frgn_sum > 0:
            flow_sc += 6.0
        elif frgn_sum < 0:
            flow_sc -= 5.0
    elif market_data.get("inst_held"):
        inst_pct = float(market_data["inst_held"]) * 100
        if inst_pct >= 65:
            flow_sc += 3.0
        elif inst_pct < 25:
            flow_sc -= 2.0

    ib_sc = 72.0
    if fh_recs:
        latest = fh_recs[0]
        sb = int(latest.get("strongBuy") or 0)
        b = int(latest.get("buy") or 0)
        h = int(latest.get("hold") or 0)
        s = int(latest.get("sell") or 0)
        ss = int(latest.get("strongSell") or 0)
        tot_r = sb + b + h + s + ss
        if tot_r > 0:
            buy_ratio = (sb + b) / tot_r
            sell_ratio = (s + ss) / tot_r
            if buy_ratio >= 0.75:
                ib_sc += 10.0
            elif buy_ratio >= 0.55:
                ib_sc += 5.0
            elif sell_ratio >= 0.30:
                ib_sc -= 8.0

    target_mean = (kr_consensus or {}).get("target_mean") or market_data.get("target_mean")
    if target_mean and price > 0:
        upside = (float(target_mean) / price - 1.0) * 100.0
        if upside >= 25:
            ib_sc += 8.0
        elif upside >= 12:
            ib_sc += 5.0
        elif upside >= 0:
            ib_sc += 2.0
        elif upside <= -15:
            ib_sc -= 8.0
        else:
            ib_sc -= 3.0

    rec_key = str(market_data.get("rec_key") or "").lower()
    if "strong_buy" in rec_key:
        ib_sc += 4.0
    elif "buy" in rec_key:
        ib_sc += 2.0
    elif "underperform" in rec_key or "sell" in rec_key:
        ib_sc -= 6.0

    macro_sc = 70.0
    us10_obj = vix_bonds.get("US10Y") if vix_bonds else None
    if us10_obj and us10_obj.get("val") is not None:
        y10 = float(us10_obj["val"])
        if y10 <= 3.8:
            macro_sc += 4.0
        elif y10 >= 4.7:
            macro_sc -= 5.0

    fx_obj = vix_bonds.get("USDKRW") if vix_bonds else None
    if fx_obj and fx_obj.get("val") is not None:
        fx_v = float(fx_obj["val"])
        if market_data.get("is_kr"):
            if fx_v >= 1420:
                macro_sc -= 3.0
            elif fx_v <= 1320:
                macro_sc += 4.0
        else:
            if fx_v >= 1420:
                macro_sc -= 2.0

    if ma60 > 0:
        gap60 = (price / ma60 - 1.0) * 100.0
        if gap60 >= 5.0:
            macro_sc += 5.0
        elif gap60 >= 0:
            macro_sc += 2.0
        elif gap60 <= -10.0:
            macro_sc -= 5.0
        else:
            macro_sc -= 2.0

    micro_sc = 72.0
    if per_val is not None and _is_valid_num(per_val):
        p_v = float(per_val)
        if 0 < p_v <= 10:
            micro_sc += 7.0
        elif 10 < p_v <= 20:
            micro_sc += 4.0
        elif 20 < p_v <= 35:
            micro_sc += 0.0
        elif p_v > 50:
            micro_sc -= 6.0
        elif p_v > 35:
            micro_sc -= 3.0

    if pbr_val is not None and _is_valid_num(pbr_val):
        b_v = float(pbr_val)
        if 0 < b_v < 1.0:
            micro_sc += 5.0
        elif b_v <= 2.5:
            micro_sc += 2.0
        elif b_v > 8.0:
            micro_sc -= 4.0

    if market_data.get("op_margin") is not None and _is_valid_num(market_data["op_margin"]):
        opm = float(market_data["op_margin"]) * 100.0
        if opm >= 20:
            micro_sc += 6.0
        elif opm >= 10:
            micro_sc += 3.0
        elif opm < 0:
            micro_sc -= 6.0

    if ma20 > 0:
        gap20 = (price / ma20 - 1.0) * 100.0
        if gap20 >= 2.0:
            micro_sc += 3.0
        elif gap20 <= -6.0:
            micro_sc -= 3.0

    scores = {
        "flow": _clamp_score(flow_sc),
        "ib": _clamp_score(ib_sc),
        "macro": _clamp_score(macro_sc),
        "micro": _clamp_score(micro_sc),
    }

    if "단기" in horizon:
        total = scores["flow"] * 0.35 + scores["micro"] * 0.25 + scores["macro"] * 0.20 + scores["ib"] * 0.20
    elif "장기" in horizon:
        total = scores["micro"] * 0.35 + scores["ib"] * 0.30 + scores["macro"] * 0.20 + scores["flow"] * 0.15
    else:
        total = scores["flow"] * 0.25 + scores["ib"] * 0.25 + scores["macro"] * 0.25 + scores["micro"] * 0.25

    total_score = _clamp_score(total)

    if total_score >= 78:
        stance = "적극 분할 매수 우위"
    elif total_score >= 68:
        stance = "분할 매수 · 눌림목 유효"
    elif total_score >= 55:
        stance = "중립 · 추세·지지 확인"
    else:
        stance = "보수적 관망 · 비중 조절"

    gap20_txt = f"{(price / ma20 - 1) * 100:+.1f}%" if ma20 > 0 else "N/A"
    gap60_txt = f"{(price / ma60 - 1) * 100:+.1f}%" if ma60 > 0 else "N/A"
    thesis = (
        f"{market_data['name']}은(는) 20일선 대비 {gap20_txt}, 60일선 대비 {gap60_txt} 위치에 있으며 "
        f"미시·수급 퀀트 지표(미시 {scores['micro']}점, 수급·변동성 {scores['flow']}점) 기준으로 {stance} 흐름을 보입니다."
    )
    risk = (
        f"현재 Z-Score {z_val:+.2f}σ, StochRSI {srsi_val:.1f}, 전일비 {chg_pct:+.2f}% 수준으로 "
        f"단기 변동성 확대 및 핵심 지지선({tech['stop_ref']:,.2f}) 이탈 여부에 유의해야 합니다."
    )
    return scores, total_score, stance, thesis, risk


@st.cache_data(ttl=1800)
def fetch_global_flows():
    all_map = {**SECTOR_ETFS, **REGION_ETFS}
    syms = list(all_map.keys())
    rows = []

    raw = None
    try:
        raw = yf.download(syms, period="4mo", interval="1d", group_by="ticker", threads=True, progress=False)
    except Exception:
        raw = None

    for sym, label in all_map.items():
        grp = "업종(Sector)" if sym in SECTOR_ETFS else "지역(Region)"
        cl = _extract_close_series(raw, sym) if raw is not None else pd.Series(dtype=float)

        if len(cl) < 22:
            try:
                h = yf.Ticker(sym).history(period="4mo", interval="1d")
                if h is not None and not h.empty and "Close" in h.columns:
                    cl = h["Close"].dropna()
            except Exception:
                pass

        if len(cl) < 22:
            continue

        last_p = float(cl.iloc[-1])
        m1_p = float(cl.iloc[-21])
        m3_p = float(cl.iloc[-63]) if len(cl) >= 63 else float(cl.iloc[0])
        ma20_p = float(cl.tail(20).mean())

        ret_1m = (last_p / m1_p - 1) * 100
        ret_3m = (last_p / m3_p - 1) * 100
        vs_ma20 = (last_p / ma20_p - 1) * 100

        if ret_1m >= 2.0 and vs_ma20 >= 0:
            flow_status = "자금 유입 우위"
        elif ret_1m <= -2.0 and vs_ma20 < 0:
            flow_status = "자금 유출·조정"
        else:
            flow_status = "중립·순환 관망"

        rows.append(
            {
                "구분": grp,
                "ETF": label,
                "1개월 수익": f"{ret_1m:+.2f}%",
                "3개월 수익": f"{ret_3m:+.2f}%",
                "20일선 괴리": f"{vs_ma20:+.2f}%",
                "동향 판단": flow_status,
                "_sort": ret_1m,
            }
        )

    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(by="_sort", ascending=False).drop(columns=["_sort"])


@st.cache_data(ttl=86400)
def translate_en_to_ko(text: str) -> str:
    clean = (text or "").strip()
    if not clean:
        return ""
    if re.search(r"[가-힣]", clean):
        return clean
    try:
        url = (
            "https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl=auto&tl=ko&dt=t&q={quote(clean)}"
        )
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=3.0)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and data and isinstance(data[0], list):
                translated = "".join(
                    str(chunk[0]) for chunk in data[0] if isinstance(chunk, list) and chunk and chunk[0]
                ).strip()
                if translated:
                    return translated
    except Exception:
        pass
    return clean


def _format_kst_age(pub_dt: datetime, ref_dt: datetime) -> str:
    diff_sec = max(0.0, (ref_dt - pub_dt).total_seconds())
    hours = int(diff_sec // 3600)
    if hours < 1:
        mins = max(1, int(diff_sec // 60))
        return f"{pub_dt.strftime('%m-%d %H:%M')} ({mins}분 전)"
    if hours < 24:
        return f"{pub_dt.strftime('%m-%d %H:%M')} ({hours}시간 전)"
    days = int(diff_sec // 86400)
    return f"{pub_dt.strftime('%m-%d %H:%M')} ({days}일 전)"


@st.cache_data(ttl=900)
def fetch_google_news_rss_items(
    query: str,
    lang: str = "ko",
    limit: int = 16,
    max_age_days: int = 3,
) -> list[dict]:
    ref_dt = now_kst()
    cutoff_dt = ref_dt - timedelta(days=max_age_days, hours=6)
    q_with_when = f"{query} when:{max_age_days}d"
    try:
        if lang == "ko":
            url = f"https://news.google.com/rss/search?q={quote(q_with_when)}&hl=ko&gl=KR&ceid=KR:ko"
        else:
            url = f"https://news.google.com/rss/search?q={quote(q_with_when)}&hl=en-US&gl=US&ceid=US:en"
        res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=3.5)
        root = ET.fromstring(res.content)
        out = []
        for item in root.findall(".//item"):
            t = (item.findtext("title") or "").strip()
            pub_raw = (item.findtext("pubDate") or "").strip()
            if not t or not pub_raw:
                continue
            try:
                pub_dt = parsedate_to_datetime(pub_raw).astimezone(ZoneInfo("Asia/Seoul"))
            except Exception:
                continue

            if pub_dt < cutoff_dt or pub_dt > ref_dt + timedelta(hours=3):
                continue

            source_el = item.find("source")
            src_name = (
                source_el.text.strip()
                if (source_el is not None and source_el.text)
                else ("Google News KR" if lang == "ko" else "Google News US")
            )
            out.append(
                {
                    "title": t,
                    "source": src_name,
                    "is_foreign": (lang != "ko"),
                    "pub_ts": pub_dt.timestamp(),
                    "pub_date": _format_kst_age(pub_dt, ref_dt),
                }
            )
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []


@st.cache_data(ttl=600)
def fetch_finnhub_news_items(
    ticker: str,
    finnhub_key: str,
    limit: int = 24,
    max_age_days: int = 3,
) -> list[dict]:
    api_key = (finnhub_key or "").strip()
    if not api_key or ticker.endswith((".KS", ".KQ")):
        return []
    ref_dt = now_kst()
    cutoff_dt = ref_dt - timedelta(days=max_age_days, hours=6)
    end_d = ref_dt.strftime("%Y-%m-%d")
    start_d = (ref_dt - timedelta(days=max_age_days + 1)).strftime("%Y-%m-%d")
    try:
        url = (
            f"https://finnhub.io/api/v1/company-news"
            f"?symbol={quote(ticker)}&from={start_d}&to={end_d}&token={quote(api_key)}"
        )
        resp = requests.get(url, timeout=4.0)
        if resp.status_code == 200:
            arr = resp.json()
            if isinstance(arr, list):
                out = []
                for item in arr:
                    hl = str(item.get("headline") or "").strip()
                    src = str(item.get("source") or "Finnhub").strip()
                    ts = item.get("datetime")
                    if not hl or not ts:
                        continue
                    try:
                        pub_dt = datetime.fromtimestamp(int(ts), ZoneInfo("Asia/Seoul"))
                    except Exception:
                        continue
                    if pub_dt < cutoff_dt or pub_dt > ref_dt + timedelta(hours=3):
                        continue
                    out.append(
                        {
                            "title": hl,
                            "source": src,
                            "is_foreign": not bool(re.search(r"[가-힣]", hl)),
                            "pub_ts": pub_dt.timestamp(),
                            "pub_date": _format_kst_age(pub_dt, ref_dt),
                        }
                    )
                    if len(out) >= limit:
                        break
                return out
    except Exception:
        pass
    return []


def collect_and_analyze_news(
    ticker: str,
    is_kr: bool,
    display_name: str,
    finnhub_key: str = "",
) -> dict:
    pos_kw = [
        "상승", "급등", "호재", "돌파", "신고가", "흑자", "실적 개선", "수주", "확대", "매수",
        "목표가 상향", "최대 실적", "성장", "반등", "강세", "기대감", "투자 유치", "배당", "자사주", "회복",
        "surge", "soar", "jump", "rally", "beat", "upgrade", "bullish", "record", "gain", "growth",
        "strong", "outperform", "boost", "expand", "profit", "buy", "optimism", "breakthrough", "deal", "rebound",
    ]
    neg_kw = [
        "하락", "급락", "악재", "이탈", "신저가", "적자", "실적 부진", "감소", "축소", "리콜",
        "소송", "관세", "우려", "매도", "목표가 하향", "약세", "둔화", "리스크", "규제", "경고", "충격", "부담",
        "drop", "plunge", "fall", "miss", "downgrade", "bearish", "loss", "cut", "lawsuit",
        "tariff", "risk", "warn", "weak", "decline", "slump", "investigation", "probe", "delay", "sell", "pressure",
    ]

    def _gather_within_days(days_window: int) -> list[dict]:
        items: list[dict] = []
        if is_kr:
            q_base = (display_name or ticker.split(".")[0]).strip()
            items.extend(fetch_google_news_rss_items(f"{q_base} 주가", lang="ko", limit=15, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{q_base} 호재 실적 상승 수주", lang="ko", limit=12, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{q_base} 악재 하락 우려 리스크", lang="ko", limit=12, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{q_base} stock", lang="en", limit=8, max_age_days=days_window))
        else:
            items.extend(fetch_finnhub_news_items(ticker, finnhub_key, limit=24, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{ticker} stock", lang="en", limit=15, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{ticker} stock surge growth upgrade", lang="en", limit=12, max_age_days=days_window))
            items.extend(fetch_google_news_rss_items(f"{ticker} stock drop risk warning downgrade", lang="en", limit=12, max_age_days=days_window))
            if display_name and re.search(r"[가-힣]", display_name):
                items.extend(fetch_google_news_rss_items(f"{display_name} 주가", lang="ko", limit=10, max_age_days=days_window))
        return items

    # 1순위: 최근 3일 이내(하루~이틀~사흘) 기사 우선 수집
    window_used = 3
    raw_items = _gather_within_days(3)

    seen = set()
    deduped: list[dict] = []
    for it in sorted(raw_items, key=lambda x: x.get("pub_ts", 0), reverse=True):
        clean_title = re.sub(r"\s+-\s+[^-]+$", "", it["title"]).strip()
        norm = re.sub(r"\s+", " ", clean_title).lower()
        key_short = norm[:55]
        if norm and key_short not in seen:
            seen.add(key_short)
            deduped.append({**it, "title": clean_title})

    # 기사 수가 극히 적은 중·소형 종목만 최대 7일(일주일) 이내로 1회 확장 (7일 초과는 절대 미수집)
    if len(deduped) < 10:
        window_used = 7
        extra_items = _gather_within_days(7)
        for it in sorted(extra_items, key=lambda x: x.get("pub_ts", 0), reverse=True):
            clean_title = re.sub(r"\s+-\s+[^-]+$", "", it["title"]).strip()
            norm = re.sub(r"\s+", " ", clean_title).lower()
            key_short = norm[:55]
            if norm and key_short not in seen:
                seen.add(key_short)
                deduped.append({**it, "title": clean_title})

    pos_bucket: list[dict] = []
    neg_bucket: list[dict] = []
    neutral_bucket: list[dict] = []

    for it in deduped:
        low = it["title"].lower()
        p_hits = sum(1 for k in pos_kw if k in low)
        n_hits = sum(1 for k in neg_kw if k in low)
        item_copy = {**it, "p_hits": p_hits, "n_hits": n_hits}
        if p_hits > n_hits:
            pos_bucket.append(item_copy)
        elif n_hits > p_hits:
            neg_bucket.append(item_copy)
        elif p_hits > 0:
            pos_bucket.append(item_copy)
        else:
            neutral_bucket.append(item_copy)

    # 최신순 우선 + 키워드 강도 정렬
    pos_bucket.sort(key=lambda x: (x["p_hits"], x.get("pub_ts", 0)), reverse=True)
    neg_bucket.sort(key=lambda x: (x["n_hits"], x.get("pub_ts", 0)), reverse=True)
    neutral_bucket.sort(key=lambda x: x.get("pub_ts", 0), reverse=True)

    # 최근 3~7일 기사 내에서만 최소 5건 이상 보충
    while len(pos_bucket) < 5 and neutral_bucket:
        cand = neutral_bucket.pop(0)
        cand["fallback_tag"] = "최신 동향"
        pos_bucket.append(cand)

    while len(neg_bucket) < 5 and neutral_bucket:
        cand = neutral_bucket.pop(0)
        cand["fallback_tag"] = "체크 변수"
        neg_bucket.append(cand)

    pos_final = pos_bucket[:6]
    neg_final = neg_bucket[:6]

    for bucket in (pos_final, neg_final):
        for it in bucket:
            if it.get("is_foreign") and not re.search(r"[가-힣]", it["title"]):
                it["ko_title"] = translate_en_to_ko(it["title"])
            else:
                it["ko_title"] = it["title"]

    pos_signal_cnt = sum(1 for x in pos_final if x.get("p_hits", 0) > 0)
    neg_signal_cnt = sum(1 for x in neg_final if x.get("n_hits", 0) > 0)
    pos_weight = sum(max(1, x.get("p_hits", 0)) for x in pos_final)
    neg_weight = sum(max(1, x.get("n_hits", 0)) for x in neg_final)

    if pos_signal_cnt > neg_signal_cnt or (pos_signal_cnt == neg_signal_cnt and pos_weight > neg_weight + 1):
        dominant = f"긍정(호재) 뉴스 우세 · 최근 {window_used}일"
        summary_line = (
            f"최근 {window_used}일 사이 보도에서는 <b>긍정(호재) 요인이 주가에 더 우세</b>합니다 "
            f"(명시적 호재 {pos_signal_cnt}건 vs 악재 {neg_signal_cnt}건). "
            f"단기 반등 모멘텀과 실적·수급 개선 기대가 경계 요인을 앞서며 상방 시도를 지지하고 있습니다."
        )
    elif neg_signal_cnt > pos_signal_cnt or (pos_signal_cnt == neg_signal_cnt and neg_weight > pos_weight + 1):
        dominant = f"부정(악재) 뉴스 우세 · 최근 {window_used}일"
        summary_line = (
            f"최근 {window_used}일 사이 보도에서는 <b>부정(악재·리스크) 요인이 주가에 더 우세</b>합니다 "
            f"(명시적 악재 {neg_signal_cnt}건 vs 호재 {pos_signal_cnt}건). "
            f"단기 가격·업황 경계감과 변동성 확대 압력이 상단을 누르고 있어 지지선 확인 후 보수적 대응이 유리합니다."
        )
    else:
        dominant = f"호재 · 악재 팽팽 (혼조) · 최근 {window_used}일"
        summary_line = (
            f"최근 {window_used}일 사이 보도에서는 <b>호재와 악재 재료가 팽팽하게 맞서는 혼조 국면</b>입니다 "
            f"(호재 {pos_signal_cnt}건 vs 악재 {neg_signal_cnt}건). "
            f"단기 반등 기대와 경계 매물이 상쇄되고 있어 뉴스 추격보다 이평선·수급 확인 후 대응이 적절합니다."
        )

    return {
        "pos": pos_final,
        "neg": neg_final,
        "dominant": dominant,
        "summary_line": summary_line,
        "window_days": window_used,
    }


@st.cache_data(ttl=120)
def fetch_real_market_data(ticker: str, display_query: str, finnhub_key: str = ""):
    is_kr = ticker.endswith((".KS", ".KQ"))
    code = ticker.split(".")[0] if is_kr else ""

    tk = yf.Ticker(ticker)
    hist = pd.DataFrame()
    naver_fund = {}

    if is_kr and code.isdigit() and len(code) == 6:
        hist = fetch_naver_kr_history(code, count=160)
        naver_fund = fetch_naver_kr_fundamentals(code)

    if hist.empty:
        try:
            hist = tk.history(period="6mo")
            if hist.empty and ticker.endswith(".KS"):
                ticker = ticker.replace(".KS", ".KQ")
                tk = yf.Ticker(ticker)
                hist = tk.history(period="6mo")
        except Exception:
            hist = pd.DataFrame()

    if not hist.empty and "Close" in hist.columns:
        hist = hist.dropna(subset=["Close"])

    if hist.empty:
        return None

    info = {}
    if not is_kr:
        try:
            info = tk.info or {}
        except Exception:
            info = {}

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

    ma20_series = close.rolling(20, min_periods=1).mean()
    ma60_series = close.rolling(60, min_periods=1).mean()
    ma20 = float(ma20_series.iloc[-1]) if _is_valid_num(ma20_series.iloc[-1]) else float(close.mean())
    ma60 = float(ma60_series.iloc[-1]) if _is_valid_num(ma60_series.iloc[-1]) else float(close.mean())

    high_52w = float(naver_fund.get("high_52w") or info.get("fiftyTwoWeekHigh") or hist["High"].max())
    low_52w = float(naver_fund.get("low_52w") or info.get("fiftyTwoWeekLow") or hist["Low"].min())

    kst_dt = now_kst()
    ext_est = None if is_kr else _fetch_us_extended_estimate(tk, info, curr_price, kst_dt)

    resolved_name = (naver_fund.get("name") or display_query) if is_kr else (info.get("shortName") or info.get("longName") or ticker)
    news_bundle = collect_and_analyze_news(
        ticker=ticker,
        is_kr=is_kr,
        display_name=naver_fund.get("name") or display_query or resolved_name,
        finnhub_key=finnhub_key,
    )

    tech = build_technical_signals(close, ma20, ma60, low_52w)

    per_out = naver_fund.get("per") if (is_kr and naver_fund.get("per") is not None) else info.get("trailingPE")
    fper_out = naver_fund.get("est_per") if (is_kr and naver_fund.get("est_per") is not None) else info.get("forwardPE")
    pbr_out = naver_fund.get("pbr") if (is_kr and naver_fund.get("pbr") is not None) else info.get("priceToBook")

    return {
        "ticker": ticker,
        "is_kr": is_kr,
        "name": resolved_name,
        "sector": info.get("sector") or ("국내 주식 / KRX" if is_kr else "Global Equity"),
        "currency": "KRW" if is_kr else (info.get("currency") or "USD"),
        "price": curr_price,
        "chg": chg,
        "chg_pct": chg_pct,
        "ext_est": ext_est,
        "_info": info,
        "_naver_fund": naver_fund,
        "ma20": ma20,
        "ma60": ma60,
        "ma20_series": ma20_series,
        "ma60_series": ma60_series,
        "high_52w": high_52w,
        "low_52w": low_52w,
        "volume": int(hist["Volume"].iloc[-1]) if "Volume" in hist.columns else 0,
        "per": per_out,
        "forward_per": fper_out,
        "pbr": pbr_out,
        "eps_naver": naver_fund.get("eps"),
        "bps_naver": naver_fund.get("bps"),
        "div_yield_naver": naver_fund.get("div_yield"),
        "frgn_rate_naver": naver_fund.get("frgn_rate"),
        "op_margin": info.get("operatingMargins"),
        "target_mean": info.get("targetMeanPrice"),
        "target_high": info.get("targetHighPrice"),
        "target_low": info.get("targetLowPrice"),
        "rec_key": info.get("recommendationKey"),
        "analyst_count": info.get("numberOfAnalystOpinions"),
        "inst_held": info.get("heldPercentInstitutions"),
        "short_ratio": info.get("shortRatio"),
        "hist": hist,
        "news_bundle": news_bundle,
        "tech": tech,
    }


@st.cache_data(ttl=3600, show_spinner=False)
def _get_kis_access_token(app_key: str, app_secret: str) -> tuple[str | None, str | None]:
    app_key = (app_key or "").strip()
    app_secret = (app_secret or "").strip()
    if not (app_key and app_secret):
        return None, "한투 API 키가 입력되지 않았습니다."

    base = "https://openapi.koreainvestment.com:9443"
    try:
        token_res = requests.post(
            f"{base}/oauth2/tokenP",
            json={"grant_type": "client_credentials", "appkey": app_key, "appsecret": app_secret},
            timeout=4,
        ).json()
        access_token = token_res.get("access_token")
        if not access_token:
            return None, f"한투 토큰 발급 실패: {token_res.get('error_description', token_res)}"
        return access_token, None
    except Exception as e:
        return None, f"한투 토큰 통신 오류: {e}"


def _request_kis_quotations(code: str, access_token: str, app_key: str, app_secret: str):
    base = "https://openapi.koreainvestment.com:9443"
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
        headers=h_inv,
        params=params,
        timeout=4,
    ).json()

    h_prc = {**common_headers, "tr_id": "FHKST01010100"}
    res_prc = requests.get(
        f"{base}/uapi/domestic-stock/v1/quotations/inquire-price",
        headers=h_prc,
        params=params,
        timeout=4,
    ).json()

    res_opn = {}
    try:
        h_opn = {**common_headers, "tr_id": "FHKST663300C0", "custtype": "P"}
        opn_params = {
            "FID_COND_MRKT_DIV_CODE": "J",
            "FID_COND_SCR_DIV_CODE": "16633",
            "FID_INPUT_ISCD": code,
            "FID_INPUT_DATE_1": (now_kst() - timedelta(days=180)).strftime("%Y%m%d"),
            "FID_INPUT_DATE_2": now_kst().strftime("%Y%m%d"),
        }
        res_opn = requests.get(
            f"{base}/uapi/domestic-stock/v1/quotations/invest-opinion",
            headers=h_opn,
            params=opn_params,
            timeout=4,
        ).json()
    except Exception:
        res_opn = {}

    return res_inv, res_prc, res_opn


@st.cache_data(ttl=30, show_spinner=False)
def fetch_kis_full_data(ticker: str, app_key: str, app_secret: str):
    app_key = (app_key or "").strip()
    app_secret = (app_secret or "").strip()
    if not (app_key and app_secret and ticker.endswith((".KS", ".KQ"))):
        return None, None, None, None

    code = ticker.split(".")[0]
    access_token, tok_err = _get_kis_access_token(app_key, app_secret)
    if not access_token:
        return None, None, None, tok_err

    try:
        res_inv, res_prc, res_opn = _request_kis_quotations(code, access_token, app_key, app_secret)
        msg_cd = str(res_prc.get("msg_cd") or res_inv.get("msg_cd") or "")
        msg1_all = f"{res_prc.get('msg1') or ''} {res_inv.get('msg1') or ''}"
        if "EGW00123" in msg_cd or "만료" in msg1_all:
            _get_kis_access_token.clear()
            access_token, tok_err = _get_kis_access_token(app_key, app_secret)
            if not access_token:
                return None, None, None, tok_err
            res_inv, res_prc, res_opn = _request_kis_quotations(code, access_token, app_key, app_secret)

        flow_list = res_inv.get("output", [])[:7]
        price_out = res_prc.get("output", {})
        opinions_out = res_opn.get("output", []) if isinstance(res_opn, dict) else []
        return flow_list, price_out, opinions_out, None
    except Exception as e:
        return None, None, None, f"한투 API 통신 오류: {e}"


def build_kr_consensus_bundle(naver_fund: dict, kis_opinions: list | None) -> dict:
    nf = naver_fund or {}
    reports = list(nf.get("kr_reports") or [])

    if kis_opinions and isinstance(kis_opinions, list):
        kis_rows = []
        for item in kis_opinions[:12]:
            if not isinstance(item, dict):
                continue
            firm = str(item.get("mbcr_name") or item.get("stck_bsop_date") or "-").strip()
            opn = str(item.get("invt_opnn") or item.get("invt_opnn_cls_code") or "매수").strip()
            tgt = _safe_float(item.get("hts_goal_prc") or item.get("stck_prpr"))
            dt = str(item.get("stck_bsop_date") or "-").strip()
            if firm and firm != "-":
                kis_rows.append(
                    {
                        "증권사": firm,
                        "투자의견": opn,
                        "목표주가": tgt,
                        "리포트 제목": f"{firm} 투자의견 ({opn})",
                        "발행일": dt,
                    }
                )
        if kis_rows:
            reports = kis_rows

    counts = {"강력매수": 0, "매수": 0, "중립/보유": 0, "비중축소/매도": 0}
    targets = []
    for r in reports:
        op_raw = str(r.get("투자의견") or "").upper()
        if any(k in op_raw for k in ["STRONG", "적극", "강력"]):
            counts["강력매수"] += 1
        elif any(k in op_raw for k in ["BUY", "매수", "OUTPERFORM", "시장수익률상회"]):
            counts["매수"] += 1
        elif any(k in op_raw for k in ["SELL", "매도", "UNDERPERFORM", "비중축소"]):
            counts["비중축소/매도"] += 1
        else:
            counts["중립/보유"] += 1

        if r.get("목표주가"):
            targets.append(float(r["목표주가"]))

    target_mean = nf.get("kr_target_mean") or (float(np.mean(targets)) if targets else None)
    target_high = nf.get("kr_target_high") or (float(np.max(targets)) if targets else None)
    target_low = nf.get("kr_target_low") or (float(np.min(targets)) if targets else None)
    recomm_mean = nf.get("kr_recomm_mean")
    recomm_label = nf.get("kr_recomm_label") or ("매수 우위" if (counts["강력매수"] + counts["매수"]) > 0 else "중립")
    analyst_cnt = nf.get("kr_analyst_cnt") or len(reports)

    return {
        "target_mean": target_mean,
        "target_high": target_high,
        "target_low": target_low,
        "recomm_mean": recomm_mean,
        "recomm_label": recomm_label,
        "analyst_cnt": analyst_cnt,
        "counts": counts,
        "reports": reports,
    }


def build_kr_opinion_bar_chart(counts: dict) -> go.Figure:
    labels = ["강력매수", "매수", "중립/보유", "비중축소/매도"]
    colors = ["#15803d", "#22c55e", "#f59e0b", "#dc2626"]
    vals = [int(counts.get(k, 0)) for k in labels]

    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=vals,
                marker_color=colors,
                text=vals,
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=24, b=12),
        height=250,
        yaxis=dict(title="증권사 건수", showgrid=True, gridcolor="#e2e8f0", dtick=1),
        xaxis=dict(showgrid=False),
    )
    return fig


def build_price_chart(data: dict) -> go.Figure:
    hist = data["hist"]
    tech = data["tech"]
    fmt = ",.0f" if data["currency"] == "KRW" else ",.2f"
    hover_tpl = "%{x|%Y-%m-%d}<br>종가: %{y:" + fmt + "} " + data["currency"] + "<extra></extra>"
    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=hist.index,
            y=tech["bb_upper_s"],
            name="볼린저 상단(+2σ)",
            line=dict(color="rgba(148, 163, 184, 0.55)", width=1.1, dash="dot"),
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hist.index,
            y=tech["bb_lower_s"],
            name="볼린저 하단(-2σ)",
            line=dict(color="rgba(148, 163, 184, 0.55)", width=1.1, dash="dot"),
            fill="tonexty",
            fillcolor="rgba(148, 163, 184, 0.10)",
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hist.index,
            y=hist["Close"],
            name="종가",
            line=dict(color="#4f46e5", width=2.4),
            hovertemplate=hover_tpl,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hist.index,
            y=data["ma20_series"],
            name="20일선",
            line=dict(color="#f59e0b", width=1.5, dash="dash"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hist.index,
            y=data["ma60_series"],
            name="60일선",
            line=dict(color="#10b981", width=1.5, dash="dashdot"),
        )
    )

    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=24, b=12),
        height=330,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0"),
        hovermode="x unified",
    )
    return fig


def build_ib_recs_chart(fh_recs: list[dict]) -> go.Figure:
    rows = list(reversed(fh_recs))
    periods = [str(r.get("period", "")) for r in rows]
    series_spec = [
        ("strongBuy", "Strong Buy", "#15803d"),
        ("buy", "Buy", "#22c55e"),
        ("hold", "Hold", "#f59e0b"),
        ("sell", "Sell", "#f97316"),
        ("strongSell", "Strong Sell", "#dc2626"),
    ]
    fig = go.Figure()
    for key, lbl, col in series_spec:
        vals = [int(r.get(key) or 0) for r in rows]
        fig.add_trace(go.Bar(name=lbl, x=periods, y=vals, marker_color=col))
    fig.update_layout(
        barmode="stack",
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=24, b=12),
        height=270,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    return fig


default_finnhub = get_secret_or_env("FINNHUB_API_KEY")
default_kis_key = get_secret_or_env("KIS_APP_KEY")
default_kis_secret = get_secret_or_env("KIS_APP_SECRET")

with st.sidebar:
    st.markdown("### 🔑 API 키 설정")
    if default_finnhub or (default_kis_key and default_kis_secret):
        st.success("Secrets 키가 자동 연결되었습니다.")
    finnhub_key = st.text_input("Finnhub API Key (무료)", value=default_finnhub, type="password")
    kis_key = st.text_input("KIS APP KEY", value=default_kis_key, type="password")
    kis_secret = st.text_input("KIS APP SECRET", value=default_kis_secret, type="password")

kst_now_dt = now_kst()
kst_now = kst_now_dt.strftime("%Y-%m-%d %H:%M:%S (KST)")

top_nav_html = (
    f'<div class="top-nav">'
    f'<div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">'
    f'<span class="brand-title">📊 Skylit Stock Intelligence</span>'
    f'<span class="live-pill">● KIS · FINNHUB · NAVER · QUANT</span>'
    f'<span style="font-size:0.78rem; color:#94a3b8;">CNN 공포탐욕·VIX·채권·글로벌 수급 · 국내/해외 증권사 컨센서스 · 거시/미시 지표 · 기술적 타점</span>'
    f'</div>'
    f'<div class="meta-pill">기준: {kst_now}</div>'
    f'</div>'
)
st.markdown(top_nav_html, unsafe_allow_html=True)

s1, s2, s3 = st.columns([3.4, 1.3, 1.2])
with s1:
    user_query = st.text_input(
        "종목 검색",
        value="삼성전자",
        label_visibility="collapsed",
        placeholder="한글 종목명 또는 티커 입력 (예: 삼성전자, SK하이닉스, 엔비디아, NVDA, AMZN)",
    )
with s2:
    horizon = st.selectbox("투자 시계", ["단기 (1~4주)", "중기 (1~6개월)", "장기 (1년+)"], label_visibility="collapsed")
with s3:
    quick_btn = st.button("빠른 시세 조회", type="primary", width="stretch")

if quick_btn:
    fetch_real_market_data.clear()
    fetch_naver_kr_history.clear()
    fetch_naver_kr_fundamentals.clear()
    fetch_kis_full_data.clear()
    fetch_finnhub_recommendations.clear()
    fetch_finnhub_news_items.clear()
    fetch_google_news_rss_items.clear()

ticker = resolve_ticker(user_query)

with st.spinner("실시간 시세·KIS 밸류에이션/수급·국내외 증권사 컨센서스·VIX·채권 지표 불러오는 중..."):
    market_data = fetch_real_market_data(ticker, user_query.strip(), finnhub_key)
    if not market_data:
        st.error(f"'{user_query}'({ticker}) 데이터를 찾지 못했습니다. 정확한 종목명 또는 영문 티커(예: AMZN, NVDA, 005930)를 입력해 주세요.")
        st.stop()

    vix_bonds = fetch_vix_bonds_and_fx()
    vix_series = fetch_vix_history("6mo")
    vix_now_num = vix_bonds["VIX"]["val"] if vix_bonds.get("VIX") else None
    cnn_fg = fetch_cnn_fear_and_greed(vix_now_num, vix_series)
    usdkrw = vix_bonds["USDKRW"]["val"] if vix_bonds.get("USDKRW") else None
    kis_flow, kis_price, kis_opinions, kis_err = fetch_kis_full_data(market_data["ticker"], kis_key, kis_secret)
    fh_recs = fetch_finnhub_recommendations(market_data["ticker"], finnhub_key)
    df_global = fetch_global_flows()

kis_curr = _safe_float(kis_price.get("stck_prpr")) if kis_price else None
kis_prev_chg = _safe_signed_float(kis_price.get("prdy_vrss")) if kis_price else None

if market_data["is_kr"] and kis_curr is not None and (kst_now_dt.hour >= 9):
    market_data["price"] = kis_curr
    if kis_prev_chg is not None:
        market_data["chg"] = kis_prev_chg
        base_prev = kis_curr - kis_prev_chg
        market_data["chg_pct"] = (kis_prev_chg / base_prev * 100.0) if base_prev > 0 else 0.0
    elif len(market_data["hist"]["Close"]) >= 2:
        prev_c = float(market_data["hist"]["Close"].iloc[-2])
        market_data["chg"] = kis_curr - prev_c
        market_data["chg_pct"] = ((kis_curr - prev_c) / prev_c * 100.0) if prev_c > 0 else 0.0

ext_est = market_data.get("ext_est")
if market_data["is_kr"]:
    is_kr_regular_hours = (9 <= kst_now_dt.hour < 15) or (kst_now_dt.hour == 15 and kst_now_dt.minute < 30)
    if kis_curr is not None and is_kr_regular_hours:
        ext_est = None
    else:
        ext_est = _extract_kr_extended_estimate(
            kis_price,
            market_data.get("_naver_fund") or {},
            market_data["price"],
        )

kis_fund = extract_kis_fundamentals(kis_price)
naver_fund = market_data.get("_naver_fund") or {}

per_val, per_src = _pick_metric_with_source(
    market_data["is_kr"], kis_fund["per"], naver_fund.get("per"), market_data.get("per")
)
fwd_per_val, fwd_per_src = _pick_forward_per_with_source(
    market_data["is_kr"],
    naver_fund.get("est_per"),
    market_data.get("forward_per"),
    fallback_per=per_val,
    fallback_src=per_src,
)
pbr_val, pbr_src = _pick_metric_with_source(
    market_data["is_kr"], kis_fund["pbr"], naver_fund.get("pbr"), market_data.get("pbr")
)
eps_val, eps_src = _pick_metric_with_source(
    market_data["is_kr"], kis_fund["eps"], naver_fund.get("eps"), None
)
bps_val, bps_src = _pick_metric_with_source(
    market_data["is_kr"], kis_fund["bps"], naver_fund.get("bps"), None
)
frgn_rate, frgn_src = _pick_metric_with_source(
    market_data["is_kr"], kis_fund["frgn_rate"], naver_fund.get("frgn_rate"), None
)
tech = market_data["tech"]

kr_consensus = (
    build_kr_consensus_bundle(naver_fund, kis_opinions)
    if market_data["is_kr"]
    else {}
)

if kis_err:
    st.warning(kis_err)

fmt = ",.0f" if market_data["currency"] == "KRW" else ",.2f"
unit = "원" if market_data["currency"] == "KRW" else f" {market_data['currency']}"
chg_cls = "chg-badge-pos" if market_data["chg"] >= 0 else "chg-badge-neg"

ext_html = ""
if ext_est:
    ext_cls = "ext-chg-pos" if ext_est["diff"] >= 0 else "ext-chg-neg"
    ext_html = (
        f'<div class="ext-price-box">'
        f'<div class="ext-price-lbl">{ext_est["label"]}</div>'
        f'<div><span class="ext-price-val">{ext_est["price"]:{fmt}}{unit}</span>'
        f'<span class="{ext_cls}">({ext_est["pct"]:+.2f}%)</span></div>'
        f'</div>'
    )

q_scores, total_score, stance_label, core_thesis, key_risk = compute_quant_scores(
    market_data, vix_bonds, kis_flow, fwd_per_val if fwd_per_val is not None else per_val, pbr_val, horizon, fh_recs, kr_consensus
)

active_target_mean = kr_consensus.get("target_mean") if market_data["is_kr"] else market_data.get("target_mean")
upside_pct = ((active_target_mean / market_data["price"] - 1) * 100) if active_target_mean else None

if tech["z_score"] <= -1.5 and total_score >= 65:
    cons_buy = f"1차({tech['buy_1']:{fmt}}{unit})·2차({tech['buy_2']:{fmt}}{unit}) 분할 매수 유리"
elif market_data["price"] >= market_data["ma20"]:
    cons_buy = f"추격 매수보다 20일선({market_data['ma20']:{fmt}}{unit}) 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 부근 눌림목 분할 접근"
else:
    cons_buy = f"반등 확인 후 20일선({market_data['ma20']:{fmt}}{unit}) 안착 또는 1차 매수가({tech['buy_1']:{fmt}}{unit}) 지지 시 소액 분할"

upside_note = f" (컨센서스 목표가 여력 {upside_pct:+.1f}%)" if upside_pct is not None else ""
cons_sell = (
    f"1차 익절 {tech['sell_1']:{fmt}}{unit}·2차 {tech['sell_2']:{fmt}}{unit} 단계적 차익실현, "
    f"손절·관망 기준 {tech['stop_ref']:{fmt}}{unit} 이탈 시 비중 축소{upside_note}"
)

mkt_tag = market_data["ticker"].split(".")[-1] if "." in market_data["ticker"] else "US"
hero_left_html = (
    f'<div class="hero-card">'
    f'<div>'
    f'<span class="tag-chip">{mkt_tag} · {market_data["currency"]}</span>'
    f'<span class="tag-chip tag-gray">{market_data["sector"]}</span>'
    f'<span class="tag-chip tag-gray">{horizon}</span>'
    f'</div>'
    f'<div class="stock-name">{market_data["name"]}<span class="stock-ticker">{market_data["ticker"]}</span></div>'
    f'<div class="price-row">'
    f'<div class="price-main-group">'
    f'<span class="price-big">{market_data["price"]:{fmt}}{unit}</span>'
    f'<span class="{chg_cls}">{market_data["chg"]:+{fmt}}{unit} ({market_data["chg_pct"]:+.2f}%)</span>'
    f'</div>'
    f'{ext_html}'
    f'</div>'
    f'</div>'
)

h_left, h_right = st.columns([1.05, 1.35])
with h_left:
    st.markdown(hero_left_html, unsafe_allow_html=True)
    st.write("")
    g1, g2, g3, g4 = st.columns(4)
    cons_lbl = "국내증권 컨센" if market_data["is_kr"] else "해외IB 컨센"
    for col_box, lbl, sc in [
        (g1, "수급·변동성", q_scores["flow"]),
        (g2, cons_lbl, q_scores["ib"]),
        (g3, "거시(Macro)", q_scores["macro"]),
        (g4, "미시(Micro)", q_scores["micro"]),
    ]:
        sc_clamped = max(10, min(100, int(sc)))
        with col_box:
            mini_html = (
                f'<div class="mini-score">'
                f'<div class="mini-score-top"><span>{lbl}</span><span style="color:#4f46e5;">{sc_clamped}</span></div>'
                f'<div class="mini-bar-bg"><div class="mini-bar-fill" style="width:{sc_clamped}%;"></div></div>'
                f'</div>'
            )
            st.markdown(mini_html, unsafe_allow_html=True)

with h_right:
    deg = int(max(0, min(100, total_score)) * 3.6)
    r_col, t_col = st.columns([0.85, 2.15])
    with r_col:
        ring_html = (
            f'<div class="hero-card" style="text-align:center; display:flex; flex-direction:column; justify-content:center;">'
            f'<div style="font-size:0.82rem; font-weight:700; color:#475569; margin-bottom:10px;">종합 투자 매력도</div>'
            f'<div class="score-ring" style="background: conic-gradient(#4f46e5 {deg}deg, #e2e8f0 0deg);">'
            f'<div class="score-ring-inner">'
            f'<div style="font-size:1.55rem; font-weight:800; color:#0f172a; line-height:1;">{total_score}</div>'
            f'<div style="font-size:0.7rem; color:#64748b; margin-top:2px;">/ 100점</div>'
            f'</div>'
            f'</div>'
            f'<div><span class="stance-pill">{stance_label}</span></div>'
            f'</div>'
        )
        st.markdown(ring_html, unsafe_allow_html=True)
    with t_col:
        thesis_card_html = (
            f'<div class="hero-card">'
            f'<div class="thesis-pos">'
            f'<div style="font-size:0.82rem; font-weight:800; color:#15803d; margin-bottom:4px;">▲ 핵심 상승 동력 (Core Thesis)</div>'
            f'<div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{core_thesis}</div>'
            f'</div>'
            f'<div class="thesis-neg">'
            f'<div style="font-size:0.82rem; font-weight:800; color:#b91c1c; margin-bottom:4px;">▼ 핵심 경계 리스크 (Key Risk)</div>'
            f'<div style="font-size:0.86rem; color:#1e293b; line-height:1.48;">{key_risk}</div>'
            f'</div>'
            f'<div class="conservative-box">'
            f'<div style="font-size:0.8rem; font-weight:800; color:#0f172a; margin-bottom:4px;">🛡️ 보수적 매수 · 매도 요약</div>'
            f'<div style="font-size:0.84rem; color:#1e293b; line-height:1.48;">'
            f'<b>매수:</b> {cons_buy}<br>'
            f'<b>매도·방어:</b> {cons_sell}'
            f'</div>'
            f'</div>'
            f'</div>'
        )
        st.markdown(thesis_card_html, unsafe_allow_html=True)

st.write("")

tab3_title = "3. 증권사 컨센서스 · 리포트" if market_data["is_kr"] else "3. 해외 기관 분석 (Finnhub·컨센서스)"
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    [
        "1. VIX · 채권 & 글로벌 수급",
        "2. 종목 수급 (외국인·기관)",
        tab3_title,
        "4. 거시·미시 지표 상세",
        "5. 최근 뉴스 (호재 vs 악재)",
        "6. 기술적 매수/매도 & 시나리오",
    ]
)

with tab1:
    vix_d = vix_bonds.get("VIX")
    us10_d = vix_bonds.get("US10Y")
    us3m_d = vix_bonds.get("US3M")
    tlt_d = vix_bonds.get("TLT")
    hyg_d = vix_bonds.get("HYG")
    spr_val = vix_bonds.get("spread_10y_3m")

    st.markdown(
        '<div class="sub-card"><span class="tag-chip">SENTIMENT · VOLATILITY & BONDS</span><strong style="font-size:1.05rem;">CNN 공포·탐욕 지수, VIX 및 주요 채권 지표</strong></div>',
        unsafe_allow_html=True,
    )

    b1, b2, b3, b4, b5 = st.columns(5)
    with b1:
        v_txt = f"{vix_d['val']:.2f}" if vix_d else "-"
        v_sub = f"전일비 {vix_d['chg']:+.2f} ({vix_d['pct']:+.2f}%)" if vix_d else "조회 대기"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>CBOE VIX 지수</div><div class='stat-tile-val'>{v_txt}</div><div class='stat-tile-sub'>{v_sub}</div><div class='stat-tile-guide'>20 미만 안정, 20~30 경계, 30 이상 공포 구간</div></div>", unsafe_allow_html=True)
    with b2:
        y10_txt = f"{us10_d['val']:.2f}%" if us10_d else "-"
        y10_sub = f"전일비 {us10_d['chg']:+.2f}%p" if us10_d else "조회 대기"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>미국 10년물 국채금리</div><div class='stat-tile-val'>{y10_txt}</div><div class='stat-tile-sub'>{y10_sub}</div><div class='stat-tile-guide'>장기 할인율·성장주 밸류에이션 기준 금리</div></div>", unsafe_allow_html=True)
    with b3:
        spr_txt = f"{spr_val:+.2f}%p" if spr_val is not None else "-"
        s3m_txt = f"3개월물 {us3m_d['val']:.2f}%" if us3m_d else "단기금리 대기"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>미 10Y-3M 금리차</div><div class='stat-tile-val'>{spr_txt}</div><div class='stat-tile-sub'>{s3m_txt}</div><div class='stat-tile-guide'>플러스 전환/확대 시 경기·유동성 국면 점검</div></div>", unsafe_allow_html=True)
    with b4:
        tlt_txt = f"${tlt_d['val']:.2f}" if tlt_d else "-"
        tlt_sub = f"전일비 {tlt_d['pct']:+.2f}%" if tlt_d else "조회 대기"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>미 장기국채 ETF (TLT)</div><div class='stat-tile-val'>{tlt_txt}</div><div class='stat-tile-sub'>{tlt_sub}</div><div class='stat-tile-guide'>금리 하락·안전선호 유입 시 반등, 금리 상승 시 하락</div></div>", unsafe_allow_html=True)
    with b5:
        hyg_txt = f"${hyg_d['val']:.2f}" if hyg_d else "-"
        hyg_sub = f"전일비 {hyg_d['pct']:+.2f}%" if hyg_d else "조회 대기"
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>미 하이일드 채권 (HYG)</div><div class='stat-tile-val'>{hyg_txt}</div><div class='stat-tile-sub'>{hyg_sub}</div><div class='stat-tile-guide'>신용스프레드 안정 여부 확인 (하락 시 신용 경계)</div></div>", unsafe_allow_html=True)

    st.write("")
    cnn_html = build_cnn_fear_greed_html(cnn_fg)
    st.markdown(
        '<div class="sub-card"><div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;"><strong style="font-size:1.02rem;">🎯 CNN Fear &amp; Greed 게이지 &amp; CBOE VIX 추이</strong><span class="tag-chip tag-gray">0 극단공포 ~ 100 극단탐욕</span></div></div>',
        unsafe_allow_html=True,
    )
    g_left, g_right = st.columns([1.05, 1.55])
    with g_left:
        st.markdown(cnn_html, unsafe_allow_html=True)
    with g_right:
        st.plotly_chart(build_vix_chart(vix_series), width="stretch")

    st.write("")
    v_regime = "안정 국면" if (vix_d and vix_d["val"] < 20) else ("변동성 경계 국면" if vix_d else "데이터 대기")
    tlt_trend = f"전일비 {tlt_d['pct']:+.2f}%" if tlt_d else "N/A"
    hyg_trend = f"전일비 {hyg_d['pct']:+.2f}%" if hyg_d else "N/A"
    st.markdown(
        f"<div class='sub-card' style='line-height:1.65; color:#1e293b;'>"
        f"<strong>📌 VIX · 채권 시장 데이터 요약:</strong><br>"
        f"현재 변동성 환경은 <b>{v_regime}</b>이며, 장기국채 ETF(TLT) {tlt_trend}, 하이일드 채권(HYG) {hyg_trend} 흐름을 나타내고 있습니다. "
        f"금리 변동성과 크레딧 스프레드가 동시에 흔들릴 경우 성장주·레버리지 자산의 일중 진폭이 커질 수 있으므로 비중 조절 기준을 함께 확인하세요."
        f"</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        "<div class='sub-card'><div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:4px;'><strong style='font-size:1.02rem;'>🌍 글로벌 주요 업종·지역 ETF 모멘텀 (1개월·3개월 수익률)</strong><span class='tag-chip tag-gray'>자금 순환 점검</span></div></div>",
        unsafe_allow_html=True,
    )
    if not df_global.empty:
        st.dataframe(df_global, width="stretch", hide_index=True)

with tab2:
    st.markdown('<div class="sub-card"><strong style="font-size:1.05rem;">🏦 종목 수급 (외국인 · 기관 · 개인)</strong></div>', unsafe_allow_html=True)
    c_l, c_r = st.columns([1.15, 1.25])
    with c_l:
        if kis_flow:
            if frgn_rate:
                st.caption(f"외국인 보유 지분율(소진율): **{frgn_rate:.2f}%** (`{frgn_src}`)")
            df_flow = pd.DataFrame(kis_flow)[["stck_bsop_date", "frgn_ntby_qty", "orgn_ntby_qty", "prsn_ntby_qty"]]
            df_flow.columns = ["일자", "외국인 순매수", "기관 순매수", "개인 순매수"]
            for col in ["외국인 순매수", "기관 순매수", "개인 순매수"]:
                df_flow[col] = pd.to_numeric(df_flow[col], errors="coerce").map(lambda x: f"{x:+,.0f}" if pd.notna(x) else "-")
            st.dataframe(df_flow, width="stretch", hide_index=True)
        else:
            frgn_txt = f"{frgn_rate:.2f}% ({frgn_src})" if frgn_rate else "집계 미제공"
            inst_pct = f"{market_data['inst_held']*100:.1f}%" if market_data["inst_held"] else "집계 미제공"
            short_r = f"{market_data['short_ratio']:.2f}일" if market_data["short_ratio"] else "해당 없음"
            if market_data["is_kr"]:
                st.info(
                    f"**외인 소진율:** {frgn_txt}\n\n"
                    "사이드바에 KIS API 키를 연결하면 일별 외국인·기관·개인 순매수 수량 표가 추가로 표시됩니다."
                )
            else:
                st.info(f"**기관 보유 비중:** {inst_pct}  |  **공매도 커버 일수:** {short_r}")
    with c_r:
        if kis_flow:
            frgn_5d = sum(float(str(r.get("frgn_ntby_qty", "0")).replace(",", "") or 0) for r in kis_flow[:5])
            orgn_5d = sum(float(str(r.get("orgn_ntby_qty", "0")).replace(",", "") or 0) for r in kis_flow[:5])
            flow_txt = (
                f"최근 조회된 일별 수급 기준 <b>외국인 5일 누적 순매수 {frgn_5d:+,.0f}주</b>, "
                f"<b>기관 5일 누적 순매수 {orgn_5d:+,.0f}주</b>입니다. "
                f"외국인과 기관의 동반 순매수 유지 여부와 장중 체결 강도를 함께 확인하세요."
            )
        else:
            if market_data["is_kr"] and frgn_rate:
                flow_txt = f"현재 기준 <b>외인 소진율은 {frgn_rate:.2f}%({frgn_src})</b>이며, 단기 수급 위치는 Z-Score({tech['z_score']:+.2f}σ) 및 20일선 이격과 함께 점검하는 것이 좋습니다."
            else:
                inst_pct = f"{market_data['inst_held']*100:.1f}%" if market_data["inst_held"] else "N/A"
                flow_txt = f"기관 보유 비중은 <b>{inst_pct}</b>이며, 단기 수급 강도는 Z-Score({tech['z_score']:+.2f}σ) 및 20일선 이격과 함께 점검하는 것이 좋습니다."
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>수급 요약</div><div style='font-size:0.9rem; line-height:1.65; color:#1e293b; margin-top:8px;'>{flow_txt}</div></div>", unsafe_allow_html=True)

with tab3:
    if market_data["is_kr"]:
        st.markdown(
            '<div class="sub-card"><strong style="font-size:1.05rem;">🏛️ 국내 증권사 컨센서스 · 투자의견 및 리포트 (KIS · 네이버 금융)</strong></div>',
            unsafe_allow_html=True,
        )
        kr_t_mean = kr_consensus.get("target_mean")
        kr_t_hi = kr_consensus.get("target_high")
        kr_t_lo = kr_consensus.get("target_low")
        kr_r_lbl = kr_consensus.get("recomm_label") or "매수 우위"
        kr_r_score = kr_consensus.get("recomm_mean")
        kr_cnt = kr_consensus.get("analyst_cnt") or 0
        kr_reports = kr_consensus.get("reports") or []

        k1, k2, k3 = st.columns(3)
        with k1:
            if kr_t_mean:
                kr_up = (kr_t_mean / market_data["price"] - 1.0) * 100.0
                st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>증권사 평균 목표주가</div><div class='stat-tile-val'>{kr_t_mean:,.0f}원</div><div class='stat-tile-sub'>현재가 대비 여력 {kr_up:+.1f}%</div><div class='stat-tile-guide'>국내 리서치 컨센서스 기준 기대 상승·괴리 여력</div></div>", unsafe_allow_html=True)
            else:
                est_p = market_data.get("forward_per")
                st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>추정 PER / 현재 PER</div><div class='stat-tile-val'>{est_p:.2f}배</div><div class='stat-tile-sub'>현재 PER {per_val:.2f}배 ({per_src})</div><div class='stat-tile-guide'>실적 추정치 반영 여부에 따른 멀티플 변화 점검</div></div>" if (est_p and per_val) else "<div class='stat-tile'><div class='stat-tile-lbl'>증권사 평균 목표주가</div><div class='stat-tile-val'>집계 대기</div><div class='stat-tile-sub'>컨센서스 미제공 종목</div><div class='stat-tile-guide'>중소형주·ETF는 증권사 목표가 커버리지가 적을 수 있습니다</div></div>", unsafe_allow_html=True)
        with k2:
            score_sub = f"평점 {kr_r_score:.2f} / 5.0 · 참여 {kr_cnt}건" if kr_r_score else f"최근 리포트 {kr_cnt}건 기준"
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>컨센서스 투자의견</div><div class='stat-tile-val'>{kr_r_lbl}</div><div class='stat-tile-sub'>{score_sub}</div><div class='stat-tile-guide'>국내 증권사 투자의견 분포 및 커버리지 강도</div></div>", unsafe_allow_html=True)
        with k3:
            hi_txt = f"{kr_t_hi:,.0f}원" if kr_t_hi else "-"
            lo_txt = f"{kr_t_lo:,.0f}원" if kr_t_lo else "-"
            st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>목표주가 상단 / 하단</div><div class='stat-tile-val'>{hi_txt}</div><div class='stat-tile-sub'>하단 {lo_txt}</div><div class='stat-tile-guide'>증권사별 목표가 최고치와 보수적 하단 밴드</div></div>", unsafe_allow_html=True)

        st.write("")
        if kr_reports:
            c_bar, c_tbl = st.columns([1.0, 1.55])
            with c_bar:
                st.markdown("<div class='sub-card'><strong>📊 증권사 투자의견 분포</strong></div>", unsafe_allow_html=True)
                st.plotly_chart(build_kr_opinion_bar_chart(kr_consensus.get("counts") or {}), width="stretch")
            with c_tbl:
                st.markdown("<div class='sub-card'><strong>📑 최근 증권사 리포트 및 목표가</strong></div>", unsafe_allow_html=True)
                df_rep = pd.DataFrame(kr_reports)
                if "목표주가" in df_rep.columns:
                    df_rep["목표주가"] = df_rep["목표주가"].map(lambda x: f"{int(x):,}원" if pd.notna(x) and x else "-")
                st.dataframe(df_rep, width="stretch", hide_index=True)
        else:
            st.info("해당 종목은 최근 집계된 국내 증권사 목표가/리포트 데이터가 적습니다. 대형주(삼성전자, SK하이닉스 등) 조회 시 투자의견 분포 차트와 리포트 목록이 표시됩니다.")
    else:
        st.markdown('<div class="sub-card"><strong style="font-size:1.05rem;">🌐 해외 기관(IB) 컨센서스 및 애널리스트 등급 추이 (Finnhub · yfinance)</strong></div>', unsafe_allow_html=True)
        if market_data["target_mean"]:
            ib1, ib2, ib3 = st.columns(3)
            t_mean = market_data["target_mean"]
            upside = ((t_mean / market_data["price"]) - 1) * 100
            with ib1:
                st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>평균 목표주가</div><div class='stat-tile-val'>{t_mean:{fmt}}{unit}</div><div class='stat-tile-sub'>현재가 대비 여력 {upside:+.1f}%</div><div class='stat-tile-guide'>애널리스트 컨센서스 기준 기대 수익·조정 여력</div></div>", unsafe_allow_html=True)
            with ib2:
                st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>컨센서스 투자의견</div><div class='stat-tile-val'>{(market_data['rec_key'] or 'N/A').upper()}</div><div class='stat-tile-sub'>참여 기관 {market_data['analyst_count'] or 0}곳</div><div class='stat-tile-guide'>매수(Buy) 비중 및 기관 커버리지 두께 확인</div></div>", unsafe_allow_html=True)
            with ib3:
                hi_s = f"{market_data['target_high']:{fmt}}{unit}" if market_data["target_high"] else "-"
                lo_s = f"{market_data['target_low']:{fmt}}{unit}" if market_data["target_low"] else "-"
                st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>목표가 상단 / 하단</div><div class='stat-tile-val'>{hi_s}</div><div class='stat-tile-sub'>하단 {lo_s}</div><div class='stat-tile-guide'>낙관적 리레이팅 상단과 보수적 하단 밴드</div></div>", unsafe_allow_html=True)
            st.write("")

        if fh_recs:
            latest_r = fh_recs[0]
            sb = int(latest_r.get("strongBuy") or 0)
            b = int(latest_r.get("buy") or 0)
            h = int(latest_r.get("hold") or 0)
            s = int(latest_r.get("sell") or 0)
            ss = int(latest_r.get("strongSell") or 0)
            tot_r = max(1, sb + b + h + s + ss)
            st.markdown(
                f"<div class='sub-card'>"
                f"<strong>📊 Finnhub 최신 월별 등급 분포 ({latest_r.get('period', '')})</strong> — "
                f"매수 우위 비중 <b>{((sb + b) / tot_r * 100):.1f}%</b> "
                f"(Strong Buy {sb} / Buy {b} / Hold {h} / Sell {s} / Strong Sell {ss})"
                f"</div>",
                unsafe_allow_html=True,
            )
            st.plotly_chart(build_ib_recs_chart(fh_recs), width="stretch")
        elif not finnhub_key:
            st.info("사이드바에 무료 **Finnhub API Key**를 입력하거나 Streamlit Secrets에 `FINNHUB_API_KEY`를 저장하면 미국/해외 종목의 월별 애널리스트 등급 분포 차트가 표시됩니다.")

with tab4:
    st.markdown('<div class="sub-card"><strong style="font-size:1.05rem;">📐 거시(Macro) · 미시(Micro) 핵심 지표 및 해석 가이드</strong></div>', unsafe_allow_html=True)

    if market_data["is_kr"]:
        st.markdown(format_kis_metric_box(kis_price, kis_err), unsafe_allow_html=True)
        with st.expander("🔍 KIS inquire-price 응답 필드 확인 (디버그)"):
            st.json(kis_price or {})

    def _badge_html(label: str, tone: str = "neutral") -> str:
        palette = {
            "pos": ("#dcfce7", "#15803d"),
            "neg": ("#fee2e2", "#b91c1c"),
            "warn": ("#fef3c7", "#b45309"),
            "neutral": ("#e0e7ff", "#3730a3"),
        }
        bg, fg = palette.get(tone, palette["neutral"])
        return (
            f"<span style='display:inline-block; background:{bg}; color:{fg}; "
            f"font-size:0.72rem; font-weight:700; padding:2px 8px; border-radius:999px; "
            f"margin-left:6px; vertical-align:middle;'>{label}</span>"
        )

    sec_name = market_data["sector"]
    room_txt = (
        f"컨센서스 목표가 기준 추가 상승 여력 약 {upside_pct:+.1f}%"
        if upside_pct is not None
        else f"단기 저항선({tech['sell_1']:{fmt}}{unit}) 및 상단 밴드({tech['bb_upper']:{fmt}}{unit}) 돌파 여부가 관건"
    )

    curr_per_note = f" / 현재 PER {per_val:.2f}배({per_src})" if (per_val is not None and _is_valid_num(per_val)) else ""
    if fwd_per_val is None or not _is_valid_num(fwd_per_val):
        fper_str, fper_badge = "-", _badge_html("선행 데이터 없음", "warn")
        fper_guide = f"<b>{sec_name} 내 위치·여력:</b> 12M 선행 이익 추정치 미집계. 실적 안정성과 {room_txt}을 함께 확인하세요."
    elif fwd_per_val <= 12:
        fper_str, fper_badge = f"{fwd_per_val:.2f}배", _badge_html("12M 저PER 매력", "pos")
        fper_guide = f"<b>저평가·여력{curr_per_note}:</b> {sec_name} 내 선행 이익 대비 부담이 낮은 구간입니다. 추정 실적 달성 시 멀티플 리레이팅 및 {room_txt} 기대."
    elif fwd_per_val <= 25:
        fper_str, fper_badge = f"{fwd_per_val:.2f}배", _badge_html("12M 적정·중립", "neutral")
        fper_guide = f"<b>적정·여력{curr_per_note}:</b> {sec_name} 평균 수준에 가까운 선행 배수이며, 추가 상승 여력은 추정 이익 성장률에 달려 있습니다({room_txt})."
    else:
        fper_str, fper_badge = f"{fwd_per_val:.2f}배", _badge_html("12M 고배수·성장 기대", "warn")
        fper_guide = f"<b>고평가 경계·여력{curr_per_note}:</b> {sec_name} 대비 선행 성장 기대가 선반영된 높은 배수입니다. 실적 둔화 시 밸류에이션 압축 주의({room_txt})."

    if pbr_val is None or not _is_valid_num(pbr_val):
        pbr_str, pbr_badge = "-", _badge_html("데이터 없음", "warn")
        pbr_guide = f"<b>{sec_name} 내 위치·여력:</b> 순자산 배수 미집계. ROE와 {room_txt}을 함께 보세요."
    elif pbr_val < 1.0:
        pbr_str, pbr_badge = f"{pbr_val:.2f}배", _badge_html("장부가 하회·저평가", "pos")
        pbr_guide = f"<b>저평가·여력:</b> 청산·장부가치 아래 거래되는 {sec_name} 저PBR 구간으로, ROE 개선 시 하방 지지와 1배 복귀 여력이 있습니다."
    elif pbr_val <= 2.5:
        pbr_str, pbr_badge = f"{pbr_val:.2f}배", _badge_html("보통·균형", "neutral")
        bps_note = f" (BPS {int(round(bps_val)):,}원·{bps_src})" if (market_data["is_kr"] and bps_val is not None) else ""
        pbr_guide = f"<b>보통·여력{bps_note}:</b> {sec_name} 내 무난한 자산가치 수준이며, 자본효율성(ROE) 개선 여부에 따라 추가 상승 여지가 열립니다."
    else:
        pbr_str, pbr_badge = f"{pbr_val:.2f}배", _badge_html("고PBR·프리미엄", "warn")
        bps_note = f" (BPS {int(round(bps_val)):,}원·{bps_src})" if (market_data["is_kr"] and bps_val is not None) else ""
        pbr_guide = f"<b>고평가·프리미엄{bps_note}:</b> {sec_name} 내 고ROE·브랜드 프리미엄이 반영된 높은 수준으로, 마진 방어력이 유지되어야 추가 상승이 가능합니다."

    z_val = tech["z_score"]
    z_badge = _badge_html("과매도·반등 후보", "pos") if z_val <= -1.5 else (_badge_html("단기 과열 경계", "neg") if z_val >= 1.5 else _badge_html("평균 회귀 구간", "neutral"))

    srsi_val = tech["stoch_rsi"]
    srsi_badge = _badge_html("침체·저점 탐색", "pos") if srsi_val <= 20 else (_badge_html("과열·속도 조절", "neg") if srsi_val >= 80 else _badge_html("중립·모멘텀 확인", "neutral"))

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>12M 선행 PER (추정){fper_badge}</div><div class='stat-tile-val'>{fper_str}</div><div class='stat-tile-sub'>출처: {fwd_per_src} · 추정 이익 대비 배수</div><div class='stat-tile-guide'>{fper_guide}</div></div>", unsafe_allow_html=True)
    with m2:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>PBR (주가순자산비율){pbr_badge}</div><div class='stat-tile-val'>{pbr_str}</div><div class='stat-tile-sub'>출처: {pbr_src} · 장부가치 대비 수준</div><div class='stat-tile-guide'>{pbr_guide}</div></div>", unsafe_allow_html=True)
    with m3:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>Z-Score (20일 종가){z_badge}</div><div class='stat-tile-val'>{z_val:+.2f}σ</div><div class='stat-tile-sub'>20일 평균 대비 표준편차 위치</div><div class='stat-tile-guide'><b>해석:</b> -1.5σ 이하는 과매도 반등 후보, +1.5σ 이상은 단기 과열·차익실현 압력 구간입니다.</div></div>", unsafe_allow_html=True)
    with m4:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>StochRSI (14, 3, 14){srsi_badge}</div><div class='stat-tile-val'>{srsi_val:.1f}</div><div class='stat-tile-sub'>0~100 모멘텀 과열/침체 지표</div><div class='stat-tile-guide'><b>해석:</b> 20 이하 침체권에서 반등 전환, 80 이상 과열권에서 상승 탄력 둔화를 점검합니다.</div></div>", unsafe_allow_html=True)

    st.write("")

    if usdkrw is None:
        fx_str, fx_badge = "-", _badge_html("조회 대기", "neutral")
    elif usdkrw >= 1400:
        fx_str, fx_badge = f"{usdkrw:,.2f}원", _badge_html("고환율 부담·수출 우위", "warn")
    elif usdkrw >= 1330:
        fx_str, fx_badge = f"{usdkrw:,.2f}원", _badge_html("중립·변동성 주시", "neutral")
    else:
        fx_str, fx_badge = f"{usdkrw:,.2f}원", _badge_html("환율 안정·수급 우호", "pos")

    gap20 = (market_data["price"] / market_data["ma20"] - 1) * 100
    ma20_badge = _badge_html("20일선 상회·지지", "pos") if gap20 >= 0 else _badge_html("20일선 하회·저항", "neg")

    gap60 = (market_data["price"] / market_data["ma60"] - 1) * 100
    ma60_badge = _badge_html("중기 상승 추세", "pos") if gap60 >= 0 else _badge_html("중기 조정·회복 필요", "neg")

    if market_data["is_kr"] and eps_val is not None:
        sub_val = f"{int(round(eps_val)):,}원"
        sub_lbl = "EPS (주당순이익)"
        sub_sub = f"출처: {eps_src} · 한 주당 순이익"
        sub_badge = _badge_html("이익 체력 확인", "neutral")
        div_note = f" / 배당수익률 {naver_fund['div_yield']:.2f}%" if naver_fund.get("div_yield") else ""
        sub_gd = f"<b>{sec_name} 내 위치·여력:</b> 한 주당 순이익 수준{div_note}으로, 이익 증가세 확인 시 {room_txt}."
    elif market_data.get("op_margin"):
        opm_pct = market_data["op_margin"] * 100
        sub_val = f"{opm_pct:.1f}%"
        sub_lbl = "영업이익률 (OPM)"
        sub_sub = "매출 대비 영업이익 비율"
        sub_badge = _badge_html("고수익·우량 마진", "pos") if opm_pct >= 15 else (_badge_html("보통 마진", "neutral") if opm_pct >= 5 else _badge_html("저마진·원가 압박", "warn"))
        sub_gd = f"<b>{sec_name} 내 위치·여력:</b> 매출 대비 영업이익률로, 마진 방어력이 강할수록 {room_txt}."
    else:
        high_pos_pct = (market_data["price"] / market_data["high_52w"] - 1) * 100 if market_data["high_52w"] else 0.0
        sub_val = f"{market_data['high_52w']:{fmt}}{unit}"
        sub_lbl = "52주 최고가"
        sub_sub = f"52주 범위 {market_data['low_52w']:{fmt}} ~ {market_data['high_52w']:{fmt}}"
        sub_badge = _badge_html("고점 근접·돌파/차익", "warn") if high_pos_pct >= -5 else _badge_html("연간 레인지 추적", "neutral")
        sub_gd = f"<b>{sec_name} 내 위치·여력:</b> 52주 고점 대비 {high_pos_pct:+.1f}% 위치(저점 {market_data['low_52w']:{fmt}}{unit})이며, {room_txt}."

    m5, m6, m7, m8 = st.columns(4)
    with m5:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>USD / KRW 환율{fx_badge}</div><div class='stat-tile-val'>{fx_str}</div><div class='stat-tile-sub'>외국인 수급·환차익 변수</div><div class='stat-tile-guide'><b>해석:</b> 원화 약세 시 외국인 수급 부담이 생길 수 있으나 수출주 원화 환산 매출에는 유리할 수 있습니다.</div></div>", unsafe_allow_html=True)
    with m6:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>20일 이평선 & 이격{ma20_badge}</div><div class='stat-tile-val'>{market_data['ma20']:{fmt}}{unit}</div><div class='stat-tile-sub'>현재가 이격도 {gap20:+.2f}%</div><div class='stat-tile-guide'><b>해석:</b> 단기(약 1개월) 추세선으로, 지지선 안착 여부와 단기 과열·눌림목 위치를 가늠합니다.</div></div>", unsafe_allow_html=True)
    with m7:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>60일 이평선 & 이격{ma60_badge}</div><div class='stat-tile-val'>{market_data['ma60']:{fmt}}{unit}</div><div class='stat-tile-sub'>현재가 이격도 {gap60:+.2f}%</div><div class='stat-tile-guide'><b>해석:</b> 중기(약 3개월) 추세선으로, 중기 방향성과 핵심 리스크 관리 기준선을 잡을 때 봅니다.</div></div>", unsafe_allow_html=True)
    with m8:
        st.markdown(f"<div class='stat-tile'><div class='stat-tile-lbl'>{sub_lbl}{sub_badge}</div><div class='stat-tile-val'>{sub_val}</div><div class='stat-tile-sub'>{sub_sub}</div><div class='stat-tile-guide'>{sub_gd}</div></div>", unsafe_allow_html=True)

    st.write("")
    st.plotly_chart(build_price_chart(market_data), width="stretch")

with tab5:
    nb = market_data["news_bundle"]
    pos_items = nb["pos"]
    neg_items = nb["neg"]

    st.markdown(
        f'<div class="news-verdict-box">'
        f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:6px;">'
        f'<strong style="font-size:1.0rem; color:#0f172a;">⚖️ 호재 vs 악재 주가 영향력 매칭 요약 (최근 {nb.get("window_days", 3)}일 이내 기사 기준)</strong>'
        f'<span class="tag-chip">{nb["dominant"]}</span>'
        f'</div>'
        f'<div style="font-size:0.92rem; color:#1e293b; line-height:1.58;">{nb["summary_line"]}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    def _render_news_cards(items: list[dict], is_pos: bool) -> str:
        if not items:
            return "<div class='news-item'>최근 며칠 사이 수집된 뉴스가 없습니다.</div>"
        blocks = []
        for idx, it in enumerate(items, start=1):
            ko_t = it.get("ko_title") or it.get("title") or ""
            orig_t = it.get("title") or ""
            src_t = it.get("source") or "News"
            dt_t = f" · {it['pub_date']}" if it.get("pub_date") else ""
            tr_badge = (
                "<span style='display:inline-block; background:#e0e7ff; color:#3730a3; "
                "font-size:0.68rem; font-weight:700; padding:1px 6px; border-radius:4px; margin-left:6px;'>해외·한글번역</span>"
                if (it.get("is_foreign") and ko_t != orig_t)
                else ""
            )
            fb_badge = (
                f"<span style='display:inline-block; background:#f1f5f9; color:#475569; "
                f"font-size:0.68rem; font-weight:600; padding:1px 6px; border-radius:4px; margin-left:6px;'>{it['fallback_tag']}</span>"
                if it.get("fallback_tag")
                else ""
            )
            orig_line = (
                f"<div class='news-item-orig'>원문({src_t}{dt_t}): {orig_t}</div>"
                if (it.get("is_foreign") and ko_t != orig_t)
                else f"<div class='news-item-orig'>출처: {src_t}{dt_t}</div>"
            )
            num_col = "#15803d" if is_pos else "#b91c1c"
            blocks.append(
                f"<div class='news-item'>"
                f"<div class='news-item-title'><span style='color:{num_col}; font-family:\"JetBrains Mono\", monospace;'>#{idx}</span> {ko_t}{tr_badge}{fb_badge}</div>"
                f"{orig_line}"
                f"</div>"
            )
        return "".join(blocks)

    n1, n2 = st.columns(2)
    with n1:
        pos_cards_html = _render_news_cards(pos_items, is_pos=True)
        st.markdown(
            f'<div class="thesis-pos" style="padding:18px 20px;">'
            f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">'
            f'<span style="font-weight:800; color:#15803d; font-size:1.0rem;">🟢 긍정적 뉴스 ({len(pos_items)}건)</span>'
            f'<span style="font-size:0.75rem; font-weight:700; color:#15803d;">호재·상승 모멘텀</span>'
            f'</div>'
            f'{pos_cards_html}'
            f'</div>',
            unsafe_allow_html=True,
        )
    with n2:
        neg_cards_html = _render_news_cards(neg_items, is_pos=False)
        st.markdown(
            f'<div class="thesis-neg" style="padding:18px 20px;">'
            f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">'
            f'<span style="font-weight:800; color:#b91c1c; font-size:1.0rem;">🔴 부정적 뉴스 ({len(neg_items)}건)</span>'
            f'<span style="font-size:0.75rem; font-weight:700; color:#b91c1c;">악재·경계 리스크</span>'
            f'</div>'
            f'{neg_cards_html}'
            f'</div>',
            unsafe_allow_html=True,
        )

with tab6:
    tech_hdr_html = (
        f'<div class="sub-card">'
        f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">'
        f'<div><span class="tag-chip">TECHNICAL LEVELS</span><strong style="font-size:1.05rem;">기술적 매수 · 매도 포인트 ({tech["signal_title"]})</strong></div>'
        f'<span class="tag-chip tag-gray">Z-Score {tech["z_score"]:+.2f} · StochRSI {tech["stoch_rsi"]:.1f}</span>'
        f'</div>'
        f'<div style="font-size:0.88rem; color:#475569;">{tech["signal_desc"]}</div>'
        f'</div>'
    )
    st.markdown(tech_hdr_html, unsafe_allow_html=True)

    t_b1, t_b2, t_b3, t_s1, t_s2, t_stop = st.columns(6)
    with t_b1:
        st.metric("1차 매수 (30%)", f"{tech['buy_1']:{fmt}}{unit}", "단기 지지/하단")
    with t_b2:
        st.metric("2차 매수 (35%)", f"{tech['buy_2']:{fmt}}{unit}", "20일선/밴드 하단")
    with t_b3:
        st.metric("3차 매수 (35%)", f"{tech['buy_3']:{fmt}}{unit}", "60일선/심층 지지")
    with t_s1:
        st.metric("1차 매도·익절", f"{tech['sell_1']:{fmt}}{unit}", "중심선/단기 저항")
    with t_s2:
        st.metric("2차 매도·익절", f"{tech['sell_2']:{fmt}}{unit}", "볼린저 상단 접근")
    with t_stop:
        st.metric("손절·관망 기준", f"{tech['stop_ref']:{fmt}}{unit}", "지지 이탈 시 점검")

    st.write("")
    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(
            f"<div class='thesis-pos' style='height:100%; padding:18px;'>"
            f"<div style='font-weight:800; color:#15803d; margin-bottom:8px;'>▲ 강세 시나리오 (BULL)</div>"
            f"<div style='font-size:0.9rem; line-height:1.6;'>20일선({market_data['ma20']:{fmt}}{unit}) 안착 및 1차 목표가({tech['sell_1']:{fmt}}{unit}) 돌파 시 2차 목표가({tech['sell_2']:{fmt}}{unit}) 및 볼린저 상단({tech['bb_upper']:{fmt}}{unit})까지 추세 확장 기대</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f"<div class='stat-tile' style='height:100%; background:#eff6ff; border-color:#bfdbfe; padding:18px;'>"
            f"<div style='font-weight:800; color:#1d4ed8; margin-bottom:8px;'>■ 기본 시나리오 (BASE)</div>"
            f"<div style='font-size:0.9rem; line-height:1.6; color:#0f172a;'>볼린저 하단({tech['bb_lower']:{fmt}}{unit})~상단({tech['bb_upper']:{fmt}}{unit}) 레인지 내 분할 매수·분할 익절 반복 및 거시/수급 지표 확인 대응</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            f"<div class='thesis-neg' style='height:100%; padding:18px;'>"
            f"<div style='font-weight:800; color:#b91c1c; margin-bottom:8px;'>▼ 약세 시나리오 (BEAR)</div>"
            f"<div style='font-size:0.9rem; line-height:1.6;'>손절·관망 기준({tech['stop_ref']:{fmt}}{unit}) 및 60일선({market_data['ma60']:{fmt}}{unit}) 하향 이탈 시 변동성 확대 가능성에 대비한 비중 축소</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
