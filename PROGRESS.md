# Progress

## Phase 0 — Bootstrap
- Assume the outer folder holds instructions and the checkout belongs in the nested airspace-monitor folder.
- Check GitHub authentication, fork or clone, preserve the actual license, and start the backend with a verified CPU checkpoint.
- Write and run a smoke test that checks the HTTP health endpoint and model load before marking the baseline working.

Fork created at rizverse/drone_live_detection_and_tracking and cloned on enhancements from upstream dev (0ded700). Read LICENSE.md, Apache-2.0. The official baseline asset was downloaded and its digest verified by scripts/fetch_baseline.py. CPU Python dependencies installed in .venv. The untouched upstream frontend built with npm.cmd --prefix frontend run build (Vite 4.5.14) and served built assets over HTTP 200. npm ci --legacy-peer-deps reported dependency audit findings in the inherited frontend. Local preview processes are stopped after each check.

Acceptance: .venv\Scripts\python scripts/smoke_test.py -> GET /health: 200, detector and tracker initialized. The server log confirms the DeepSORT MobileNetV2 embedder ran on CPU without half precision. pip freeze reported torch==2.15.0+cpu, ultralytics==8.4.239, deep-sort-realtime==1.3.2 and fastapi==0.168.1. pytest and httpx were installed for the alert and API checks in subsequent phases.

## Phase 1 — Replay simulator
- Accept only a local video file, configured at startup. Retain the route names the upstream frontend calls.
- Check actual decoding, inference and EOF over HTTP with a smoke-test replay option. Find and credit small, freely licensed clips.

Acceptance: .venv\Scripts\python scripts/smoke_test.py --replay samples/quadcopter-hover.webm -> health HTTP 200 with detector and tracker initialized. Replay reached EOF after 256 inferred frames and returned the last processed JPEG. OpenCV decoded the first frame of both attributed Wikimedia originals at 1920x1080. No camera device is opened. Inference runs sequentially, with up to four PyTorch CPU threads to limit contention.

## Phase 2 — Detector evaluation
- Look for a reusable licensed annotated corpus with video identities and hard negatives. Fix source-level splits before tuning or looking at test predictions.
- Use official YOLOv8n as the baseline unless a source-verified drone checkpoint fits the split. Preserve the actual label mapping and measure results with seed 42.
- Compare validation sizes and thresholds where usable, then run the two locked models on the test split together. Compare ONNX CPU detections and timing.

Data preparation completed. scripts/check_model.py verified 1,016 images from 220 disjoint source sequences with no exact cross-split PNG duplicate. Reviewed twenty validation crops spanning all four classes. Excluded eleven bird recordings whose decoder row counts diverged from video frame counts by more than two. Source provenance, split support and alignment assumptions are in data/README.md. CPU training is active under .run/train.log with a four-hour process deadline.

The initial validation policy allowed at most 5% of bird-positive frames to contain a drone prediction. Its selected operating point recalled 21 of 102 validation drone boxes. Since recall is the first priority and the test split remains unopened for inference, refined the confidence grid and allowed up to 10% on validation with the same 70% minimum drone precision.

Fine-tuning ran eight CPU epochs in about eight minutes. Trainer validation selected epoch seven by mAP50-95. Validation inference selected 416 pixels, confidence 0.28 and NMS IoU 0.40. The final validation round reached 68.6% drone recall with 9.8% bird-frame false positives. The locked test command finished once and wrote results/model_metrics.json. On the held-out 204 frames from 34 source videos, drone precision was 84.0%, recall was 77.5%, AP50 was 0.8055 and AP50-95 was 0.2660. Overall mAP50-95 was 0.1991. The bird-frame false-positive count was 1 of 39. The official COCO baseline had no true positive at its operating point. Its validation AP had a small nonzero value and its held-out AP was zero.

Acceptance commands: scripts/check_model.py --report verified the source split, metrics JSON and PR image. scripts/compare_backends.py reported PyTorch median 29.92 ms and ONNX Runtime median 21.08 ms on CPU, with matching detections on the 24-frame validation parity sample. The default ONNX export loaded and processed all 256 frames of the replay smoke test. The licensed model files, report and representative derived error images are included. The training corpus and intermediate outputs stay under ignored local directories.

## Phase 3 — Tracker comparison
- Use the locked detector and compare DeepSORT, ByteTrack and BoT-SORT on the same frames and detections from both replay clips.
- Count the primary fresh track, its gaps and identity changes as proxies. Report tracker-only and stage-combined throughput, then choose a configurable default from the observations.

Acceptance checks: scripts/compare_trackers.py ran on both Wikimedia clips and again with --append samples/drone-field-demo.mp4. Results are in results/tracker_metrics.json. Hover yielded zero confirmed tracks with all trackers. ByteTrack and BoT-SORT covered 68 of 1,619 wind-clip frames. ByteTrack covered 247 of 300 field frames at 43.78 combined FPS, with 11 gaps followed by resumed segments. DeepSORT covered 235 at 19.38 combined FPS, with three such gaps. ByteTrack is the default for coverage and CPU performance. The field clip is a re-encoded excerpt of a training-source video and is excluded from held-out model claims. The smoke test with --expect-detections returned 300 inferred frames, five SQLite detections and ByteTrack in health. This check also exposed an upstream naive-datetime persistence error under the installed SQLModel. Database timestamp fields now explicitly preserve the original SQLite storage behavior, and smoke runs use isolated diagnostic DB files under .run.

## Phase 4 — Polygon alert engine
- Use a 640 by 512 replay plane. Boundary contact counts as entry. Use recent source-time positions to decide whether an outside track is heading into a nearby zone.
- Write geometry, movement, alert-level and configuration tests before the pure implementation. Choose the demo polygon from the separate field replay trajectory.

Acceptance: .venv\Scripts\python -m pytest tests/test_alerts.py -q initially failed because the implementation did not exist. After implementation, all 24 geometry and rule cases passed. The demo polygon uses the field replay trajectory and was selected without using test predictions.

## Phase 5 — Incident service and WebSocket integration
- Put severity on detection-associated track updates. Persist maximum severity, first track observation and first breach per replay, track and zone.
- Validate zones and incident queries. Exercise HTTP and WebSocket on the real field replay and require a saved HIGH entry before passing Gate A.

Acceptance: .venv\Scripts\python -m pytest tests -q --basetemp=.run/pytest-phase5-final returned 31 passed in 11.78 seconds. The API replay emitted a HIGH WebSocket update and exposed the same incident in list, detail and export. SQLite recorded track 4 entering the west enclosure at replay second 1.5 after an initial detection at 1.0333 seconds. A separate smoke run processed all 300 frames and retrieved five saved detections.

## Gate A
- Held-out detector report, curve and error artifacts checked by scripts/check_model.py --report.
- Replay smoke and real WebSocket-to-SQLite breach test passed. The full current suite passed.
- This commit is the Gate A delivery. Push enhancements and gate-a together before the frontend phase.

## Phase 6 — Simulator performance
- Repeat the field replay for at least 120 source seconds with the shipping CPU detector, ByteTrack, geometry and SQLite writer.
- Measure wall throughput and inference timing at the worker. Measure from the end of inference on a breach frame until the new HIGH event reaches the publisher, and record the source-time observation-to-breach delay separately.

Remote verification before Phase 6: origin/enhancements and origin's gate-a tag both resolved to c22c4749fd410a83d14172ae9a1ac7a3e4c0358f. The tree was clean at that point. The benchmark initially missed the root package on its import path when invoked as a script. It now sets the root and backend paths explicitly and is running against the real replay worker.

Acceptance: .venv\Scripts\python scripts/benchmark.py ran 12 complete field replays covering 120 source seconds, 3,600 frames and 12 persisted HIGH incidents. scripts/benchmark.py --check verified the resulting JSON. The i5-1240P Windows 11 laptop with 15.7 GiB of usable RAM processed 44.29 FPS. Mean/p95 detector latency was 20.88/23.41 ms. Mean/p95 inference-completion-to-HIGH-publication latency was 6.37/7.91 ms. See results/benchmark.json for scope and source-time delay.

## Phase 7 — Offline plotting interface
- Use the dusk survey-table brief with a live canvas, ruled alert queue, event timeline and incident view. Retain the upstream frontend in Git history and replace only its application entry and runtime surface.
- Verify real backend replay and incident export in Playwright. Capture 1366×768 and 1920×1080 screenshots and check the layout at 1024 pixels wide.

Acceptance: npm run build succeeded. Playwright started the built app with the real backend, selected the recorded HIGH event, checked the incident table and JSON download, and observed no external HTTP requests. The 1024px check had no horizontal overflow. Reviewed docs/img/replay-1366.png and docs/img/replay-1920.png after one refinement to fit the timeline and reveal the selected breach position. The lowest tested text token contrast was 5.91:1 on the selected-row background. The full backend suite still passed all 31 tests. Font license files match the installed Fontsource packages.

## Phase 8 — Reproducible launch, CI and documentation
- Pin the installed Python dependency set, launch through the local FastAPI dashboard and retain the frontend npm lockfile.
- Verify the launch scripts by starting a real local service. Generate README metrics from the checked-in JSON and write application material tied to the same observations.

Resumed on a93b722 with Phase 8 changes uncommitted. Queried origin and verified gate-a still resolves to c22c474. In this session the saved-report checks, benchmark --check, README metrics --check, 31 unit/API tests, field smoke, frontend build and one Playwright test passed. Training, held-out inference and the full benchmark were not rerun.

Both launchers served the built dashboard at /demo and persisted a HIGH incident during isolated HTTP replay checks. Git Bash on Windows delegates to the PowerShell launcher so npm can use its native command runner. The native Bash path will also be exercised on the hosted Linux runner. requirements.txt was generated from the installed pip freeze and pip check found no broken dependencies. The result-table generator check passed. Phase 8 includes the application draft and pinned CI workflow.

## Phase 9 — Final checks and handoff
- Run the local test suite, real-replay smoke test, dashboard build and browser test once more. Check checked-in measurement artifacts without regenerating them.
- Write the handoff and push the final commit, then open an unmerged pull request against the fork's existing default branch if main is absent.

Final local checks returned 31 unit/API passes, one Playwright pass and a successful production build. The real smoke replay processed 300 frames and returned five saved detections. The saved held-out report and benchmark passed their validators, and the README table matched the JSON. Playwright sometimes logs a Windows socket reset during test teardown after the scenario has passed.

The first hosted CI run installed the pinned Python environment, then failed because pytest's explicit scratch directory had no parent in a fresh checkout. The workflow now creates .run before starting pytest. Added HANDOFF.md and verified the fork has only dev as a base branch.
