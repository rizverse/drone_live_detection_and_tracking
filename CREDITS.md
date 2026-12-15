# Credits

- Upstream: [DivyaJain-DataAnalyst/drone_live_detection_and_tracking](https://github.com/DivyaJain-DataAnalyst/drone_live_detection_and_tracking), forked from Nitish Biswas. The checked-in [LICENSE.md](LICENSE.md) is Apache License 2.0 and carries the original copyright. The upstream tree has no NOTICE file.
- Ultralytics library and official COCO YOLOv8n checkpoint: AGPL-3.0. See the [license text](licenses/AGPL-3.0.txt), the [published model terms](https://www.ultralytics.com/license), and the [v8.3.0 checkpoint asset](https://github.com/ultralytics/assets/releases/tag/v8.3.0).
- [deep-sort-realtime](https://github.com/levan92/deep_sort_realtime/blob/master/LICENSE): MIT, copyright Ling Evan. Its bundled MobileNet embedder ships with the library.
- The inherited `backend/best.pt` has no checkpoint-specific provenance or license statement in the checkout. It is UNVERIFIED and the demo uses the official checkpoint instead.

## Changes

Phase 0 made the model path and device configurable, applied a CPU-safe DeepSORT configuration, used a single database engine, filtered detections by class, and added a backend smoke test. Modified upstream source carries change notices.

Replay samples and source licenses are listed in [samples/README.md](samples/README.md). Phase 1 replaced hardware capture with a configured local video decoder and exposed replay state in the existing status response.
