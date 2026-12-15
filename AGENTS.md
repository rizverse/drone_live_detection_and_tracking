# AGENTS.md: Restricted-Airspace Drone Monitoring & Alerting

## 0. Context
The owner is a final-year CS student and is asleep during this run. Nobody will
answer questions. The result goes into a DRDO internship application and will
be examined by technical people. Honesty, a working demo and measured accuracy
matter more than feature count.

**Scope.** This is a passive monitoring demo: detect and track drones in
replayed public video, and raise alerts when one enters a configured restricted
airspace zone (think airport perimeter, stadium, power plant, event venue).
It is a software-engineering and machine-learning portfolio project. It does not
and must not include anything about targeting, engaging, jamming, neutralising
or any real-world operational deployment, and it controls no hardware.

Base project (open source): https://github.com/DivyaJain-DataAnalyst/drone_live_detection_and_tracking
The README there says MIT, but the LICENSE file may say otherwise (reported to
be Apache 2.0). Read the actual LICENSE file and follow it exactly (keep the
license and notices, state your changes in `CREDITS.md`).
Its stack: YOLOv8, DeepSORT, FastAPI, React, WebSocket, Leaflet, SQLite.
You fork and clone it yourself in Phase 0.

## 1. Priorities, in strict order
1. Detector accuracy and CPU performance (the model).
2. Tracking, alert logic, backend, tests.
3. Measured results and documentation.
4. Front-end design and polish.

If time or usage runs short, cut from the bottom. **Do no front-end work until
Gate A is met.** Gate A: model evaluated on a held-out test set,
`results/model_metrics.json` written, simulator runs end to end, tests pass,
everything committed and pushed, tag `gate-a`.

## 2. How to behave (common agent mistakes to avoid)

**Think before coding**
- Before each phase, write your assumptions and plan (5 lines max) in `PROGRESS.md`.
- If a request has several reasonable readings, choose one, record why, continue.

**Keep it simple**
- Write the least code that meets the acceptance check. No speculative features,
  no abstraction layers for one use, no config for things that never change.
- Add a dependency only when needed; record why in `PROGRESS.md`.

**Make surgical changes**
- Touch only what the current phase needs. Do not reformat, rename or rewrite
  upstream files without reason. Match existing style. Remove only the mess you made.
- Never delete or weaken a test to make it pass.

**Work toward checks you can run**
- For each phase, write the acceptance check first (test or script), then make
  it pass. Show the command and its real output summary in `PROGRESS.md`.

**Never hallucinate**
- Never invent a function, CLI flag, package, file path, URL, dataset, model or
  license. Verify by reading installed package source, running `--help`, opening
  the file or running the command. If you cannot verify it, mark it `UNVERIFIED`
  in the docs and do not depend on it.
- Never report a result you did not observe. "Tests pass" only after you ran
  them in this session and saw them pass.
- Read the actual LICENSE file of every repo, dataset and weights file you use.
  Record it in `CREDITS.md`.
- Take version numbers from `pip freeze` / `npm ls`, not from memory.
- No hard-coded metrics, no mocks that exist only to make tests pass, no silent
  `except: pass`.
- If a number looks too good (for example above 98% on a hard task), assume data
  leakage or a bug and investigate before reporting it.

**Run hygiene (unattended runs)**
- Put a timeout on every command that could hang. Run servers in the background
  with logs, then stop them. Log long jobs to a file and check progress.
- Windows-safe code: `pathlib`, no hard-coded slashes, explicit UTF-8, no emoji
  or non-ASCII in console prints. Supply `.ps1` and `.sh` scripts.
- Set random seeds and record them. Add `.gitignore`. Never commit datasets,
  venvs, `node_modules` or any file over 50 MB.

## 3. Hard rules
1. No fabricated numbers. Every README metric comes from a script and
   `results/*.json`. If unmeasured, write "not measured".
2. Credit upstream: keep LICENSE, add `CREDITS.md` (upstream repo, Ultralytics,
   tracker, datasets, weights, fonts, with licenses). README says
   "Extended from <upstream URL>" near the top.
3. Work on branch `enhancements`. Never push to `main`. Commit after every phase
   and push the branch.
4. No secrets in the repo. Provide `.env.example`.
5. Stay inside the working folder (where this file was placed and the project
   folder you create in it). No deleting anything outside it.
6. CPU first. Use a GPU only if `torch.cuda.is_available()`, never require one.
7. No Docker (not installed). Do not make anything depend on it.
8. Do not ask the owner questions. Decide, log in `PROGRESS.md`, continue.
9. Be honest about what this is: a simulation using replayed video. No real
   radar/RF/acoustic sensors, no sensor fusion claims. Positions are plan-view
   units and speeds are pixels per second, not real-world units. Do not write
   "military-grade", "99% accuracy" or similar.
10. Blocked item: apply the fallback, log it in `BLOCKERS.md`, move on.
    Time-box any step to about 45 minutes, except model training (Phase 2).

## 4. Phases

### Phase 0: Bootstrap and baseline
- Fork upstream to the owner's GitHub and clone to `./airspace-monitor`. Preferred:
  `gh repo fork <url> --clone` after checking `gh auth status`. If `gh` is
  unavailable or not logged in: plain `git clone`, work locally, log in
  `BLOCKERS.md` that pushing needs authentication.
- Copy this file into the repo root. Create branch `enhancements`.
- Create `.venv`, install dependencies, get the original app running.
- Write `scripts/smoke_test.py` (start backend, hit health endpoint, confirm the
  model loads). Fix breakage in the base repo. Tag `baseline-working`.

### Phase 1: Replay simulator
- Let the pipeline read a video file instead of a webcam (option or env var).
- Add 2 or 3 short freely licensed drone clips in `samples/` (log source and
  license). If none can be downloaded, document how to add one.
- Acceptance: whole app runs with no webcam.

### Phase 2: Model (the most important phase; take the time it needs)
a. **Data.** Find a permissively licensed public drone dataset that also has
   birds and other aircraft (search Roboflow Universe, Kaggle, Hugging Face,
   GitHub). Verify license by reading it. If it needs a login you do not have,
   log it and use the fallback below.
b. **Splits.** Train/val/test split by source video or sequence, never random
   frames from the same clip across splits. Test set is used once, at the end.
   Write counts per split and class in `data/README.md`.
c. **Baseline.** Evaluate the best available pretrained weights (an existing
   drone model if license allows, else generic YOLOv8n) on val and test.
d. **Improve.** Fine-tune YOLOv8n (transfer learning). Choose `imgsz`
   (416 to 640) by validation results. Moderate augmentation, early stopping,
   select the best checkpoint by validation mAP50-95, not training loss.
   CPU training budget: 4 hours total. Log progress to a file.
e. **Threshold.** Choose confidence and NMS thresholds on validation to reach a
   high recall while limiting bird false positives. Then report on test.
f. **Speed.** Export to ONNX. Compare PyTorch vs ONNX Runtime CPU latency.
   Use the faster one as default only if detections match on sample frames.
g. **Error analysis.** Save the worst false positives and false negatives to
   `results/errors/`. Summarise failure patterns (tiny drones, backgrounds,
   birds) and limits in `docs/MODEL_CARD.md`.
h. **Report** via `scripts/evaluate_model.py` into `results/model_metrics.json`:
   precision, recall, mAP50, mAP50-95 overall and per class, confusion matrix,
   bird false-positive rate, PR curve image, and a baseline-vs-improved table
   on the same test set.
- Fallback if no usable dataset: use the baseline, build a small evaluation set
  from `samples/` frames you label yourself, state its tiny size clearly, and
  do not present it as a benchmark.

### Phase 3: Tracking
- Compare available trackers (existing DeepSORT vs Ultralytics ByteTrack and
  BoT-SORT) on the sample clips with proxy measures: unique IDs per
  single-drone clip, track fragmentation, ID switches, FPS. State that these
  are proxy measures, not standard MOT benchmarks. Pick one, justify in
  `docs/ARCHITECTURE.md`, make it configurable.

### Phase 4: Alert engine
- Module `alerts/` with pure, tested functions and `config/zones.json`:
  restricted polygon zones, distance to zone, heading toward zone from recent
  positions, speed in px/s, level LOW / MEDIUM / HIGH.
- Document rules, thresholds and limits in `docs/ALERT_RULES.md`.
- Acceptance: at least 15 unit tests pass.

### Phase 5: Backend integration
- Attach alert level to every WebSocket track event. Persist incidents
  (track id, first seen, max level, zone breach time). Endpoints: list,
  get, export JSON. Validate inputs (pydantic). Add API tests.
- Acceptance: API tests pass; incident created when the simulated drone
  enters a zone.

### GATE A check
Confirm every Gate A item in section 1, run the full tests, push, tag `gate-a`.
Write the status in `PROGRESS.md`.

### Phase 6: End-to-end benchmark
- `scripts/benchmark.py`: FPS, mean and p95 inference ms, detection-to-alert
  latency over at least 2 minutes of simulator time. Write
  `results/benchmark.json`. State the laptop spec used.

### Phase 7: Front end (only after Gate A)
Redesign the UI so it does not look like a generic AI-built dashboard. Full
creative liberty inside the direction below. Logic of the upstream UI can be
reused; its default look must not remain.

**Concept: a survey plotting table at dusk**, not a neon hacker screen.
- **Palette (starting point, refine with intent):** warm graphite ground
  `#121110`, raised surface `#1b1916`, rules `#2e2a25`, bone text `#e9e2d0`,
  muted `#8f887a`; LOW verdigris `#5fb3a1`, MEDIUM amber `#e3a43b`,
  HIGH vermilion `#ee4b2b`, info faded cobalt `#6d8fb8`. Few colours, used
  with discipline. Define as CSS variables.
- **Type:** self-host open-licensed fonts via `@fontsource` (no external
  requests). Suggested: Big Shoulders Display for headings and big numerals,
  JetBrains Mono for data, Instrument Sans for body. Swap if install fails.
  Record font licenses in `CREDITS.md`.
- **Layout:** a large plan-view canvas as the hero (range rings, bearing ticks,
  zone polygons, track trails). Not Leaflet tiles: coordinates are simulated
  and it must work offline. Right rail: alert queue as a ruled ledger, not
  rounded cards. Bottom strip: event timeline. Incidents on their own view.
- **Detail:** 1px rules, square or 2px corners, no drop shadows, no glass
  effects, no gradient backgrounds, very faint paper grain at low opacity,
  tabular numerals for data, intentional spacing.
- **Motion:** restrained. A subtle sweep line (can be turned off), one pulse for
  a new HIGH entry. Respect `prefers-reduced-motion`.
- **Accessibility:** text contrast at least 4.5:1; alert level shown by label
  and glyph shape as well as colour.
- **Banned generic looks:** purple or blue gradients, neon cyan on black,
  glassmorphism, grids of rounded cards, a row of four KPI cards on top, default
  MUI/Bootstrap/shadcn themes, emoji icons.
- **States:** design empty, connecting, disconnected and error states.
- **Screens:** design for 1366x768 first; also fine at 1920x1080 and 1024 wide.
- **Check:** capture Playwright screenshots at 1366x768 and 1920x1080 into
  `docs/img/`, review them against this list, and do at most 3 refinement
  passes. `npm run build` must succeed. Core UI tests (if any) still pass.

### Phase 8: Docs, CI, scripts
- Pinned `requirements.txt`; `run_demo.ps1` and `run_demo.sh` that set up the
  venv, install and start the simulator demo in one command.
- GitHub Actions CI running unit and API tests.
- README: what it is, a short original product name, Mermaid architecture
  diagram, what was added on top of upstream, how to run, a results table
  generated from `results/*.json`, a **Limitations** section, **Roadmap**
  (Docker, real multi-sensor input, real-world calibration), credits.
- `docs/ARCHITECTURE.md`, `docs/MODEL_CARD.md`, `docs/ALERT_RULES.md`.
- `RESUME_DRAFT.md`: 3 resume bullets and a short email to HR, using only
  numbers found in `results/*.json`, plus a note that the project extends an
  open-source base.

### Phase 9: Wrap-up
- Run all tests and the smoke test one last time. Push `enhancements` and open
  a pull request to the fork's `main`. Do not merge.
- Write `HANDOFF.md`: how to run, what was verified and how, what was not,
  known issues, and 12 questions an interviewer might ask about the model,
  tracking, alert logic and design choices, each with a short answer.

## 5. Definition of done
Gate A met and tagged; simulator demo runs with one command; every number in
the README traces to a file in `results/`; upstream credited; tests pass and
you saw them pass; front end follows Phase 7 or is clearly logged as not done;
branch pushed; `HANDOFF.md` written.
