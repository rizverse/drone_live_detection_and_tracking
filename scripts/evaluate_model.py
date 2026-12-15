"""Tune on validation and report a locked, source-disjoint test evaluation."""
import argparse
from collections import Counter
import csv
import hashlib
import itertools
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "data" / "local"
RESULTS = ROOT / "results"
RUN = ROOT / ".run"
os.environ.setdefault("YOLO_CONFIG_DIR", str(RUN / "ultralytics"))
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", str(RUN / "matplotlib"))

import cv2
import matplotlib.pyplot as plt
import numpy as np
import torch
from ultralytics import YOLO
from ultralytics.utils.metrics import compute_ap

from prepare_data import CLASSES, SEED

IOU_LEVELS = np.linspace(0.5, 0.95, 10)
PREDICTION_FLOOR = 0.001
BASELINE = {"imgsz": 640, "confidence": 0.25, "nms": 0.55}


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def load_data(split):
    manifest = json.loads((LOCAL / "manifest.json").read_text(encoding="utf-8"))
    return [item for item in manifest if item["split"] == split]


def iou(box, candidates):
    intersection = np.maximum(0, np.minimum(box[2:], candidates[:, 2:])
                              - np.maximum(box[:2], candidates[:, :2])).prod(axis=1)
    area = np.maximum(0, box[2:] - box[:2]).prod()
    other_area = np.maximum(0, candidates[:, 2:] - candidates[:, :2]).prod(axis=1)
    return intersection / np.maximum(area + other_area - intersection, 1e-12)


def targets(item, width, height):
    data = []
    for line in (LOCAL / item["label"]).read_text(encoding="utf-8").splitlines():
        cls, cx, cy, w, h = map(float, line.split())
        data.append((int(cls), np.array([(cx - w / 2) * width, (cy - h / 2) * height,
                                         (cx + w / 2) * width, (cy + h / 2) * height])))
    return data


def prediction_rows(result):
    rows = []
    for *box, confidence, cls in result.boxes.data.cpu().tolist():
        name = result.names[int(cls)].lower()
        if name in CLASSES:
            rows.append((CLASSES.index(name), confidence, np.array(box)))
    return sorted(rows, key=lambda prediction: -prediction[1])


def predict(model, entries, settings):
    predictions = []
    for batch in itertools.batched(entries, 8):
        images = [str(LOCAL / item["image"]) for item in batch]
        results = model.predict(images, device="cpu", verbose=False, stream=True,
                                imgsz=settings["imgsz"], iou=settings["nms"],
                                conf=PREDICTION_FLOOR, rect=False)
        for item, result in zip(batch, results, strict=True):
            height, width = result.orig_shape
            predictions.append((targets(item, width, height), prediction_rows(result)))
    return predictions


def matches(truth, predictions, threshold, class_aware):
    found = {}
    used = set()
    for index, (cls, _, box) in enumerate(predictions):
        candidates = [j for j, (label, _) in enumerate(truth)
                      if j not in used and (not class_aware or cls == label)]
        if candidates:
            overlaps = iou(box, np.stack([truth[j][1] for j in candidates]))
            best = int(overlaps.argmax())
            if overlaps[best] >= threshold:
                found[index] = candidates[best]
                used.add(candidates[best])
    return found


def operating_point(predictions, confidence):
    classes = len(CLASSES)
    matrix = np.zeros((classes + 1, classes + 1), dtype=int)
    tp, fp, fn = (np.zeros(classes, dtype=int) for _ in range(3))
    bird_frames = bird_fp = 0
    errors = {"fp": [], "fn": []}
    for index, (truth, predicted) in enumerate(predictions):
        kept = [row for row in predicted if row[1] >= confidence]
        actual = {cls for cls, _ in truth}
        if 1 in actual and 0 not in actual:
            bird_frames += 1
            bird_fp += any(row[0] == 0 for row in kept)
        for class_aware in (True, False):
            found = matches(truth, kept, 0.5, class_aware)
            matched = set(found.values())
            for k, (cls, score, box) in enumerate(kept):
                if class_aware:
                    if k in found:
                        tp[cls] += 1
                    else:
                        fp[cls] += 1
                        if cls == 0:
                            errors["fp"].append((score, index, box))
                else:
                    matrix[truth[found[k]][0] if k in found else classes, cls] += 1
            for j, (cls, box) in enumerate(truth):
                if j in matched:
                    continue
                if class_aware:
                    fn[cls] += 1
                    if cls == 0:
                        errors["fn"].append((np.prod(box[2:] - box[:2]), index, box))
                else:
                    matrix[cls, classes] += 1
    return tp, fp, fn, matrix, bird_frames, bird_fp, errors


def rate(numerator, denominator):
    return float(numerator / denominator) if denominator else 0.0


def report(predictions, confidence):
    truth_count = Counter(cls for truth, _ in predictions for cls, _ in truth)
    scored = [[] for _ in CLASSES]
    for truth, kept in predictions:
        hits = [matches(truth, kept, threshold, True) for threshold in IOU_LEVELS]
        for j, (cls, score, _) in enumerate(kept):
            scored[cls].append((score, [j in found for found in hits]))

    tp, fp, fn, matrix, bird_frames, bird_fp, errors = operating_point(predictions, confidence)
    metrics = {}
    curves = {}
    for cls, name in enumerate(CLASSES):
        count = truth_count[cls]
        rows = sorted(scored[cls], key=lambda row: -row[0])
        ap = np.zeros(len(IOU_LEVELS))
        if rows and count:
            positive = np.array([row[1] for row in rows]).cumsum(axis=0)
            precision = positive / np.arange(1, len(rows) + 1)[:, None]
            recall = positive / count
            ap = [compute_ap(recall[:, k], precision[:, k])[0] if positive[-1, k] else 0.0
                  for k in range(len(IOU_LEVELS))]
            curves[name] = (recall[:, 0], precision[:, 0])
        else:
            curves[name] = ([0, 1], [0, 0])
        metrics[name] = {"support": count, "tp": int(tp[cls]), "fp": int(fp[cls]), "fn": int(fn[cls]),
                         "precision": rate(tp[cls], tp[cls] + fp[cls]),
                         "recall": rate(tp[cls], tp[cls] + fn[cls]),
                         "mAP50": float(ap[0]), "mAP50_95": float(np.mean(ap))}
    available = [row for row in metrics.values() if row["support"]]
    overall = {"precision": rate(tp.sum(), tp.sum() + fp.sum()),
               "recall": rate(tp.sum(), tp.sum() + fn.sum()),
               **{metric: float(np.mean([row[metric] for row in available]))
                  for metric in ("mAP50", "mAP50_95")}}
    return {"overall": overall, "classes": metrics, "confusion_matrix": matrix.tolist(),
            "bird_false_positive_rate": rate(bird_fp, bird_frames) if bird_frames else None,
            "bird_frames": bird_frames, "bird_false_positive_frames": bird_fp}, curves, errors


def tune(baseline, candidate):
    validation = load_data("val")
    baseline_val, _, _ = report(predict(baseline, validation, BASELINE), BASELINE["confidence"])
    probes = []
    for size in (416, 512, 640):
        settings = {"imgsz": size, "nms": 0.55}
        raw = predict(candidate, validation, settings)
        metrics, _, _ = report(raw, 0.25)
        probes.append((metrics["overall"]["mAP50_95"], size, raw))
        print(f"Validation size {size}: mAP50-95={probes[-1][0]:.4f}", flush=True)
    _, size, default_raw = max(probes, key=lambda row: (row[0], -row[1]))
    choices = []
    for nms in (0.40, 0.55, 0.70):
        raw = default_raw if nms == 0.55 else predict(candidate, validation, {"imgsz": size, "nms": nms})
        for conf in (0.05, 0.10, 0.15, 0.25, 0.28, 0.30, 0.32, 0.35, 0.38, 0.40, 0.45, 0.50):
            tp, fp, fn, _, n_bird, false_birds, _ = operating_point(raw, conf)
            choices.append({"confidence": conf, "nms": nms, "imgsz": size,
                            "drone_recall": rate(tp[0], tp[0] + fn[0]),
                            "drone_precision": rate(tp[0], tp[0] + fp[0]),
                            "bird_fpr": rate(false_birds, n_bird), "drone_fp": int(fp[0])})
    # Prefer high recall under the validation bird FPR and drone precision limits.
    selected = max(choices, key=lambda row: (row["bird_fpr"] <= 0.10 and row["drone_precision"] >= 0.7,
                                            row["drone_recall"], -row["bird_fpr"],
                                            row["drone_precision"], -row["drone_fp"], row["confidence"]))
    return {"baseline": baseline_val, "target_bird_fpr_max": 0.10, "target_drone_precision_min": 0.70,
            "size_probes": {str(size): score for score, size, _ in probes},
            "operating_points": choices, "selected": selected}


def draw_errors(entries, predictions, errors, confidence):
    output = RESULTS / "errors"
    output.mkdir(exist_ok=True)
    written = []
    for kind, rows in errors.items():
        for number, (score, index, error_box) in enumerate(sorted(rows, key=lambda item: -item[0])[:6], 1):
            item = entries[index]
            image = cv2.imread(str(LOCAL / item["image"]))
            truth, predicted = predictions[index]
            boxes = [(box, (10, 220, 250), f"Label {CLASSES[cls]}") for cls, box in truth]
            boxes += [(box, (220, 150, 30), f"{CLASSES[cls]} {conf:.2f}") for cls, conf, box in predicted
                      if conf >= confidence]
            boxes.append((error_box, (40, 40, 255), f"Drone {kind.upper()}"))
            for box, color, label in boxes:
                x1, y1, x2, y2 = np.round(box).astype(int)
                cv2.rectangle(image, (x1, y1), (x2, y2), color, 1)
                cv2.putText(image, label, (x1, max(12, y1 - 3)), cv2.FONT_HERSHEY_SIMPLEX, 0.38, color, 1)
            relative = Path("errors") / f"{kind}-{number:02d}-{Path(item['image']).stem}.jpg"
            if not cv2.imwrite(str(RESULTS / relative), image):
                raise OSError(relative)
            written.append({"file": relative.as_posix(), "kind": kind, "sequence": item["sequence"],
                            "distance_bin": item["distance_bin"], "rank_value": float(score)})
    return written


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def test(baseline, candidate, validation):
    entries = load_data("test")
    test_report = {}
    figure, axes = plt.subplots(1, 2, figsize=(10, 4.3), sharey=True, layout="constrained")
    for axis, name, model, settings in zip(axes, ("baseline", "fine_tuned"), (baseline, candidate),
                                           (BASELINE, validation["selected"]), strict=True):
        raw = predict(model, entries, settings)
        metrics, curves, errors = report(raw, settings["confidence"])
        test_report[name] = {"settings": settings, **metrics}
        for cls, (recall, precision) in curves.items():
            axis.plot(recall, precision, label=cls)
        axis.set(xlim=(0, 1), ylim=(0, 1.02), xlabel="Recall", title=name.replace("_", " ").title())
        axis.legend(loc="lower left")
        if name == "fine_tuned":
            test_report[name]["error_examples"] = draw_errors(entries, raw, errors, settings["confidence"])
    axes[0].set_ylabel("Precision")
    figure.suptitle("Held-out visible replay frames | IoU 0.50")
    figure.savefig(RESULTS / "precision_recall.png", dpi=150)
    plt.close(figure)
    return {"split": "test", "seed": SEED, "test_frames": len(entries),
            "test_sequences": len({item["sequence"] for item in entries}),
            "classes_and_background": [*CLASSES, "background"],
            "box_match_iou_for_operating_point": 0.50, "confidence_floor_for_ap": PREDICTION_FLOOR,
            "validation": validation, "test": test_report}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("tune", "test"))
    parser.add_argument("--checkpoint", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(min(4, torch.get_num_threads()))
    baseline_path = RUN / "weights" / "yolov8n.pt"
    baseline = YOLO(baseline_path)
    candidate = YOLO(args.checkpoint.resolve(strict=True))
    locked = RUN / "validation.json"
    hashes = {"baseline_sha256": digest(baseline_path), "checkpoint_sha256": digest(args.checkpoint),
              "manifest_sha256": digest(LOCAL / "manifest.json")}
    if args.mode == "tune":
        output = tune(baseline, candidate)
        save_json(locked, {**output, **hashes})
        print(output["selected"])
    else:
        validation = json.loads(locked.read_text(encoding="utf-8"))
        if any(validation[key] != value for key, value in hashes.items()):
            raise SystemExit("Checkpoint or splits changed after validation")
        RESULTS.mkdir(exist_ok=True)
        output = test(baseline, candidate, validation)
        speed = RUN / "backend_comparison.json"
        comparison = json.loads(speed.read_text(encoding="utf-8")) if speed.is_file() else None
        if comparison and comparison["checkpoint_sha256"] != hashes["checkpoint_sha256"]:
            raise SystemExit("Backend comparison belongs to a different checkpoint")
        output["cpu_backends"] = comparison
        training_log = args.checkpoint.parent.parent / "results.csv"
        if training_log.is_file():
            with training_log.open(encoding="utf-8", newline="") as stream:
                epochs = list(csv.DictReader(stream))
            metric = "metrics/mAP50-95(B)"
            best = max(epochs, key=lambda row: float(row[metric]))
            output["training"] = {
                "epochs_run": len(epochs), "selected_epoch": int(best["epoch"]),
                "trainer_selected_val_map50_95": float(best[metric]),
                "wall_seconds_to_last_epoch": float(epochs[-1]["time"]),
            }
        save_json(RESULTS / "model_metrics.json", {**output, **hashes})
        for model, row in output["test"].items():
            print(model, row["overall"], "drone", row["classes"]["drone"])


if __name__ == "__main__":
    main()
