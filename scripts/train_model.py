"""Fine-tune the official YOLOv8n checkpoint using the fixed training split."""
import argparse
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".run" / "ultralytics"))
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".run" / "matplotlib"))

import torch
from ultralytics import YOLO

from check_model import verify_data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=8)
    args = parser.parse_args()
    torch.set_num_threads(min(6, torch.get_num_threads()))
    verify_data()
    model = YOLO(ROOT / ".run" / "weights" / "yolov8n.pt")
    model.train(
        data=str(ROOT / "data" / "local" / "dataset.yaml"),
        project=str(ROOT / ".run" / "training"), name="yolov8n-416",
        device="cpu", imgsz=416, epochs=args.epochs, batch=8, workers=0,
        seed=42, deterministic=True, patience=3, freeze=6, amp=False,
        mosaic=0.3, close_mosaic=2, degrees=4, translate=0.08, scale=0.25,
        plots=True, exist_ok=False, save=True,
    )


if __name__ == "__main__":
    main()
