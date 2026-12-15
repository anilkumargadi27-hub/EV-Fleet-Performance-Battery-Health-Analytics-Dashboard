import json
from pathlib import Path
import shutil
import joblib
import pandas as pd
import pytest
from src.simulate.fleet import simulate
from src.etl.clean import clean, validate
from src.etl.warehouse import check_sql
from src.ml.train import train
from src.data_access import load
from src.insights.ask import INTENTS, ask
from src.measures import MEASURES
from src.insights import scenario


def test_regenerate(tmp_path, monkeypatch):
    shutil.copytree("sql", tmp_path / "sql")
    monkeypatch.chdir(tmp_path)
    simulate()
    clean()
    assert min(check_sql()) > 0
    train()
    for path in Path("models").glob("*.joblib"):
        assert joblib.load(path) is not None
    report = json.loads(Path("data/quality_report.json").read_text())
    assert report["clean_rows"] == 150 * 365
    assert report["raw_rows"] - report["duplicates"] == report["clean_rows"]
    data = pd.read_parquet("models/predictions.parquet")
    assert data.risk.between(0, 1).all()
    assert data.anomaly.between(0, 1).all()
    assert "true_soh" not in pd.read_parquet("data/features/rolling.parquet")
    with pytest.raises(ValueError):
        validate(data, ["vehicle"])


def test_measures():
    d = pd.DataFrame(
        dict(
            vehicle=[1, 1],
            date=[1, 2],
            soh=[96, 95],
            km=[20, 30],
            down=[2, 0],
            active=[8, 9],
            energy=[4, 6],
            charge_cost=[50, 60],
            grid=[6, 6],
            delivered=[5, 5],
            failures=[1, 0],
            repair=[30, 0],
        )
    )
    expected = [22 / 24, 17 / 22, 1, 10, 0.2, 2, 17, 10 / 12, 9 - 0.71 * 12]
    for fn, val in zip(MEASURES, expected, strict=True):
        assert fn(d) == pytest.approx(val)


def test_answers():
    d, ch, ev, m = load()
    for q, *_ in INTENTS:
        assert not ask(q, d).empty, q
    assert ask("unrecognized", d).empty
    assert set(ask("Compare Pune and Chennai", d).city) == {"Chennai", "Pune"}
    assert (
        scenario(d, ch, 0, 0.8, 0.7, 0.7)["savings"]
        > scenario(d, ch, 1, 0, 0, 0)["savings"]
    )
    assert m["battery"]["mae"] >= 0
    assert ev.vehicle.isin(d.vehicle).all()
