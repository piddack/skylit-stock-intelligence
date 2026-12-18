from datetime import datetime
import math
import os
import re
import requests
import streamlit as st

from config import FOREIGN_IB_KEYWORDS, KST_TZ


def now_kst() -> datetime:
    return datetime.now(KST_TZ)


def get_secret_or_env(key_name: str) -> str:
    try:
        if key_name in st.secrets:
            val = str(st.secrets[key_name]).strip()
            if val:
                return val
    except Exception:
        pass
    return str(os.getenv(key_name, "")).strip()


def _get_query_param_admin() -> str:
    try:
        qp = st.query_params
        val = qp.get("admin", "")
        if isinstance(val, list):
            return str(val[0] if val else "").strip()
        return str(val or "").strip()
    except Exception:
        return ""


def _http_get(url: str, headers: dict | None = None, params: dict | None = None, timeout: float = 3.5):
    try:
        return requests.get(url, headers=headers, params=params, timeout=timeout)
    except Exception:
        return None


def _safe_json(resp):
    if resp is None or resp.status_code != 200:
        return None
    try:
        return resp.json()
    except Exception:
        return None


def _decode_kr_html(resp) -> str:
    if resp is None or resp.status_code != 200:
        return ""
    try:
        return resp.content.decode("euc-kr", errors="replace")
    except Exception:
        return ""


def _parse_num(val, signed: bool = False, positive_only: bool = False):
    if val is None or isinstance(val, bool):
        return None
    try:
        s = re.sub(r"[^0-9.\-]", "", str(val).replace(",", "").strip())
        if not s or s in (".", "-", "-."):
            return None
        f = float(s)
        if not math.isfinite(f):
            return None
        if positive_only or not signed:
            return f if f > 0 else None
        return f
    except Exception:
        return None


def _safe_float(v):
    return _parse_num(v, signed=False, positive_only=True)


def _safe_signed_float(v):
    return _parse_num(v, signed=True, positive_only=False)


def _is_valid_num(v) -> bool:
    return v is not None and not isinstance(v, bool) and math.isfinite(float(v))


def _fmt_num(val, suffix: str = "", fmt: str = ",.2f", integer: bool = False) -> str:
    if not _is_valid_num(val):
        return "-"
    fv = float(val)
    return f"{int(round(fv)):,}{suffix}" if integer else f"{fv:{fmt}}{suffix}"


def _normalize_ymd(raw_date: str) -> str:
    digits = re.sub(r"[^0-9]", "", str(raw_date or ""))
    if len(digits) == 6:
        return "20" + digits
    return digits[:8] if len(digits) >= 8 else ""


def _is_foreign_ib_name(name: str) -> bool:
    low = (name or "").lower()
    return any(k in low for k in FOREIGN_IB_KEYWORDS)


def _sanitize_url(raw_url: str) -> str:
    u = (raw_url or "").strip()
    return u if u.startswith(("http://", "https://")) else ""


def is_kr_market_closed(kst_dt: datetime, naver_fund: dict | None = None) -> bool:
    if kst_dt.weekday() >= 5:
        return True
    mins = kst_dt.hour * 60 + kst_dt.minute
    if mins < 540 or mins >= 930:
        return True
    st_txt = str((naver_fund or {}).get("market_status") or "").upper()
    return any(k in st_txt for k in ("CLOSE", "END", "AFTER"))
