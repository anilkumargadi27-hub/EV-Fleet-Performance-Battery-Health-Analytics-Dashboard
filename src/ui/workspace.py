from html import escape
import json
from pathlib import Path
import streamlit as st
import pandas as pd
from src.insights import fleet, recommendations, scenario
from src.insights.ask import ask, INTENTS
from src.measures import MEASURES
from src.reporting import reports
from src.ui.components import box, tiles, table, bars


def lab(d, prev, ch, ev, metrics) -> None:
    with box("Operating assumptions", "Adjust to recalculate"):
        a, b = st.columns(2)
        eligible = ch[ch.vehicle.isin(d.loc[d.model != "Mahindra Treo", "vehicle"])]
        base = (
            100 * eligible.loc[eligible.dc, "grid"].sum() / max(1, eligible.grid.sum())
        )
        with a:
            fast = st.slider(
                "Target DC share on eligible vehicles (%)", 0, 100, int(round(base))
            )
            off = st.slider("Evening AC shifted off peak (%)", 0, 100, 50)
        with b:
            prevent = st.slider("Preventive maintenance coverage (%)", 0, 100, 60)
            coach = st.slider("Driver coaching adoption (%)", 0, 100, 40)
    r = scenario(d, ch, fast / 100, off / 100, prevent / 100, coach / 100)
    tiles(
        [
            ("Annual savings", f"₹{r['savings']:,.0f}", "Net opportunity", []),
            ("Downtime saved", f"{r['hours']:,.0f} h", "Per year", []),
            ("Battery life", f"{r['months']:+z.1f} mo", "Sensitivity estimate", []),
            ("Energy saved", f"{r['energy']:,.0f}", "kWh per year", []),
        ]
    )
    with box("Projected savings by city", "Annual INR"):
        values = {
            city: scenario(
                part,
                ch[ch.vehicle.isin(part.vehicle.unique())],
                fast / 100,
                off / 100,
                prevent / 100,
                coach / 100,
            )["savings"]
            for city, part in d.groupby("city", observed=True)
        }
        bars(pd.Series(values), 275, 0)
    st.caption(
        f"Observed DC share on eligible vehicles is {base:.1f}%. Assumptions include a ₹5 DC premium, ₹3.80 evening spread, 18% downtime and 8% repair reductions at full coverage, 6% energy savings at full coaching, and 0.6 months per 10 points of fleet DC reduction. Annualization assumes this period repeats. No causal effect has been measured."
    )


def questions(d, prev, ch, ev, metrics) -> None:
    with box("Ask a fleet question", "Read-only SQL"):
        opts = [q[0] for q in INTENTS]

        def fill(value):
            st.session_state.query = value

        for col, question in zip(st.columns(2), [opts[:2], opts[2:4]], strict=True):
            for item in question:
                col.button(item, on_click=fill, args=(item,), width="stretch")
        q = st.text_input(
            "Your question", placeholder="Which city has most downtime?", key="query"
        )
        with st.expander("All supported questions"):

            def choose_query():
                fill(st.session_state.chosen or "")

            st.selectbox(
                "Choose a question",
                opts,
                index=None,
                key="chosen",
                on_change=choose_query,
            )
        query = q or opts[0]
        result = ask(query, d)
    with box(escape(query), "Filtered results"):
        if result.empty:
            st.info(
                "No matching records or intent. Try one of the supported questions."
            )
        else:
            if len(result.columns) > 1:
                st.write(
                    f"First result · {result.iloc[0,0]} — {result.columns[1].replace('_',' ')} = {result.iloc[0,1]}"
                )
                bars(result.set_index(result.columns[0]).iloc[:, 0])
            table(result)


def report(d, prev, ch, ev, metrics) -> None:
    with box("Executive brief", "PDF and Excel"):
        st.write(
            f"{d.vehicle.nunique()} vehicles · {d.km.sum():,.0f} km · ₹{d.cost.sum():,.0f} operating cost. The workbook includes session details, maintenance records and city comparisons."
        )
        pdf, xlsx = reports(d, ch, ev)
        a, b = st.columns(2)
        a.download_button(
            "Download executive PDF",
            pdf,
            "executive_brief.pdf",
            "application/pdf",
            type="primary",
            width="stretch",
            on_click="ignore",
        )
        b.download_button(
            "Download Excel workbook",
            xlsx,
            "fleet_summary.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
            on_click="ignore",
        )
    with box("Action register", "Estimates overlap"):
        table(recommendations(d, ch, fleet(d)))


def methodology(d, prev, ch, ev, metrics) -> None:
    st.info(
        "VoltRoute Mobility is fictional. All operating data, failure events, tariffs, and financial opportunities are simulated. Metrics below cover the full generated dataset."
    )
    with box("Data quality", "Ingestion audit"):
        table(
            pd.Series(json.loads(Path("data/quality_report.json").read_text()))
            .rename_axis("Check")
            .reset_index(name="Count")
        )
    with st.expander("Measure definitions and DAX"):
        for fn in MEASURES:
            st.write(fn.__name__.replace("_", " ").title())
            st.code(fn.__doc__, language="text")
    with st.expander("Data dictionary"):
        st.markdown(Path("docs/data_dictionary.md").read_text())
    with st.expander("Model cards and evaluation"):
        for card in sorted(Path("docs/model_cards").glob("*.md")):
            st.markdown(card.read_text())
        st.json(metrics)
    st.link_button(
        "View on GitHub",
        "https://github.com/anilkumargadi27-hub/EV-Fleet-Performance-Battery-Health-Analytics-Dashboard",
    )
