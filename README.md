# VoltRoute Intelligence

[![Open live fleet dashboard](https://img.shields.io/badge/Render-Open%20dashboard-087E68?style=for-the-badge)](https://voltroute-intelligence.onrender.com)
[![Fleet quality](https://github.com/anilkumargadi27-hub/EV-Fleet-Performance-Battery-Health-Analytics-Dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/anilkumargadi27-hub/EV-Fleet-Performance-Battery-Health-Analytics-Dashboard/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3476AA)
![DuckDB](https://img.shields.io/badge/SQL-DuckDB-F9CE34)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF5263)

**[Open the public dashboard](https://voltroute-intelligence.onrender.com) · [Executive PDF](reports/executive_brief.pdf) · [Excel report](reports/fleet_summary.xlsx) · [Screenshot gallery](reports/screenshots)**

![Command Center showing a fleet map, availability, vehicle status and inspection priorities](reports/screenshots/01.jpg)

VoltRoute Mobility is a fictional Indian electric fleet operator. The application connects vehicle performance, battery health, charging tariffs and maintenance incidents to a weekly operations review. No login, API key or external database is required. The free Render instance may take time to wake after inactivity.

## Explore the product

1. Start in **Command Center**, select a city and compare the period with the preceding window. The status filter selects vehicles by their final recorded day.
2. Check **Battery Intelligence** and **Vehicle 360** for pack history, a 30-day forecast and a diagnosis tied to observed readings.
3. Use **Predictive Maintenance** and **Fleet Performance** to compare the service queue with downtime, model peers and driver-related energy signals.
4. Open **Cost and Energy**, then move the **Scenario Lab** sliders to estimate tariff, coaching and service opportunities. Annualized scenarios are assumptions. Individual recommendations can overlap.
5. Try “Compare Pune and Chennai” in **Ask the Fleet**. Only allowlisted SQL templates run, with city parameters bound separately.
6. Export the selected period in **Report Center**. Review **Methodology** for cleaning counts, measure definitions and evaluation limitations.

<!-- generated -->
## What the fleet shows

The default window covers **01 Nov 2026 to 30 Nov 2026**. These findings describe a deterministic simulation.

- The 150 vehicles travelled **584,288 km** at **99.66% availability**, with 183.4 hours lost to service.
- Fleet cost was **INR 1.76/km** including lost time. Ahmedabad was highest at INR 2.32/km. Compare duty mix before shifting vehicles.
- Batch 4 lost **0.60 percentage points** of observed health against a fleet mean of 0.29. Check pack history before assigning more rapid charging.
- Tata Tigor EV recorded **4 of 6 HVAC events**. Review repeat incidents and normalize by fleet size.
- Shifting half of 32,202 eligible evening AC kWh to off-peak rates would save **INR 61,185** over this window at the simulated INR 3.80/kWh spread.

## Held-out results

| Task | Metric | Model | Reference |
|---|---|---:|---:|
| Battery forecast | 30-day MAE in percentage points ↓ | 0.070 | 0.332 last reading |
| Anomalies | F1 ↑ | 0.964 | 0.900 robust threshold |
| Breakdown in 14 days | Average precision ↑ | 0.144 | 0.137 prevalence |
| Vehicle profiles | Silhouette ↑ | 0.131 | 0.061 mileage quartiles |

The maintenance model reached 16.3% precision and 9.7% recall on 7,050 held-out vehicle-days at the validation-selected threshold. Its advantage over prevalence is small. Use it to prioritize checks, never to certify safety. The battery band covered 99.6% of true 30-day observations, suggesting conservative intervals. Cost decomposition is an accounting identity, with reconciliation error of 4e-08 INR/km. See [model cards](docs/model_cards) and [raw metrics](models/metrics.json).
<!-- end -->

## Architecture

```mermaid
flowchart TD
    A["Seeded fleet simulation"] --> B["Messy telemetry"]
    A --> H["Hidden evaluation data"]
    B --> C["Validation and cleaning"]
    C --> D["Parquet and DuckDB views"]
    D --> E["Rolling features"]
    E --> F["Offline training"]
    F --> G["Predictions and model cards"]
    H --> I["Evaluation only"]
    G --> I
    D --> J["Shared measures"]
    G --> J
    J --> K["Scenarios and recommendations"]
    K --> L["Streamlit, PDF and Excel"]
```

```mermaid
erDiagram
  VEHICLE ||--o{ DAILY_OPS : operates
  DRIVER ||--o{ DAILY_OPS : drives
  CITY ||--o{ DAILY_OPS : hosts
  DATE ||--o{ DAILY_OPS : indexes
  VEHICLE ||--o{ CHARGING : charges
  VEHICLE ||--o{ MAINTENANCE : receives
  VEHICLE ||--o{ TRIPS : serves
  DRIVER ||--o{ TRIPS : completes
```

[Architecture and assumptions](docs/architecture.md) · [Dictionary](docs/data_dictionary.md) · [SQL analyses](sql/analysis.sql) · [EDA notebook](notebooks/01_exploratory_analysis.ipynb)

## Local setup

Use Python 3.12 and run from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
make run
```

On Windows use `.venv\Scripts\Activate.ps1` and `streamlit run app.py`. The committed sample runs immediately. For a lean web installation use requirements.txt only.

| Command | Purpose |
|---|---|
| make data | Recreate raw and hidden data, validate SQL, refit offline and refresh reports |
| make lint | Check Ruff and Black |
| make test | Run the isolated pipeline rebuild and all-view AppTest suite with a coverage gate |
| make screenshots | Capture the running app after installing Chromium with playwright install chromium |
| python -m scripts.publish | Refresh the PDF, Excel, DAX and computed findings |

## Power BI equivalents

| Python measure | DAX logic |
|---|---|
| availability | Available shift hours divided by scheduled hours |
| utilization | Active hours divided by available hours |
| degradation | Average per-pack first minus last SoH |
| cost_km | Energy, repair and downtime expense divided by distance |
| energy_km | Energy divided by distance |
| downtime | Sum of unavailable shift hours |
| mtbf | Active hours divided by breakdowns |
| efficiency | Delivered kWh divided by grid kWh |
| avoided | Distance times ICE factor minus grid kWh times power factor |

[Optional Power Query and DAX files](powerbi) · [Render deployment](docs/deployment.md)

## Limits and next steps

Synthetic behavior cannot establish commercial savings or real battery life. Recorded days are simulated snapshots. The city map is schematic. Only the held-out period supports model comparisons. Future validation should use independent operator telemetry, longer component histories and measured tariffs. The optional Power BI package contains source scripts. Streamlit is the interactive product.

MIT licensed. Inter is distributed under the [SIL Open Font License](assets/OFL.txt).
