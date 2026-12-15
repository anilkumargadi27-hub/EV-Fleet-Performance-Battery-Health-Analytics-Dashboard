CREATE OR REPLACE VIEW fleet AS
SELECT d.*,v.model,v.batch,c.city,charge_cost+repair+down*180 AS operating_cost,
       energy/nullif(km,0) AS intensity
FROM fact_daily_ops d JOIN dim_vehicle v USING(vehicle) JOIN dim_city c ON c.city_id=d.city_id;
CREATE OR REPLACE VIEW kpi_city AS
SELECT city, date_trunc('month',date) AS period,
1-sum(down)/(12*count(*)) AS availability,
sum(active)/(12*count(*)-sum(down)) AS utilization,
sum(operating_cost)/nullif(sum(km),0) AS cost_km,
sum(energy)/nullif(sum(km),0) AS energy_km,
sum(down) AS downtime, sum(active)/nullif(sum(failures),0) AS mtbf,
sum(delivered)/nullif(sum(grid),0) AS efficiency,
sum(km*.18-grid*.71) AS avoided_kg,
avg(soh) AS mean_soh
FROM fleet GROUP BY ALL;
