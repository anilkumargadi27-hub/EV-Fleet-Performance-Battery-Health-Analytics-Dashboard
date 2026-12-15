"""Only allowlisted SQL is executed. User text never becomes SQL."""

import re
import duckdb
import pandas as pd
from src.simulate.fleet import CITIES

INTENTS = [
    (
        "Which city has the highest cost per km?",
        "city.*cost|cost.*city|compare",
        "city, sum(cost)/nullif(sum(km),0) as inr_km",
        "city",
    ),
    (
        "Which batteries have lowest health?",
        "lowest|weakest|battery health",
        "vehicle, 100-arg_max(soh,date) as wear_pct",
        "vehicle",
    ),
    (
        "Show the least efficient vehicles",
        "least efficient|inefficient",
        "vehicle,sum(energy)/nullif(sum(km),0) as kwh_km",
        "vehicle",
    ),
    (
        "Which model needs most repairs?",
        "model.*(repair|maintenance)",
        "model,sum(failures) as events",
        "model",
    ),
    (
        "What is our cost per km?",
        "cost per|cost/km",
        "sum(cost)/nullif(sum(km),0) as inr_km",
        "",
    ),
    ("Which city has most downtime?", "downtime", "city,sum(down) as hours", "city"),
    (
        "Which vehicles have high failure risk?",
        "risk|fail",
        "vehicle,arg_max(risk,date) as probability",
        "vehicle",
    ),
    (
        "How much electricity was used?",
        "electricity|energy use",
        "city,sum(grid) as kwh",
        "city",
    ),
    (
        "Who uses fast charging most?",
        "fast charg|rapid charg",
        "vehicle,sum(fast) as sessions",
        "vehicle",
    ),
    (
        "Which battery batch degrades fastest?",
        "batch|degrad",
        "batch,avg(loss) as loss_pp",
        "batch",
    ),
    (
        "Monthly maintenance expenses",
        "monthly maintenance|repair cost",
        "date_trunc('month',date) as period,sum(repair) as inr",
        "period",
    ),
    (
        "How much CO2 was avoided?",
        "carbon|co2|emission",
        "city,sum(km*.18-grid*.71) as avoided_kg",
        "city",
    ),
    (
        "Show monthly availability",
        "availab",
        "date_trunc('month',date) as period,100-100*avg(down)/12 as availability_pct",
        "period",
    ),
    (
        "Which drivers use most energy per km?",
        "driver",
        "driver,sum(energy)/nullif(sum(km),0) as kwh_km",
        "driver",
    ),
    ("Show idle drain", "idle", "vehicle,avg(idle) as kwh_day", "vehicle"),
    (
        "Show distance by model",
        "distance|mileage",
        "model,sum(km) as distance_km",
        "model",
    ),
    (
        "Which cities have most charging sessions?",
        "charging session",
        "city,sum(sessions) as sessions",
        "city",
    ),
    (
        "Show fleet utilization",
        "utili",
        "model,100*sum(active)/nullif(12*count(*)-sum(down),0) as usage_pct",
        "model",
    ),
    (
        "Off-peak charging savings",
        "off.peak",
        "city,sum(peak)*3.8 as potential_inr",
        "city",
    ),
    (
        "Which vehicles have repeat HVAC repairs?",
        "hvac",
        "vehicle,sum(hvac) as events",
        "vehicle",
    ),
]


def ask(q: str, d: pd.DataFrame) -> pd.DataFrame:
    text = q.lower().strip()
    matches = [i for i in INTENTS if re.search(i[1], text)]
    if not matches:
        return pd.DataFrame()
    _, _, fields, group = matches[0]
    cities = [c for c in CITIES if c.lower() in text] or CITIES
    db = duckdb.connect(config={"threads": 1})
    db.register("ops", d)
    source = "ops"
    if group == "batch":
        source = "(SELECT batch,city,vehicle,arg_min(soh,date)-arg_max(soh,date) as loss FROM ops GROUP BY ALL)"
    query = f"SELECT {fields} FROM {source} WHERE city IN (SELECT unnest(?))"
    if group:
        query += (
            " GROUP BY ALL"
            + (" HAVING sum(hvac)>1" if "hvac" in fields else "")
            + " ORDER BY 2 DESC NULLS LAST LIMIT 10"
        )
    result = db.execute(query, [cities]).df().round(4)
    db.close()
    return result
