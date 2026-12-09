# Proposal-to-implementation traceability
| Objective | Delivered evidence | Limit |
|---|---|---|
| RO1 | Seeded simulator, 289,080 hourly rows, physical inventory assertions, dictionary | Assumptions illustrative; 33 offered pairs |
| RO2 | Trained XGBoost JSON, calibrated 24h risk, TreeExplainer UI and global attribution | No real validation |
| RO3 | Two baselines, chronological holdout with purges, five stress scenarios, metrics and calibration bins | One prediction stress seed per scenario; more repetitions needed |
| RO4 | 15 matched scenario pairs, CSV and visual comparison with unmet demand, duration and distance | Descriptive results only; no route optimization or causal attribution |
| RO5 | React customer, station operator, administrator interfaces, SQLite, timestamp/status distinction, audit, auth | Local research prototype; direct browser test blocked in build environment |

All expected outcomes represented as prototype evidence; formal supervisor approval, literature validation and dissertation evaluation remain separate. The newer 24-hour proposal takes precedence over the earlier 48-hour concept. Local standalone frontend replaces Vite/Tailwind to simplify running. A map is not needed for the fictional station list; distances are scenario assumptions.
