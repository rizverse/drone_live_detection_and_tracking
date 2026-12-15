"""Compare the demo's PyTorch and ONNX Runtime inference on validation frames."""
import argparse
import json
from pathlib import Path
import platform
from time import perf_counter

import cv2
import numpy as np
import torch
from evaluate_model import LOCAL, RUN, YOLO, digest, iou, load_data, prediction_rows, save_json


def run(model, frame, settings):
    return model.predict(frame, verbose=False, device="cpu", rect=False,
                         imgsz=settings["imgsz"], iou=settings["nms"],
                         conf=settings["confidence"])[0]


def measure(model, frames, settings):
    for frame in frames[:4]:
        run(model, frame, settings)
    rows, durations = [], []
    for frame in frames:
        start = perf_counter()
        result = run(model, frame, settings)
        durations.append((perf_counter() - start) * 1000)
        rows.append(prediction_rows(result))
    return rows, {"mean_ms": float(np.mean(durations)), "median_ms": float(np.median(durations)),
                  "p95_ms": float(np.percentile(durations, 95)),
                  "detections": sum(len(row) for row in rows)}


def compare(pytorch, onnx):
    for index, (reference, exported) in enumerate(zip(pytorch, onnx, strict=True)):
        unmatched = list(exported)
        for cls, score, box in reference:
            for candidate, (other_cls, other_score, other_box) in enumerate(unmatched):
                if cls == other_cls and abs(score - other_score) < 0.02 and iou(box, other_box[None])[0] > 0.95:
                    unmatched.pop(candidate)
                    break
            else:
                return False, index
        if unmatched:
            return False, index
    return any(pytorch), None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(min(4, torch.get_num_threads()))
    cv2.setNumThreads(1)
    settings = json.loads((RUN / "validation.json").read_text(encoding="utf-8"))["selected"]
    model = YOLO(args.checkpoint.resolve(strict=True))
    onnx = Path(model.export(format="onnx", imgsz=settings["imgsz"], simplify=False,
                             opset=17, device="cpu", dynamic=False))
    validation = load_data("val")
    indices = np.linspace(0, len(validation) - 1, 24).astype(int)
    frames = [cv2.imread(str(LOCAL / validation[index]["image"])) for index in indices]
    reference, pt_times = measure(model, frames, settings)
    exported, onnx_times = measure(YOLO(onnx, task="detect"), frames, settings)
    parity, failed_frame = compare(reference, exported)
    default = "onnx" if parity and onnx_times["median_ms"] < pt_times["median_ms"] else "pytorch"
    payload = {"checkpoint_sha256": digest(args.checkpoint), "validation_frames": len(frames), "warmup_frames": 4, "imgsz": settings["imgsz"],
               "cpu": platform.processor(), "measurement": "single image preprocess, inference and NMS",
               "pytorch": pt_times, "onnxruntime": onnx_times, "parity": parity,
               "first_mismatch_index": failed_frame, "default": default, "opset": 17}
    save_json(RUN / "backend_comparison.json", payload)
    print(payload)


if __name__ == "__main__":
    main()
