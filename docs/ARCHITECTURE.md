# Architecture

A local file supplies BGR frames through OpenCV. The CPU detector reads each frame and retains drone boxes above the validation-selected confidence threshold. The configured tracker turns those detections into replay identities and emits positions only when a detection was associated on that frame. The service uses FastAPI, WebSocket events and SQLite. The existing HTTP routes retain their original paths for compatibility.

## Tracking comparison

`scripts/compare_trackers.py` runs each tracker on the same detections at the original sample cadence. BoT-SORT uses sparse optical flow for camera motion and no ReID. DeepSORT uses its bundled MobileNetV2 embedder. ByteTrack uses the library's default association thresholds. The detector cutoff exceeds ByteTrack's high threshold, so this comparison does not exercise recovery from lower-confidence detections.

For these single-drone clips, the highest-confidence confirmed and detection-associated track is the primary track. Coverage counts frames with a primary track. A fragment is a resumed primary segment after a gap. Adjacent ID switches count different primary IDs on consecutive covered frames. An apparent switch can also be a change of selected detection. Combined FPS divides frame count by decode, inference and the tracker's association time. These are proxies. They do not measure MOT identity accuracy and zero switches can coincide with zero detections. See [tracker results](../results/tracker_metrics.json).

The default is ByteTrack. It had the greatest primary coverage, tied BoT-SORT for the observed continuity proxies, and was faster on the field and wind clips. DeepSORT yielded fewer gaps and IDs on the field clip, at lower combined throughput. The hover clip yielded no confirmed tracks with any tracker. The field excerpt comes from a training source and demonstrates the runtime pipeline only. Set `REPLAY_TRACKER` to `bytetrack`, `botsort` or `deepsort` before starting the backend.
