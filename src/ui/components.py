import base64
from pathlib import Path
import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from src.measures import (
    availability,
    utilization,
    cost_km,
    efficiency,
    energy_km,
    downtime,
    avoided,
    mtbf,
)

PALETTE = [
    "#39d5a7",
    "#52bdf6",
    "#f4bd61",
    "#fa788f",
    "#b29df9",
    "#83d9db",
    "#e995c5",
    "#cbd5e1",
]
LIGHT = [
    "#047857",
    "#0369a1",
    "#965611",
    "#be123c",
    "#6845bd",
    "#0f766e",
    "#a83276",
    "#506080",
]


def svg(code: str) -> str:
    return (
        '<img alt="" src="data:image/svg+xml;base64,'
        + base64.b64encode(code.encode()).decode()
        + '"/>'
    )


LOGO = svg(
    '<svg xmlns="http://www.w3.org/2000/svg" width="37" height="37" viewBox="0 0 40 40"><rect width="40" height="40" rx="11" fill="#44dfb4"/><path fill="#092029" d="M22 5 8 23h10l-1 12 15-19H21z"/></svg>'
)


def colors() -> list:
    return LIGHT if st.session_state.get("light") else PALETTE


def css() -> None:
    font = base64.b64encode(Path("assets/inter.woff2").read_bytes()).decode()
    light = (
        ":root{--bg:#f3f6fa;--panel:#fff;--nav:#f9fbfe;--line:#d5dfed;--text:#132034;--dim:#4b5d78;--green:#047857;--soft:#dbf7ee;--accent:#0369a1}"
        if st.session_state.get("light")
        else ""
    )
    st.html(
        f"<style>@font-face{{font-family:Inter;src:url(data:font/woff2;base64,{font})}}"
        + Path("assets/styles.css").read_text()
        + light
        + "</style>"
    )


def panel(title: str, note: str = "") -> None:
    st.html(f'<div class="panel">{title}<small>{note}</small></div>')


def box(title: str, note: str = "", height: int | str = "content"):
    obj = st.container(border=True, height=height)
    with obj:
        panel(title, note)
    return obj


def plot(fig: go.Figure, h: int = 234, legend: bool = False) -> None:
    light = st.session_state.get("light")
    fg = "#475974" if light else "#9db0c9"
    grid = "#dce4ef" if light else "#233145"
    fig.update_layout(
        height=h,
        margin=dict(l=6, r=9, t=9, b=5),
        template="none",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=11, color=fg),
        hoverlabel=dict(bgcolor="#18273a", font_color="white"),
        colorway=colors(),
        showlegend=legend,
        legend=dict(orientation="h", y=1.04, yanchor="bottom"),
        separators=".,",
    )
    fig.update_xaxes(showgrid=False, zeroline=False, automargin=True)
    fig.update_yaxes(gridcolor=grid, zeroline=False, automargin=True)
    st.plotly_chart(
        fig,
        theme=None,
        config={"displayModeBar": False, "scrollZoom": False, "responsive": True},
    )


def line(series: pd.Series, name: str = "Trend", h: int = 234, c: int = 0) -> None:
    fig = go.Figure(
        go.Scatter(
            x=series.index,
            y=series.values,
            name=name,
            mode="lines+markers" if len(series) < 2 else "lines",
            line=dict(width=2.6, color=colors()[c]),
            fill="tozeroy",
            fillcolor="rgba(51,211,174,.09)",
            hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>",
        )
    )
    if len(series) > 1:
        fig.update_yaxes(range=[series.min() * 0.95, series.max() * 1.035 + 0.001])
    plot(fig, h)


def bars(series: pd.Series, h: int = 234, c: int = 1) -> None:
    s = series.sort_values()
    fig = go.Figure(
        go.Bar(
            y=s.index.astype(str),
            x=s,
            orientation="h",
            marker_color=colors()[c],
            width=0.52,
            hovertemplate="%{y} · %{x:,.2f}<extra></extra>",
        )
    )
    plot(fig, h)


def ring(series: pd.Series, title: str, h: int = 234) -> None:
    s = series[series > 0]
    if s.empty:
        st.caption("No activity during this period.")
        return
    fig = go.Figure(
        go.Pie(
            labels=s.index,
            values=s.values,
            hole=0.77,
            sort=False,
            textinfo="none",
            marker_colors=colors(),
            hovertemplate="%{label} · %{value} (%{percent})<extra></extra>",
        )
    )
    fig.add_annotation(text=title, x=0.5, y=0.5, font_size=19, showarrow=False)
    plot(fig, h, True)


def table(df: pd.DataFrame, height: int | str = "auto") -> None:
    if df.empty:
        st.caption("No matching records in this period.")
    else:
        st.dataframe(df.round(3), width="stretch", hide_index=True, height=height)


def spark(vals: np.ndarray, color: str) -> str:
    a = np.nan_to_num(vals)
    pts = " ".join(
        f"{x:.1f},{y:.1f}"
        for x, y in zip(
            np.linspace(1, 99, len(a)),
            26 - 21 * (a - a.min()) / (np.ptp(a) + 1e-8),
            strict=True,
        )
    )
    return svg(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 30" preserveAspectRatio="none"><polygon points="1,30 {pts} 99,30" fill="{color}" opacity=".1"/><polyline fill="none" stroke="{color}" stroke-width="2.1" points="{pts}"/></svg>'
    )


def tiles(items: list) -> None:
    html = ""
    for i, (name, value, desc, trend) in enumerate(items):
        col = colors()[[0, 1, 4, 2, 0][i % 5]]
        mini = spark(np.array(trend), col) if len(trend) else ""
        html += f'<div class="tile"><div class="label">{name}<span class="dot" style="color:{col}"></span></div><div class="value">{value}</div><div class="mini"><span>{desc}</span>{mini}</div></div>'
    st.html('<div class="tiles">' + html + "</div>")


def kpis(
    d: pd.DataFrame, prev: pd.DataFrame, keys: str = "fleet available usage health cost"
) -> None:
    items = []
    funcs = dict(
        fleet=("Vehicles", lambda x: x.vehicle.nunique(), ",.0f"),
        available=("Availability", availability, ".1%"),
        usage=("Utilization", utilization, ".1%"),
        health=(
            "Battery SoH",
            lambda x: x.groupby("vehicle").soh.last().mean() / 100,
            ".1%",
        ),
        cost=("Cost / km", cost_km, ".2f"),
        charge=("Charge efficiency", efficiency, ".1%"),
        power=("kWh / km", energy_km, ".3f"),
        lost=("Downtime · h", downtime, ",.0f"),
        carbon=("CO₂ saved · kg", avoided, ",.0f"),
        mtbf=("MTBF · h", mtbf, ",.0f"),
        risk=(
            "Mean 14d risk",
            lambda x: x.groupby("vehicle").risk.last().mean(),
            ".1%",
        ),
    )
    last = list(d.groupby("date"))[-30:]
    for key in keys.split():
        label, fn, fmt = funcs[key]
        v = fn(d)
        old = fn(prev) if len(prev) else np.nan
        dif = (v - old) / old if old else np.nan
        desc = f"{dif:+.1%} vs prior" if np.isfinite(dif) else "Selected period"
        value = (
            ("₹" if key == "cost" else "") + format(v, fmt) if np.isfinite(v) else "—"
        )
        items.append((label, value, desc, [fn(x) for _, x in last]))
    tiles(items)
