### Operations
One row per vehicle and IST service date. Vehicle, driver and city_id are zero-based keys. VR display IDs add one to vehicle. Active and down are hours of a 12-hour shift. Km is distance, energy and idle are kWh, temp is °C, and soh is observed capacity retention in percent. Charge_cost and repair are INR. Failures counts breakdowns. Flagged indicates an outlier or spike.
### Charging and maintenance
Start and end are local timestamps. Grid and delivered are kWh purchased and received. DC is the fast-charger flag. Tariff is INR/kWh. Parts and labour are INR. Hours is full repair duration including any carryover.
### Model outputs
Risk is calibrated 14-day event probability. Level and slope are smoothed SoH and daily loss. RUL estimates days to 80%. Anomaly stores scores for flagged readings only. Segment uses training-window clusters. Scores before October 2026 are retrospective.
