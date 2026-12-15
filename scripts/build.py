import logging
from src.simulate.fleet import simulate
from src.etl.clean import clean
from src.etl.warehouse import check_sql, warehouse
from src.ml.train import train

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format='{"level":"%(levelname)s","step":"%(message)s"}'
    )
    for step in (simulate, clean, check_sql, train):
        logging.info(step.__name__)
        step()
    warehouse("data/fleet.duckdb").close()
