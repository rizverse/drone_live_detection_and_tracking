# Progress

## Phase 0 — Bootstrap
- Assume the outer folder holds instructions and the checkout belongs in the nested airspace-monitor folder.
- Check GitHub authentication, fork or clone, preserve the actual license, and start the backend with a verified CPU checkpoint.
- Write and run a smoke test that checks the HTTP health endpoint and model load before marking the baseline working.

Fork created at rizverse/drone_live_detection_and_tracking and cloned on enhancements from upstream dev (0ded700). Read LICENSE.md, Apache-2.0. The official baseline asset was downloaded and its digest verified by scripts/fetch_baseline.py. CPU Python dependencies installed in .venv. The untouched upstream frontend built with npm.cmd --prefix frontend run build (Vite 4.5.14) and served built assets over HTTP 200. npm ci --legacy-peer-deps reported dependency audit findings in the inherited frontend. Local preview processes are stopped after each check.

Acceptance: .venv\Scripts\python scripts/smoke_test.py -> GET /health: 200, detector and tracker initialized. The server log confirms the DeepSORT MobileNetV2 embedder ran on CPU without half precision. pip freeze reported torch==2.15.0+cpu, ultralytics==8.4.239, deep-sort-realtime==1.3.2 and fastapi==0.168.1. pytest and httpx were installed for the alert and API checks in subsequent phases.
