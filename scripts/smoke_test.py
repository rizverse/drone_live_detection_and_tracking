"""Start a real backend process and require its detector to load."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import mkdtemp
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def check_replay(base_url, expect_detections=False):
    request = Request(base_url + "/camera/start", method="POST")
    with urlopen(request, timeout=8) as response:
        if not json.load(response)["is_running"]:
            raise SystemExit("Replay did not start")
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        with urlopen(base_url + "/camera/status", timeout=5) as response:
            status = json.load(response)
        if status.get("replay_state") == "error":
            raise SystemExit(f"Replay failed: {status}")
        if status.get("replay_state") == "finished":
            if status["frames_processed"] < 2:
                raise SystemExit(f"Expected video frames before EOF: {status}")
            with urlopen(base_url + "/video", timeout=5) as response:
                jpeg_header = response.read(128)
            if b"\xff\xd8" not in jpeg_header:
                raise SystemExit("Expected the processed JPEG stream after EOF")
            if expect_detections:
                with urlopen(base_url + "/detections/today", timeout=5) as response:
                    detections = json.load(response)
                if not detections:
                    raise SystemExit("Expected saved detector-backed tracks")
                print(f"SQLite returned {len(detections)} saved detections")
            print(f"Replay reached EOF after {status['frames_processed']} inferred frames")
            return
        time.sleep(0.25)
    raise SystemExit("Replay timed out")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path, help="Run the video through the HTTP service")
    parser.add_argument("--expect-detections", action="store_true")
    args = parser.parse_args()
    logs = ROOT / ".run"
    logs.mkdir(exist_ok=True)
    log = logs / "smoke.log"
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    env = dict(os.environ, PYTHONUTF8="1", PYTHONPATH=str(ROOT),
               YOLO_CONFIG_DIR=str(logs / "ultralytics"))
    if args.replay:
        env["REPLAY_VIDEO"] = str(args.replay.resolve(strict=True))
    db_dir = Path(mkdtemp(prefix="smoke-", dir=logs))
    env["DATABASE_URL"] = "sqlite:///" + (db_dir / "demo.db").as_posix()
    with log.open("w", encoding="utf-8") as output:
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1",
             "--port", str(port)],
            cwd=ROOT / "backend", env=env, stdout=output, stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline and server.poll() is None:
                try:
                    with urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as response:
                        health = json.load(response)
                except (URLError, TimeoutError):
                    time.sleep(0.25)
                    continue
                if health.get("status") == "healthy" and health.get("tracker_initialized"):
                    print(f"GET /health: 200, detector and tracker initialized ({health.get('tracker_method', 'upstream')})")
                    if args.replay:
                        check_replay(f"http://127.0.0.1:{port}", args.expect_detections)
                    return
                raise SystemExit(f"Model load failed: {health}. See {log}")
            raise SystemExit(f"Backend exited or timed out. See {log}")
        finally:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)


if __name__ == "__main__":
    main()
