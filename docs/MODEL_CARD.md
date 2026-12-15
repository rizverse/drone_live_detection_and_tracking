# Detector model card

## Intended use

This model detects drones in local video replay for a passive simulation. Its four visible-light classes are drone, bird, airplane and helicopter. The backend only tracks detections labeled as drones. Image positions and pixel speeds in the demo describe the replay coordinate space.

## Data and training

See the [data record](../data/README.md) for provenance, class support and sequence isolation. The official Ultralytics COCO YOLOv8n checkpoint is the baseline. It includes airplane and bird classes. Its taxonomy has no drone or helicopter class, so it cannot emit true positives for those classes when detections retain their original labels. The fine-tuned model inherits the official YOLOv8n weights, trains with four classes and uses the checkpoint selected by validation mAP50–95. The pipeline uses seed 42, mild affine and mosaic transforms, CPU-only training, and early stopping.

## Evaluation

`scripts/evaluate_model.py tune` compares inference resolution on validation. It compares the confidence and NMS settings for drone recall, preferring settings at or below 10% bird-frame false positives and at or above 70% drone precision. When none meet both targets, it chooses the highest observed recall and breaks ties using the recorded false-positive rate and precision. An initial 5% validation limit sacrificed most drone positives. We revised the limit before test evaluation and refined the confidence grid around the change in recall. The resulting configuration is locked with model and manifest digests before test inference.

`scripts/evaluate_model.py test` evaluates both checkpoints on the same held-out frame set. Overall precision and recall are micro-averaged at the listed operating point. AP uses predictions above the recorded score floor, greedy score-ordered matching within each class, and Ultralytics' interpolated AP. mAP is the mean across the four supported classes. The confusion matrix has true classes on rows, predicted classes on columns, and background last. The bird false-positive rate is the fraction of bird-positive, drone-negative frames that have any surviving drone prediction.

The [results JSON](../results/model_metrics.json) contains operating points, AP, class support, validation probes, the confusion matrices and the CPU backend comparison. The [PR plot](../results/precision_recall.png) plots the held-out IoU 0.50 curves. The [error examples](../results/errors) show high-confidence false drone predictions and the largest missed annotated drones. Yellow boxes are annotations and blue boxes are retained predictions. The selected error box is red.

## Limits

The dataset records a designated target per clip. Incidental objects can be unannotated, so some apparent false positives can be real objects outside the annotation scope. The subset uses RGB clips from one corpus, with limited variety in aircraft, perspective and conditions. Sequence separation prevents adjacent frames of the same clip crossing splits. Shared sites and capture hardware still limit independence. Reported values describe this sampled split and should not be generalized to arbitrary camera footage. Very small boxes are especially sensitive to annotation alignment and resize. The sample clips in the demo are separate Wikimedia originals and can have different object scales or backgrounds.

## Observed errors and runtime choice

Several examples are counted as both a false positive and a miss because the detector recognized the approximate object location but the predicted box fell below IoU 0.50. Misses also occurred near low-contrast backgrounds and at very small angular sizes. One bird-positive frame contributed a drone false positive. These cases warrant keeping the replay review and human interpretation visible alongside alert state.

The held-out accuracy report uses the original fine-tuned PyTorch checkpoint. The demo loads its ONNX export by default because the detections matched on the validation parity sample and ONNX had lower CPU latency. Parity was checked at the selected operating point with matching classes, IoU above 0.95 and confidence difference below 0.02. The sample is too small to assert equivalence for all inputs.

## Reproduce the experiment

Use the pinned Python environment. From the repository root, run the commands below. Paths are relative to the checkout. If a training directory already exists, replace the example weight path with the new run path printed by the trainer.

```text
python scripts/fetch_baseline.py
python scripts/prepare_data.py
python scripts/check_model.py
python scripts/train_model.py
python scripts/evaluate_model.py tune --checkpoint .run/training/yolov8n-416/weights/best.pt
python scripts/compare_backends.py .run/training/yolov8n-416/weights/best.pt
python scripts/evaluate_model.py test --checkpoint .run/training/yolov8n-416/weights/best.pt
python scripts/check_model.py --report
```

The report command regenerates the evaluation artifacts. Keep the test split reserved until the model and settings are locked. The checked-in demo artifacts in models/ are already available to the launch scripts.
