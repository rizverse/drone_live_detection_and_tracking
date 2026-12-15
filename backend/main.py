# Modified for the replay demo: configurable checkpoint and shared database.
from fastapi import FastAPI, HTTPException, Depends, WebSocket, WebSocketDisconnect, Query, Path as RoutePath
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select
import time
from contextlib import asynccontextmanager, suppress
from sqlmodel import SQLModel
from database import engine, get_session
from models import (
    Detection, DetectionResponse, DetectionCreate, 
    CameraStatus, WebSocketMessage
)
from tracker import DroneTracker
from incidents import Incident, ZoneConfig
import cv2
import json
import asyncio
import logging
from datetime import date, datetime
from typing import List, Optional
import os
from pathlib import Path
import numpy as np

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
BACKEND_DIR = Path(__file__).resolve().parent

@asynccontextmanager
async def lifespan(app: FastAPI):
    global tracker, manager
    SQLModel.metadata.create_all(engine)
    app.state.zones = ZoneConfig.load(PROJECT_DIR / "config" / "zones.json")
    manager = ConnectionManager()
    loop = asyncio.get_running_loop()
    events = asyncio.Queue()

    def publish(event):
        loop.call_soon_threadsafe(events.put_nowait, event)

    async def dispatch():
        while True:
            await manager.broadcast(await events.get())

    task = asyncio.create_task(dispatch())
    try:
        try:
            if not Path(MODEL_PATH).is_file():
                raise FileNotFoundError(MODEL_PATH)
            tracker = DroneTracker(
                MODEL_PATH, confidence_threshold=MODEL_PROFILE.get("confidence", 0.5),
                video_path=os.getenv("REPLAY_VIDEO"), image_size=MODEL_PROFILE.get("imgsz", 640),
                nms_iou=MODEL_PROFILE.get("nms", 0.7),
                tracker_name=os.getenv("REPLAY_TRACKER", DEFAULT_TRACKER),
                zones=app.state.zones, publish=publish,
            )
            logger.info("Replay detector and tracker initialized")
        except Exception:
            logger.exception("Replay detector could not initialize")
            tracker = None
        yield
    finally:
        if tracker and tracker.is_camera_running():
            await asyncio.to_thread(tracker.stop)
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        engine.dispose()


# Initialize FastAPI app
app = FastAPI(
    title="Drone Tracking API",
    description="Passive drone monitoring using local video replay",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "http://127.0.0.1:3000", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory=BACKEND_DIR / "static"), name="static")

# Global tracker instance
DEFAULT_TRACKER = "bytetrack"
PROJECT_DIR = BACKEND_DIR.parent
WEB_DIST = PROJECT_DIR / "frontend" / "dist"
if (WEB_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="demo_assets")


@app.get("/demo", include_in_schema=False)
def replay_dashboard():
    index = WEB_DIST / "index.html"
    if not index.is_file():
        raise HTTPException(status_code=503, detail="Build the replay dashboard first")
    return FileResponse(index)
MODEL_CONFIG = PROJECT_DIR / "config" / "model.json"
MODEL_PROFILE = json.loads(MODEL_CONFIG.read_text(encoding="utf-8")) if MODEL_CONFIG.is_file() else {}
MODEL_PATH = os.getenv("MODEL_PATH") or str(
    PROJECT_DIR / MODEL_PROFILE.get("file", ".run/weights/yolov8n.pt")
)
tracker: Optional[DroneTracker] = None

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket, initial: dict):
        await websocket.accept()
        await websocket.send_json(initial)
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")

    async def broadcast(self, event: dict):
        for connection in tuple(self.active_connections):
            try:
                async with asyncio.timeout(1):
                    await connection.send_json(event)
            except (TimeoutError, WebSocketDisconnect, OSError, RuntimeError):
                logger.info("Dropped an unavailable WebSocket client")
                self.disconnect(connection)


manager = ConnectionManager()


def generate_frames():
    """Generate video frames for streaming"""
    try:
        while True:
            frame = tracker.get_latest_frame() if tracker else None
            if frame is None:
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(frame, "Awaiting video replay", (120, 240),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (200, 200, 200), 2)
            ret, buffer = cv2.imencode(".jpg", frame)
            if ret:
                yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
                       + buffer.tobytes() + b"\r\n")
            else:
                logger.error("Failed to encode replay frame")
            time.sleep(0.033)  # ~30 FPS
            
    except Exception as e:
        logger.error(f"Error generating frame: {e}")
        # Create final error frame
        error_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(error_frame, "Stream Error", (200, 240), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        
        ret, buffer = cv2.imencode('.jpg', error_frame)
        if ret:
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

# API Routes

@app.get("/")
async def root():
    """Root endpoint with API info"""
    return {
        "message": "Drone Tracking API",
        "version": "1.0.0",
        "endpoints": [
            "/video - Video stream",
            "/camera/{action} - Replay start or stop",
            "/detections/today - Today's detections",
            "/detections/ - All detections",
            "/ws - WebSocket connection"
        ]
    }

@app.get("/video")
async def video_feed():
    logger.info("streaming video feed")
    
    """Stream video feed with drone detection overlay"""
    return StreamingResponse(
        generate_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache", 
            "Expires": "0",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET",
            "Access-Control-Allow-Headers": "*"
        }
    )

@app.post("/camera/{action}")
async def camera_control(action: str) -> CameraStatus:
    """Control camera (start/stop)"""
    global tracker
    
    if not tracker:
        raise HTTPException(status_code=503, detail="Tracker not initialized")
    
    if action.lower() == "start":
        if tracker.is_camera_running():
            return CameraStatus(
                is_running=True,
                message="Camera is already running",
                total_detections_today=tracker.get_today_detection_count()
            )
        
        success = tracker.start()
        if success:
            return CameraStatus(
                is_running=True,
                message="Replay started successfully",
                total_detections_today=tracker.get_today_detection_count()
            )
        else:
            raise HTTPException(status_code=503, detail="Replay unavailable. Check REPLAY_VIDEO and server logs.")
            
    elif action.lower() == "stop":
        if not tracker.is_camera_running():
            return CameraStatus(
                is_running=False,
                message="Camera is already stopped",
                total_detections_today=tracker.get_today_detection_count()
            )
        
        success = tracker.stop()
        if success:
            return CameraStatus(
                is_running=False,
                message="Replay stopped successfully",
                total_detections_today=tracker.get_today_detection_count()
            )
        else:
            raise HTTPException(status_code=500, detail="Failed to stop camera")
            
    else:
        raise HTTPException(status_code=400, detail="Invalid action. Use 'start' or 'stop'")

@app.get("/camera/status")
async def camera_status() -> CameraStatus:
    """Get current camera status"""
    global tracker
    
    if not tracker:
        return CameraStatus(
            is_running=False,
            message="Tracker not initialized",
            total_detections_today=0
        )
    
    return CameraStatus(
        is_running=tracker.is_camera_running(),
        message="Replay status retrieved",
        total_detections_today=tracker.get_today_detection_count(),
        replay_state=tracker.replay_state,
        frames_processed=tracker.frames_processed,
        replay_id=tracker.replay_id
    )

@app.get("/detections/today", response_model=List[DetectionResponse])
async def get_today_detections(session: Session = Depends(get_session)):
    """Get all detections for today"""
    today = date.today()
    statement = select(Detection).where(Detection.detection_date == today).order_by(Detection.start_time.desc())
    detections = session.exec(statement).all()
    logger.info(f"Retrieved {len(detections)} detections for today: {today}")
    return detections

@app.get("/detections/", response_model=List[DetectionResponse])
async def get_all_detections(
    limit: int = 100,
    offset: int = 0,
    session: Session = Depends(get_session)
):
    """Get all detections with pagination"""
    statement = select(Detection).order_by(Detection.start_time.desc()).offset(offset).limit(limit)
    detections = session.exec(statement).all()
    return detections

@app.get("/detections/date/{detection_date}", response_model=List[DetectionResponse])
async def get_detections_by_date(detection_date: date, session: Session = Depends(get_session)):
    """Get detections for specific date"""
    statement = select(Detection).where(Detection.detection_date == detection_date).order_by(Detection.start_time.desc())
    detections = session.exec(statement).all()
    logger.info(f"Retrieved {len(detections)} detections for date: {detection_date}")
    return detections

@app.post("/detections/", response_model=DetectionResponse)
async def create_detection(detection: DetectionCreate, session: Session = Depends(get_session)):
    """Create a new detection (mainly for testing)"""
    db_detection = Detection.from_orm(detection)
    session.add(db_detection)
    session.commit()
    session.refresh(db_detection)
    return db_detection

@app.delete("/detections/{detection_id}")
async def delete_detection(detection_id: int, session: Session = Depends(get_session)):
    """Delete a detection"""
    detection = session.get(Detection, detection_id)
    if not detection:
        raise HTTPException(status_code=404, detail="Detection not found")
    
    session.delete(detection)
    session.commit()
    return {"message": "Detection deleted successfully"}

@app.get("/zones", response_model=ZoneConfig)
def get_zones():
    return app.state.zones


@app.get("/incidents", response_model=List[Incident])
def list_incidents(limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0),
                   session: Session = Depends(get_session)):
    query = select(Incident).order_by(Incident.id.desc()).offset(offset).limit(limit)
    return session.exec(query).all()


@app.get("/incidents/export")
def export_incidents(session: Session = Depends(get_session)):
    incidents = session.exec(select(Incident).order_by(Incident.id.desc())).all()
    return JSONResponse([incident.model_dump(mode="json") for incident in incidents],
                        headers={"Content-Disposition": 'attachment; filename="incidents.json"'})


@app.get("/incidents/{incident_id}", response_model=Incident)
def get_incident(incident_id: int = RoutePath(ge=1), session: Session = Depends(get_session)):
    incident = session.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    initial = tracker.status_event() if tracker else {
        "event": "status_update", "is_running": False, "replay_state": "error",
        "total_detections_today": 0,
    }
    try:
        await manager.connect(websocket, initial)
        while True:
            if await websocket.receive_text() == "ping":
                await websocket.send_json({"event": "pong", "timestamp": datetime.now().isoformat()})
    except WebSocketDisconnect:
        logger.info("Client closed WebSocket")
    finally:
        manager.disconnect(websocket)


# Serve static files for development
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    global tracker
    return {
        "status": "healthy",
        "tracker_initialized": tracker is not None,
        "tracker_method": tracker.tracker.name if tracker else None,
        "camera_running": tracker.is_camera_running() if tracker else False,
        "timestamp": datetime.now().isoformat()
    }

# Development static file serving
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
