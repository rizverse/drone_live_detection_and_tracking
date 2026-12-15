"""Build a sequence-disjoint YOLO dataset from pinned CC0 visible video clips."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import random
import shutil
from urllib.request import urlopen

import cv2
from mcos_decoder import load_groundtruth
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "data" / "local"
SOURCE = LOCAL / "source"
REVISION = "442d0c6750708cc221636f7a1fd31cbd8cb0aeb8"
ORIGIN = f"https://raw.githubusercontent.com/DroneDetectionThesis/Drone-detection-dataset/{REVISION}/Data"
CLASSES = ("drone", "bird", "airplane", "helicopter")
SPLITS = ("train", "val", "test")
SEED = 42


def download(filename, path=None):
    target = SOURCE / filename
    if target.is_file() and target.stat().st_size:
        return target
    partial = target.with_suffix(target.suffix + ".part")
    for attempt in range(3):
        try:
            with urlopen(f"{ORIGIN}/{path or filename}", timeout=25) as response, partial.open("wb") as stream:
                shutil.copyfileobj(response, stream)
            partial.replace(target)
            return target
        except OSError:
            partial.unlink(missing_ok=True)
            if attempt == 2:
                raise


def split_sequences(book):
    groups = defaultdict(list)
    for sensor, cls, number, distance, _, source in list(book.active.values)[1:]:
        if sensor != "V" or source and (source.startswith("http") or "," in source or " and " in source):
            continue
        groups[(cls.lower(), distance)].append(f"V_{cls}_{number:03d}")
    rng = random.Random(SEED)
    selected = []
    for (cls, distance), ids in sorted(groups.items()):
        ids.sort()
        rng.shuffle(ids)
        size = max(1, round(len(ids) * 0.15))
        for split, members in zip(SPLITS, (ids[2 * size:], ids[:size], ids[size:2 * size]), strict=True):
            selected.extend((split, sequence, cls, distance) for sequence in members)
    return selected


def fetch_sequence(item):
    _, sequence, _, _ = item
    video = f"{sequence}.mp4"
    label = f"{sequence}_LABELS.mat"
    return download(video, f"Video_V/{video}"), download(label, f"Video_V/{label}")


def extract(item, paths, seen):
    split, sequence, cls, distance = item
    video, mat = paths
    labels = load_groundtruth(mat)
    cap = cv2.VideoCapture(str(video))
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if abs(frame_count - len(labels)) > 2 or not labels or frame_count <= 0:
        cap.release()
        print(f"Excluded {sequence}: {frame_count} video frames vs {len(labels)} annotation rows", flush=True)
        return []
    if frame_count != len(labels):
        print(f"Using the common prefix for {sequence}: {frame_count} frames vs {len(labels)} label rows", flush=True)
        frame_count = min(frame_count, len(labels))
    n = 4 if split == "train" else 6
    chosen = {min(frame_count - 1, int((i + 0.5) * frame_count / n)) for i in range(n)}
    samples = []
    try:
        for index in range(max(chosen) + 1):
            ok = cap.grab()
            if not ok:
                raise ValueError(f"Can't decode {sequence} at frame {index}")
            if index not in chosen:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError(f"Can't retrieve {sequence} at frame {index}")
            digest = sha256(frame.tobytes()).hexdigest()
            if digest in seen and seen[digest] != split:
                print(f"Skipped duplicate frame {sequence}:{index}", flush=True)
                continue
            seen[digest] = split
            height, width = frame.shape[:2]
            stem = f"{sequence}_{index:05d}"
            image = LOCAL / "images" / split / f"{stem}.png"
            label = LOCAL / "labels" / split / f"{stem}.txt"
            if not cv2.imwrite(str(image), frame):
                raise OSError(image)
            bbox = labels[index]
            line = ""
            if bbox is not None:
                x, y, w, h = bbox
                # MATLAB image coordinates are one-based.
                x1, y1 = max(0.0, x - 1), max(0.0, y - 1)
                x2, y2 = min(width, x + w - 1), min(height, y + h - 1)
                if x2 <= x1 or y2 <= y1:
                    raise ValueError(f"{sequence}:{index}: invalid box {bbox}")
                box = ((x1 + x2) / (2 * width), (y1 + y2) / (2 * height),
                       (x2 - x1) / width, (y2 - y1) / height)
                line = f"{CLASSES.index(cls)} " + " ".join(f"{value:.8f}" for value in box) + "\n"
            label.write_text(line, encoding="utf-8")
            samples.append({"split": split, "sequence": sequence, "class": cls,
                            "distance_bin": distance, "has_box": bool(line), "frame": index,
                            "image": image.relative_to(LOCAL).as_posix(),
                            "label": label.relative_to(LOCAL).as_posix()})
    finally:
        cap.release()
    return samples


def main():
    SOURCE.mkdir(parents=True, exist_ok=True)
    for split in SPLITS:
        for folder in ("images", "labels"):
            (LOCAL / folder / split).mkdir(parents=True, exist_ok=True)
    for cache in (LOCAL / "labels").glob("*.cache"):
        cache.unlink()
    book = load_workbook(download("Video_dataset_description.xlsx"), read_only=True)
    selection = split_sequences(book)
    seen = {}
    manifest = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        for item, paths in zip(selection, pool.map(fetch_sequence, selection), strict=True):
            manifest.extend(extract(item, paths, seen))
            print(*item, flush=True)
    (LOCAL / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    config = [f"path: {json.dumps(LOCAL.as_posix())}"]
    for split in SPLITS:
        files = ["./" + item["image"] for item in manifest if item["split"] == split]
        (LOCAL / f"{split}.txt").write_text("\n".join(files) + "\n", encoding="utf-8")
        config.append(f"{split}: {split}.txt")
    config += ["names: " + json.dumps(list(CLASSES))]
    (LOCAL / "dataset.yaml").write_text("\n".join(config) + "\n", encoding="utf-8")
    print("images", Counter(r["split"] for r in manifest))
    print("boxes", Counter((r["split"], r["class"]) for r in manifest if r["has_box"]))


if __name__ == "__main__":
    main()
