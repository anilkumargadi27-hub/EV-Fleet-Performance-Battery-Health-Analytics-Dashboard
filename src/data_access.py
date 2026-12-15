import json
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st


@st.cache_resource(show_spinner=False)
def load() -> tuple:
    def read(name):
        return pd.read_parquet(f"data/processed/{name}.parquet")

    daily = read("daily")
    ch = read("charging")
    ev = read("maintenance")
    cities = read("cities")
    v = read("vehicles").merge(cities)
    key = ["vehicle", "date"]
    daily = daily.merge(v, on=["vehicle", "city_id"]).merge(
        pd.read_parquet("models/predictions.parquet"), on=key, validate="1:1"
    )
    hv = ev[ev.component == "HVAC"].groupby(key).size().rename("hvac")
    peak = (
        ch[(~ch.dc) & ch.start.dt.hour.between(18, 21)]
        .groupby(key)
        .grid.sum()
        .rename("peak")
    )
    daily = daily.join(peak, on=key).join(hv, on=key).fillna({"peak": 0, "hvac": 0})
    daily["cost"] = daily.charge_cost + daily.repair + 180 * daily.down
    daily["status"] = np.select(
        [daily.down > 0, daily.active == 0, daily.soh < 90],
        ["Service", "Idle", "Monitor"],
        default="Active",
    )
    for k in ["status", "city", "model", "segment", "reason", "duty"]:
        daily[k] = daily[k].astype("category")
    if daily.empty or daily.duplicated(key).any() or not daily.risk.between(0, 1).all():
        raise ValueError("Fleet contract failed")
    return (
        daily.sort_values("date"),
        ch,
        ev,
        json.loads(Path("models/metrics.json").read_text()),
    )


def select(
    d: pd.DataFrame,
    city: str,
    model: str,
    status: str,
    start: pd.Timestamp,
    end: pd.Timestamp,
) -> pd.DataFrame:
    sel = d.date.between(start, end)
    for key, value in zip(["city", "model"], [city, model], strict=True):
        if value != "All":
            sel &= d[key] == value
    part = d.loc[sel]
    if status != "All":
        last = part.drop_duplicates("vehicle", keep="last")
        part = part[part.vehicle.isin(last.loc[last.status == status, "vehicle"])]
    return part
