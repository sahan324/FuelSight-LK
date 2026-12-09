# FuelSight-LK
FuelSight LK – An explainable AI-powered fuel stockout prediction and replenishment prioritization system for rural Sri Lanka. Built using React, FastAPI, SQLite, XGBoost and SHAP, featuring 24-hour shortage predictions, synthetic data simulation, role-based dashboards and an AI research laboratory.
[README.md](https://github.com/user-attachments/files/36084979/README.md)
# FuelSight LK — version 1.0
**Local, reproducible final-year AI research prototype.**

Research title: *An Explainable Machine Learning Framework for Fuel Stockout Prediction and Replenishment Prioritization in Rural Sri Lanka Using Simulated Data.*

**All stations, fuel amounts, deliveries, distances and predictions are fictional.** No CEYPETCO operational data was supplied. This is not a real-time travel or fuel service, nor an official CEYPETCO product. It is a local academic demonstration, not production software.

## 1. Quick start on Windows (VS Code)
1. Extract the entire ZIP to `C:\Projects\FuelSight_LK` (or another writable folder). Do not run inside the ZIP.
2. Install [Python 3.13 (64-bit)](https://www.python.org/downloads/) and [Visual Studio Code](https://code.visualstudio.com/). Enable **Add Python to PATH** and the Python launcher. Python 3.12 x64 is also supported by the setup script but has not been executed here. If XGBoost reports a missing DLL, install the Microsoft Visual C++ 2015–2022 x64 Redistributable from Microsoft.
3. Open VS Code → File → Open Folder → select `FuelSight_LK` (the folder with `requirements.txt`).
4. In Extensions (`Ctrl+Shift+X`), install **Python** (Microsoft, `ms-python.python`) and **Pylance** (Microsoft, `ms-python.vscode-pylance`). Optional: Python Debugger (`ms-python.debugpy`), Prettier (`esbenp.prettier-vscode`), Thunder Client (`rangav.vscode-thunder-client`), SQLite (`alexcvzz.vscode-sqlite`). The extensions.json file includes recommendations. None is required for running the server.
5. Double-click `setup_windows.bat` (or run it in Command Prompt). It creates a virtual environment, installs the pinned dependencies and runs automated tests. An internet connection is required for dependency installation. Wait until the script reports setup and tests complete. No paid APIs, accounts or services are needed.
6. Double-click `start_windows.bat`. When Uvicorn says it is running, open **http://127.0.0.1:8000** in Chrome or Edge. Keep the terminal open; Ctrl+C stops the app.
7. Use the public fuel finder, Research lab, or Staff sign in. FastAPI Swagger documentation is at **http://127.0.0.1:8000/docs**. The model and research outputs are already included. SQLite is initialized automatically on first launch.

### Manual alternative (PowerShell or Command Prompt)
From the project root (use `py -3.12` if that is your installed version):
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
No virtual-environment activation is required; this avoids PowerShell execution-policy issues. **Do not open index.html directly or use Live Server.** FastAPI serves the UI and APIs together. Node.js/npm is not necessary for the included offline frontend; optional Node.js runs the component smoke test.

### Linux/macOS
Use Python 3.13 x64 where available, from the project root:
```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Windows setup and macOS installation have not been run in the build environment; actual tests were on Linux x64 with Python 3.13.5.

## 2. Demo accounts
| Role | Username | Password | Access |
|---|---|---|---|
| Public customer | None | None | Fuel finder and research results |
| Administrator | `admin` | `AdminDemo!2026` | All stations, AI, priority queue and clock |
| Operator | `operator01` | `OperatorDemo!2026` | FS01 only |
| Other station operators | `operator02` through `operator10` | `OperatorDemo!2026` | Corresponding assigned station |

Passwords are hashed with salted PBKDF2-SHA256; API sessions are hashed and expire after eight hours. Demo credentials are deliberately public within the local prototype. **Do not expose this service to the internet**. Production deployment would require credential rotation, HTTPS, rate limiting, security review, password administration, backups and authenticated operational data.

## 3. Demonstration walkthrough
1. Fuel finder → search `FS01`, filter Petrol 92, inspect availability, last update and expected delivery. Not offered is distinct from unavailable. Stale reports (>12 simulated hours) are unknown. Scheduled/estimated delivery times are not official confirmation. Actual quantities are restricted to staff.
2. Staff sign in → Use operator demo → Sign in. Correct Petrol 92 stock to `0` then refresh public view; it becomes unavailable. Correct to `500` and it becomes available. Try exceeding the tank capacity; the server rejects it. Select an offered grade without a pending delivery and schedule a delivery of `100` L in `12` hours; stock remains unchanged. Record arrival; stock increases by 100 L (if capacity permits). Audit records show the actions. You may need to correct stock first to make room for an existing delivery.
3. Sign out → Use admin demo. View 24-hour grade-specific calibrated risks, threshold warnings and ranked eligible replenishment suggestions. Click Explain to view SHAP contributions. Admin also has access to Station operations for all stations. Advancing the simulation clock by 24 hours makes old reports unknown; it does not automatically simulate new fuel sales or deliveries.
4. Research lab → change evaluation scenario and review baseline comparisons, calibration, global SHAP, matched replenishment outcomes and download CSVs. Negative findings are displayed rather than hidden.

## 4. Research and project structure
```
FuelSight_LK/
  backend/               FastAPI routes, SQLite initialization, training/simulation
    main.py
    research.py
  frontend/              React views, CSS, local vendor assets
  data/                  compressed synthetic records, station catalog, demo snapshot
  models/                trained XGBoost JSON and calibrated metadata
  outputs/               experimental CSVs and JSON report
  tests/                 API/research tests and frontend smoke tests
  docs/                  methodology, data dictionary, traceability and test report
  .vscode/               recommended extensions and test settings
  requirements.txt
  setup_windows.bat
  start_windows.bat
  retrain_windows.bat
  reset_demo_windows.bat
```
The local UI uses browser-ready React with plain CSS, rather than requiring Vite/Tailwind setup. React/ReactDOM 16.0.x were the offline builds available in the testing environment; this is not the latest React release. They are bundled to make the first run simple and self-contained. For a maintained production frontend, migrate to current React/Vite and complete security/browser regression testing. No live maps, remote hosting or real station integration is included because the updated proposal uses fictional stations and a local SQLite prototype.

## 5. Reproduce the experiments
Stop the running server first. Use `retrain_windows.bat`, or run:
```powershell
.\.venv\Scripts\python.exe backend\research.py
```
This overwrites the bundled data, trained model and research results using fixed seeds. Restart the application to load the trained model. If you wish to reseed the demo database from the new snapshot, stop the server and run `reset_demo_windows.bat`. It only deletes the demo SQLite file and any sidecars; stock corrections, audit logs and sessions will be lost. Source, historical data and experiment results are retained.

Open `data/synthetic_hourly.csv.gz` with Python/Pandas (or decompress before opening elsewhere). The dataset is deliberately compressed to reduce ZIP size. Example:
```python
import pandas as pd
frame = pd.read_csv('data/synthetic_hourly.csv.gz')
print(frame.shape)
print(frame.head())
```
Consult `docs/RESEARCH_METHODS.md` for assumptions and exact model evaluation. Back up the entire folder and optionally create a private GitHub repository. Keep an independent backup of the SQLite file when the server is stopped. The local project does not require a continuously active online hosting account; dependency changes and OS upgrades may require maintenance.

## 6. Tests and troubleshooting
- `python -m pytest -q` (within the venv, or use its executable): seven integration tests; see `docs/TEST_REPORT.md`.
- Optional Node.js: `node --check frontend/app.js` and `node tests/frontend_render.cjs`.
- Optional actual browser smoke test: install Playwright `python -m pip install playwright`, then `python -m playwright install chromium`. Start a disposable server on port 8765 with a separate DB (PowerShell: `$env:FUELSIGHT_DB='data/browser_test.sqlite3'`; then `python -m uvicorn backend.main:app --port 8765`). Run `python tests/browser_check.py`. The test writes demo data; do not use your valuable database. Full browser navigation was blocked by the sandbox, so it is not claimed as passed. Run it on your own Windows computer after installation.
- `py` not found: install Python launcher and reopen VS Code.
- `No module named ...`: install requirements using the virtual environment executable, not a different Python interpreter.
- PowerShell policy error: use the executable commands above or the .bat scripts; do not change global policies.
- Port already in use: stop the previous server, or run the same Uvicorn command with `--port 8001`, then use http://127.0.0.1:8001.
- Backend model missing: ensure the entire ZIP was extracted; run retrain if necessary.
- Browser shows data error: confirm the terminal shows Uvicorn running and `/api/health` returns status ok. Refresh browser; no external service is needed.
- Package installation failure: check internet connection, Python version/architecture, disk space and error output. Versions are pinned to those tested here; dependency availability on every OS is not guaranteed.

## 7. Academic scope
This is a working research prototype and starting point, not a completed dissertation or proof of real-world performance. The selected simulation assumptions need supervisor review, the literature gap needs a fuller review, and final experiments should use a pre-specified protocol with more independent runs and sensitivity analyses. Keep actual work dates and do not present the 7-day/10-month plan as completed work. No first-class grade or error-free operation on every device is guaranteed.
