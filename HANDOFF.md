# Vesper handoff

## Run

Install Python 3.12 and Node.js with npm. From the repository root, run `.\run_demo.ps1` in Windows PowerShell or `./run_demo.sh` on Linux x86-64. Open [the local dashboard](http://127.0.0.1:8000/demo), select **Start replay**, then select the HIGH alert to see the recorded breach position. **Incidents** lists the stored rows and exports JSON. Ctrl+C stops the service.

The default clip is `samples/drone-field-demo.mp4`. Set `REPLAY_VIDEO` to use another local file. Change the polygon and approach distance in [config/zones.json](config/zones.json). The launch scripts store incidents in `.run/vesper.db` by default. See [.env.example](.env.example) for overrides, including the tracker and local port.

## Verification and artifacts

- `python -m pytest tests -q` covers the geometry and alert rules, API input validation, WebSocket severity and a real replay that persists and exports a HIGH incident.
- `python scripts/smoke_test.py --replay samples/drone-field-demo.mp4 --expect-detections` starts an isolated backend, checks health, verifies model-backed detections in SQLite and reads the final frame after EOF.
- The Vite production build and Playwright replay test cover the dashboard, a selectable HIGH event and the incident download. Playwright captures [1366×768](docs/img/replay-1366.png) and [1920×1080](docs/img/replay-1920.png) views and checks that the layout fits at 1024 pixels wide. The run requested no external HTTP assets.
- Both launcher entry points served the dashboard and persisted a HIGH incident on Windows. Git Bash uses the PowerShell launcher there. The [GitHub Actions workflow](.github/workflows/replay-tests.yml) covers the Linux launch path and Python tests.
- `python scripts/check_model.py --report`, `python scripts/benchmark.py --check` and `python scripts/render_readme_metrics.py --check` verify the saved measurements and README. The wrap-up reused those artifacts rather than rerunning training, held-out inference or the timed benchmark. See the [model card](docs/MODEL_CARD.md), [tracker comparison](results/tracker_metrics.json) and [CPU benchmark](results/benchmark.json).
- `gate-a` marks the tested backend and held-out detector report before frontend work began. GitHub exposes `dev` as the fork's default branch, so the delivery pull request uses `dev` as its base.

## Known limits

The held-out detector test is a small visible-light subset from one corpus. The hover clip yielded no confirmed tracks, and the detector produced sparse tracks on the wind clip. The default field clip demonstrates the workflow and comes from a training-source video. Benchmark results describe repeated unpaced runs of that clip on one Windows laptop. Tracker scores are continuity proxies. The chart, zone distance and speed are in replay pixels. The evidence supports a passive software simulation using local video.

Initial setup requires access to package registries. Launching after setup serves video, model, fonts and UI locally. The inherited npm dependency tree reported audit findings during setup. macOS was outside the verification scope.

Playwright may log a Windows socket reset as its temporary server is torn down. The final browser test passed and produced both screenshots.

## Interview questions

1. **How did you guard against leakage?** The split unit is a source video. Sampled frames inherit that split, and the verification script checks both source IDs and exact image hashes across splits.
2. **What is the baseline?** The official COCO YOLOv8n is the starting point. Its class list has no drone or helicopter class, so the baseline cannot emit true positives for those classes under the original mapping.
3. **Why did you choose that input size and checkpoint?** The winning checkpoint was selected by validation mAP50–95. Validation inference probes also selected the 416-pixel input. Test predictions were opened after the settings were locked.
4. **How did you choose a detector threshold?** The validation sweep compared detection confidence and NMS settings for drone recall under a bird-frame false-positive budget and a minimum drone precision.
5. **Why report AP at several IoUs?** AP50 measures ranking with a permissive box-overlap requirement. AP50–95 also tests tighter localization. The stricter score drops substantially when the object is only a few pixels wide.
6. **What does the bird false-positive rate measure?** It is the fraction of bird-positive, drone-negative frames that contain a surviving drone prediction. The held-out result was one of 39 such frames.
7. **Why use ONNX Runtime?** The ONNX export had lower median CPU latency on the validation parity sample and produced matching detections under the recorded class, IoU and confidence tolerances.
8. **Why ByteTrack instead of DeepSORT?** ByteTrack had better measured throughput and more covered frames in the field clip. DeepSORT had fewer resumed segments there, so it remains selectable for comparison.
9. **What counts as entering a zone?** A fresh detection-associated track center inside the polygon or on an edge is HIGH. An outside track can be MEDIUM if it is close and its motion ray intersects the zone.
10. **How do you estimate speed and direction?** Velocity uses the first and last positions of a short history divided by elapsed time on the source video clock. A long gap clears the history. The units are replay pixels per second.
11. **What is persisted?** One SQLite row represents a replay, track ID and zone. It retains the first observed replay time, highest severity and first breach time. The writer commits a severity increase before publishing the track event.
12. **What does the benchmark cover, and how does the UI fit?** The worker benchmark includes decoding, inference, tracking, polygon evaluation, SQLite and publication. WebSocket delivery and rendering were checked separately in Playwright. The offline canvas presents the same replay-space positions and events.
