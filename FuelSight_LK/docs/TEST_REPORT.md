# Test report — build validation
Environment: Linux x64, Python 3.13.5, Node 22.16.0, installed dependency versions pinned in requirements.txt. Tests performed during build:

| Check | Result |
|---|---|
| Research generation and training completed | PASS |
| Python syntax compilation | PASS |
| FastAPI server startup on local port 8765 | PASS |
| Actual HTTP health, public data, staff login, predictions, SHAP, research endpoints | PASS |
| pytest: seven integration tests | PASS (7 passed) |
| Node JavaScript syntax check | PASS |
| Offline component tree smoke test with real API fixtures (7 views + filter) | PASS |
| Direct Chromium end-to-end test | NOT VERIFIED — browser navigation blocked by environment administrator policy |
| Windows dependency installation / batch files | NOT EXECUTED — Linux build environment |

The seven pytest tests cover public grade states, unauthorized access, station scoping, wrong credentials, logout, stock capacity, updates, delivery scheduling and no double-arrival, stale records, SHAP additivity, prediction range, inventory balance, labels, deterministic exogenous seeds and research downloads. The offline JS test does not replace browser interaction testing. A Playwright script is included to run on your own machine.

No errors occurred in the final executed API and component tests. This does not guarantee all possible workflows, installations or browsers are defect-free. Do not deploy with demo credentials. See README for Windows setup and limitations.
