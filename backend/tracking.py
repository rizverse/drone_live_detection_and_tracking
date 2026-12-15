"""Normalize the three tracker outputs to detection-associated replay tracks."""
from dataclasses import dataclass
from pathlib import Path

from deep_sort_realtime.deepsort_tracker import DeepSort
import numpy as np
import ultralytics
from ultralytics.engine.results import Boxes
from ultralytics.utils import IterableSimpleNamespace, YAML

TRACKERS = ("deepsort", "bytetrack", "botsort")
DRONE_LABELS = {"drone", "uav", "quadcopter"}


@dataclass(frozen=True)
class Track:
    id: str
    box: tuple[int, int, int, int]
    confidence: float


def drone_detections(results, threshold):
    detections = []
    for result in results:
        for x1, y1, x2, y2, confidence, cls in result.boxes.data.cpu().tolist():
            if confidence < threshold or result.names[int(cls)].strip().lower() not in DRONE_LABELS:
                continue
            box = tuple(map(int, (x1, y1, x2, y2)))
            if box[2] > box[0] and box[3] > box[1]:
                detections.append((box, confidence))
    return detections


class Tracker:
    def __init__(self, name, device="cpu"):
        self.name = name
        if name == "deepsort":
            self.impl = DeepSort(max_age=40, n_init=5, embedder="mobilenet",
                                 embedder_gpu=device == "cuda", half=device == "cuda",
                                 max_cosine_distance=0.85, bgr=True)
        elif name in ("bytetrack", "botsort"):
            from ultralytics.trackers.bot_sort import BOTSORT
            from ultralytics.trackers.byte_tracker import BYTETracker
            yaml_file = Path(ultralytics.__file__).parent / "cfg" / "trackers" / f"{name}.yaml"
            args = IterableSimpleNamespace(**YAML.load(yaml_file))
            self.impl = (BYTETracker if name == "bytetrack" else BOTSORT)(args)
        else:
            raise ValueError(f"Unknown replay tracker {name!r}. Use one of {', '.join(TRACKERS)}.")

    def reset(self):
        if self.name == "deepsort":
            self.impl.delete_all_tracks()
        else:
            self.impl.reset()

    def update(self, detections, frame):
        if self.name == "deepsort":
            ltwh = [([x1, y1, x2 - x1, y2 - y1], score, "drone")
                    for (x1, y1, x2, y2), score in detections]
            tracks = self.impl.update_tracks(ltwh, frame=frame)
            return [Track(str(track.track_id), tuple(map(int, track.to_ltrb(orig=True))), track.get_det_conf())
                    for track in tracks if track.is_confirmed() and track.time_since_update == 0]
        data = np.asarray([(*box, score, 0) for box, score in detections], dtype=np.float32).reshape(-1, 6)
        rows = self.impl.update(Boxes(data, frame.shape[:2]), img=frame)
        return [Track(str(int(row[4])), detections[int(row[7])][0], float(row[5])) for row in rows]
