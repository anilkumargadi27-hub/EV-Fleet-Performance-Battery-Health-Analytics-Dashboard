"""Context is a filtered daily fact table. Ratios are expressed as fractions."""

import pandas as pd
import numpy as np


def ratio(a: float, b: float) -> float:
    return float(a / b) if b > 0 else np.nan


def availability(d: pd.DataFrame) -> float:
    """DIVIDE(12*COUNTROWS(Ops)-SUM(Ops[down]),12*COUNTROWS(Ops))"""
    return 1 - ratio(d.down.sum(), 12 * len(d))


def utilization(d: pd.DataFrame) -> float:
    """DIVIDE(SUM(Ops[active]),12*COUNTROWS(Ops)-SUM(Ops[down]))"""
    return ratio(d.active.sum(), 12 * len(d) - d.down.sum())


def degradation(d: pd.DataFrame) -> float:
    """AVERAGEX(VALUES(Ops[vehicle]),[Opening SoH]-[Closing SoH])"""
    by = d.sort_values("date").groupby("vehicle").soh
    return float((by.first() - by.last()).mean())


def cost_km(d: pd.DataFrame) -> float:
    """DIVIDE(SUM(Ops[charge_cost])+SUM(Ops[repair])+180*SUM(Ops[down]),SUM(Ops[km]))"""
    return ratio(d.charge_cost.sum() + d.repair.sum() + 180 * d.down.sum(), d.km.sum())


def energy_km(d: pd.DataFrame) -> float:
    """DIVIDE(SUM(Ops[energy]),SUM(Ops[km]))"""
    return ratio(d.energy.sum(), d.km.sum())


def downtime(d: pd.DataFrame) -> float:
    """SUM(Ops[down])"""
    return float(d.down.sum())


def mtbf(d: pd.DataFrame) -> float:
    """DIVIDE(SUM(Ops[active]),SUM(Ops[failures]))"""
    return ratio(d.active.sum(), d.failures.sum())


def efficiency(d: pd.DataFrame) -> float:
    """DIVIDE(SUM(Ops[delivered]),SUM(Ops[grid]))"""
    return ratio(d.delivered.sum(), d.grid.sum())


def avoided(d: pd.DataFrame) -> float:
    """0.18*SUM(Ops[km])-0.71*SUM(Ops[grid])"""
    return float(0.18 * d.km.sum() - 0.71 * d.grid.sum())


MEASURES = [
    availability,
    utilization,
    degradation,
    cost_km,
    energy_km,
    downtime,
    mtbf,
    efficiency,
    avoided,
]
