# Credits

- Upstream: [DivyaJain-DataAnalyst/drone_live_detection_and_tracking](https://github.com/DivyaJain-DataAnalyst/drone_live_detection_and_tracking), forked from Nitish Biswas. The checked-in [LICENSE.md](LICENSE.md) is Apache License 2.0 and carries the original copyright. The upstream tree has no NOTICE file.
- Ultralytics library and official COCO YOLOv8n checkpoint: AGPL-3.0. See the [license text](licenses/AGPL-3.0.txt), the [published model terms](https://www.ultralytics.com/license), and the [v8.3.0 checkpoint asset](https://github.com/ultralytics/assets/releases/tag/v8.3.0).
- [deep-sort-realtime](https://github.com/levan92/deep_sort_realtime/blob/master/LICENSE): MIT, copyright Ling Evan. Its bundled MobileNet embedder ships with the library.
- The inherited `backend/best.pt` has no checkpoint-specific provenance or license statement in the checkout. It is UNVERIFIED and the demo uses the official checkpoint instead.

## Changes

Phase 0 made the model path and device configurable, applied a CPU-safe DeepSORT configuration, used a single database engine, filtered detections by class, and added a backend smoke test. Modified upstream source carries change notices.

Replay samples and source licenses are listed in [samples/README.md](samples/README.md). Phase 1 replaced hardware capture with a configured local video decoder and exposed replay state in the existing status response.

- The visible-light training and evaluation subset uses [Svanström et al.'s Drone Detection Dataset](https://doi.org/10.5281/zenodo.5500576), [CC0 1.0](licenses/DroneDetectionThesis-CC0.txt). The project excludes Internet-sourced entries and does not redistribute the extracted dataset. See [data/README.md](data/README.md).
- [mcos-decoder](https://github.com/bozdemir/mcos-decoder) reads MATLAB annotation objects. Its installed license is [MIT](licenses/mcos-decoder-MIT.txt), copyright Burak Ozdemir. Openpyxl (MIT) reads source metadata. ONNX (Apache-2.0) and ONNX Runtime (MIT) support the CPU comparison.
- DejaVu Sans, bundled with Matplotlib, renders the report plot under the [DejaVu font license](licenses/DejaVu.txt). The training library auto-cached Arial locally. Its font metadata says copyright Monotype Corporation, all rights reserved. The repository does not distribute that font or the training plots.

The integrated demo and the fine-tuned PyTorch checkpoint and ONNX export in models/ are distributed under [AGPL-3.0](licenses/AGPL-3.0.txt), following the published Ultralytics model terms. The inherited Apache-2.0 license and attribution remain in [LICENSE.md](LICENSE.md). Phase 2 added corpus preparation, training and held-out evaluation, and replaced the startup checkpoint with the measured export.

Phase 3 added configurable ByteTrack and BoT-SORT from the same AGPL-licensed Ultralytics distribution alongside DeepSORT. Their matching code requires lap 0.5.14. Its installed license is BSD 2-Clause, copyright Tomas Kazmar.
