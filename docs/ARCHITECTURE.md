# Architecture

A local file supplies BGR frames through OpenCV. The CPU detector reads each frame and retains drone boxes above the validation-selected confidence threshold. The configured tracker turns those detections into replay identities and emits positions only when a detection was associated on that frame. The service uses FastAPI, WebSocket events and SQLite. The existing HTTP routes retain their original paths for compatibility.

## Tracking comparison

`scripts/compare_trackers.py` runs each tracker on the same detections at the original sample cadence. BoT-SORT uses sparse optical flow for camera motion and no ReID. DeepSORT uses its bundled MobileNetV2 embedder. ByteTrack uses the library's default association thresholds. The detector cutoff exceeds ByteTrack's high threshold, so this comparison does not exercise recovery from lower-confidence detections.

For these single-drone clips, the highest-confidence confirmed and detection-associated track is the primary track. Coverage counts frames with a primary track. A fragment is a resumed primary segment after a gap. Adjacent ID switches count different primary IDs on consecutive covered frames. An apparent switch can also be a change of selected detection. Combined FPS divides frame count by decode, inference and the tracker's association time. These are proxies. They do not measure MOT identity accuracy and zero switches can coincide with zero detections. See [tracker results](../results/tracker_metrics.json).

The default is ByteTrack. It had the greatest primary coverage, tied BoT-SORT for the observed continuity proxies, and was faster on the field and wind clips. DeepSORT yielded fewer gaps and IDs on the field clip, at lower combined throughput. The hover clip yielded no confirmed tracks with any tracker. The field excerpt comes from a training source and demonstrates the runtime pipeline only. Set `REPLAY_TRACKER` to `bytetrack`, `botsort` or `deepsort` before starting the backend.

## Incident flow

The worker projects confirmed detections onto the configured plane and retains up to five recent positions per track. A gap over half a replay second resets the motion history. The worker assesses each zone, persists increases from LOW to MEDIUM or HIGH, and then publishes the highest current severity. For equal levels, nearer zones take priority. The replay worker queues events onto the FastAPI event loop, where one dispatcher sends them in order.

Each press of replay start creates a fresh replay identity. The incident table has one row per replay, track and zone. SQLite retains the first tracked time, the greatest observed level and the first entry into the zone. Times are seconds on the source replay clock. HTTP list, detail and JSON export read those same rows. The polygon and plot dimensions are exposed through `/zones`.

## Benchmark scope

`scripts/benchmark.py` runs the shipped worker, detector, tracker, alert rules and SQLite writer repeatedly on the field demo. Wall throughput includes capture startup, decoding, inference, association and incident writes. Inference latency includes the model's preprocessing and NMS. Detection-to-alert latency measures the interval from completion of prediction on a breach frame through geometry and durable incident storage to the publication callback. The asynchronous WebSocket transport and browser are outside that timing window. A separate source-time delay measures how much replay time elapsed between first observation and breach. The test suite exercises WebSocket delivery separately.

The React view is built to frontend/dist and served by FastAPI at /demo. It uses the same-origin WebSocket, zone and incident endpoints. The plot renders image-plane tracks and a selectable history of events without network tiles. Playback, selection and export operate with self-hosted fonts and assets.
