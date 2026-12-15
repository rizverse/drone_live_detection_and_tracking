# Visible-light data

The source is Svanström, Alonso-Fernandez and Englund, *A Dataset for Multi-Sensor Drone Detection* (2021), [DOI 10.5281/zenodo.5500576](https://doi.org/10.5281/zenodo.5500576). The [source archive at the pinned revision](https://github.com/DroneDetectionThesis/Drone-detection-dataset/tree/442d0c6750708cc221636f7a1fd31cbd8cb0aeb8) carries CC0 1.0. See the [actual license](../licenses/DroneDetectionThesis-CC0.txt).

`scripts/prepare_data.py` downloads the visible footage and MATLAB annotations from the pinned archive. It excludes clips marked as Internet sourced and clips documented as having more than one drone because this decoder loads one box per frame. It shuffles source IDs within class and distance strata using seed 42, reserves roughly 15% of the sequences in each stratum for each of validation and test, and samples frames at equal intervals within each split. It retains unboxed frames as background. Clips with frame and annotation counts differing by more than two are excluded. Minor count differences use the common prefix. The alignment assumes that the annotations start at the first video frame and can differ slightly at frame boundaries.

| Split | Source videos | Frames | Drone boxes | Bird boxes | Airplane boxes | Helicopter boxes | Unboxed frames |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Train | 152 | 608 | 300 | 85 | 136 | 68 | 19 |
| Validation | 34 | 204 | 102 | 41 | 42 | 18 | 1 |
| Test | 34 | 204 | 102 | 39 | 42 | 18 | 3 |

Counts are emitted by data preparation from the local manifest. `scripts/check_model.py` checks file existence and verifies that no source ID or image hash spans splits. Footage, extracted images, labels, and the manifest are downloaded or generated locally under the git-ignored `data/local/` directory. The project uses the dataset's single designated target class per video. Incidental objects can be unannotated. The source IDs identify videos, and the available metadata does not provide capture-session identities for a more conservative split.
