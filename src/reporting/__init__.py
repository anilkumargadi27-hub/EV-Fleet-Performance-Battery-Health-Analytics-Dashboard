from io import BytesIO
import pandas as pd
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from src.measures import MEASURES
from src.insights import fleet, recommendations


def reports(d: pd.DataFrame, ch: pd.DataFrame, ev: pd.DataFrame) -> tuple[bytes, bytes]:
    f = fleet(d)
    actions = recommendations(d, ch, f)
    data = f.reset_index()
    dates = f"{d.date.min():%d %b %Y} - {d.date.max():%d %b %Y}"
    brief = BytesIO()
    p = Canvas(brief, pagesize=A4)
    p.setTitle("VoltRoute | Operations brief")
    p.setFillColorRGB(0.04, 0.10, 0.18)
    p.rect(0, 715, 596, 130, fill=1, stroke=0)

    def label(y, text, size=11, x=38, color="#162a40", bold=False):
        p.setFillColor(color)
        p.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        p.drawString(x, y, str(text))

    label(802, "VOLTROUTE    /    OPERATIONS", 11, color="#47e3ba", bold=True)
    label(764, "Executive fleet brief", 25, color="#ffffff", bold=True)
    label(737, dates + "    |    Simulated fleet", 11, color="#d0edff")
    label(
        681,
        f"{len(f)} vehicles   /   {d.km.sum():,.0f} km   /   INR {d.cost.sum():,.0f} economic cost",
        14,
        bold=True,
    )
    label(
        653,
        f"Average closing health {f.soh.mean():.1f}%   |   Downtime {d.down.sum():,.1f} hours   |   Repairs {len(ev)}",
    )
    label(609, "Inspection priorities", 16, bold=True)
    for j, (v, r) in enumerate(f.head().iterrows()):
        label(580 - 23 * j, f"VR-{v+1:03}     {r.model}    /    {r.city}")
        label(580 - 23 * j, f"{r.risk:.1%} risk within 14 days", x=390)
    label(433, "Annual opportunities", 16, bold=True)
    for i, (_, r) in enumerate(actions.iterrows()):
        label(403 - i * 40, r.Action, 11, bold=True)
        label(387 - i * 40, r.Evidence + "   /   " + r.Owner, 10, color="#526478")
        label(400 - i * 40, f"INR {r['INR / year']:,.0f}", x=436)
    label(
        57,
        "Estimates may overlap. Predicted risks are screening signals. Downtime assumes INR 180/hour.",
        10,
    )
    label(
        38, "VoltRoute Mobility     /     Synthetic operations data", 9, color="#526478"
    )
    p.save()
    buf = BytesIO()
    city = (
        d.groupby("city", observed=True)
        .agg(km=("km", "sum"), cost=("cost", "sum"), downtime=("down", "sum"))
        .reset_index()
    )
    summary = pd.DataFrame(
        {
            "Measure": [fn.__name__ for fn in MEASURES],
            "Value": [fn(d) for fn in MEASURES],
        }
    )
    sheets = {
        "Summary": summary,
        "Fleet": data,
        "Battery": data[["vehicle", "batch", "soh", "loss"]],
        "Maintenance": ev,
        "Charging": ch,
        "Cities": city,
        "Actions": actions,
    }
    import json
    from pathlib import Path

    sheets["Quality - full dataset"] = (
        pd.Series(json.loads(Path("data/quality_report.json").read_text()))
        .rename_axis("Check")
        .reset_index(name="Count")
    )
    with pd.ExcelWriter(buf, engine="xlsxwriter") as writer:
        wb = writer.book
        header = wb.add_format(
            {
                "bg_color": "#12253A",
                "font_color": "#51E9BE",
                "bold": True,
                "valign": "vcenter",
            }
        )
        for name, df in sheets.items():
            df.to_excel(writer, sheet_name=name, index=False, startrow=1, header=False)
            ws = writer.sheets[name]
            ws.write_row(0, 0, df.columns, header)
            ws.set_row(0, 27)
            ws.set_column(0, len(df.columns) - 1, 24)
            ws.set_column(0, 0, 33)
            ws.freeze_panes(1, 1)
            ws.autofilter(0, 0, len(df), len(df.columns) - 1)
            if len(df):
                ws.conditional_format(
                    1,
                    1,
                    len(df),
                    len(df.columns) - 1,
                    {
                        "type": "2_color_scale",
                        "min_color": "#f1fafb",
                        "max_color": "#58CEB6",
                    },
                )
        for idx, c in enumerate([1, 2]):
            chart = wb.add_chart({"type": "column"})
            chart.add_series(
                {
                    "name": city.columns[c],
                    "categories": ["Cities", 1, 0, len(city), 0],
                    "values": ["Cities", 1, c, len(city), c],
                    "fill": {"color": "#078C7A"},
                }
            )
            chart.set_title(
                {"name": ["Distance by city (km)", "Cost by city (INR)"][idx]}
            )
            chart.set_legend({"none": True})
            writer.sheets["Summary"].insert_chart(2 + idx * 17, 3, chart)
    return brief.getvalue(), buf.getvalue()
