"""Measure repeatable detector-to-incident latency in the production replay worker."""
import argparse
import json
import os
from pathlib import Path
import platform
from statistics import fmean
import sys
from time import perf_counter
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / ".run"
OUTPUT = ROOT / "results" / "benchmark.json"


def check_report(report):
    assert report["simulated_seconds"] >= 120
    assert report["frames"] > 0 and report["fps"] > 0
    assert report["inference_ms"]["p95"] > 0
    assert report["detection_to_alert_ms"]["count"] >= report["replays"]
    assert report["persisted_high_incidents"] == report["detection_to_alert_ms"]["count"]


def summary(values):
    from numpy import percentile
    return {"mean": fmean(values), "p95": float(percentile(values, 95)), "count": len(values)}


def cpu_name():
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    path = Path("/proc/cpuinfo")
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                return line.partition(":")[2].strip()
    return platform.processor() or platform.machine()


def benchmark(video):
    sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
    RUN.mkdir(exist_ok=True)
    os.environ["DATABASE_URL"] = "sqlite:///" + (RUN / f"benchmark-{uuid4().hex}.db").as_posix()
    os.environ["YOLO_CONFIG_DIR"] = str(RUN / "ultralytics")
    os.environ["REPLAY_DEVICE"] = "cpu"

    import psutil
    from sqlmodel import SQLModel, Session, select
    from main import DEFAULT_TRACKER, MODEL_PROFILE
    from database import engine
    from incidents import Incident, ZoneConfig
    from tracker import DroneTracker

    inference_ms, alert_ms = [], []
    SQLModel.metadata.create_all(engine)
    zones = ZoneConfig.load(ROOT / "config" / "zones.json")

    class MeasuredReplay(DroneTracker):
        def predict_frame(self, frame):
            start = perf_counter()
            result = super().predict_frame(frame)
            self.detection_done = perf_counter()
            inference_ms.append(1000 * (self.detection_done - start))
            return result

        def observe(self, event):
            if event.get("new_breaches"):
                latency = 1000 * (perf_counter() - self.detection_done)
                alert_ms.extend(latency for _ in event["new_breaches"])

    replay = MeasuredReplay(str(ROOT / MODEL_PROFILE["file"]), MODEL_PROFILE["confidence"],
                            str(video), MODEL_PROFILE["imgsz"], MODEL_PROFILE["nms"],
                            DEFAULT_TRACKER, zones)
    replay.publish = replay.observe
    inference_ms.clear()  # Exclude startup warmup.
    measured = wall = 0.0
    frames = runs = 0
    while measured < 120:
        started = perf_counter()
        if not replay.start():
            raise RuntimeError(f"Could not replay {video}")
        replay.thread.join(timeout=90)
        if replay.thread.is_alive():
            replay.stop()
            raise TimeoutError("Replay exceeded the per-run benchmark deadline")
        if replay.replay_state != "finished":
            raise RuntimeError(f"Replay ended with state {replay.replay_state}")
        wall += perf_counter() - started
        frames += replay.frames_processed
        measured += replay.frames_processed / replay.replay_fps
        runs += 1
        print(f"Replay {runs}: {measured:.2f} source seconds, {frames} frames", flush=True)
    with Session(engine) as session:
        high = session.exec(select(Incident).where(Incident.breached_at_s.is_not(None))).all()
        to_breach = [row.breached_at_s - row.first_seen_s for row in high]
    engine.dispose()
    return {"cpu": cpu_name(), "logical_cores": os.cpu_count(), "ram_gib": psutil.virtual_memory().total / 2**30,
            "os": platform.platform(), "clip": video.name, "replays": runs,
            "frames": frames, "simulated_seconds": measured, "wall_seconds": wall, "fps": frames / wall,
            "inference_ms": summary(inference_ms), "detection_to_alert_ms": summary(alert_ms),
            "first_observation_to_breach_source_s": summary(to_breach), "persisted_high_incidents": len(high),
            "scope": "Local CPU decode, inference, association, geometry, SQLite and dispatch to the publisher. "
                     "Latency starts after model prediction on the breach frame and ends after incident persistence. "
                     "The worker is unpaced. WebSocket transport, JPEG streaming and browser rendering are excluded."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", type=Path, default=ROOT / "samples" / "drone-field-demo.mp4")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        report = json.loads(OUTPUT.read_text(encoding="utf-8"))
    else:
        report = benchmark(args.video.resolve(strict=True))
    check_report(report)
    if not args.check:
        OUTPUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {report['simulated_seconds']:.1f} simulated seconds and {report['fps']:.2f} FPS")


if __name__ == "__main__":
    main()
