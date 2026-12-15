"""Start a real backend process and require its detector to load."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def check_replay(base_url):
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
            print(f"Replay reached EOF after {status['frames_processed']} inferred frames")
            return
        time.sleep(0.25)
    raise SystemExit("Replay timed out")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path, help="Run the video through the HTTP service")
    args = parser.parse_args()
    logs = ROOT / ".run"
    logs.mkdir(exist_ok=True)
    log = logs / "smoke.log"
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    env = dict(os.environ, PYTHONUTF8="1", DATABASE_URL="sqlite://",
               YOLO_CONFIG_DIR=str(logs / "ultralytics"))
    if args.replay:
        env["REPLAY_VIDEO"] = str(args.replay.resolve(strict=True))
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
                    print("GET /health: 200, detector and tracker initialized")
                    if args.replay:
                        check_replay(f"http://127.0.0.1:{port}")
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
