"""Time-separated training. Hidden files are opened only by final evaluation."""

import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.cluster import KMeans
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    f1_score,
    mean_absolute_error,
    precision_recall_curve,
    silhouette_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from src.etl.warehouse import warehouse
from src.etl.clean import validate
from src.simulate.fleet import write

OUT = Path("models")


def save(name: str, obj: object) -> None:
    joblib.dump(obj, OUT / f"{name}.joblib", compress=5)


def train() -> None:
    OUT.mkdir(exist_ok=True)
    db = warehouse()
    d = db.execute(
        "SELECT fleet.*,score,purchased FROM fleet JOIN dim_driver USING(driver) JOIN dim_vehicle USING(vehicle,model,batch) ORDER BY vehicle,date"
    ).df()
    db.close()
    g = d.groupby("vehicle")
    day = (d.date - d.date.min()).dt.days
    cutoff = day.max()
    tr = day < 229
    val = day.between(243, 289)
    test = day.between(304, cutoff - 14)
    metrics = {}
    out = d[["vehicle", "date"]].copy()
    x = pd.DataFrame(
        dict(age=(d.date - d.purchased).dt.days, score=d.score, temp=d.temp, soh=d.soh)
    )
    x["service_gap"] = (
        d.date
        - d.date.where(d.failures > 0).groupby(d.vehicle).ffill().fillna(d.purchased)
    ).dt.days
    for col in ["km", "energy", "failures", "down", "fast"]:
        x[col] = g[col].rolling(28, min_periods=1).sum().to_numpy()
    x = pd.concat([x, pd.get_dummies(d.model, dtype=int)], axis=1)
    validate(pd.concat([out, x], axis=1), ["vehicle", "date"])
    write(pd.concat([out, x], axis=1), "rolling", "features")
    y = (
        g.failures.cumsum().groupby(d.vehicle).shift(-14) - g.failures.cumsum() > 0
    ).astype(int)
    clf = HistGradientBoostingClassifier(
        max_iter=45,
        max_leaf_nodes=8,
        min_samples_leaf=80,
        learning_rate=0.075,
        random_state=42,
        class_weight="balanced",
        early_stopping=False,
    )
    clf.fit(x[tr], y[tr])
    logits = clf.decision_function(x).reshape(-1, 1)
    cal = LogisticRegression().fit(logits[val], y[val])
    risk = cal.predict_proba(logits)[:, 1]
    out["risk"] = risk.round(4)
    save("maintenance", (clf, cal))
    pr, rc, threshold = precision_recall_curve(y[val], risk[val])
    candidates = np.flatnonzero(pr[:-1] >= 0.2)
    cut = float(threshold[candidates[0]]) if len(candidates) else 1.0
    yy = y[test]
    rr = risk[test]
    flagged = rr >= cut
    observed, predicted = calibration_curve(yy, rr, n_bins=6, strategy="quantile")
    imp = permutation_importance(
        clf, x[test], yy, n_repeats=3, random_state=42, scoring="average_precision"
    )
    metrics["maintenance"] = dict(
        pr_auc=average_precision_score(yy, rr),
        baseline=float(yy.mean()),
        brier=brier_score_loss(yy, rr),
        baseline_brier=brier_score_loss(yy, np.repeat(y[tr].mean(), len(yy))),
        target_precision=0.2,
        threshold=cut,
        precision=float(yy[flagged].mean()) if flagged.any() else None,
        recall=float(yy[flagged].sum() / yy.sum()),
        observed=observed.tolist(),
        predicted=predicted.tolist(),
        importance=dict(zip(x.columns, imp.importances_mean.tolist(), strict=True)),
        examples=int(test.sum()),
    )
    # Forecast with smoothed endpoints and a 60-day trailing slope.
    smooth = g.soh.rolling(7, min_periods=1).mean().to_numpy()
    delta = pd.Series(smooth).groupby(d.vehicle).diff(60)
    slope = (-delta / 60).clip(0.001, 0.09).fillna(0.012)
    level = smooth - 3 * slope
    future = g.soh.shift(-30)
    forecast = level - 30 * slope
    valid = day.between(243, 273)
    width = float(np.quantile(abs(future[valid] - forecast[valid]), 0.9))
    out["level"] = level.round(3)
    out["slope"] = slope.round(5)
    out["rul"] = ((level - 80) / slope).clip(lower=0).round()
    save(
        "battery",
        dict(interval=width, curves=out.groupby("vehicle").last()[["slope", "level"]]),
    )
    # Anomalies relative to a vehicle's historical median.
    a = pd.DataFrame(
        dict(
            consumption=d.energy / d.km.where(d.km > 1),
            efficiency=d.delivered / d.grid.where(d.grid > 0),
            idle=d.idle,
        )
    ).replace([np.inf, -np.inf], np.nan)
    center = (
        a[tr].groupby(d.vehicle[tr]).median().reindex(d.vehicle).reset_index(drop=True)
    )
    diff = a.fillna(center) - center
    mad = (
        diff[tr]
        .abs()
        .groupby(d.vehicle[tr])
        .median()
        .reindex(d.vehicle)
        .reset_index(drop=True)
        .clip(lower=0.001)
    )
    z = diff / 0.999 * 0.6745 / mad
    iso = IsolationForest(
        n_estimators=60, max_samples=256, contamination=0.018, random_state=42
    ).fit(z[tr])
    severity = -iso.score_samples(z)
    alert = (severity >= -iso.offset_) & (z.abs().max(axis=1) > 3.5)
    out["anomaly"] = np.where(alert, severity.round(3), 0)
    out["reason"] = np.where(
        alert,
        z.abs()
        .idxmax(axis=1)
        .map(
            {
                "consumption": "Energy per km",
                "efficiency": "Charge efficiency",
                "idle": "Idle drain",
            }
        ),
        "",
    )
    save(
        "anomaly",
        (iso, center.groupby(d.vehicle).first(), mad.groupby(d.vehicle).first()),
    )

    # Learn names from the dominant standardized feature of each cluster.
    def segment(mask):
        return (
            d[mask]
            .groupby("vehicle")[["km", "temp", "fast", "down", "intensity"]]
            .mean()
        )

    seg = make_pipeline(StandardScaler(), KMeans(4, random_state=42, n_init=15))
    seg.fit(segment(tr))
    names = [
        "High mileage",
        "Heat exposed",
        "Frequent DC",
        "Long repairs",
        "Energy intensive",
    ]
    titles = [names[i] for i in seg[-1].cluster_centers_.argmax(axis=1)]
    labels = seg.predict(segment(day >= 304))
    st = seg[0].transform(segment(day >= 304))
    base = pd.qcut(segment(day >= 304).km, 4, labels=False)
    metrics["segments"] = dict(
        silhouette=silhouette_score(st, labels),
        baseline=silhouette_score(st, base),
        profiles=titles,
    )
    out["segment"] = d.vehicle.map(dict(enumerate(np.array(titles)[seg[-1].labels_])))
    save("segments", seg)
    costs = (
        d.groupby("date")[["charge_cost", "repair", "down", "km", "operating_cost"]]
        .sum()
        .astype(float)
    )
    actual = costs.operating_cost / costs.km
    reconciled = (costs.charge_cost + costs.repair + 180 * costs.down) / costs.km
    metrics["costs"] = dict(
        reconciliation_mae=mean_absolute_error(
            actual.iloc[304:], reconciled.iloc[304:]
        ),
        historical_mae=mean_absolute_error(
            actual.iloc[304:], np.repeat(actual.iloc[:229].mean(), len(actual) - 304)
        ),
    )
    validate(out, ["vehicle", "date"])
    out.to_parquet(OUT / "predictions.parquet", index=False, compression="zstd")
    # No fitted object has access to these independent evaluation targets.
    truth = (
        pd.read_parquet("data/ground_truth/truth.parquet")
        .sort_values(["vehicle", "date"])
        .reset_index(drop=True)
    )
    assert (truth.vehicle == d.vehicle).all() and (truth.date == d.date).all()
    future_true = truth.groupby("vehicle").true_soh.shift(-30)
    mask = day.between(304, cutoff - 30)
    metrics["battery"] = dict(
        mae=mean_absolute_error(future_true[mask], forecast[mask]),
        baseline=mean_absolute_error(future_true[mask], d.soh[mask]),
        interval=width,
        coverage=float((abs(future_true[mask] - forecast[mask]) <= width).mean()),
    )
    metrics["anomaly"] = dict(
        f1=f1_score(truth.anomaly[test], alert[test]),
        baseline=f1_score(truth.anomaly[test], (z.abs().max(axis=1) > 3.5)[test]),
    )
    hidden = truth.groupby("vehicle").failed.cumsum()
    assert (y[test] == (hidden.groupby(d.vehicle).shift(-14) - hidden > 0)[test]).all()
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False))
