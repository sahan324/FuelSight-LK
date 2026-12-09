# Synthetic dataset data dictionary
All values are fictional. The station catalog contains 40 station/grade entries, of which 33 are offered. The main hourly file contains only offered pairs. In `synthetic_hourly.csv.gz`:

| Field | Meaning | Unit / type | Used as feature? |
|---|---|---|---|
| hour | Elapsed simulated hours from start | integer | No |
| unit | Internal station-grade index | integer | No |
| station_id | Fictional station identifier | FS01–FS10 | No |
| grade | Fuel grade name | string | Encoded as grade_code |
| timestamp | Simulated hourly cutoff | ISO date/time, local-naive | Derived features only |
| scenario_seed | Random seed | integer | No |
| scenario | Operating condition | string | No |
| opening_stock | Stock before receipt and sales | litres | No |
| arrived_litres | Fuel received this hour after capacity cap | litres | No |
| demand | Latent desired fuel demand | litres | No |
| sales | Actual fulfilled fuel sales | litres | No (history features only) |
| closing_stock | Actual hidden simulated stock | litres | No |
| unmet_litres | Demand minus sales | litres | No |
| empty | Closing stock zero | 0/1 | No |
| planned_arrival_hour | Known promised hour, -1 if none | integer | Derived hours_to_delivery |
| actual_arrival_hour_pending | Hidden simulator arrival time, -1 if none | integer | No; diagnostic only |
| delivery_arrived | Delivery event this hour | 0/1 | No |
| observed_stock | Last reported stock as of cutoff | litres | Yes |
| capacity | Tank capacity | litres | Yes |
| mean_hourly_sales | Slow exponentially weighted historical sales | L/h | Yes |
| recent_hourly_sales | Fast exponentially weighted historical sales | L/h | Yes |
| hours_to_delivery | Promised ETA, max(0, planned-hour); 168 if unknown | hours | Yes |
| planned_litres | Pending planned delivery volume or 0 | litres | Yes |
| update_age_hours | Time since last stock report | hours | Yes |
| hour_sin / hour_cos | Cyclical time-of-day encoding | float | Yes |
| weekend | Saturday/Sunday indicator | 0/1 | Yes |
| grade_code | Petrol 92=0, Petrol 95=1, Auto Diesel=2, Super Diesel=3 | integer | Yes |
| alternative_km | Assumed distance to an alternative station | km | Yes |
| first_empty_lead | First future empty hour (0 if none); diagnostic | hours | No |
| stockout_24h | Target: any zero stock in next 24h; final 24h missing | 0/1/NaN | Target only |

Station catalog also contains station name, context area, offered flag, base demand rate and depot distance. `demo_snapshot.csv` is the last synthetic reported state used to seed SQLite. The data set is not collected from CEYPETCO or any other real filling station.
