import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from src.ui.components import colors, plot, kpis, box, line, ring, table
from src.insights import fleet, recommendations


def map_chart(d: pd.DataFrame) -> None:
    # A stylized mainland silhouette in lon/lat, rendered entirely offline.
    pts = [
        (74, 35),
        (76, 35.7),
        (78.5, 34.8),
        (79, 32.5),
        (77, 31.5),
        (80.5, 30.5),
        (81, 29),
        (80.3, 28.6),
        (84.8, 27),
        (88.1, 26.6),
        (88.5, 27.8),
        (89, 26.8),
        (92, 27),
        (95.8, 29.3),
        (97.3, 28.3),
        (95.4, 26.7),
        (94.2, 25.1),
        (93, 22.3),
        (92.3, 24.1),
        (91.6, 23.4),
        (92, 25.1),
        (89, 25.5),
        (88, 24),
        (89, 22),
        (87.6, 21.6),
        (86.9, 20),
        (84.8, 19.1),
        (83.4, 17.8),
        (81, 16.5),
        (80.2, 15.8),
        (80.3, 13),
        (79.8, 11.8),
        (79.8, 10.3),
        (78.2, 9.3),
        (77.5, 8.1),
        (76.7, 8.6),
        (75.3, 12.2),
        (74.6, 14.5),
        (73.3, 16),
        (72.8, 19),
        (72.7, 21.6),
        (71.4, 20.8),
        (69, 22),
        (70.2, 22.6),
        (68.4, 23.6),
        (69.4, 24.5),
        (71, 24.3),
        (70.4, 26.4),
        (69.7, 27.3),
        (72.7, 28.6),
        (74.6, 31.6),
        (73.7, 33.3),
        (74, 35),
    ]
    x, y = zip(*pts, strict=True)
    light = st.session_state.get("light")
    fig = go.Figure(
        go.Scatter(
            x=x,
            y=y,
            mode="lines",
            fill="toself",
            fillcolor="#d8edfa" if light else "#1a3249",
            line=dict(color="#5782a2", width=1),
            hoverinfo="skip",
        )
    )
    cities = (
        d.drop_duplicates("vehicle", keep="last")
        .groupby("city", observed=True)
        .agg(
            lat=("lat", "first"),
            lon=("lon", "first"),
            size=("vehicle", "size"),
            soh=("soh", "mean"),
        )
    )
    for city, row in cities.iterrows():
        c = colors()[0 if row.soh >= 92 else 2 if row.soh >= 88 else 3]
        fig.add_trace(
            go.Scatter(
                x=[row.lon],
                y=[row.lat],
                mode="markers+text",
                text=[city],
                textposition={
                    "Bengaluru": "bottom left",
                    "Pune": "bottom left",
                    "Chennai": "middle right",
                    "Hyderabad": "middle right",
                    "Kolkata": "middle right",
                }.get(city, "middle left"),
                textfont=dict(size=10, color="#24405a" if light else "#d3e4f4"),
                marker=dict(
                    size=6 + np.sqrt(row["size"]) * 1.65,
                    color=c,
                    line=dict(width=2, color="#0a2233"),
                ),
                hovertemplate=f'{city}<br>{int(row["size"])} vehicles · {row.soh:.1f}% SoH<extra></extra>',
            )
        )
    fig.update_xaxes(visible=False, range=[59, 100])
    fig.update_yaxes(visible=False, range=[6, 37], scaleanchor="x", scaleratio=1.05)
    plot(fig, 255)


def overview(d, prev, ch, ev, metrics) -> None:
    kpis(d, prev)
    f = fleet(d)
    a, b = st.columns([1.45, 1])
    with a, box("Fleet footprint", "City size · mean SoH"):
        map_chart(d)
    with b, box("Vehicle status", "Period end"):
        status = f.status.value_counts().reindex(
            ["Active", "Monitor", "Idle", "Service"], fill_value=0
        )
        ring(
            status,
            f"<b>{len(f)}</b><br><span style='font-size:11px'>vehicles</span>",
            255,
        )
    a, b = st.columns([1.45, 1])
    with a, box("Distance travelled", "km · latest 30 days"):
        line(d.groupby("date").km.sum().tail(30), "Distance", 265)
    with b, box("Inspection queue", "14-day risk · period cost"):
        rows = ""
        for v, r in f.head().iterrows():
            c = colors()[3 if r.risk >= metrics["maintenance"]["threshold"] else 2]
            rows += f'<div class="event"><span class="signal" style="background:{c}1c;color:{c}">{r.risk:.1%}</span><div>VR-{v+1:03} · {r.model}<small>{r.city} · {r.reason}</small></div><strong>₹{r.spend:,.0f}</strong></div>'
        st.html(rows)
    with box("Recommended actions", "Annual opportunity · estimates overlap"):
        table(recommendations(d, ch, f))
