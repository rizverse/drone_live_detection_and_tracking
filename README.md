<!-- Modified for the Vesper offline replay demo. See CREDITS.md. -->
# Vesper

Extended from https://github.com/DivyaJain-DataAnalyst/drone_live_detection_and_tracking

Vesper is a passive drone-monitoring simulation. It decodes a local public video, detects and tracks drones on a CPU, and shows alerts when a track approaches or enters a polygon on a replay plotting plane. The dashboard shows the recorded path, alert ledger and stored incidents. It uses a local video file as its only sensor input.

[Replay screenshot](docs/img/replay-1366.png) · [Wide screenshot](docs/img/replay-1920.png) · [Model card](docs/MODEL_CARD.md) · [Handoff](HANDOFF.md)

## Run the demo

Install Python 3.12 and Node.js with npm. Open a terminal in the checkout.

**Windows PowerShell**

```powershell
.\run_demo.ps1
```

**Linux (x86-64)**

```bash
./run_demo.sh
```

Open [the local dashboard](http://127.0.0.1:8000/demo) and select **Start replay**. Select the HIGH entry in the alert queue to locate the breach, or open **Incidents** to export the stored rows. Stop the service with Ctrl+C. The first setup downloads the pinned packages. The running demo uses local video, weights, fonts and frontend assets.

The default field replay shows the alert workflow. Its source video contributed to training and was excluded from the held-out evaluation. To replay your own local file, set `REPLAY_VIDEO` using [.env.example](.env.example) as a shell-variable reference. Edit [config/zones.json](config/zones.json) to change the simulated zone. The default launch creates `.run/vesper.db` for local incident storage.

## Architecture

```mermaid
flowchart LR
    A[Local replay video] --> B[OpenCV decoder]
    B --> C[YOLOv8n via ONNX Runtime]
    C --> D[ByteTrack]
    D --> E[Polygon and motion rules]
    E --> F[SQLite incident log]
    E --> G[FastAPI WebSocket]
    F --> H[FastAPI incident endpoints]
    G --> I[React plotting interface]
    H --> I
```

Vesper adds sequence-disjoint model evaluation, fine-tuned CPU weights, selectable trackers, rule-based zone alerts, an incident API and an offline plan-view plotting interface. It reuses the upstream FastAPI, SQLite, OpenCV and React foundations. See the [architecture](docs/ARCHITECTURE.md) and [alert rules](docs/ALERT_RULES.md).

## Results

<!-- metrics:start -->
Held-out visible-light evaluation used 204 frames across 34 source videos.

| Detector and scope | Precision | Recall | AP50 | AP50–95 |
| --- | ---: | ---: | ---: | ---: |
| COCO YOLOv8n · all classes | 0.0% | 0.0% | 0.000 | 0.000 |
| Fine-tuned YOLOv8n · all classes | 78.4% | 57.7% | 0.537 | 0.199 |
| Fine-tuned YOLOv8n · drone class | 84.0% | 77.5% | 0.805 | 0.266 |

On bird-positive, drone-negative test frames, the tuned detector predicted a drone in 1 of 39 frames (2.6%).

On the 12th Gen Intel(R) Core(TM) i5-1240P laptop (15.7 GiB usable RAM), the worker processed 3,600 frames over 120 source seconds.

| CPU measurement | Result |
| --- | ---: |
| Simulator throughput | 44.29 FPS |
| Inference mean / p95 | 20.88 / 23.41 ms |
| Detection to HIGH publication mean / p95 | 6.37 / 7.91 ms |
| PyTorch / ONNX Runtime median latency, validation subset | 29.92 / 21.08 ms |
<!-- metrics:end -->

The generic baseline has no drone or helicopter class. The held-out accuracy scores use the fine-tuned PyTorch checkpoint. Its ONNX export is the demo default after a validation parity comparison. Benchmark latency ends at the backend publisher after SQLite persistence. It excludes WebSocket transport and rendering.

[Detector results](results/model_metrics.json) · [Precision–recall plot](results/precision_recall.png) · [Tracker comparison](results/tracker_metrics.json) · [Simulator benchmark](results/benchmark.json)

## Verification

After setup, use the environment's Python to run the following commands.

```text
python -m pytest tests -q --basetemp=.run/pytest-local
python scripts/smoke_test.py --replay samples/drone-field-demo.mp4 --expect-detections
python scripts/render_readme_metrics.py --check
```

The model card and [data notes](data/README.md) describe the reproducible training and evaluation setup. Data files and training logs are generated locally and excluded from Git. The [benchmark script](scripts/benchmark.py) runs the shipped CPU replay worker repeatedly and writes the performance report.

## Limitations

- The held-out results represent a small visible-light subset from one corpus. Detection can fail on new viewpoints, large scale changes, tiny targets, clutter and aircraft look-alikes.
- The public hover sample produced no confirmed tracks under the selected detector and tracker settings. The field replay demonstrates the workflow in a familiar visual domain.
- Tracker numbers are continuity proxies from a few single-drone clips. The IDs can fragment across occlusion, detector gaps or changing confidence.
- The chart represents video pixels. Pixel speed, heading and distance depend on perspective and camera motion. They do not encode geographic coordinates, range, altitude or real-world speed.
- The throughput benchmark reuses the field clip in an unpaced backend replay. It does not measure browser FPS or live-camera latency.

## Roadmap

- Package the local replay environment in Docker where available.
- Evaluate additional recorded sensor modalities in offline experiments with separately measured accuracy.
- Study camera calibration and compare the simulated pixel plane against reference measurements from recorded scenes.

## Credits

See [CREDITS.md](CREDITS.md) for source, dataset, model, tracker and font attribution. The integrated project and fine-tuned weights use the [AGPL-3.0 terms](licenses/AGPL-3.0.txt). The upstream notices and [Apache-2.0 license](LICENSE.md) are preserved.
