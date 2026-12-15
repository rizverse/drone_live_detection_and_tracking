# Replay samples

Both files are unmodified originals from Wikimedia Commons. Applicable Creative Commons licenses cover the individual clips.

| Local file | Original work and attribution | License |
| --- | --- | --- |
| quadcopter-hover.webm | [Quadcopter 20200202](https://commons.wikimedia.org/wiki/File:Quadcopter_20200202.webm), Project Kei | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode) |
| quadcopter-wind.webm | [Quadcopter (drone)](https://commons.wikimedia.org/wiki/File:Quadcopter_(drone).webm), Sounds of Changes / Työväenmuseo Werstas, recorded by Mikael Maffei. [Original publication](https://www.youtube.com/watch?v=acTo0o5hBK8). | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/legalcode) |

Set the absolute path to a sample or another local video in the `REPLAY_VIDEO` environment variable before starting the backend. The `/camera/start` route starts the configured replay. Replay stops at the end of the file and can be started again from the first frame.

The [Drone Detection Dataset](https://doi.org/10.5281/zenodo.5500576) field demo, `drone-field-demo.mp4`, is a re-encoded excerpt of [V_DRONE_101](https://github.com/DroneDetectionThesis/Drone-detection-dataset/blob/442d0c6750708cc221636f7a1fd31cbd8cb0aeb8/Data/Video_V/V_DRONE_101.mp4) by Svanström, Alonso-Fernandez and Englund under [CC0 1.0](../licenses/DroneDetectionThesis-CC0.txt). The first part of the video was re-encoded without audio. Some frames of the source sequence were used for training. This clip demonstrates the pipeline and was excluded from held-out performance.
