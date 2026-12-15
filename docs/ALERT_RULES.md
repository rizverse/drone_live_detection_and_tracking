# Alert rules

Each replay has a simulated plotting plane. A detected box contributes its center, projected linearly onto the configured plane. Zones are simple polygons in those plane coordinates. The point-in-polygon test includes the boundary. Approach distance is the Euclidean distance to the nearest polygon edge, and becomes zero inside.

| Level | Condition for a zone |
| --- | --- |
| HIGH | The current center is inside or touches the zone. |
| MEDIUM | The center is outside, within the configured approach distance, and the motion ray from the last center intersects a zone edge. |
| LOW | The center is outside and the MEDIUM rule does not apply. |

The default plot measures 640 by 512 replay pixels. The default approach distance is 65 replay pixels. Speed is displacement divided by the elapsed source-video time over the recent positions supplied by the tracker. Direction comes from the same displacement. A single sample or zero motion has no approach direction. A motion ray assumes straight-line continuation until the next observation.

The polygon and approach distance are demonstration settings. Motion is measured in replay pixels per second. Perspective, camera motion, detection jitter, missed observations and identity changes can change the alert without a corresponding change in a drone's real-world trajectory.

The backend uses up to the last five observed positions and resets motion history across gaps over half a replay second. It stores an incident on the first MEDIUM or HIGH event for a given replay, track and zone. The highest level and earliest breach persist even if the track leaves. Contact at the first detection can produce a breach and first-seen time that are equal.
