# Replay samples

Both files are unmodified originals from Wikimedia Commons. Applicable Creative Commons licenses cover the individual clips.

| Local file | Original work and attribution | License |
| --- | --- | --- |
| quadcopter-hover.webm | [Quadcopter 20200202](https://commons.wikimedia.org/wiki/File:Quadcopter_20200202.webm), Project Kei | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode) |
| quadcopter-wind.webm | [Quadcopter (drone)](https://commons.wikimedia.org/wiki/File:Quadcopter_(drone).webm), Sounds of Changes / Työväenmuseo Werstas, recorded by Mikael Maffei. [Original publication](https://www.youtube.com/watch?v=acTo0o5hBK8). | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/legalcode) |

Set the absolute path to a sample or another local video in the `REPLAY_VIDEO` environment variable before starting the backend. The `/camera/start` route starts the configured replay. Replay stops at the end of the file and can be started again from the first frame.
