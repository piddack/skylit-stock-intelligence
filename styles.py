import html
import inspect
import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def configure_page():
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


def _stat_tile_html(lbl: str, val: str, sub: str, guide: str = "", sm: bool = True) -> str:
    v_cls = "stat-tile-val-sm" if sm else "stat-tile-val"
    g_html = f"<div class='stat-tile-guide'>{guide}</div>" if guide else ""
    return (
        f"<div class='stat-tile'><div class='stat-tile-lbl'>{lbl}</div>"
        f"<div class='{v_cls}'>{val}</div><div class='stat-tile-sub'>{sub}</div>{g_html}</div>"
    )


def _base_bar_layout(height: int = 270, barmode: str | None = None) -> dict:
    kw = dict(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=12, r=12, t=28, b=12),
        height=height,
        dragmode="pan",
        xaxis=dict(showgrid=False, fixedrange=False),
        yaxis=dict(showgrid=True, gridcolor="#e2e8f0", fixedrange=False),
    )
    if barmode:
        kw["barmode"] = barmode
    return kw


def inject_styles():
    st.markdown(
        """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }
.stApp { background: linear-gradient(180deg, #f3f6fb 0%, #eef2f8 100%); color: #0f172a; }
[data-testid="stAppViewContainer"] .main .block-container,
.block-container {
    padding-top: 3.45rem !important;
    padding-bottom: 2rem !important;
}
[data-testid="stHeader"] {
    height: 3.25rem !important;
    background: transparent !important;
}
@media (max-width: 640px) {
  [data-testid="stAppViewContainer"] .main .block-container,
  .block-container {
      padding-top: 3.75rem !important;
  }
}
.top-nav { background: #0f172a; color: #f8fafc; border-radius: 14px; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin-top: 0; margin-bottom: 14px; box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12); }
.brand-title { font-size: 1.15rem; font-weight: 800; letter-spacing: -0.02em; color: #ffffff; }
.live-pill { background: rgba(16, 185, 129, 0.18); color: #34d399; border: 1px solid rgba(52, 211, 153, 0.4); font-size: 0.72rem; font-weight: 700; padding: 3px 9px; border-radius: 999px; }
.quant-nav-pill { background: rgba(99, 102, 241, 0.25); color: #c7d2fe; border: 1px solid rgba(129, 140, 248, 0.5); font-size: 0.72rem; font-weight: 800; padding: 3px 10px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.meta-group { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.meta-pill { background: rgba(255, 255, 255, 0.08); color: #cbd5e1; font-size: 0.78rem; padding: 5px 12px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.nq-pill-pos { background: rgba(239, 68, 68, 0.18); color: #fca5a5; border: 1px solid rgba(248, 113, 113, 0.4); font-size: 0.76rem; font-weight: 700; padding: 5px 11px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.nq-pill-neg { background: rgba(59, 130, 246, 0.18); color: #93c5fd; border: 1px solid rgba(96, 165, 250, 0.4); font-size: 0.76rem; font-weight: 700; padding: 5px 11px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.hero-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 18px; padding: 20px 22px; box-shadow: 0 6px 20px rgba(15, 23, 42, 0.05); height: 100%; }
.tag-chip { display: inline-block; font-size: 0.72rem; font-weight: 600; padding: 3px 8px; border-radius: 6px; background: #eef2ff; color: #4338ca; margin-right: 5px; margin-bottom: 4px; white-space: nowrap; }
.tag-quant { background: #0f172a; color: #e0e7ff; font-family: 'JetBrains Mono', monospace; font-size: 0.7rem; font-weight: 700; white-space: nowrap; }
.tag-gray { background: #f1f5f9; color: #475569; white-space: nowrap; }
.chart-meta-stack { display: flex; flex-direction: column; align-items: flex-end; gap: 4px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 7px 11px; font-size: 0.74rem; font-weight: 600; color: #334155; font-family: 'JetBrains Mono', monospace; line-height: 1.35; }
@media (max-width: 640px) {
  .chart-meta-stack { align-items: flex-start; width: 100%; font-size: 0.7rem; }
}
.tab-banner-title { font-size: 1.05rem; font-weight: 800; color: #0f172a; margin-top: 8px; line-height: 1.4; }
.stock-name { font-size: 1.75rem; font-weight: 800; color: #0f172a; margin: 8px 0 2px 0; letter-spacing: -0.03em; }
.stock-ticker { font-size: 0.9rem; color: #64748b; font-weight: 600; font-family: 'JetBrains Mono', monospace; margin-left: 6px; }
.price-row { display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: nowrap; gap: 10px; margin: 10px 0 4px 0; }
.price-main-group { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; padding-top: 2px; min-width: 0; }
.price-big { font-size: 1.95rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; letter-spacing: -0.03em; line-height: 1.08; white-space: nowrap; }
.ext-price-box { background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 12px; padding: 9px 12px; text-align: right; line-height: 1.32; min-width: 175px; max-width: 58%; flex: 0 0 auto; }
.ext-price-lbl { font-size: 0.72rem; font-weight: 700; color: #475569; letter-spacing: 0.01em; display: flex; align-items: center; justify-content: flex-end; gap: 5px; flex-wrap: wrap; }
.ext-price-val { font-size: 1.02rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; margin-top: 2px; }
.ext-price-sub { font-size: 0.7rem; font-weight: 600; color: #64748b; font-family: 'JetBrains Mono', monospace; margin-top: 2px; word-break: break-word; }
.ext-chg-pos { font-size: 0.74rem; font-weight: 700; color: #dc2626; font-family: 'JetBrains Mono', monospace; margin-left: 4px; }
.ext-chg-neg { font-size: 0.74rem; font-weight: 700; color: #2563eb; font-family: 'JetBrains Mono', monospace; margin-left: 4px; }
.frgn-buy { color: #dc2626 !important; }
.frgn-sell { color: #2563eb !important; }
.closed-badge { display: inline-block; background: #0f172a; color: #ffffff; font-size: 0.64rem; font-weight: 800; padding: 2px 7px; border-radius: 5px; letter-spacing: 0.02em; white-space: nowrap; vertical-align: middle; }
.live-dot-badge { display: inline-block; background: #dcfce7; color: #15803d; border: 1px solid #86efac; font-size: 0.64rem; font-weight: 800; padding: 2px 7px; border-radius: 5px; white-space: nowrap; vertical-align: middle; }
.chg-badge-pos { display: inline-block; background: #fee2e2; color: #dc2626; font-weight: 700; font-size: 0.84rem; padding: 3px 9px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; white-space: nowrap; }
.chg-badge-neg { display: inline-block; background: #dbeafe; color: #2563eb; font-weight: 700; font-size: 0.84rem; padding: 3px 9px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; white-space: nowrap; }
@media (max-width: 640px) {
  .hero-card { padding: 16px 15px; }
  .stock-name { font-size: 1.45rem; }
  .price-big { font-size: 1.55rem; }
  .chg-badge-pos, .chg-badge-neg { font-size: 0.75rem; padding: 3px 8px; }
  .ext-price-box { min-width: 158px; max-width: 55%; padding: 8px 10px; }
  .ext-price-lbl { font-size: 0.66rem; }
  .ext-price-val { font-size: 0.92rem; }
  .ext-price-sub { font-size: 0.64rem; }
}
.mini-score { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 9px 10px; }
.mini-score-top { display: flex; justify-content: space-between; font-size: 0.76rem; font-weight: 700; color: #334155; margin-bottom: 3px; }
.mini-score-sub { font-size: 0.66rem; color: #475569; font-family: 'JetBrains Mono', monospace; margin-bottom: 5px; display: flex; justify-content: space-between; gap: 4px; }
.contrib-pos { color: #15803d; font-weight: 800; }
.contrib-neg { color: #dc2626; font-weight: 800; }
.contrib-neu { color: #64748b; font-weight: 700; }
.mini-bar-bg { height: 5px; background: #e2e8f0; border-radius: 999px; overflow: hidden; }
.mini-bar-fill { height: 100%; background: #4f46e5; border-radius: 999px; }
.score-ring { width: 104px; height: 104px; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center; margin: 0 auto; }
.score-ring-inner { width: 82px; height: 82px; border-radius: 50%; background: #ffffff; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.stance-pill { background: #eef2ff; color: #4338ca; font-weight: 700; font-size: 0.78rem; padding: 5px 12px; border-radius: 999px; display: inline-block; margin-top: 10px; }
.quant-badge-box { background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px 8px; margin-top: 10px; font-size: 0.68rem; color: #334155; font-family: 'JetBrains Mono', monospace; line-height: 1.4; }
.thesis-pos { background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 12px; padding: 12px 14px; margin-bottom: 10px; }
.thesis-neg { background: #fef2f2; border: 1px solid #fecaca; border-radius: 12px; padding: 12px 14px; }
.conservative-box { background: #f8fafc; border: 1px solid #cbd5e1; border-left: 4px solid #334155; border-radius: 12px; padding: 12px 14px; margin-top: 10px; }
.quant-audit-card { background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); color: #f8fafc; border-radius: 16px; padding: 16px 20px; margin-bottom: 14px; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.10); }
.quant-audit-heading-main { font-size: 0.98rem; font-weight: 800; color: #ffffff; line-height: 1.35; }
.quant-audit-heading-sub { font-size: 0.84rem; font-weight: 700; color: #fb923c; margin-top: 2px; font-family: 'JetBrains Mono', monospace; }
.quant-audit-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 10px; margin-top: 12px; }
.quant-audit-item { background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(148, 163, 184, 0.25); border-radius: 10px; padding: 10px 12px; }
.quant-audit-title { font-size: 0.75rem; font-weight: 700; color: #a5b4fc; display: flex; justify-content: space-between; align-items: center; gap: 6px; }
.quant-audit-contrib { font-size: 0.7rem; font-family: 'JetBrains Mono', monospace; color: #e2e8f0; background: rgba(99, 102, 241, 0.25); border: 1px solid rgba(129, 140, 248, 0.35); border-radius: 6px; padding: 3px 7px; margin-top: 5px; display: flex; justify-content: space-between; }
.quant-audit-metric { font-size: 0.86rem; font-weight: 800; color: #ffffff; font-family: 'JetBrains Mono', monospace; margin: 5px 0 4px 0; }
.quant-audit-desc { font-size: 0.74rem; color: #cbd5e1; line-height: 1.42; }
.mid-long-card { background: #ffffff; border: 1px solid #c7d2fe; border-left: 5px solid #4f46e5; border-radius: 16px; padding: 16px 20px; margin-bottom: 14px; box-shadow: 0 4px 16px rgba(79, 70, 229, 0.06); }
.mid-long-header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
.mid-long-badge { background: #eef2ff; color: #3730a3; border: 1px solid #c7d2fe; font-size: 0.72rem; font-weight: 800; padding: 3px 10px; border-radius: 999px; }
.mid-long-tag { background: #0f172a; color: #f8fafc; font-size: 0.72rem; font-weight: 700; padding: 3px 10px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; }
.mid-long-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin-top: 10px; }
.mid-long-box { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px 14px; }
.mid-long-box-title { font-size: 0.78rem; font-weight: 800; color: #1e293b; margin-bottom: 5px; }
.mid-long-box-body { font-size: 0.83rem; color: #334155; line-height: 1.52; }
button[data-baseweb="tab"] { color: #1e293b !important; background-color: #f8fafc !important; border: 1px solid #cbd5e1 !important; opacity: 1 !important; font-weight: 700 !important; font-size: 0.84rem !important; padding: 9px 10px !important; border-radius: 10px !important; }
button[data-baseweb="tab"] *, button[data-baseweb="tab"] p, button[data-baseweb="tab"] span { color: #1e293b !important; opacity: 1 !important; }
[data-baseweb="tab-list"] { flex-wrap: wrap !important; gap: 6px !important; }
button[data-baseweb="tab"][aria-selected="true"] { background-color: #4f46e5 !important; border-color: #4f46e5 !important; color: #ffffff !important; }
button[data-baseweb="tab"][aria-selected="true"] *, button[data-baseweb="tab"][aria-selected="true"] p, button[data-baseweb="tab"][aria-selected="true"] span { color: #ffffff !important; }
.sub-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 16px 20px; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04); margin-bottom: 14px; }
.pick5-card { background: #ffffff; border: 1px solid #cbd5e1; border-left: 5px solid #0f172a; border-radius: 14px; padding: 14px 18px; margin-bottom: 14px; box-shadow: 0 3px 12px rgba(15, 23, 42, 0.04); }
.pick5-title { font-size: 0.96rem; font-weight: 800; color: #0f172a; margin-bottom: 8px; }
.pick5-list { margin: 0; padding-left: 18px; font-size: 0.84rem; color: #1e293b; line-height: 1.55; }
.pick5-list li { margin-bottom: 4px; }
.stat-tile { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 14px 16px; height: 100%; }
.stat-tile-lbl { font-size: 0.76rem; color: #64748b; font-weight: 600; }
.stat-tile-val-sm { font-size: 1.02rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; margin-top: 4px; }
.stat-tile-sub { font-size: 0.78rem; color: #475569; margin-top: 4px; }
.stat-tile-guide { font-size: 0.8rem; color: #334155; background: #ffffff; border-top: 1px dashed #cbd5e1; padding-top: 8px; margin-top: 10px; line-height: 1.5; }
.tech-target-card { border-radius: 12px; padding: 11px 12px; height: 100%; border: 1px solid #e2e8f0; background: #ffffff; }
.tech-card-buy { background: #f0fdf4; border: 1px solid #86efac; border-top: 4px solid #15803d; }
.tech-card-buy .tech-target-lbl { color: #166534; }
.tech-card-buy .tech-target-val { color: #15803d; }
.tech-card-buy .tech-target-sub { color: #14532d; }
.tech-card-sell { background: #eff6ff; border: 1px solid #93c5fd; border-top: 4px solid #1d4ed8; }
.tech-card-sell .tech-target-lbl { color: #1e40af; }
.tech-card-sell .tech-target-val { color: #1d4ed8; }
.tech-card-sell .tech-target-sub { color: #1e3a8a; }
.tech-card-stop { background: #fef2f2; border: 1px solid #fca5a5; border-top: 4px solid #b91c1c; }
.tech-card-stop .tech-target-lbl { color: #991b1b; }
.tech-card-stop .tech-target-val { color: #b91c1c; }
.tech-card-stop .tech-target-sub { color: #7f1d1d; }
.tech-target-lbl { font-size: 0.73rem; font-weight: 800; color: #64748b; }
.tech-target-val { font-size: 1.02rem; font-weight: 800; color: #0f172a; font-family: 'JetBrains Mono', monospace; margin-top: 4px; }
.tech-target-sub { font-size: 0.72rem; color: #475569; margin-top: 3px; font-weight: 600; }
.news-item { background: #ffffff; border: 1px solid rgba(15, 23, 42, 0.08); border-radius: 10px; padding: 10px 12px; margin-bottom: 9px; line-height: 1.48; transition: border-color 0.15s ease, box-shadow 0.15s ease; }
.news-item:hover { border-color: #818cf8; box-shadow: 0 3px 10px rgba(79, 70, 229, 0.08); }
.news-item-title { font-size: 0.89rem; font-weight: 700; color: #0f172a; }
.news-link { color: #0f172a; text-decoration: none; border-bottom: 1px solid transparent; transition: color 0.15s ease, border-color 0.15s ease; }
.news-link:hover { color: #4338ca; border-bottom-color: #4338ca; }
.news-ext-pill { display: inline-block; background: #f1f5f9; color: #4338ca; border: 1px solid #cbd5e1; font-size: 0.66rem; font-weight: 700; padding: 1px 6px; border-radius: 4px; margin-left: 6px; text-decoration: none; vertical-align: middle; }
.news-ext-pill:hover { background: #eef2ff; border-color: #818cf8; }
.news-item-orig { font-size: 0.76rem; color: #64748b; margin-top: 3px; }
.news-verdict-box { background: linear-gradient(135deg, #f8fafc 0%, #eef2ff 100%); border: 1px solid #c7d2fe; border-left: 5px solid #4f46e5; border-radius: 14px; padding: 14px 18px; margin-bottom: 14px; }
.rec-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 14px 16px; margin-bottom: 10px; box-shadow: 0 3px 10px rgba(15, 23, 42, 0.03); }
.rec-card-long { border-left: 5px solid #4f46e5; }
.rec-card-mid { border-left: 5px solid #0284c7; }
.rec-card-blend { border-left: 5px solid #0f766e; }
.rec-rank-pill { background: #0f172a; color: #ffffff; font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; font-weight: 800; padding: 2px 8px; border-radius: 6px; margin-right: 6px; }
.rec-score-pill { background: #eef2ff; color: #4338ca; font-family: 'JetBrains Mono', monospace; font-size: 0.75rem; font-weight: 800; padding: 2px 9px; border-radius: 999px; }
.rec-metrics { font-size: 0.76rem; color: #475569; font-family: 'JetBrains Mono', monospace; margin: 6px 0; }
.rec-reason { font-size: 0.84rem; color: #1e293b; line-height: 1.48; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 8px 11px; }
.acct-card { background: #ffffff; border: 1px solid #e2e8f0; border-top: 4px solid #4f46e5; border-radius: 14px; padding: 14px 16px; margin-bottom: 12px; box-shadow: 0 3px 10px rgba(15, 23, 42, 0.04); }
.acct-badge { display: inline-block; background: #eef2ff; color: #3730a3; font-size: 0.72rem; font-weight: 800; padding: 2px 8px; border-radius: 6px; margin-bottom: 6px; }
.div-top-card { background: #ffffff; border: 1px solid #e2e8f0; border-left: 5px solid #059669; border-radius: 14px; padding: 14px 16px; margin-bottom: 10px; box-shadow: 0 3px 10px rgba(15, 23, 42, 0.03); }
.tr-top-card { background: #ffffff; border: 1px solid #e2e8f0; border-left: 5px solid #4f46e5; border-radius: 14px; padding: 14px 16px; margin-bottom: 10px; box-shadow: 0 3px 10px rgba(15, 23, 42, 0.03); }
.div-rate-pill { background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; font-weight: 800; padding: 2px 9px; border-radius: 999px; }
.tr-rate-pill { background: #eef2ff; color: #3730a3; border: 1px solid #c7d2fe; font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; font-weight: 800; padding: 2px 9px; border-radius: 999px; }
/* SKYLIT_KR_BOX_FIX */
.sub-card, .stat-tile, .pick5-card, .mid-long-box, .mid-long-grid, .mid-long-box-body,
.acct-card, .div-top-card, .tr-top-card {
    font-family: 'Pretendard', 'Noto Sans KR', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    letter-spacing: -0.01em !important;
    word-break: keep-all;
    overflow-wrap: break-word;
}
.sub-card *, .stat-tile *, .pick5-card *, .mid-long-box *,
.acct-card *, .div-top-card *, .tr-top-card * {
    letter-spacing: normal !important;
    line-height: 1.45;
}
.acct-badge, .mid-long-badge, .mid-long-tag, .div-rate-pill, .tr-rate-pill {
    white-space: nowrap;
}
/* SKYLIT_HYBRID_EXECUTIVE_V1 */
:root {
    --exec-sans: "Pretendard", "Noto Sans KR", -apple-system, BlinkMacSystemFont, "Malgun Gothic", sans-serif;
    --exec-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
    --exec-bg: #f4f6f9;
    --exec-surface: #ffffff;
    --exec-ink: #0f172a;
    --exec-muted: #64748b;
    --exec-line: #e2e8f0;
    --exec-dark-bg: #0b101b;
    --exec-dark-surface: #111827;
    --exec-dark-line: rgba(148, 163, 184, 0.22);
    --exec-accent: #4f46e5;
    --exec-pos: #059669;
    --exec-neg: #e11d48;
}

.stApp,
[data-testid="stAppViewContainer"] {
    background: var(--exec-bg) !important;
    color: var(--exec-ink) !important;
    font-family: var(--exec-sans) !important;
}

[data-testid="stAppViewContainer"] div:not(pre):not(code):not([data-testid="stCodeBlock"]),
[data-testid="stAppViewContainer"] span:not(code),
[data-testid="stAppViewContainer"] p:not(code) {
    font-family: var(--exec-sans) !important;
}

/* 숫자 세로 정렬(가격, 수익률, 점수, ATR) */
[data-testid="stMetricValue"],
[data-testid="stMetricDelta"],
.mono,
.stat-tile-val-sm,
.div-rate-pill,
.tr-rate-pill {
    font-family: var(--exec-mono) !important;
    font-variant-numeric: tabular-nums !important;
}

/* 메인 카드: 과한 그림자 대신 얇은 헤어라인 + 넉넉한 호흡 */
.sub-card,
.acct-card,
.div-top-card,
.tr-top-card {
    background: var(--exec-surface) !important;
    border: 1px solid var(--exec-line) !important;
    border-radius: 14px !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
    padding: 18px 20px !important;
    word-break: keep-all !important;
    overflow-wrap: break-word !important;
}

.stat-tile {
    background: #f8fafc !important;
    border: 1px solid var(--exec-line) !important;
    border-radius: 12px !important;
    padding: 14px 16px !important;
    word-break: keep-all !important;
    overflow-wrap: break-word !important;
}

.pick5-card {
    background: var(--exec-surface) !important;
    border: 1px solid var(--exec-line) !important;
    border-left: 4px solid var(--exec-accent) !important;
    border-radius: 12px !important;
    padding: 16px 18px !important;
}

/* 다크 팩터/터미널 영역 대비 강화 */
.mid-long-box,
.mid-long-grid {
    background: var(--exec-dark-surface) !important;
    border-color: var(--exec-dark-line) !important;
    color: #e2e8f0 !important;
    word-break: keep-all !important;
    overflow-wrap: break-word !important;
}

/* 탭 네비게이션: 세그먼트형으로 정리 */
[data-baseweb="tab-list"] {
    gap: 6px !important;
    flex-wrap: wrap !important;
    border-bottom: 1px solid var(--exec-line) !important;
    padding-bottom: 6px !important;
}

button[data-baseweb="tab"] {
    background: var(--exec-surface) !important;
    color: #334155 !important;
    border: 1px solid var(--exec-line) !important;
    border-radius: 9px !important;
    padding: 8px 12px !important;
    font-weight: 600 !important;
    font-size: 0.84rem !important;
    opacity: 1 !important;
}

button[data-baseweb="tab"][aria-selected="true"] {
    background: var(--exec-dark-bg) !important;
    color: #f8fafc !important;
    border-color: var(--exec-dark-bg) !important;
}

button[data-baseweb="tab"][aria-selected="true"] * {
    color: #f8fafc !important;
}

/* 모바일(<= 768px) 여백 및 오버플로우 방지 */
@media (max-width: 768px) {
    .block-container {
        padding-left: 0.85rem !important;
        padding-right: 0.85rem !important;
    }
    .sub-card, .acct-card, .pick5-card {
        padding: 14px 14px !important;
        border-radius: 12px !important;
    }
    button[data-baseweb="tab"] {
        font-size: 0.78rem !important;
        padding: 6px 9px !important;
    }
}
/* SKYLIT_HERO_GRID_FIX */
.hero-card {
    border-radius: 14px !important;
    padding: 14px 12px !important;
    min-width: 0 !important;
}
.hero-card * {
    word-break: keep-all !important;
    overflow-wrap: break-word !important;
}
[data-testid="stHorizontalBlock"] > div {
    min-width: 0 !important;
}
/* SKYLIT_MID_LONG_LIGHT_FIX */
.mid-long-grid {
    background: transparent !important;
    border: none !important;
    gap: 12px !important;
}
.mid-long-box {
    background: #f8fafc !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 10px !important;
    color: #1e293b !important;
    padding: 14px 16px !important;
}
.mid-long-box * {
    color: #1e293b !important;
}
.mid-long-box strong,
.mid-long-box b,
.mid-long-box .title {
    color: #0f172a !important;
}
/* SKYLIT_MOBILE_STACK_FIX */
@media (max-width: 768px) {
    html, body, .stApp, [data-testid="stAppViewContainer"] {
        max-width: 100vw !important;
        overflow-x: hidden !important;
    }
    [data-testid="stHorizontalBlock"] {
        flex-direction: column !important;
        gap: 10px !important;
        width: 100% !important;
    }
    [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        width: 100% !important;
        flex: 1 1 100% !important;
        min-width: 100% !important;
    }
    /* 4열 미니 팩터 카드는 모바일에서 2x2 그리드로 전환 */
    .mini-factor-grid,
    [data-testid="stHorizontalBlock"]:has(.stat-tile) {
        display: grid !important;
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
        gap: 8px !important;
    }
    [data-testid="stHorizontalBlock"]:has(.stat-tile) > [data-testid="column"] {
        min-width: 0 !important;
        width: 100% !important;
    }
    /* 중장기 3열 박스도 모바일에서 1열 */
    .mid-long-grid {
        display: grid !important;
        grid-template-columns: 1fr !important;
        gap: 10px !important;
    }
    /* 상단 헤더 배지·메타 줄바꿈 */
    .exec-header-bar, .hero-meta-row {
        flex-wrap: wrap !important;
        gap: 6px !important;
    }
    .sub-card, .acct-card, .pick5-card, .hero-card, .mid-long-box {
        width: 100% !important;
        max-width: 100% !important;
        padding: 12px 14px !important;
        box-sizing: border-box !important;
    }
    .sub-card *, .stat-tile *, .mid-long-box *, .hero-card * {
        word-break: keep-all !important;
        overflow-wrap: break-word !important;
        white-space: normal !important;
    }
    .stButton > button {
        width: 100% !important;
        min-height: 42px !important;
    }
}
/* SKYLIT_MOBILE_V3_HARDFIX */
@media (max-width: 768px) {
    /* 1. 버튼 텍스트 잘림 방지 */
    .stButton > button,
    .stButton > button * {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
        line-height: 1.25 !important;
    }

    /* 2. 히어로 카드 내부 가로 겹침(가격 + 집계대기) 세로 분리 */
    .sub-card [style*="display:flex"],
    .sub-card [style*="display: flex"],
    .hero-card [style*="display:flex"],
    .hero-card [style*="display: flex"] {
        flex-wrap: wrap !important;
        gap: 8px !important;
        position: static !important;
    }
    .sub-card [style*="position:absolute"],
    .sub-card [style*="position: absolute"] {
        position: static !important;
        margin-top: 8px !important;
        width: 100% !important;
    }

    /* 3. stat-tile(4개 미니 팩터) 초슬림 세로 쪼개짐 방지 -> 2열 그리드 강제 */
    [data-testid="stHorizontalBlock"] {
        display: flex !important;
        flex-direction: column !important;
        width: 100% !important;
        max-width: 100% !important;
    }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
    [data-testid="stHorizontalBlock"] > div {
        width: 100% !important;
        max-width: 100% !important;
        min-width: 0 !important;
        flex: 0 0 auto !important;
    }

    /* stat-tile이 들어간 행은 2열로 배치 */
    [data-testid="stHorizontalBlock"]:has(.stat-tile) {
        display: grid !important;
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
        gap: 8px !important;
    }
    .stat-tile {
        width: 100% !important;
        min-width: 0 !important;
        padding: 10px 12px !important;
        box-sizing: border-box !important;
    }
    .stat-tile * {
        white-space: normal !important;
        word-break: keep-all !important;
        overflow-wrap: break-word !important;
        font-size: 0.78rem !important;
        line-height: 1.35 !important;
    }
}
/* SKYLIT_EXEC_V3_1_2_PALETTE_HERO */
:root {
    --exec-accent: #3b5bdb;
    --exec-accent-soft: rgba(59, 91, 219, 0.10);
    --exec-ink: #0f172a;
    --exec-muted: #64748b;
    --exec-line: #e2e8f0;
    --exec-pos: #0f766e;
    --exec-neg: #be123c;
}

/* 1. 브랜드 1색 통일: 조회/액션 버튼은 딥네이비 또는 인디고로 고정 */
.stButton > button,
.stButton > button[kind="primary"],
.stButton > button[kind="secondary"],
button[data-testid="baseButton-primary"],
button[data-testid="baseButton-secondary"] {
    background: #0f172a !important;
    color: #f8fafc !important;
    border: 1px solid #1e293b !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    transition: background-color 120ms ease, border-color 120ms ease !important;
}
.stButton > button:hover,
button[data-testid="baseButton-primary"]:hover {
    background: var(--exec-accent) !important;
    border-color: var(--exec-accent) !important;
}

/* 과한 칩/배지 색감 차분하게 정리 */
.hero-meta-row .badge,
.hero-meta-row [class*="badge"],
.sub-card [class*="pill"] {
    background: #f1f5f9 !important;
    color: #334155 !important;
    border: 1px solid #cbd5e1 !important;
}

/* 2. 히어로 스캔 3초: '집계 대기'를 독립 박스 대신 캡션형으로 다운그레이드 */
.hero-status-caption,
.wait-badge,
[data-testid="stMarkdownContainer"] .집계대기 {
    display: inline-flex !important;
    align-items: center !important;
    gap: 6px !important;
    padding: 3px 8px !important;
    border-radius: 6px !important;
    background: #f8fafc !important;
    border: 1px solid #e2e8f0 !important;
    color: #64748b !important;
    font-size: 0.74rem !important;
    font-weight: 500 !important;
    box-shadow: none !important;
    position: static !important;
}

/* 카드 hover 시 보더 명도만 미세 반응 */
.sub-card,
.acct-card,
.pick5-card,
.stat-tile {
    transition: border-color 120ms ease, background-color 120ms ease !important;
}
.sub-card:hover,
.pick5-card:hover {
    border-color: #cbd5e1 !important;
}
/* SKYLIT_EXEC_V3_3_4_5_POLISH */
/* 3. 차트 & 테이블 크롬 다이어트 */
[data-testid="stPlotlyChart"] {
    border: 1px solid var(--exec-line) !important;
    border-radius: 14px !important;
    background: #ffffff !important;
    padding: 8px 10px 4px 10px !important;
    overflow: hidden !important;
}
[data-testid="stPlotlyChart"] .modebar-container {
    opacity: 0.25;
    transition: opacity 140ms ease;
}
[data-testid="stPlotlyChart"]:hover .modebar-container {
    opacity: 0.9;
}
[data-testid="stDataFrame"] th,
[data-testid="stDataFrame"] td,
.stTable th,
.stTable td {
    border-right: none !important;
    font-variant-numeric: tabular-nums !important;
}

/* 5. 마이크로 인터랙션 & CLS 방지 스켈레톤 */
@keyframes skylitPulse {
    0% { background-position: 200% 0; }
    100% { background-position: -200% 0; }
}
.skylit-skeleton {
    border-radius: 12px;
    background: linear-gradient(90deg, #eef2f6 25%, #f8fafc 50%, #eef2f6 75%);
    background-size: 200% 100%;
    animation: skylitPulse 1.3s ease-in-out infinite;
    min-height: 120px;
}
[data-testid="stVerticalBlockBorderWrapper"] > div,
.sub-card,
.pick5-card,
.stat-tile {
    will-change: border-color;
}
/* SKYLIT_TOGGLE_ALIGNMENT_FIX */
/* st.toggle 스위치 노브 위치·히트박스 보호 */
[data-testid="stToggle"],
[data-testid="stToggle"] > label,
[data-testid="stToggle"] label[data-baseweb="checkbox"] {
    display: inline-flex !important;
    align-items: center !important;
    gap: 10px !important;
    width: auto !important;
    max-width: fit-content !important;
    cursor: pointer !important;
    user-select: none !important;
}

[data-testid="stToggle"] [role="switch"],
[data-testid="stToggle"] input[type="checkbox"] {
    flex: 0 0 auto !important;
    margin: 0 !important;
    position: relative !important;
}

/* 켜짐(aria-checked="true") 트랙 색상을 브랜드 1색(인디고/슬레이트)으로 통일 */
[data-testid="stToggle"] [aria-checked="true"] > div:first-child,
[data-testid="stToggle"] input:checked + div {
    background-color: #3b5bdb !important;
    border-color: #3b5bdb !important;
}

/* 노브(thumb)가 버튼 CSS의 width/transform 영향을 받지 않도록 격리 */
[data-testid="stToggle"] [role="switch"] > div,
[data-testid="stToggle"] [role="switch"] span {
    box-sizing: border-box !important;
}
/* SKYLIT_TOGGLE_BOX_V1 */
[data-testid="stToggle"] {
    background: #ffffff !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 999px !important;
    padding: 5px 12px !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05) !important;
    width: fit-content !important;
    margin-left: auto !important;
}
[data-testid="stToggle"] > label {
    margin: 0 !important;
    padding: 0 !important;
    gap: 8px !important;
    align-items: center !important;
    white-space: nowrap !important;
}
[data-testid="stToggle"] p {
    font-size: 0.82rem !important;
    font-weight: 700 !important;
    color: #0f172a !important;
    margin: 0 !important;
}
/* SKYLIT_TAB_STRIP_V2 */
div[data-testid="stHorizontalBlock"]:has(button[kind="secondary"][data-testid^="stBaseButton"], button[kind="primary"][data-testid^="stBaseButton"]) {
    gap: 6px !important;
    border-bottom: 1px solid #cbd5e1 !important;
    padding-bottom: 0 !important;
    margin-bottom: 14px !important;
    flex-wrap: nowrap !important;
    overflow-x: auto !important;
}
div[data-testid="stHorizontalBlock"] button[data-testid^="stBaseButton"] {
    border-radius: 8px 8px 0 0 !important;
    border: 1px solid transparent !important;
    border-bottom: 2px solid transparent !important;
    padding: 8px 12px !important;
    min-height: 38px !important;
    font-size: 0.83rem !important;
    font-weight: 600 !important;
    white-space: nowrap !important;
    box-shadow: none !important;
}
div[data-testid="stHorizontalBlock"] button[kind="secondary"][data-testid^="stBaseButton"] {
    background: transparent !important;
    color: #475569 !important;
}
div[data-testid="stHorizontalBlock"] button[kind="secondary"][data-testid^="stBaseButton"]:hover {
    background: #f8fafc !important;
    color: #0f172a !important;
    border-color: #e2e8f0 #e2e8f0 #cbd5e1 !important;
}
div[data-testid="stHorizontalBlock"] button[kind="primary"][data-testid^="stBaseButton"] {
    background: #ffffff !important;
    color: #0f172a !important;
    border-color: #cbd5e1 #cbd5e1 #ffffff !important;
    border-bottom: 2px solid #0f172a !important;
    margin-bottom: -1px !important;
}
/* SKYLIT_TAB_ROW_SCROLL_V4 */
div[data-testid="stHorizontalBlock"]:has(button[data-testid^="stBaseButton"]),
div[data-testid="stHorizontalBlock"]:has(button[data-testid^="stBaseButton"][kind]) {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    overflow-x: auto !important;
    overflow-y: hidden !important;
    gap: 6px !important;
    scrollbar-width: thin !important;
    -webkit-overflow-scrolling: touch !important;
}
div[data-testid="stHorizontalBlock"] > div:is([data-testid="column"], [data-testid="stColumn"]) {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: fit-content !important;
}
div[data-testid="stHorizontalBlock"] button[data-testid^="stBaseButton"] {
    width: auto !important;
    min-width: fit-content !important;
    white-space: nowrap !important;
    padding: 6px 12px !important;
    border-radius: 8px 8px 0 0 !important;
}
/* SKYLIT_TAB_STRIP_V5 */
div[data-testid="stHorizontalBlock"]:has(button[data-testid^="stBaseButton"]) {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    overflow-x: auto !important;
    overflow-y: hidden !important;
    gap: 3px !important;
    padding: 4px 4px 0 4px !important;
    background: #e2e8f0 !important;
    border-radius: 10px 10px 0 0 !important;
    border-bottom: 1px solid #cbd5e1 !important;
    width: 100% !important;
    max-width: 100% !important;
}
div[data-testid="stHorizontalBlock"]:has(button[data-testid^="stBaseButton"]) > div:is([data-testid="column"], [data-testid="stColumn"]) {
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: fit-content !important;
    padding: 0 !important;
}
div[data-testid="stHorizontalBlock"]:has(button[data-testid^="stBaseButton"]) button[data-testid^="stBaseButton"] {
    width: 100% !important;
    min-width: fit-content !important;
    white-space: nowrap !important;
    padding: 7px 10px !important;
    font-size: 0.8rem !important;
    font-weight: 600 !important;
    border-radius: 8px 8px 0 0 !important;
    border: 1px solid #cbd5e1 !important;
    border-bottom: none !important;
    box-shadow: none !important;
}
/* 홀수/짝수 교대 색 (회색 / 흰색 계열) */
div[data-testid="stHorizontalBlock"]:has(button[data-testid^="stBaseButton"]) > div:is([data-testid="column"], [data-testid="stColumn"]):nth-child(odd) button[kind="secondary"] {
    background: #f1f5f9 !important;
    color: #334155 !important;
}
div[data-testid="stHorizontalBlock"]:has(button[data-testid^="stBaseButton"]) > div:is([data-testid="column"], [data-testid="stColumn"]):nth-child(even) button[kind="secondary"] {
    background: #ffffff !important;
    color: #334155 !important;
}
div[data-testid="stHorizontalBlock"]:has(button[data-testid^="stBaseButton"]) button[kind="primary"] {
    background: #0f172a !important;
    color: #ffffff !important;
    border-color: #0f172a !important;
}
</style>
""",
        unsafe_allow_html=True,
    )


APP_CSS = ""
