import json
import numpy as np
import pandas as pd
from src.simulate.fleet import CITIES, ROOT, write


def validate(frame: pd.DataFrame, keys: list[str]) -> None:
    if frame.empty or frame.duplicated(keys).any() or frame.isna().any().any():
        raise ValueError(f"Invalid data for {keys}")


def clean() -> None:
    def read(name):
        return pd.read_parquet(ROOT / "raw" / f"{name}.parquet")

    raw = read("daily")
    raw["date"] = (
        pd.to_datetime(raw.date, format="mixed", utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    d = raw.drop_duplicates(["vehicle", "date"]).sort_values(["date", "vehicle"]).copy()
    categories = {c.lower(): c for c in CITIES} | {"hyd": "Hyderabad"}
    d["city"] = d.city.str.lower().map(categories)
    wh = d.unit == "Wh"
    d.loc[wh, "energy"] /= 1000
    vehicles = read("vehicles")
    d["model"] = d.vehicle.map(vehicles.set_index("vehicle").model)
    missing = d.isna().sum().sum()
    invalid = (d.km < 0) | (d.soh > 100)
    d.loc[d.km < 0, "km"] = np.nan
    d.loc[d.soh > 100, "soh"] = np.nan
    d["km"] = d.km.fillna(d.groupby(["model", "date"]).km.transform("median")).where(
        d.active > 0, 0
    )
    d["soh"] = d.groupby("vehicle").soh.ffill()
    for col in ["soh", "temp", "idle"]:
        d[col] = d[col].fillna(d.groupby(["date", "model"])[col].transform("median"))
    ch = read("charging")
    daily = (
        ch.groupby(["vehicle", "date"])
        .agg(
            grid=("grid", "sum"),
            delivered=("delivered", "sum"),
            sessions=("dc", "size"),
            fast=("dc", "sum"),
        )
        .reset_index()
    )
    d = d.merge(daily, how="left").fillna(0)
    rate = d.energy / d.km.where(d.km > 1)
    g = rate.groupby([d.model, d.date])
    med = g.transform("median")
    mad = (
        (rate - med)
        .abs()
        .groupby([d.model, d.date])
        .transform("median")
        .clip(lower=0.001)
    )
    q1 = g.transform("quantile", 0.25)
    q3 = g.transform("quantile", 0.75)
    flag = ((rate - med).abs() * 0.6745 / mad > 3.5) & (
        (rate > q3 + 1.5 * (q3 - q1)) | (rate < q1 - 1.5 * (q3 - q1))
    )
    spikes = (d.energy > d.delivered * 2 + 0.8) & (d.energy > 1)
    d["flagged"] = flag | spikes
    d.loc[spikes, "energy"] = d.loc[spikes, "delivered"]
    d.loc[d.active == 0, "energy"] = d.loc[d.active == 0, "idle"]
    maint = read("maintenance")
    repair = (
        maint.assign(repair=maint.parts + maint.labour)
        .groupby(["vehicle", "date"])
        .agg(repair=("repair", "sum"), failures=("parts", "size"))
        .reset_index()
    )
    d = d.merge(repair, how="left").fillna(0)
    d = (
        d.drop(columns=["model", "unit"])
        .merge(read("cities")[["city", "city_id"]])
        .drop(columns="city")
    )
    d = d.sort_values(["vehicle", "date"]).reset_index(drop=True)
    validate(d, ["vehicle", "date"])
    if not (
        d.soh.between(0, 100).all()
        and (d.active + d.down <= 12.001).all()
        and (d.km >= 0).all()
    ):
        raise ValueError("Invalid daily telemetry")
    for name, frame in dict(
        vehicles=vehicles,
        drivers=read("drivers"),
        cities=read("cities"),
        charging=ch,
        maintenance=maint,
        daily=d,
        trips=read("trips"),
    ).items():
        if frame.empty or frame.isna().any().any():
            raise ValueError(name)
        for c in frame.select_dtypes("float64"):
            frame[c] = frame[c].astype("float32")
        write(frame, name, "processed")
    report = dict(
        raw_rows=len(raw),
        clean_rows=len(d),
        duplicates=len(raw) - len(d),
        missing_cells=int(missing),
        unit_conversions=int(wh.sum()),
        invalid_readings=int(invalid.sum()),
        outlier_flags=int(d.flagged.sum()),
        energy_reconciled=int(spikes.sum()),
        trips=len(read("trips")),
        sessions=len(ch),
        events=len(maint),
    )
    (ROOT / "quality_report.json").write_text(json.dumps(report, indent=2))
