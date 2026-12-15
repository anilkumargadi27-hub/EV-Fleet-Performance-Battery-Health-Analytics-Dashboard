"""Build reports and refresh the numerical README sections from the default view."""

from pathlib import Path
from src.data_access import load
from src.insights import fleet
from src.reporting import reports
from src.measures import MEASURES, availability, cost_km, degradation
import pandas as pd


def publish() -> None:
    raw, ch, ev, m = load()
    start = raw.date.max() - pd.Timedelta(days=29)
    d = raw[raw.date >= start]
    ch = ch[ch.date >= start]
    ev = ev[ev.date >= start]
    f = fleet(d)
    pdf, book = reports(d, ch, ev)
    Path("reports").mkdir(exist_ok=True)
    Path("reports/executive_brief.pdf").write_bytes(pdf)
    Path("reports/fleet_summary.xlsx").write_bytes(book)
    energy = d.groupby("city", observed=True).agg(
        km=("km", "sum"), cost=("cost", "sum")
    )
    cpk = energy.cost / energy.km
    hvac = (
        ev[ev.component == "HVAC"]
        .merge(f[["model"]], left_on="vehicle", right_index=True)
        .model.value_counts()
    )
    batch = f.groupby("batch").loss.mean()
    stats = f"""## What the fleet shows

The default window covers **{start:%d %b %Y} to {d.date.max():%d %b %Y}**. These findings describe a deterministic simulation.

- The {len(f)} vehicles travelled **{d.km.sum():,.0f} km** at **{availability(d):.2%} availability**, with {d.down.sum():,.1f} hours lost to service.
- Fleet cost was **INR {cost_km(d):.2f}/km** including lost time. {cpk.idxmax()} was highest at INR {cpk.max():.2f}/km. Compare duty mix before shifting vehicles.
- Batch {batch.idxmax()} lost **{batch.max():.2f} percentage points** of observed health against a fleet mean of {degradation(d):.2f}. Check pack history before assigning more rapid charging.
- {hvac.idxmax()} recorded **{hvac.max()} of {len(ev[ev.component=="HVAC"])} HVAC events**. Review repeat incidents and normalize by fleet size.
- Shifting half of {d.peak.sum():,.0f} eligible evening AC kWh to off-peak rates would save **INR {d.peak.sum()*1.9:,.0f}** over this window at the simulated INR 3.80/kWh spread.

## Held-out results

| Task | Metric | Model | Reference |
|---|---|---:|---:|
| Battery forecast | 30-day MAE in percentage points ↓ | {m['battery']['mae']:.3f} | {m['battery']['baseline']:.3f} last reading |
| Anomalies | F1 ↑ | {m['anomaly']['f1']:.3f} | {m['anomaly']['baseline']:.3f} robust threshold |
| Breakdown in 14 days | Average precision ↑ | {m['maintenance']['pr_auc']:.3f} | {m['maintenance']['baseline']:.3f} prevalence |
| Vehicle profiles | Silhouette ↑ | {m['segments']['silhouette']:.3f} | {m['segments']['baseline']:.3f} mileage quartiles |

The maintenance model reached {m['maintenance']['precision']:.1%} precision and {m['maintenance']['recall']:.1%} recall on {m['maintenance']['examples']:,} held-out vehicle-days at the validation-selected threshold. Its advantage over prevalence is small. Use it to prioritize checks, never to certify safety. The battery band covered {m['battery']['coverage']:.1%} of true 30-day observations, suggesting conservative intervals. Cost decomposition is an accounting identity, with reconciliation error of {m['costs']['reconciliation_mae']:.2g} INR/km. See [model cards](docs/model_cards) and [raw metrics](models/metrics.json).
"""
    path = Path("README.md")
    before, _, tail = path.read_text().partition("<!-- generated -->")
    after = tail.partition("<!-- end -->")[2]
    path.write_text(before + "<!-- generated -->\n" + stats + "<!-- end -->" + after)
    definitions = "Opening SoH = CALCULATE(AVERAGE(Ops[soh]),FIRSTDATE(Ops[date]))\nClosing SoH = CALCULATE(AVERAGE(Ops[soh]),LASTDATE(Ops[date]))\n"
    Path("powerbi/measures.dax").write_text(
        definitions
        + "\n".join(f"{fn.__name__} = {fn.__doc__}" for fn in MEASURES)
        + "\n"
    )


if __name__ == "__main__":
    publish()
