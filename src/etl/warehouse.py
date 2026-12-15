from pathlib import Path
import duckdb


def warehouse(path: str = ":memory:") -> duckdb.DuckDBPyConnection:
    db = duckdb.connect(path, config={"threads": 2})
    for f in ["schema", "views"]:
        db.execute(Path(f"sql/{f}.sql").read_text())
    if Path("data/processed/trips.parquet").exists():
        db.execute(
            "CREATE OR REPLACE VIEW fact_trips AS SELECT * FROM 'data/processed/trips.parquet'"
        )
    return db


def check_sql() -> list[int]:
    db = warehouse()
    sizes = [
        len(db.execute(q).fetchall())
        for q in Path("sql/analysis.sql").read_text().split(";")
        if q.strip()
    ]
    db.close()
    if len(sizes) < 10 or not min(sizes):
        raise ValueError(sizes)
    return sizes
