CREATE OR REPLACE VIEW dim_vehicle AS SELECT * FROM 'data/processed/vehicles.parquet';
CREATE OR REPLACE VIEW dim_driver AS SELECT * FROM 'data/processed/drivers.parquet';
CREATE OR REPLACE VIEW dim_city AS SELECT * FROM 'data/processed/cities.parquet';
CREATE OR REPLACE VIEW fact_daily_ops AS SELECT * FROM 'data/processed/daily.parquet';
CREATE OR REPLACE VIEW fact_charging AS SELECT * FROM 'data/processed/charging.parquet';
CREATE OR REPLACE VIEW fact_maintenance AS SELECT * FROM 'data/processed/maintenance.parquet';
CREATE OR REPLACE VIEW dim_date AS SELECT DISTINCT date, month(date) AS month_id, dayofweek(date) IN (0,6) AS weekend, quarter(date) AS quarter_id FROM fact_daily_ops;
