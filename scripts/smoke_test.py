"""Start a real backend process and require its detector to load."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    logs = ROOT / ".run"
    logs.mkdir(exist_ok=True)
    log = logs / "smoke.log"
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    env = dict(os.environ, PYTHONUTF8="1", DATABASE_URL="sqlite://",
               YOLO_CONFIG_DIR=str(logs / "ultralytics"))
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
