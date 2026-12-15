-- Performance relative to peers
WITH metrics AS (SELECT model,vehicle,sum(operating_cost)/sum(km) AS cpk FROM fleet GROUP BY ALL)
SELECT *,percent_rank() OVER(PARTITION BY model ORDER BY cpk) AS relative_cost,
ntile(4) OVER(ORDER BY cpk) AS quartile FROM metrics;
-- Repeat repairs, inclusive 90-day calendar window
SELECT * FROM (SELECT vehicle,component,date,count(*) OVER(PARTITION BY vehicle,component ORDER BY date RANGE BETWEEN INTERVAL 89 DAYS PRECEDING AND CURRENT ROW) AS occurrences FROM fact_maintenance) WHERE occurrences>1;
-- Month-end health
WITH s AS (SELECT vehicle,date_trunc('month',date) AS period,arg_max(soh,date) AS health FROM fleet GROUP BY ALL),
changes AS (SELECT *,lag(health) OVER(PARTITION BY vehicle ORDER BY period)-health AS loss FROM s)
SELECT *,rank() OVER(PARTITION BY period ORDER BY loss DESC) AS position FROM changes WHERE loss IS NOT NULL;
-- Expense history
WITH costs AS (SELECT city,model,date_trunc('month',date) AS period,sum(operating_cost) AS spend,sum(km) AS distance FROM fleet GROUP BY ALL)
SELECT *,spend/distance AS cpk,sum(spend) OVER(PARTITION BY city,model ORDER BY period) AS running_cost FROM costs;
-- Charging mix
SELECT vehicle,sum(sessions) AS charges,sum(fast)/sum(sessions) AS dc_share,arg_min(soh,date)-arg_max(soh,date) AS degradation FROM fleet GROUP BY vehicle;
-- Health score
WITH scores AS (SELECT vehicle,avg(soh)*.6+40*(1-sum(down)/(count(*)*12)) AS score FROM fleet GROUP BY vehicle)
SELECT *,dense_rank() OVER(ORDER BY score DESC) AS position FROM scores;
-- Share of packs retaining 90 percent SoH
SELECT batch,date_trunc('month',date) AS period,avg((health>=90)::INT) AS retention FROM
(SELECT batch,vehicle,date_trunc('month',date) AS date,avg(soh) AS health FROM fleet GROUP BY ALL) GROUP BY ALL;
-- Driver efficiency
SELECT driver,score,sum(energy)/sum(km) AS intensity FROM fleet JOIN dim_driver USING(driver) GROUP BY ALL;
-- Component exposure hours per failure
SELECT component,(SELECT sum(active) FROM fleet)/count(*) AS fleet_mtbf FROM fact_maintenance GROUP BY component;
-- Off-peak opportunity on AC sessions
SELECT city,sum(grid*3.8) AS shift_potential FROM fact_charging JOIN dim_vehicle USING(vehicle) JOIN dim_city USING(city_id) WHERE NOT dc AND hour(start) BETWEEN 18 AND 21 GROUP BY city;
