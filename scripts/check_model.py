"""Check sequence isolation and JSON evaluation output."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify_data():
    local = ROOT / "data" / "local"
    items = json.loads((local / "manifest.json").read_text(encoding="utf-8"))
    by_sequence = defaultdict(set)
    by_image = defaultdict(set)
    for item in items:
        split = item["split"]
        image = local / item["image"]
        assert image.is_file() and (local / item["label"]).is_file(), item
        by_sequence[item["sequence"]].add(split)
        by_image[sha256(image.read_bytes()).hexdigest()].add(split)
    assert {item["split"] for item in items} == {"train", "val", "test"}
    assert all(len(splits) == 1 for splits in by_sequence.values()), "Sequence crosses splits"
    assert all(len(splits) == 1 for splits in by_image.values()), "Exact duplicate frame crosses splits"
    print(f"Verified {len(items)} images from {len(by_sequence)} disjoint source sequences")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    verify_data()
    if args.report:
        path = ROOT / "results" / "model_metrics.json"
        summary = json.loads(path.read_text(encoding="utf-8"))
        assert summary["split"] == "test"
        assert set(summary["test"]) == {"baseline", "fine_tuned"}
        for model in summary["test"].values():
            assert model["overall"]["mAP50_95"] is not None
            assert model["confusion_matrix"] and model["classes"]
        assert (path.parent / "precision_recall.png").is_file()
        print("Held-out report and PR plot verified")


if __name__ == "__main__":
    main()
