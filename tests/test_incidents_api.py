"""Exercise incidents over actual HTTP and WebSocket replay."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from time import monotonic, sleep

import httpx
import pytest
from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def service(tmp_path_factory):
    folder = tmp_path_factory.mktemp("replay-api")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    variables = dict(os.environ, PYTHONUTF8="1", PYTHONPATH=str(ROOT),
                     REPLAY_VIDEO=str(ROOT / "samples" / "drone-field-demo.mp4"),
                     REPLAY_TRACKER="bytetrack", REPLAY_DEVICE="cpu",
                     DATABASE_URL="sqlite:///" + (folder / "incidents.db").as_posix(),
                     YOLO_CONFIG_DIR=str(ROOT / ".run" / "ultralytics"))
    with (folder / "server.log").open("w", encoding="utf-8") as log:
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app",
                                   "--host", "127.0.0.1", "--port", str(port)],
                                  cwd=ROOT / "backend", env=variables, stdout=log,
                                  stderr=subprocess.STDOUT)
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=8) as client:
                deadline = monotonic() + 60
                while monotonic() < deadline and server.poll() is None:
                    try:
                        health = client.get("/health")
                        health.raise_for_status()
                        assert health.json()["tracker_initialized"], folder
                        break
                    except httpx.TransportError:
                        sleep(0.25)
                else:
                    pytest.fail(f"Server unavailable. See {folder / 'server.log'}")
                yield client, f"ws://127.0.0.1:{port}/ws"
        finally:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)


@pytest.mark.parametrize(("path", "status"), [
    ("/incidents?limit=0", 422), ("/incidents?limit=201", 422),
    ("/incidents?offset=-1", 422), ("/incidents/0", 422), ("/incidents/99999", 404),
])
def test_incident_query_validation(service, path, status):
    client, _ = service
    assert client.get(path).status_code == status


def test_zone_config(service):
    client, _ = service
    response = client.get("/zones")
    assert response.status_code == 200
    assert response.json()["zones"][0]["id"] == "west-enclosure"


def test_replay_persists_and_broadcasts_a_breach(service):
    client, ws_url = service
    assert client.get("/incidents").json() == []
    levels = set()
    with connect(ws_url, open_timeout=5, close_timeout=2) as stream:
        assert json.loads(stream.recv(timeout=5))["event"] == "status_update"
        assert client.post("/camera/start").status_code == 200
        deadline = monotonic() + 60
        high = None
        while monotonic() < deadline:
            event = json.loads(stream.recv(timeout=15))
            if event["event"] in {"new_drone", "track_update"}:
                assert event["alert_level"] in {"LOW", "MEDIUM", "HIGH"}
                assert event["speed_px_s"] >= 0
                levels.add(event["alert_level"])
                if event["alert_level"] == "HIGH":
                    high = event
            if event.get("replay_state") == "finished":
                break
        assert high is not None, "The simulated replay did not enter the zone"
        assert "LOW" in levels
    listed = client.get("/incidents").json()
    breach = next(item for item in listed if (item["replay_id"], item["track_id"], item["zone_id"])
                  == (high["replay_id"], high["track_id"], high["zone_id"]))
    assert breach["max_level"] == "HIGH"
    assert 0 <= breach["first_seen_s"] < breach["breached_at_s"] <= high["replay_seconds"]
    assert client.get(f"/incidents/{breach['id']}").json() == breach
    export = client.get("/incidents/export")
    assert export.headers["content-type"].startswith("application/json")
    assert "attachment" in export.headers["content-disposition"]
    assert export.json() == listed
