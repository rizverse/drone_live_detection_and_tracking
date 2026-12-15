"""Compare trackers over the same inferred boxes from each complete replay."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import cv2
import numpy as np
from evaluate_model import YOLO, save_json, torch
from tracking import TRACKERS, Tracker, drone_detections


def summarize(ids, elapsed, decode, inference):
    seen = {track_id for track_id in ids if track_id is not None}
    segments = sum(current is not None and previous is None
                   for previous, current in zip([None, *ids], ids))
    changes = sum(a is not None and b is not None and a != b for a, b in zip(ids, ids[1:]))
    return {"primary_unique_ids": len(seen), "coverage_frames": sum(item is not None for item in ids),
            "fragmentation": max(0, segments - 1), "adjacent_id_switches": changes,
            "tracker_fps": len(ids) / elapsed, "combined_fps": len(ids) / (decode + inference + elapsed)}


def measure(path, model, settings):
    trackers = {name: Tracker(name) for name in TRACKERS}
    ids = {name: [] for name in trackers}
    elapsed = {name: 0.0 for name in trackers}
    first_detections = []
    inference = decode = 0.0
    cap = cv2.VideoCapture(str(path))
    frames = 0
    try:
        while True:
            start = perf_counter()
            ok, frame = cap.read()
            decode += perf_counter() - start
            if not ok:
                break
            start = perf_counter()
            result = model.predict(frame, imgsz=settings["imgsz"], conf=settings["confidence"],
                                   iou=settings["nms"], rect=False, device="cpu", verbose=False)
            detections = drone_detections(result, settings["confidence"])
            inference += perf_counter() - start
            for name, tracker in trackers.items():
                start = perf_counter()
                tracks = tracker.update(detections, frame)
                elapsed[name] += perf_counter() - start
                primary = max(tracks, key=lambda track: track.confidence, default=None)
                ids[name].append(primary.id if primary else None)
                if primary and name == "bytetrack":
                    first_detections.append((frames, primary.box))
            frames += 1
            if frames % 300 == 0:
                print(path.name, frames, flush=True)
    finally:
        cap.release()
    if not frames:
        raise SystemExit(f"No frames decoded from {path}")
    if not any(track is not None for series in ids.values() for track in series):
        print(f"No confirmed tracks from any tracker on {path.name}")
    save_json(ROOT / ".run" / f"{path.stem}-track-centers.json", first_detections)
    return {"frames": frames, "trackers": {name: summarize(values, elapsed[name], decode, inference)
                                          for name, values in ids.items()}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("clips", type=Path, nargs="+")
    parser.add_argument("--append", action="store_true", help="Add clips to an existing comparison report")
    args = parser.parse_args()
    torch.set_num_threads(min(4, torch.get_num_threads()))
    cv2.setNumThreads(1)
    cv2.setRNGSeed(42)
    settings = json.loads((ROOT / "config" / "model.json").read_text(encoding="utf-8"))
    model = YOLO(ROOT / settings["file"], task="detect")
    size = settings["imgsz"]
    model.predict(np.zeros((size, size, 3), dtype=np.uint8), imgsz=size, device="cpu", verbose=False)
    report = {"method": "One highest-confidence confirmed, detection-associated track per frame on each single-drone clip",
              "fps_scope": "Per-clip shared decoding and inference time plus each tracker's association time",
              "clips": {}}
    output = ROOT / "results" / "tracker_metrics.json"
    if args.append:
        report = json.loads(output.read_text(encoding="utf-8"))
    for clip in args.clips:
        report["clips"][clip.name] = measure(clip, model, settings)
        print(clip.name, report["clips"][clip.name], flush=True)
    save_json(output, report)


if __name__ == "__main__":
    main()
