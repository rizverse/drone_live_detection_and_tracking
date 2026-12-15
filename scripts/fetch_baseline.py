"""Fetch the official startup checkpoint and verify the asset used in this demo."""
import hashlib
from pathlib import Path
import shutil
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt"
SHA256 = "f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36"


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    target = ROOT / ".run" / "weights" / "yolov8n.pt"
    if target.is_file() and checksum(target) == SHA256:
        print("Verified official YOLOv8n checkpoint")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    try:
        with urlopen(URL, timeout=20) as response, partial.open("wb") as output:
            shutil.copyfileobj(response, output)
        if checksum(partial) != SHA256:
            raise SystemExit("Downloaded checkpoint differs from the verified SHA-256")
        partial.replace(target)
        print("Downloaded and verified official YOLOv8n checkpoint")
    finally:
        partial.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
