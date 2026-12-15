import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from src.insights import fleet
from src.ui.components import bars, box, colors, kpis, plot, ring, table


def choose(f: pd.DataFrame) -> int:
    return st.selectbox(
        "Vehicle",
        sorted(f.index),
        format_func=lambda v: f"VR-{v+1:03} · {f.loc[v,'model']} · {f.loc[v,'city']}",
    )


def forecast(s: pd.DataFrame, metrics: dict) -> None:
    end = s.iloc[-1]
    fig = go.Figure(
        go.Scatter(
            x=s.date, y=s.soh, name="Observed", mode="lines+markers", marker_size=4
        )
    )
    days = np.arange(31)
    x = end.date + pd.to_timedelta(days, unit="D")
    y = end.level - end.slope * days
    w = metrics["battery"]["interval"]
    fig.add_trace(
        go.Scatter(x=x, y=y + w, line_width=0, showlegend=False, hoverinfo="skip")
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y - w,
            fill="tonexty",
            line_width=0,
            fillcolor="rgba(82,189,246,.16)",
            name="90% band",
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(x=x, y=y, line=dict(dash="dot", color=colors()[1]), name="Forecast")
    )
    plot(fig, 245, True)


def battery(d, prev, ch, ev, metrics) -> None:
    kpis(d, prev, "health charge power risk")
    f = fleet(d)
    v = choose(f)
    s = d[d.vehicle == v]
    a, b = st.columns([2, 1])
    with a, box("Health trajectory", "30-day forecast · SoH %"):
        forecast(s, metrics)
    with b, box("Pack health", "80% reference"):
        h = f.loc[v, "soh"]
        plot(
            go.Figure(
                go.Indicator(
                    mode="gauge+number",
                    value=h,
                    number=dict(suffix="%", valueformat=".1f"),
                    gauge=dict(
                        axis=dict(range=[0, 100], nticks=4),
                        bar_color=colors()[0],
                        threshold=dict(value=80, line=dict(color=colors()[2], width=3)),
                    ),
                )
            ),
            176,
        )
        st.caption(
            f"Estimated time to 80% · {s.rul.iloc[-1]:,.0f} days. Linear extrapolation."
        )
    a, b = st.columns(2)
    with a, box("SoH distribution", "Vehicles"):
        plot(
            go.Figure(
                go.Histogram(x=f.soh, nbinsx=18, marker_color=colors()[1])
            ).update_layout(bargap=0.08)
        )
    with b, box("DC share vs health loss", "% of sessions · pp"):
        q = f.dropna(subset=["dc", "loss"])
        fig = go.Figure(
            go.Scatter(x=q.dc, y=q.loss, mode="markers", marker_color=colors()[0])
        )
        if q.dc.nunique() > 1:
            xx = np.linspace(q.dc.min(), q.dc.max(), 20)
            fig.add_trace(
                go.Scatter(
                    x=xx,
                    y=np.polyval(np.polyfit(q.dc, q.loss, 1), xx),
                    mode="lines",
                    line_color=colors()[2],
                )
            )
        plot(fig)
    with box("Average state of health", "Observed %"):
        group = st.radio("Compare by", ["model", "city"], horizontal=True)
        fig = go.Figure()
        for label, sub in d.groupby(group, observed=True):
            s = sub.groupby("date").soh.mean()
            fig.add_trace(
                go.Scatter(
                    x=s.index,
                    y=s,
                    name=label,
                    mode="lines" if len(s) > 1 else "markers",
                )
            )
        plot(fig, 325, True)


def maintenance(d, prev, ch, ev, metrics) -> None:
    f = fleet(d)
    kpis(d, prev, "risk lost mtbf available")
    a, b = st.columns([1.4, 1])
    with a, box("Service this week", "Review highest scores first"):
        work = f.head(10)[["model", "city", "risk", "reason"]].copy()
        work.insert(0, "Vehicle", [f"VR-{v+1:03}" for v in work.index])
        work["risk"] = (work.risk * 100).round(2)
        work["Action"] = work.reason.map(
            {
                "Within range": "Routine inspection",
                "Low usage": "Check availability",
                "Energy above peers": "Check energy logs",
                "Repair time": "Check service history",
                "Battery wear": "Check pack history",
            }
        )
        table(work.rename(columns={"risk": "14d risk %"}), 255)
    with b, box("Component exposure", "14-day historical incidence"):
        if ev.empty:
            st.caption("No component failures recorded.")
        else:
            bars((1 - np.exp(-14 * ev.component.value_counts() / len(d))) * 100, 255, 2)
    with box("Anomaly feed", "Highest isolation scores"):
        table(
            d[d.anomaly > 0].nlargest(12, "anomaly")[
                ["date", "vehicle", "city", "reason", "anomaly"]
            ],
            234,
        )
    m = metrics["maintenance"]
    with box("Held-out model performance", "Entire fleet"):
        st.write(
            f"PR-AUC {m['pr_auc']:.3f} · baseline {m['baseline']:.3f} · recall {m['recall']:.1%} · achieved precision {m['precision']:.1%}. The validation precision target of {m['target_precision']:.0%} did not carry over to the test set. Use the ranking for triage only."
        )
        a, b = st.columns(2)
        with a:
            st.caption("Calibration · predicted vs observed")
            fig = go.Figure(
                go.Scatter(x=m["predicted"], y=m["observed"], mode="markers+lines")
            )
            fig.add_trace(go.Scatter(x=[0.1, 0.18], y=[0.1, 0.18], line_dash="dot"))
            plot(fig)
        with b:
            st.caption("Permutation importance · PR-AUC change")
            bars(pd.Series(m["importance"]).nlargest(6))


def performance(d, prev, ch, ev, metrics) -> None:
    f = fleet(d)
    kpis(d, prev, "fleet usage available lost")
    with box("Vehicle league", "Sorted by health · click any column to reorder"):
        rank = f.sort_values("health").reset_index()[
            [
                "vehicle",
                "model",
                "city",
                "health",
                "reason",
                "utilization",
                "cost_km",
                "segment",
            ]
        ]
        rank.vehicle = rank.vehicle.map(lambda x: f"VR-{x+1:03}")
        st.dataframe(
            rank.style.format(precision=2).map(
                lambda x: "background-color:"
                + ("#91402f" if x < 90 else "#146653")
                + ";color:white",
                subset=["health"],
            ),
            hide_index=True,
            width="stretch",
            height=322,
        )
    a, b = st.columns(2)
    with a, box("Duty profiles", "Training-period clusters"):
        ring(f.segment.value_counts(), "Segments", 270)
    with b, box("City comparison", "Scores · 0 to 100"):
        fig = go.Figure()
        for city, q in f.groupby("city", observed=True):
            vals = [
                q.utilization.mean(),
                q.soh.mean(),
                100 * (1 - q.down.sum() / (q.days.sum() * 12)),
                100 * (1 - q.risk.mean()),
            ]
            fig.add_trace(
                go.Scatterpolar(
                    r=vals + [vals[0]],
                    theta=["Use", "SoH", "Available", "Reliability", "Use"],
                    name=city,
                )
            )
        fig.update_layout(
            polar=dict(
                bgcolor="rgba(0,0,0,0)", radialaxis=dict(range=[0, 100], visible=False)
            )
        )
        plot(fig, 270, True)
    with box("Downtime heatmap", "Hours · up to 20 vehicles"):
        grid = d[d.vehicle.isin(f.nlargest(20, "down").index)].pivot_table(
            index="vehicle",
            columns=d.date.dt.to_period("W").dt.start_time,
            values="down",
            aggfunc="sum",
        )
        plot(
            go.Figure(
                go.Heatmap(
                    x=grid.columns,
                    y=[f"VR-{v+1:03}" for v in grid.index],
                    z=grid.values,
                    colorscale=["#1d3547", "#2ebcaa", "#ffbf69"],
                )
            ),
            395,
        )


def costs(d, prev, ch, ev, metrics) -> None:
    kpis(d, prev, "cost power carbon charge")
    a, b = st.columns(2)
    with a, box("Cost per kilometer", "INR · includes downtime"):
        if d.km.sum() > 0:
            vals = (
                np.array([d.charge_cost.sum(), d.repair.sum(), 180 * d.down.sum(), 0])
                / d.km.sum()
            )
            plot(
                go.Figure(
                    go.Waterfall(
                        x=["Energy", "Repairs", "Lost time", "Total"],
                        y=vals,
                        measure=["relative"] * 3 + ["total"],
                        increasing_marker_color=colors()[1],
                        totals_marker_color=colors()[0],
                    )
                )
            )
        else:
            st.caption("No distance recorded.")
    with b, box("Charging sessions", "AC vs DC"):
        ring(ch.dc.map({True: "DC fast", False: "AC"}).value_counts(), f"{len(ch):,}")
    a, b = st.columns(2)
    with a, box("Charging costs", "INR · start hour IST"):
        s = ch.groupby(ch.start.dt.hour).cost.sum().reindex(range(24), fill_value=0)
        plot(go.Figure(go.Bar(x=s.index, y=s, marker_color=colors()[1])))
    with b, box("Operating cost by city", "INR"):
        bars(d.groupby("city", observed=True).cost.sum())
    st.info(
        f"Moving half of eligible evening AC charging off peak could save ₹{d.peak.sum()*1.9:,.0f} this period at a simulated ₹3.80/kWh spread. Downtime is valued at ₹180/h."
    )


def vehicle(d, prev, ch, ev, metrics) -> None:
    f = fleet(d)
    v = choose(f)
    s = d[d.vehicle == v]
    r = s.iloc[-1]
    row = f.loc[v]
    kpis(s, prev[prev.vehicle == v], "health risk usage cost")
    with box(f"VR-{v+1:03} · {r.model}", r.status):
        st.write(f"{r.duty} · {r.city} · {r.capacity:g} kWh pack · Batch {r.batch}")
        st.write(
            f"{row.reason}. This vehicle covered {row.km:,.0f} km with {row.down:,.1f} hours of downtime. Its estimated 14-day failure risk is {r.risk:.1%}, compared with {f.risk.mean():.1%} across the selection. "
            + (
                "Review its maintenance record this week."
                if r.risk >= metrics["maintenance"]["threshold"]
                else "Continue routine checks."
            )
        )
        forecast(s, metrics)
    with box("Service history", "Recorded failures"):
        table(ev[ev.vehicle == v].sort_values("date", ascending=False))
    with box("Charging log", "Latest sessions first"):
        table(ch[ch.vehicle == v].sort_values("start", ascending=False), 285)
