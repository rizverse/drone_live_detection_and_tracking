# Modified for the replay demo: CPU defaults and class-aware detection.
import cv2
import numpy as np
import datetime
from ultralytics import YOLO
from tracking import Tracker, drone_detections
import threading
from pathlib import Path
from math import isfinite
import os
from sqlmodel import Session, select
from database import engine
from models import Detection
import logging
from collections import deque
from uuid import uuid4
from alerts import Level, Sample, assess
from incidents import SEVERITY, ZoneConfig, record_incident
# Add this for device detection
try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DroneTracker:
    def __init__(self, model_path: str, confidence_threshold: float = 0.5,
                 video_path: str | None = None, image_size: int = 640, nms_iou: float = 0.7,
                 tracker_name: str = "deepsort", zones: ZoneConfig | None = None, publish=None):
        # Initialize YOLO model
        self.device = self._detect_device()
        if self.device == "cpu" and TORCH_AVAILABLE:
            torch.set_num_threads(min(4, torch.get_num_threads()))
        self.model = YOLO(model_path, task="detect")
        if Path(model_path).suffix.lower() == ".pt":
            self.model.to(self.device)
        self.confidence_threshold = confidence_threshold
        self.image_size = image_size
        self.nms_iou = nms_iou
        self.predict_frame(np.zeros((image_size, image_size, 3), dtype=np.uint8))
        
        self.tracker = Tracker(tracker_name, self.device)
        # Tracking variables
        self.daily_id_counter = 0
        self.tracked_objects = {}
        self.current_date = datetime.date.today()
        self.zones = zones
        self.publish = publish
        self.replay_id = None
        
        # Threading and streaming variables
        self.is_running = False
        self.thread = None
        self.cap = None
        self.video_path = Path(video_path).expanduser() if video_path else None
        self.replay_state = "idle"
        self.frames_processed = 0
        self.replay_fps = 0.0
        self.latest_frame = None
        self.frame_lock = threading.Lock()
        
        # Load existing daily data
        self.load_daily_data()

    def _detect_device(self):
        """Default to CPU and allow CUDA only when requested and available."""
        if os.getenv("REPLAY_DEVICE") == "cuda" and TORCH_AVAILABLE and torch.cuda.is_available():
            return "cuda"
        return "cpu"

    def load_daily_data(self):
        """Load existing daily tracking data from database"""
        try:
            with Session(engine) as session:
                # Get today's detections
                today = datetime.date.today()
                statement = select(Detection).where(Detection.detection_date == today)
                results = session.exec(statement).all()
                
                if results:
                    # Find the highest daily_id for today
                    self.daily_id_counter = max([d.daily_id for d in results])
                    logger.info(f"Loaded {len(results)} existing detections for today. Counter at {self.daily_id_counter}")
                else:
                    self.daily_id_counter = 0
                    logger.info("No existing detections found for today")
                    
        except Exception as e:
            logger.error(f"Error loading daily data: {e}")
            self.daily_id_counter = 0
            
    def get_bounding_box_center(self, bbox):
        """Calculate center coordinates of bounding box"""
        x1, y1, x2, y2 = bbox
        center_x = int((x1 + x2) / 2)
        center_y = int((y1 + y2) / 2)
        return center_x, center_y
        
    def save_detection_to_db(self, daily_id: int, center_x: int, center_y: int, 
                           start_time: datetime.datetime, confidence: float = None):
        """Save detection to database"""
        try:
            if confidence is None:
                confidence = 0.5 

           
            with Session(engine) as session:
                detection = Detection(
                    daily_id=daily_id,
                    center_x=center_x,
                    center_y=center_y,
                    start_time=start_time,
                    detection_date=start_time.date(),
                    confidence=confidence
                )
                session.add(detection)
                session.commit()
                logger.info(f"Saved detection {daily_id} to database")
                
        except Exception as e:
            logger.error(f"Error saving detection to database: {e}")
            
    def status_event(self, name="status_update"):
        return {"event": name, "is_running": self.is_running, "replay_state": self.replay_state,
                "frames_processed": self.frames_processed, "replay_id": self.replay_id,
                "replay_seconds": self.frames_processed / self.replay_fps if self.replay_fps else 0.0,
                "source_label": self.video_path.name if self.video_path else None,
                "total_detections_today": self.daily_id_counter,
                "timestamp": datetime.datetime.now().isoformat()}

    def update_tracking_info(self, track, frame_shape):
        now = datetime.datetime.now()
        seconds = self.frames_processed / self.replay_fps
        center_x, center_y = self.get_bounding_box_center(track.box)
        new = track.id not in self.tracked_objects
        if new:
            self.daily_id_counter += 1
            self.tracked_objects[track.id] = {
                "daily_id": self.daily_id_counter, "start_time": now, "first_seen_s": seconds,
                "history": deque(maxlen=5), "peaks": {},
            }
            self.save_detection_to_db(self.daily_id_counter, center_x, center_y, now, track.confidence)
        entry = self.tracked_objects[track.id]
        entry["last_seen_s"] = seconds
        if self.zones is None:
            return Level.LOW

        height, width = frame_shape[:2]
        position = Sample(center_x * self.zones.width / width, center_y * self.zones.height / height, seconds)
        history = entry["history"]
        if history and seconds - history[-1].seconds > 0.5:
            history.clear()
        history.append(position)
        measured = []
        new_breaches = []
        for zone in self.zones.zones:
            alert = assess(tuple(history), zone.polygon, self.zones.approach_distance_px)
            measured.append((zone.id, alert))
            peak = entry["peaks"].get(zone.id, Level.LOW)
            if SEVERITY[alert.level] > SEVERITY[peak]:
                with Session(engine) as session:
                    record_incident(session, self.replay_id, track.id, zone.id,
                                    entry["first_seen_s"], alert.level, seconds)
                entry["peaks"][zone.id] = alert.level
                if alert.level == Level.HIGH:
                    new_breaches.append(zone.id)

        zone_id, alert = max(measured, key=lambda pair: (SEVERITY[pair[1].level], -pair[1].distance_px))
        if self.publish:
            self.publish({
                "event": "new_drone" if new else "track_update",
                "replay_id": self.replay_id, "replay_seconds": seconds, "track_id": track.id,
                "daily_id": entry["daily_id"], "center": [position.x, position.y],
                "timestamp": now.isoformat(), "confidence": track.confidence,
                "alert_level": alert.level, "zone_id": zone_id, "distance_px": alert.distance_px,
                "speed_px_s": alert.speed_px_s, "heading_toward_zone": alert.toward,
                "new_breaches": new_breaches,
            })
        return alert.level

    def draw_tracking_info(self, frame, tracks):
        """Draw bounding boxes and tracking information on frame"""
        for track in tracks:
            track_id = track.id
            x1, y1, x2, y2 = track.box
            alert_level = self.update_tracking_info(track, frame.shape)

            center_x, center_y = self.get_bounding_box_center([x1, y1, x2, y2])
            daily_id = self.tracked_objects[track_id]['daily_id']
            start_time = self.tracked_objects[track_id]['start_time']
            current_time = datetime.datetime.now()
            duration = current_time - start_time
            
            # Draw bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            
            # Draw center point
            cv2.circle(frame, (center_x, center_y), 5, (0, 0, 255), -1)
            
            # Draw tracking information
            info_text = f"Drone {daily_id} | {alert_level}"
            time_text = f"Duration: {str(duration).split('.')[0]}"
            center_text = f"Center: ({center_x}, {center_y})"
            
            cv2.putText(frame, info_text, (x1, y1-40), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            cv2.putText(frame, time_text, (x1, y1-25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            cv2.putText(frame, center_text, (x1, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
    def cleanup_inactive_tracks(self):
        seconds = self.frames_processed / self.replay_fps
        horizon = max(10.0, 41.0 / self.replay_fps)
        expired = [track_id for track_id, entry in self.tracked_objects.items()
                   if seconds - entry["last_seen_s"] > horizon]
        for track_id in expired:
            del self.tracked_objects[track_id]

    def predict_frame(self, frame):
        return self.model(frame, verbose=False, device=self.device, rect=False,
                          imgsz=self.image_size, conf=self.confidence_threshold, iou=self.nms_iou)

    def capture_frames(self):
        """Process each decoded frame exactly once on the replay worker."""
        try:
            while self.is_running:
                ret, frame = self.cap.read()
                if not ret:
                    self.replay_state = "finished" if self.frames_processed else "error"
                    break

                results = self.predict_frame(frame)
                detections = drone_detections(results, self.confidence_threshold)
                tracks = self.tracker.update(detections, frame)
                if tracks:
                    self.draw_tracking_info(frame, tracks)
                self.cleanup_inactive_tracks()

                with self.frame_lock:
                    self.latest_frame = frame.copy()
                    self.frames_processed += 1
        except Exception:
            self.replay_state = "error"
            logger.exception("Replay pipeline failed")
        finally:
            self.cap.release()
            self.cap = None
            if self.replay_state == "running":
                self.replay_state = "stopped"
            self.is_running = False
            if self.publish:
                self.publish(self.status_event("camera_stopped"))

    def get_latest_frame(self):
        """Get the latest frame for streaming"""
        with self.frame_lock:
            if self.latest_frame is not None:
                return self.latest_frame.copy()
            return None
            
    def start(self):
        """Start the camera capture in a separate thread"""
        if self.thread is not None and self.thread.is_alive():
            return False
        if self.video_path is None or not self.video_path.is_file():
            logger.error("Set REPLAY_VIDEO to a readable local video file")
            self.replay_state = "error"
            return False
        capture = cv2.VideoCapture(str(self.video_path))
        fps = capture.get(cv2.CAP_PROP_FPS)
        if not capture.isOpened() or not isfinite(fps) or fps <= 0:
            capture.release()
            self.replay_state = "error"
            logger.error("Replay requires a decodable video with finite positive FPS")
            return False

        self.cap = capture
        self.latest_frame = None
        self.frames_processed = 0
        self.replay_fps = fps
        self.tracked_objects.clear()
        self.tracker.reset()
        self.replay_id = uuid4().hex
        self.replay_state = "running"
        self.is_running = True
        self.thread = threading.Thread(target=self.capture_frames, daemon=True)
        if self.publish:
            self.publish(self.status_event("camera_started"))
        self.thread.start()
        return True

    def stop(self):
        """Request worker shutdown and wait briefly for capture to close."""
        if not self.is_running:
            return False
        self.is_running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2)
        return True

    def is_camera_running(self):
        """Check if camera is currently running"""
        return self.is_running
        
    def get_today_detection_count(self):
        """Get total detections for today"""
        return self.daily_id_counter
