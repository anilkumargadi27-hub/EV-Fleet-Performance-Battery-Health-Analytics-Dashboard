import pandas as pd
import numpy as np
from src.measures import ratio


def fleet(d: pd.DataFrame) -> pd.DataFrame:
    f = (
        d.sort_values("date")
        .groupby("vehicle")
        .agg(
            model=("model", "last"),
            city=("city", "last"),
            status=("status", "last"),
            km=("km", "sum"),
            days=("date", "size"),
            opening=("soh", "first"),
            soh=("soh", "last"),
            active=("active", "sum"),
            down=("down", "sum"),
            sessions=("sessions", "sum"),
            fast=("fast", "sum"),
            energy=("energy", "sum"),
            spend=("cost", "sum"),
            risk=("risk", "last"),
            segment=("segment", "last"),
            failures=("failures", "sum"),
            batch=("batch", "last"),
        )
    )
    f["utilization"] = 100 * f.active / (12 * f.days - f.down).replace(0, np.nan)
    f["cost_km"] = f.spend / f.km.replace(0, np.nan)
    f["intensity"] = f.energy / f.km.replace(0, np.nan)
    f["dc"] = 100 * f.fast / f.sessions.replace(0, np.nan)
    f["loss"] = f.opening - f.soh
    f["health"] = 0.6 * f.soh + 40 * (1 - f.down / (12 * f.days))
    f["reason"] = np.select(
        [
            f.utilization < 55,
            f.intensity
            > 1.12 * f.groupby("model", observed=True).intensity.transform("median"),
            f.down > f.days * 0.24,
            f.soh < 90,
        ],
        ["Low usage", "Energy above peers", "Repair time", "Battery wear"],
        default="Within range",
    )
    return f.sort_values("risk", ascending=False)


def scenario(
    d: pd.DataFrame,
    ch: pd.DataFrame,
    fast: float,
    off: float,
    prevent: float,
    coach: float,
) -> dict:
    """Rates are fractions. Change charger type only on DC-capable vehicles."""
    annual = 365 / d.date.nunique()
    dc = ch.dc.astype(bool)
    eligible = ch.vehicle.isin(d.loc[d.model != "Mahindra Treo", "vehicle"])
    kwh = ch.grid.sum()
    delta = ch.loc[dc, "grid"].sum() - ch.loc[eligible, "grid"].sum() * fast
    peak = ch.loc[(~dc) & ch.start.dt.hour.between(18, 21), "grid"].sum()
    energy = (
        ch.cost.sum()
        - delta * 5
        - min(peak, max(0, kwh - ch.loc[eligible, "grid"].sum() * fast)) * 3.8 * off
    )
    hours = d.down.sum() * 0.18 * prevent
    saved = (
        ch.cost.sum()
        - energy * (1 - 0.06 * coach)
        + 180 * hours
        + d.repair.sum() * 0.08 * prevent
    )
    return dict(
        savings=saved * annual,
        hours=hours * annual,
        months=ratio(delta, max(kwh, 1)) * 6,
        energy=kwh * 0.06 * coach * annual,
    )


def recommendations(d: pd.DataFrame, ch: pd.DataFrame, f: pd.DataFrame) -> pd.DataFrame:
    annual = 365 / d.date.nunique()
    rows = []

    def add(title, team, severity, evidence, amount, confidence):
        if amount > 0:
            rows.append(
                [title, team, severity, evidence, round(amount * annual), confidence]
            )

    peak = ch.loc[(~ch.dc) & ch.start.dt.hour.between(18, 21), "grid"].sum()
    dc = ch.loc[ch.dc, "grid"].sum()
    add(
        "Shift evening AC sessions",
        "Charging",
        "Medium",
        f"{peak:,.0f} peak kWh",
        peak * 3.8 * 0.5,
        "High",
    )
    add(
        "Review rapid charging",
        "Energy",
        "Medium",
        f"{dc:,.0f} DC kWh",
        dc * 5 * 0.15,
        "Medium",
    )
    top = f.head(5)
    add(
        "Inspect priority vehicles",
        "Service",
        "High",
        f"{top.down.sum():,.1f} h lost in top five",
        top.down.sum() * 180 * 0.18,
        "Low",
    )
    repeat = f[f.failures >= 2]
    add(
        "Audit repeat repairs",
        "Workshop",
        "High",
        f"{len(repeat)} repeat vehicles",
        d[d.vehicle.isin(repeat.index)].repair.sum() * 0.08,
        "Medium",
    )
    hungry = f[f.reason == "Energy above peers"]
    add(
        "Coach high-use drivers",
        "Drivers",
        "Medium",
        f"{len(hungry)} above peer threshold",
        d[d.vehicle.isin(hungry.index)].charge_cost.sum() * 0.06,
        "Medium",
    )
    low = f[f.utilization < 55]
    add(
        "Rebalance idle shifts",
        "Dispatch",
        "Medium",
        f"{len(low)} below 55% use",
        ((low.days * 12 - low.down) * 0.55 - low.active).sum() * 180 * 0.1,
        "Low",
    )
    weak = f[f.soh < 90]
    add(
        "Check weak packs",
        "Battery",
        "High",
        f"{len(weak)} below 90% SoH",
        d[d.vehicle.isin(weak.index)].charge_cost.sum() * 0.025,
        "Low",
    )
    add(
        "Reduce idle drain",
        "Operations",
        "Low",
        f"{d.idle.sum():,.0f} idle kWh",
        d.idle.sum() * 0.25 * ratio(ch.cost.sum(), ch.grid.sum()),
        "Medium",
    )
    return pd.DataFrame(
        rows,
        columns=["Action", "Owner", "Priority", "Evidence", "INR / year", "Confidence"],
    ).sort_values("INR / year", ascending=False)
