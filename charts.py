import math
import pandas as pd
import plotly.graph_objects as go

from styles import _base_bar_layout


def build_price_chart(data: dict, chart_height: int = 340, show_trade_lines: bool = True) -> go.Figure:
    hist, tech = data["hist"], data["tech"]
    fmt = ",.0f" if data["currency"] == "KRW" else ",.2f"
    unit = "원" if data["currency"] == "KRW" else f" {data['currency']}"
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hist.index, y=tech["bb_upper_s"], name="볼린저 상단(+2σ)", line=dict(color="rgba(148,163,184,0.55)", width=1.1, dash="dot"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=hist.index, y=tech["bb_lower_s"], name="볼린저 하단(-2σ)", line=dict(color="rgba(148,163,184,0.55)", width=1.1, dash="dot"), fill="tonexty", fillcolor="rgba(148,163,184,0.10)", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=hist.index, y=hist["Close"], name="종가(일간)", line=dict(color="#4f46e5", width=2.5), hovertemplate="%{x|%Y-%m-%d}<br>종가: %{y:" + fmt + "}" + unit + "<extra></extra>"))
    fig.add_trace(go.Scatter(x=hist.index, y=data["ma20_series"], name="20일선", line=dict(color="#f59e0b", width=1.6, dash="dash")))
    fig.add_trace(go.Scatter(x=hist.index, y=data["ma60_series"], name="60일선", line=dict(color="#10b981", width=1.6, dash="dashdot")))
    if show_trade_lines:
        for val, col, lbl, pos in [
            (tech["sell_1"], "#1d4ed8", f"1차 익절 {tech['sell_1']:{fmt}}", "top right"),
            (tech["buy_1"], "#15803d", f"1차 매수 {tech['buy_1']:{fmt}}", "bottom right"),
            (tech["stop_ref"], "#b91c1c", f"손절·관망 {tech['stop_ref']:{fmt}}", "bottom left"),
        ]:
            fig.add_hline(y=val, line_dash="dot", line_color=col, line_width=1.3, annotation_text=lbl, annotation_position=pos, annotation_font=dict(size=10, color=col))
    fig.update_layout(
        **_base_bar_layout(height=chart_height),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hovermode="x unified",
    )
    return fig


def build_vix_chart(vix_series: pd.Series) -> go.Figure:
    fig = go.Figure()
    if vix_series is not None and not vix_series.empty:
        fig.add_trace(go.Scatter(x=vix_series.index, y=vix_series, name="CBOE VIX", line=dict(color="#dc2626", width=2.4), fill="tozeroy", fillcolor="rgba(220,38,38,0.08)"))
        fig.add_trace(go.Scatter(x=vix_series.index, y=vix_series.rolling(20, min_periods=1).mean(), name="VIX 20일선", line=dict(color="#4f46e5", width=1.5, dash="dash")))
        fig.add_hline(y=20, line_dash="dot", line_color="#d97706", annotation_text="경계(20)", annotation_position="top left")
        fig.add_hline(y=30, line_dash="dot", line_color="#991b1b", annotation_text="공포(30)", annotation_position="top left")
    fig.update_layout(
        **_base_bar_layout(height=320),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hovermode="x unified",
    )
    return fig


def build_cnn_fear_greed_html(fg: dict) -> str:
    sc = int(fg.get("score", 50))
    rating = str(fg.get("rating", "NEUTRAL")).upper()
    col = fg.get("color", "#475569")
    cx, cy, r = 190.0, 168.0, 122.0
    p_xy = lambda s: (
        cx + r * math.cos(math.radians(180.0 - (max(0.0, min(100.0, s)) / 100.0) * 180.0)),
        cy - r * math.sin(math.radians(180.0 - (max(0.0, min(100.0, s)) / 100.0) * 180.0)),
    )
    segs = []
    for a, b, c in [(0.0, 24.4, "#ef4444"), (25.6, 44.4, "#f97316"), (45.6, 54.4, "#cbd5e1"), (55.6, 74.4, "#84cc16"), (75.6, 100.0, "#22c55e")]:
        x0, y0 = p_xy(a)
        x1, y1 = p_xy(b)
        boost = " filter='drop-shadow(0px 2px 5px rgba(15,23,42,0.22))'" if ((a <= sc <= b + 1.0) or (a - 1.0 <= sc <= b)) else ""
        segs.append(f"<path d='M {x0:.2f} {y0:.2f} A {r:.2f} {r:.2f} 0 0 1 {x1:.2f} {y1:.2f}' fill='none' stroke='{c}' stroke-width='26'{boost}/>")
    nx, ny = cx + (r - 12.0) * math.cos(math.radians(180.0 - sc * 1.8)), cy - (r - 12.0) * math.sin(math.radians(180.0 - sc * 1.8))
    ticks = "".join(
        f"<text x='{cx + (r + 24.0) * math.cos(math.radians(180.0 - tv * 1.8)):.1f}' y='{cy - (r + 24.0) * math.sin(math.radians(180.0 - tv * 1.8)) + 4:.1f}' text-anchor='middle' font-size='11' font-weight='700' fill='#64748b'>{tv}</text>"
        for tv in [0, 25, 50, 75, 100]
    )
    return (
        f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-radius:14px; padding:14px 16px; text-align:center;">'
        f'<div style="display:flex; justify-content:space-between; align-items:center;"><span style="font-size:0.9rem; font-weight:800; color:#0f172a;">CNN Fear &amp; Greed Index</span>'
        f'<span style="font-size:0.72rem; font-weight:700; color:#4f46e5; background:#eef2ff; padding:2px 8px; border-radius:999px;">{fg.get("source", "CNN Business")}</span></div>'
        f'<div style="margin-top:6px; font-size:0.78rem; font-weight:700; color:#64748b;">{rating}</div>'
        f'<div style="font-size:2.05rem; font-weight:800; color:#0f172a; line-height:1.1; font-family:\'JetBrains Mono\', monospace; margin:2px 0 4px 0;">{sc}</div>'
        f'<svg viewBox="0 0 380 215" style="width:100%; max-width:350px; height:auto; margin:0 auto; display:block;">{"".join(segs)}{ticks}'
        f'<text x="42" y="196" text-anchor="start" font-size="10" font-weight="800" fill="#dc2626">EXTREME FEAR</text><text x="338" y="196" text-anchor="end" font-size="10" font-weight="800" fill="#16a34a">EXTREME GREED</text>'
        f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="#0f172a" stroke-width="4.5" stroke-linecap="round"/><circle cx="{cx}" cy="{cy}" r="9" fill="{col}" stroke="#0f172a" stroke-width="2.5"/></svg>'
        f'<div style="font-size:0.76rem; color:#64748b; border-top:1px solid #f1f5f9; padding-top:8px; margin-top:4px; display:flex; justify-content:space-between;">'
        f'<span>Previous close</span><strong style="color:#0f172a; font-family:\'JetBrains Mono\', monospace;">{fg.get("prev_close", "-")}</strong></div></div>'
    )
