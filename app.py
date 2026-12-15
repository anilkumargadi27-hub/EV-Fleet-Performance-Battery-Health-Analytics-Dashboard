import logging
import os
from pathlib import Path
import streamlit as st
import pandas as pd
from src.ui.components import LOGO, css
from src.data_access import load, select

st.set_page_config(
    page_title="VoltRoute Intelligence",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="auto",
)
titles = [
    "Command Center",
    "Battery Intelligence",
    "Predictive Maintenance",
    "Fleet Performance",
    "Cost and Energy",
    "Vehicle 360",
    "Scenario Lab",
    "Ask the Fleet",
    "Report Center",
    "Methodology",
]
icons = [
    "space_dashboard",
    "battery_charging_full",
    "build",
    "monitoring",
    "bolt",
    "directions_car",
    "tune",
    "forum",
    "description",
    "info",
]
paths = sorted(Path("pages").glob("[0-9]*.py"))
pages = [
    st.Page(
        str(path),
        title=title,
        icon=f":material/{icon}:",
        default=i == 0,
    )
    for i, (path, title, icon) in enumerate(zip(paths, titles, icons, strict=True))
]
page = st.navigation(pages, position="hidden")
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format='{"severity":"%(levelname)s","event":"%(message)s"}',
)


def main() -> None:
    css()
    active = pages.index(page) + 1
    st.html(
        f"<style>[data-testid=stSidebar] [data-testid=stElementContainer]:nth-child({active+(2 if active<=5 else 3)}) [data-testid=stPageLink-NavLink]{{background:var(--soft)!important;color:var(--green)!important}}</style>"
    )
    with st.sidebar:
        st.html(
            f'<div class="brand">{LOGO}<div>VoltRoute<small>INTELLIGENCE</small></div></div>'
        )
        for i, p in enumerate(pages):
            if i in [0, 5]:
                st.html(
                    '<div class="section">'
                    + ("Fleet operations" if i == 0 else "Workspace")
                    + "</div>"
                )
            st.page_link(p, width="stretch")
        st.html('<div class="section">Global filters</div>')
        all_data, charging, events, metrics = load()
        city = st.selectbox(
            "City", ["All"] + sorted(all_data.city.unique()), key="city"
        )
        model = st.selectbox(
            "Vehicle model", ["All"] + sorted(all_data.model.unique()), key="model"
        )
        status = st.selectbox(
            "End status", ["All", "Active", "Service", "Idle", "Monitor"], key="status"
        )
        earliest, latest = all_data.date.min(), all_data.date.max()
        dates = st.date_input(
            "Reporting period",
            (latest - pd.Timedelta(days=29), latest),
            min_value=earliest,
            max_value=latest,
            format="DD/MM/YYYY",
            key="dates",
        )
        st.toggle("Light mode", key="light")
        st.caption("VoltRoute Mobility · Synthetic fleet")
    if len(dates) != 2:
        st.info("Select an end date to complete the range.")
        return
    start, end = map(pd.Timestamp, dates)
    d = select(all_data, city, model, status, start, end)
    st.html(
        f'<div class="head"><div><div class="eyebrow">VOLTROUTE MOBILITY &nbsp; / &nbsp; {city.upper() if city!="All" else "ALL CITIES"}</div><b>{page.title}</b><div class="sub">{start:%d %b %Y} &nbsp; – &nbsp; {end:%d %b %Y} &nbsp; · &nbsp; {d.vehicle.nunique()} vehicles &nbsp; · &nbsp; {d.city.nunique()} cities</div></div><span class="badge"><span class="dot"></span> Simulated fleet</span></div>'
    )
    if d.empty:
        st.info("No vehicles match these filters. Try another city, model or status.")
        return
    prev = (
        select(
            all_data,
            city,
            model,
            status,
            start - (end - start) - pd.Timedelta(days=1),
            start - pd.Timedelta(days=1),
        )
        if start - (end - start) - pd.Timedelta(days=1) >= earliest
        else d.iloc[:0]
    )

    def subset(df):
        return df[df.vehicle.isin(d.vehicle.unique()) & df.date.between(start, end)]

    st.session_state.context = (d, prev, subset(charging), subset(events), metrics)
    page.run()


try:
    main()
except Exception:
    logging.exception("render_failed_%s", page.title)
    st.error("This view could not load. Reset the filters or refresh to try again.")
