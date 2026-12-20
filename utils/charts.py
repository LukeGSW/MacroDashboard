"""
Grafici Plotly con lo stile Kriterion Quant
===========================================
Template unico, numeri all'italiana, bande di recessione NBER, watermark.
"""

from __future__ import annotations

import math
import textwrap

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

from catalog import Band
from config import BRAND, LEVEL_COLORS, PALETTE, SERIES_COLORS
from utils import fmt

TEMPLATE = "kq"
FONT = '-apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
PLOTLY_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d", "toggleSpikelines"],
    "toImageButtonOptions": {"format": "png", "scale": 2},
}
_DAY_MS = 86_400_000


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def register_template() -> None:
    if TEMPLATE in pio.templates:
        return
    axis = dict(
        gridcolor=PALETTE["line"], linecolor=PALETTE["line2"], zerolinecolor=PALETTE["line2"],
        tickfont=dict(color=PALETTE["mut"], size=11), title=dict(font=dict(color=PALETTE["mut"], size=12)),
        automargin=True,
    )
    t = go.layout.Template()
    t.layout = go.Layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=PALETTE["txt"], size=13),
        colorway=SERIES_COLORS,
        separators=",.",
        xaxis=axis,
        yaxis=axis,
        hoverlabel=dict(bgcolor=PALETTE["card"], bordercolor=PALETTE["line2"],
                        font=dict(family=FONT, color=PALETTE["txt"], size=12)),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0,
                    bgcolor="rgba(0,0,0,0)", font=dict(color=PALETTE["mut"], size=12)),
        margin=dict(t=36, b=24, l=8, r=8),
        hovermode="x unified",
    )
    pio.templates[TEMPLATE] = t


register_template()


def show(fig: go.Figure, key: str | None = None) -> None:
    st.plotly_chart(fig, width="stretch", theme=None, config=PLOTLY_CONFIG, key=key)


def _watermark(fig: go.Figure) -> None:
    fig.add_annotation(
        text=BRAND, xref="paper", yref="paper", x=0.995, y=0.03, xanchor="right", yanchor="bottom",
        showarrow=False, font=dict(size=11, color=_rgba(PALETTE["txt"], 0.22)),
    )


def _date_axis(fig: go.Figure) -> None:
    fig.update_xaxes(
        type="date",
        hoverformat="%d/%m/%Y",
        tickformatstops=[
            dict(dtickrange=[None, 40 * _DAY_MS], value="%d/%m/%y"),
            dict(dtickrange=[40 * _DAY_MS, 300 * _DAY_MS], value="%m/%Y"),
            dict(dtickrange=[300 * _DAY_MS, None], value="%Y"),
        ],
    )


def add_recessions(fig: go.Figure, periods, x_min: pd.Timestamp, x_max: pd.Timestamp) -> None:
    for start, end in periods or []:
        if end < x_min or start > x_max:
            continue
        fig.add_vrect(x0=max(start, x_min), x1=min(end, x_max),
                      fillcolor=_rgba(PALETTE["mut"], 0.14), line_width=0, layer="below")


def time_chart(
    traces: list[dict],
    *,
    title: str | None = None,
    y_title: str | None = None,
    height: int = 360,
    recessions=None,
    zero_line: bool = False,
    hlines: list[dict] | None = None,
    hbands: list[dict] | None = None,
    suffix: str = "",
    decimals: int = 2,
    clip_outliers: bool = True,
) -> go.Figure:
    """Grafico temporale.

    ``traces``: dict con ``series`` (pd.Series), ``name`` e opzionali ``color``,
    ``kind`` ('line' | 'bar'), ``dash``, ``width``, ``fill`` (bool), ``colors`` (per barre).
    ``hlines``: dict con ``y``, ``label``, ``color``. ``hbands``: dict con ``y0``, ``y1``, ``color``.
    """
    fig = go.Figure()
    x_min, x_max = None, None
    for i, tr in enumerate(traces):
        s: pd.Series = tr["series"]
        if s is None or s.empty:
            continue
        x_min = s.index.min() if x_min is None else min(x_min, s.index.min())
        x_max = s.index.max() if x_max is None else max(x_max, s.index.max())
        color = tr.get("color", SERIES_COLORS[i % len(SERIES_COLORS)])
        dec = tr.get("decimals", decimals)
        suf = tr.get("suffix", suffix)
        hover = f"{tr['name']}: %{{y:,.{dec}f}}{suf}<extra></extra>"
        if tr.get("kind") == "bar":
            colors = tr.get("colors")
            if colors is None:
                colors = [PALETTE["teal"] if v >= 0 else PALETTE["coral"] for v in s.to_numpy()]
            fig.add_trace(go.Bar(x=s.index, y=s.to_numpy(), name=tr["name"], marker_color=colors,
                                 marker_line_width=0, hovertemplate=hover, opacity=0.9))
        else:
            fig.add_trace(go.Scatter(
                x=s.index, y=s.to_numpy(), name=tr["name"], mode="lines",
                line=dict(color=color, width=tr.get("width", 2), dash=tr.get("dash")),
                fill="tozeroy" if tr.get("fill") else None,
                fillcolor=_rgba(color, 0.10) if tr.get("fill") else None,
                hovertemplate=hover,
            ))
    shown = [tr["series"] for tr in traces if tr.get("series") is not None and not tr["series"].empty]
    if shown and hbands:
        all_vals = pd.concat(shown)
        v_min, v_max = float(all_vals.min()), float(all_vals.max())
        margin = 0.06 * ((v_max - v_min) or 1.0)
        for band in hbands:
            # la fascia non deve allargare l'asse oltre i dati mostrati
            y0 = max(band["y0"], v_min - margin)
            y1 = min(band["y1"], v_max + margin)
            if y1 > y0:
                fig.add_hrect(y0=y0, y1=y1, fillcolor=_rgba(band.get("color", PALETTE["mut"]), 0.08),
                              line_width=0, layer="below")
    if zero_line:
        fig.add_hline(y=0, line_color=_rgba(PALETTE["txt"], 0.35), line_width=1)
    for hl in hlines or []:
        fig.add_hline(
            y=hl["y"], line_dash=hl.get("dash", "dash"), line_width=1.2,
            line_color=hl.get("color", _rgba(PALETTE["txt"], 0.6)),
            annotation_text=hl.get("label"), annotation_position=hl.get("position", "top left"),
            annotation_font=dict(size=11, color=hl.get("color", PALETTE["mut"])),
        )
    if x_min is not None and recessions:
        add_recessions(fig, recessions, x_min, x_max)
    fig.update_layout(
        template=TEMPLATE, height=height, showlegend=len(traces) > 1, bargap=0.15,
        title=dict(text=title, font=dict(size=15, color=PALETTE["txt"]), x=0, xanchor="left") if title else None,
        margin=dict(t=48 if (title or len(traces) > 1) else 16, b=24, l=8, r=8),
    )
    fig.update_yaxes(title_text=y_title, ticksuffix=suffix.strip() if suffix.strip() in ("%",) else "")
    if clip_outliers:
        _clip_outliers(fig, traces, hlines or [])
    _date_axis(fig)
    _watermark(fig)
    return fig


def _clip_outliers(fig: go.Figure, traces: list[dict], hlines: list[dict]) -> None:
    """Limita l'asse Y quando pochi valori estremi (es. 2020) schiaccerebbero il grafico."""
    series = [tr["series"] for tr in traces if tr.get("series") is not None and not tr["series"].empty]
    if not series:
        return
    values = pd.concat(series)
    if len(values) < 40:
        return
    q1, q3 = values.quantile(0.25), values.quantile(0.75)
    iqr = q3 - q1
    if iqr <= 0:
        return
    fence_hi, fence_lo = q3 + 8 * iqr, q1 - 8 * iqr
    too_high = values.max() > fence_hi
    too_low = values.min() < fence_lo
    if not (too_high or too_low):
        return
    inside = values[(values >= fence_lo) & (values <= fence_hi)]
    pad = 0.08 * (inside.max() - inside.min() or iqr)
    lo = inside.min() - pad
    hi = inside.max() + pad
    for hl in hlines:
        lo, hi = min(lo, hl["y"] - pad), max(hi, hl["y"] + pad)
    if any(tr.get("kind") == "bar" for tr in traces):
        lo, hi = min(lo, 0), max(hi, 0)
    fig.update_yaxes(range=[lo, hi])
    fig.update_xaxes(title=dict(text="Scala verticale limitata: alcuni valori estremi (es. 2020) sono fuori grafico",
                                font=dict(size=10, color=PALETTE["mut"]), standoff=6))


# --- gauge ad arco a segmenti ------------------------------------------------
# Geometria in coordinate cartesiane: centro (0, 0), raggio 1. La scala parte in basso
# a sinistra (210°) e gira in senso orario per 240°, lasciando aperto il fondo.
_GAUGE_START = 210.0
_GAUGE_SWEEP = 240.0
_GAUGE_THICK = 0.12      # spessore dell'arco, in unità di raggio
_GAUGE_GAP = 1.2         # gradi tolti a ciascun lato di una soglia: separa i segmenti
_GAUGE_DIM = 0.28        # opacità delle zone in cui il valore non cade


def _gauge_angle(frac: float) -> float:
    """Angolo (radianti) di un punto della scala: 0 = minimo, 1 = massimo."""
    return math.radians(_GAUGE_START - _GAUGE_SWEEP * frac)


def _gauge_arc(radius: float, frac0: float, frac1: float) -> tuple[list[float], list[float]]:
    """Punti lungo l'arco tra due posizioni della scala (circa uno ogni 2°)."""
    n = max(2, math.ceil(abs(frac1 - frac0) * _GAUGE_SWEEP / 2) + 1)
    angles = [_gauge_angle(frac0 + (frac1 - frac0) * i / (n - 1)) for i in range(n)]
    return [radius * math.cos(a) for a in angles], [radius * math.sin(a) for a in angles]


def _gauge_text(x: float, suffix: str = "") -> str:
    """Numero compatto per scala, riferimento e soglie: '7', '0,5', '4,23%', '−1,5'."""
    s = fmt.num(x, 2)
    if "," in s:
        s = s.rstrip("0").rstrip(",")
    return f"{s}{suffix}".replace("-", "−")


def _gauge_band_hover(b: Band, suffix: str) -> str:
    """Testo mostrato passando sopra una zona: lettura + intervallo."""
    label = "<br>".join(textwrap.wrap(b.label, 30)) or "Zona"
    if b.lo is None and b.hi is None:
        return f"<b>{label}</b>"
    if b.lo is None:
        rng = f"sotto {_gauge_text(b.hi, suffix)}"
    elif b.hi is None:
        rng = f"da {_gauge_text(b.lo, suffix)} in su"
    else:
        rng = f"da {_gauge_text(b.lo, suffix)} a {_gauge_text(b.hi, suffix)}"
    return f"<b>{label}</b><br>{rng}"


def gauge(
    value: float,
    bands: list[Band],
    rng: tuple[float, float],
    *,
    suffix: str = "",
    decimals: int = 2,
    target: float | None = None,
    reference: float | None = None,
    delta_color: str = "off",
    height: int = 200,
    target_label: str = "",
) -> go.Figure:
    """Indicatore ad arco a segmenti.

    Ogni fascia di ``bands`` è un segmento dell'arco: quello in cui cade ``value`` è a colore
    pieno, gli altri attenuati. Il pallino segna il valore (fermo a fine scala se è fuori
    da ``rng``), il trattino il riferimento ``target``; al centro valore e variazione
    rispetto a ``reference``.
    """
    lo, hi = rng
    span = (hi - lo) or 1.0
    finite = value is not None and math.isfinite(value)

    def frac(v: float) -> float:
        return min(1.0, max(0.0, (v - lo) / span))

    fig = go.Figure()
    r_in, r_out = 1 - _GAUGE_THICK / 2, 1 + _GAUGE_THICK / 2

    def segment(f0: float, f1: float, color: str, hover: str | None = None) -> None:
        xo, yo = _gauge_arc(r_out, f0, f1)
        xi, yi = _gauge_arc(r_in, f1, f0)
        fig.add_trace(go.Scatter(
            x=xo + xi + xo[:1], y=yo + yi + yo[:1], mode="lines", line=dict(width=0),
            fill="toself", fillcolor=color, hoveron="fills", text=hover,
            hoverinfo="text" if hover else "skip", showlegend=False,
        ))

    # Fasce visibili nella scala; è "attiva" quella che contiene il valore (stessa regola dei semafori)
    segments = []
    for b in bands:
        b_lo = lo if b.lo is None else max(b.lo, lo)
        b_hi = hi if b.hi is None else min(b.hi, hi)
        if b_hi > b_lo:
            active = finite and (b.lo is None or value >= b.lo) and (b.hi is None or value < b.hi)
            segments.append((frac(b_lo), frac(b_hi), b, active))

    # Fondo dell'arco: quasi invisibile sotto le fasce, ben visibile se le soglie non sono disponibili
    segment(0.0, 1.0, PALETTE["card2"] if segments else PALETTE["line2"])
    gap = _GAUGE_GAP / _GAUGE_SWEEP
    for f0, f1, b, active in segments:
        g0 = gap if f0 > 0 else 0.0
        g1 = gap if f1 < 1 else 0.0
        if f1 - g1 <= f0 + g0:      # fascia troppo stretta per lo stacco
            g0 = g1 = 0.0
        segment(f0 + g0, f1 - g1, _rgba(LEVEL_COLORS[b.level], 1.0 if active else _GAUGE_DIM),
                _gauge_band_hover(b, suffix))

    note = dict(showarrow=False, xanchor="center", yanchor="middle",
                font=dict(size=11, color=PALETTE["mut"], family=FONT))

    # Riferimento (obiettivo, tasso neutrale, zero...): trattino che attraversa l'arco. Il nome si
    # legge passandoci sopra; il valore è scritto accanto solo dove non può uscire dalla colonna.
    if target is not None and math.isfinite(target) and lo <= target <= hi:
        a = _gauge_angle(frac(target))
        ca, sa = math.cos(a), math.sin(a)
        label = _gauge_text(target, suffix)
        name = target_label or "Riferimento"
        if target != 0 and not any(ch.isdigit() for ch in name):   # "Obiettivo Fed 2%" lo dice già
            name = f"{name}: {label}"
        radii = (1 - 0.16, 1.0, 1 + 0.16)
        fig.add_trace(go.Scatter(
            x=[r * ca for r in radii], y=[r * sa for r in radii], mode="lines",
            line=dict(color=PALETTE["txt"], width=2), text=name, hoverinfo="text", showlegend=False,
        ))
        # Ancorato sull'arco (un punto fuori dagli assi verrebbe nascosto) e spostato in pixel verso
        # l'esterno. A fine scala è superfluo; molto di lato verrebbe tagliato nelle colonne strette.
        side = "right" if ca < -0.35 else "left" if ca > 0.35 else "center"
        fits = side == "center" or 106 * abs(ca) + 6.5 * len(label) <= 100
        if fits and 0.04 < frac(target) < 0.96:
            fig.add_annotation(x=ca, y=sa, xshift=round(22 * ca), yshift=round(24 * sa),
                               text=label, **{**note, "xanchor": side})

    # Estremi della scala
    for f, v in ((0.0, lo), (1.0, hi)):
        a = _gauge_angle(f)
        fig.add_annotation(x=math.cos(a), y=math.sin(a), yshift=-16, text=_gauge_text(v), **note)

    # Valore e variazione al centro
    number = f"{fmt.num(value, decimals)}{suffix}".replace("-", "−") if finite else "n.d."
    size = 30 if len(number) <= 7 else max(18, round(30 * 7 / len(number)))
    has_delta = finite and reference is not None and math.isfinite(reference)
    fig.add_annotation(x=0, y=0, yshift=6 if has_delta else -2, text=number, showarrow=False,
                       xanchor="center", yanchor="middle",
                       font=dict(size=size, color=PALETTE["txt"], family=FONT))
    if has_delta:
        up, down = PALETTE["teal"], PALETTE["coral"]
        if delta_color == "inverse":
            up, down = down, up
        elif delta_color == "off":
            up = down = PALETTE["mut"]
        change = value - reference
        if round(change, decimals) == 0:
            text, color = "invariato", PALETTE["mut"]
        else:
            arrow, color = ("▲", up) if change > 0 else ("▼", down)
            text = f"{arrow} {fmt.num(change, decimals, sign=True)}".replace("-", "−")
        fig.add_annotation(x=0, y=0, yshift=-20, text=text, showarrow=False,
                           xanchor="center", yanchor="middle",
                           font=dict(size=13, color=color, family=FONT))

    # Pallino del valore, sopra tutto il resto
    if finite:
        a = _gauge_angle(frac(value))
        fig.add_trace(go.Scatter(
            x=[math.cos(a)], y=[math.sin(a)], mode="markers", cliponaxis=False,
            marker=dict(size=15, color=PALETTE["txt"], line=dict(color=PALETTE["bg"], width=3)),
            text=f"Valore attuale: {number}", hoverinfo="text", showlegend=False,
        ))

    # Assi nascosti e bloccati, stessa scala su x e y: l'arco resta un cerchio a ogni larghezza
    axis = dict(visible=False, fixedrange=True, constrain="domain")
    fig.update_layout(
        template=TEMPLATE, height=height, margin=dict(t=26, b=34, l=16, r=16),
        showlegend=False, hovermode="closest", dragmode=False,
        xaxis=dict(range=[-1.08, 1.08], **axis),
        yaxis=dict(range=[-0.58, 1.08], scaleanchor="x", scaleratio=1, **axis),
    )
    return fig


def yield_curve(curves: list[dict], height: int = 380) -> go.Figure:
    """``curves``: dict con ``name``, ``x`` (scadenze), ``y`` (rendimenti), ``color``, ``dash``."""
    fig = go.Figure()
    for c in curves:
        fig.add_trace(go.Scatter(
            x=c["x"], y=c["y"], name=c["name"], mode="lines+markers",
            line=dict(color=c["color"], width=c.get("width", 2.5), dash=c.get("dash")),
            marker=dict(size=c.get("marker", 8), color=c["color"]),
            hovertemplate=f"{c['name']}: %{{y:,.2f}}%<extra></extra>",
        ))
    fig.update_layout(template=TEMPLATE, height=height, hovermode="x unified",
                      margin=dict(t=40, b=24, l=8, r=8))
    fig.update_yaxes(ticksuffix="%")
    fig.update_xaxes(type="category", title_text="Scadenza")
    _watermark(fig)
    return fig
