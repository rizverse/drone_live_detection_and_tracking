"""Render the README result table from the checked-in measurements."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- metrics:start -->"
END = "<!-- metrics:end -->"


def load(name):
    return json.loads((ROOT / "results" / name).read_text(encoding="utf-8"))


def model_row(label, scores):
    return (f"| {label} | {scores['precision']:.1%} | {scores['recall']:.1%} | "
            f"{scores['mAP50']:.3f} | {scores['mAP50_95']:.3f} |")


def render():
    model = load("model_metrics.json")
    speed = model["cpu_backends"]
    replay = load("benchmark.json")
    baseline = model["test"]["baseline"]
    tuned = model["test"]["fine_tuned"]
    return "\n".join([
        f"Held-out visible-light evaluation used {model['test_frames']} frames across "
        f"{model['test_sequences']} source videos.",
        "",
        "| Detector and scope | Precision | Recall | AP50 | AP50–95 |",
        "| --- | ---: | ---: | ---: | ---: |",
        model_row("COCO YOLOv8n · all classes", baseline["overall"]),
        model_row("Fine-tuned YOLOv8n · all classes", tuned["overall"]),
        model_row("Fine-tuned YOLOv8n · drone class", tuned["classes"]["drone"]),
        "",
        f"On bird-positive, drone-negative test frames, the tuned detector predicted a drone in "
        f"{tuned['bird_false_positive_frames']} of {tuned['bird_frames']} frames "
        f"({tuned['bird_false_positive_rate']:.1%}).",
        "",
        f"On the {replay['cpu']} laptop ({replay['ram_gib']:.1f} GiB usable RAM), the worker processed "
        f"{replay['frames']:,} frames over {replay['simulated_seconds']:.0f} source seconds.",
        "",
        "| CPU measurement | Result |",
        "| --- | ---: |",
        f"| Simulator throughput | {replay['fps']:.2f} FPS |",
        f"| Inference mean / p95 | {replay['inference_ms']['mean']:.2f} / {replay['inference_ms']['p95']:.2f} ms |",
        f"| Detection to HIGH publication mean / p95 | {replay['detection_to_alert_ms']['mean']:.2f} / "
        f"{replay['detection_to_alert_ms']['p95']:.2f} ms |",
        f"| PyTorch / ONNX Runtime median latency, validation subset | {speed['pytorch']['median_ms']:.2f} / "
        f"{speed['onnxruntime']['median_ms']:.2f} ms |",
    ])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = ROOT / "README.md"
    original = path.read_text(encoding="utf-8")
    before, marker, block = original.partition(START)
    _, end, after = block.partition(END)
    if not marker or not end:
        raise SystemExit("README is missing the metrics markers")
    expected = f"{before}{START}\n{render()}\n{END}{after}"
    if args.check:
        if original != expected:
            raise SystemExit("README metrics are out of sync with results/*.json")
        print("README metrics match the measured JSON")
    else:
        path.write_text(expected, encoding="utf-8")


if __name__ == "__main__":
    main()
