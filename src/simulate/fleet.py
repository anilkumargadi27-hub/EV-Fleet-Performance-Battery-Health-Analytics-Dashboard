"""Reproducible fleet simulator. All tariffs, behaviours and hazards are assumptions."""

from pathlib import Path
import pandas as pd
import numpy as np

CITIES = [
    "Hyderabad",
    "Bengaluru",
    "Chennai",
    "Mumbai",
    "Delhi NCR",
    "Pune",
    "Kolkata",
    "Ahmedabad",
]
MODELS = [
    "Tata Nexon EV",
    "Tata Tigor EV",
    "MG ZS EV",
    "Mahindra e-Verito",
    "Mahindra Treo",
    "Tata Ace EV",
]
COMPONENTS = ["Brakes", "HVAC", "12V battery", "Tyres", "Drive unit"]
DATES = pd.date_range("2025-12-01", periods=365)
ROOT = Path("data")


def write(df: pd.DataFrame, name: str, folder: str = "raw") -> None:
    target = ROOT / folder
    target.mkdir(exist_ok=True, parents=True)
    df.to_parquet(target / f"{name}.parquet", index=False, compression="zstd")


def simulate(seed: int = 42) -> None:
    rng = np.random.default_rng(seed)
    n = 150
    v = np.arange(n)
    city = rng.permutation(np.repeat(range(8), [24, 26, 18, 20, 24, 16, 12, 10]))
    m = rng.permutation(np.repeat(range(6), [35, 30, 15, 20, 25, 25]))
    cap = np.array([45, 26, 50.3, 21.2, 7.37, 21.3])[m]
    batch = rng.integers(1, 11, n)
    age = (11 - batch) * 46 + rng.integers(10, 46, n)
    hot = batch == 4
    weak = np.isin(city, [2, 6, 7])
    poor = np.isin(v, rng.choice(v, 10, replace=False))
    driver = rng.permutation(v)
    harsh = driver % 9 == 0
    propensity = rng.uniform(0.65, 1.25, n) + harsh * 1.65
    braking = rng.poisson(13 * propensity)
    accel = rng.poisson(18 * propensity)
    score = np.clip(108 - braking * 0.7 - accel * 0.65, 35, 99)
    write(
        pd.DataFrame(
            dict(
                driver=driver,
                brakes_per_1000km=braking,
                accelerations_per_1000km=accel,
                score=score.round(1),
            )
        ),
        "drivers",
    )
    write(
        pd.DataFrame(
            dict(
                city_id=range(8),
                city=CITIES,
                lat=[17.39, 12.97, 13.08, 19.08, 28.61, 18.52, 22.57, 23.02],
                lon=[78.49, 77.59, 80.27, 72.88, 77.21, 73.86, 88.36, 72.57],
            )
        ),
        "cities",
    )
    write(
        pd.DataFrame(
            dict(
                vehicle=v,
                city_id=city,
                model=np.array(MODELS)[m],
                capacity=cap,
                rated_km=np.array([489, 315, 461, 181, 110, 154])[m],
                batch=batch,
                purchased=DATES[0] - pd.to_timedelta(age, unit="D"),
                duty=np.where(m == 5, "Delivery", "Ride-hailing"),
            )
        ),
        "vehicles",
    )
    write(
        pd.DataFrame(
            dict(
                vehicle=v,
                weak=weak,
                chronic=poor,
                harsh=harsh,
                batch_defect=hot,
                hvac_defect=m == 1,
            )
        ),
        "planted",
        "ground_truth",
    )
    soh = 100 - age * rng.uniform(0.006, 0.016, n) - hot * 2.5
    random_effect = rng.lognormal(0, 0.16, n)
    component_age = rng.uniform(0.05, 1, (5, n)) * age
    daily = []
    sessions = []
    events = []
    truth = []
    carry = np.zeros(n)
    for day, date in enumerate(DATES):
        mon = date.month - 1
        temp = (
            np.array([26, 23, 29, 27, 24, 24, 27, 28])[city]
            + np.array([5, 3, 4, 3, 12, 4, 7, 8])[city]
            * np.cos((mon - 4.9) * np.pi / 6)
            + rng.normal(0, 1.9, 8)[city]
        )
        rain = rng.random(8)[city] < (0.59 if mon in [5, 6, 7, 8] else 0.09)
        demand = (
            1 + 0.10 * (date.dayofweek >= 5) + 0.12 * (mon in [9, 10, 11]) - 0.06 * rain
        )
        wear = (1 + (95 - score) / 80 + poor * 0.68 + rain * 0.22) * demand
        scale = np.array([430, 600, 800, 350, 1650])[:, None]
        hazard = 1.8 / scale * (component_age / scale) ** 0.8 * wear
        hazard[1] *= (1 + (temp > 30) * 0.8 + (m == 1) * 4) * (m != 4)
        hazard[3] *= 1 + rain * 0.4
        failure = rng.random((5, n)) < 1 - np.exp(-hazard)
        down = carry.copy()
        for c, i in zip(*np.where(failure), strict=True):
            hours = round(rng.uniform(2, [7, 12, 4, 6, 25][c]), 1)
            down[i] += hours
            events.append(
                (
                    i,
                    date,
                    COMPONENTS[c],
                    round(rng.uniform(0.55, 1.5) * [2400, 3800, 4500, 3400, 16000][c]),
                    round(220 * hours),
                    hours,
                )
            )
        carry = np.maximum(down - 12, 0)
        down = np.minimum(down, 12)
        active = np.minimum(
            12 - down,
            np.clip(
                rng.normal(8.6, 0.95, n) * demand - weak * 0.75 - poor * 2.8, 0, 12
            ),
        )
        active[rng.random(n) < 0.043] = 0
        spike = (rng.random(n) < 0.012) & (active > 0)
        km = active * np.array([18, 17, 18, 16, 10, 11])[m] * rng.uniform(0.8, 1.12, n)
        idle = np.maximum(0.01, rng.normal(0.21, 0.06, n)) * (1 + spike * 6)
        energy = (
            km
            * np.array([0.131, 0.113, 0.148, 0.118, 0.059, 0.153])[m]
            * (
                1
                + np.maximum(temp - 26, 0) * 0.009
                + rain * 0.055
                + (90 - score) * 0.003
                + poor * 0.14
                + spike * 0.33
            )
            * rng.uniform(0.94, 1.06, n)
            + idle
        )
        fast = (rng.random(n) < (0.21 + weak * 0.23 + poor * 0.16)) & (m != 4)
        eff = np.clip(
            rng.normal(0.912, 0.018, n) - fast * 0.024 - spike * 0.115, 0.65, 0.98
        )
        cycles = energy / cap
        count = np.where(active > 0, np.ceil(cycles / 0.85), 0).astype(int)
        share = energy / np.maximum(count, 1)
        cost = np.zeros(n)
        for slot in range(count.max()):
            ids = v[count > slot]
            dc = fast[ids]
            hr = np.where(
                slot > 0,
                13,
                np.where(
                    dc,
                    rng.integers(14, 22, len(ids)),
                    rng.choice([18, 19, 20, 22, 23], len(ids)),
                ),
            )
            tariff = (
                np.array([7.4, 7.1, 7.6, 9.1, 6.6, 8.2, 7.8, 6.9])[city[ids]]
                + dc * 5
                + np.where(hr >= 22, -1.4, np.where(hr >= 18, 2.4, 0))
            )
            kwh = share[ids] / eff[ids]
            hours = kwh / np.where(
                dc, np.minimum(35, cap[ids] * 0.9), np.where(m[ids] == 4, 2, 3.6)
            )
            start = date + pd.to_timedelta(
                hr * 60 + rng.integers(0, 55, len(ids)), unit="m"
            )
            cost[ids] += np.round(kwh * tariff, 2)
            sessions.append(
                pd.DataFrame(
                    dict(
                        vehicle=ids,
                        date=date,
                        start=start,
                        end=start + pd.to_timedelta(np.ceil(hours * 60), unit="m"),
                        dc=dc,
                        grid=kwh.round(3),
                        delivered=share[ids].round(3),
                        tariff=tariff.round(2),
                        cost=(kwh * tariff).round(2),
                    )
                )
            )
        component_age += km / 130
        component_age[failure] = 0
        accel_temp = np.exp(3250 * (1 / 298.15 - 1 / (temp + 273.15)))
        c_rate = np.where(fast, np.minimum(35 / cap, 0.9), np.minimum(3.6 / cap, 0.28))
        soh -= (
            random_effect
            * accel_temp
            * (
                0.0034
                + 0.009 * cycles * (1 + 0.3 * fast + 0.24 * c_rate + 0.45 * share / cap)
            )
            * (1 + 0.95 * hot)
        )
        truth.append(
            pd.DataFrame(
                dict(
                    vehicle=v,
                    date=date,
                    true_soh=soh.copy(),
                    anomaly=spike,
                    failed=failure.any(0),
                )
            )
        )
        daily.append(
            pd.DataFrame(
                dict(
                    vehicle=v,
                    date=date,
                    driver=driver,
                    city=np.array(CITIES)[city],
                    km=km,
                    active=active,
                    energy=energy,
                    idle=idle,
                    down=down,
                    temp=temp,
                    soh=soh + rng.normal(0, 0.12, n),
                    charge_cost=cost,
                )
            ).round(3)
        )
    clean = pd.concat(daily, ignore_index=True)
    write(pd.concat(truth, ignore_index=True), "truth", "ground_truth")
    write(pd.concat(sessions, ignore_index=True), "charging")
    write(
        pd.DataFrame(
            events, columns=["vehicle", "date", "component", "parts", "labour", "hours"]
        ),
        "maintenance",
    )
    trips = clean.loc[
        clean.active > 0, ["vehicle", "date", "driver", "km", "active"]
    ].copy()
    counts = np.maximum(1, np.ceil(trips.km / 24).astype(int))
    trips = trips.loc[trips.index.repeat(counts)].copy()
    weights = pd.Series(rng.uniform(0.4, 1.6, len(trips)), index=trips.index)
    trips[["km", "active"]] = trips[["km", "active"]].mul(
        weights / weights.groupby(level=0).transform("sum"), axis=0
    )
    write(trips.assign(trip_id=np.arange(len(trips))).round(3), "trips")
    dirty = clean.copy()
    dirty["unit"] = "kWh"
    dirty["date"] = dirty.date.dt.strftime("%Y-%m-%dT00:00:00+05:30")
    dirty.loc[::31, "date"] = (
        clean.date[::31].dt.tz_localize("Asia/Kolkata").dt.tz_convert("UTC").astype(str)
    )
    dirty.loc[::21, "unit"] = "Wh"
    dirty.loc[::21, "energy"] *= 1000
    dirty.loc[::13, "city"] = dirty.city[::13].str.upper().replace({"HYDERABAD": "hyd"})
    dirty.loc[::211, "km"] = -7
    dirty.loc[::173, "soh"] = 125
    dirty.loc[::137, "energy"] *= 20
    for col in ["temp", "idle", "soh"]:
        dirty.loc[rng.random(len(clean)) < 0.03, col] = np.nan
    write(pd.concat([dirty, dirty.iloc[::90]]), "daily")
