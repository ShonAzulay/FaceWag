# FaceWag

Recognizing emotional states in dogs from their facial expressions is important for animal welfare, but it is unclear which facial cues humans and machines rely on.

A recent deep learning model distinguished positive anticipation from frustration in dogs with about 89% accuracy, but it is unknown whether humans look at the same facial regions or make the same mistakes.

This project will build a web-based eye-tracking experiment in which dog professionals and laypeople classify dog images on which the model was either right or wrong.

We will compare the accuracy and gaze patterns of professionals, laypeople and the model to understand which facial regions lead to correct and incorrect recognition.

## Experiment platform

A browser-based experiment that estimates gaze from the participant's own webcam. Gaze is computed in the browser with [WebGazer.js](https://webgazer.cs.brown.edu/) (Papoutsaki et al., 2016). **Only gaze coordinates leave the participant's computer. Video is never sent or stored.** A Python (FastAPI) back end manages the session flow, counterbalanced stimulus orders, responses and storage.

### Participant flow

1. Welcome screen, with device requirements. Phones and tablets are blocked.
2. Consent. The text is a draft that must be replaced with the ethics-approved wording.
3. Background questions: age, gender, dog ownership, Labrador ownership (yes / no), profession, years of experience, familiarity with dog body language (1–5) and vision correction. All are required except country. Age and years of experience are stored only as ranges (see [Privacy and security](#privacy-and-security)). The server assigns the group from profession and years only:
   - `lay`: no professional work with dogs.
   - `professional`: veterinarian or trainer with at least 3 years of active work.
   - `ineligible`: anyone else. These participants may continue, and their data is flagged.
4. Screen measurement. The participant matches an on-screen rectangle to a credit card, which gives px/cm and lets errors be reported in degrees of visual angle. The participant is then asked to sit at arm's length, about 60 cm.
5. Camera check. The face must be detected for at least 1 s before the participant can continue.
6. Full screen. Exits and tab switches are logged and flagged on the trial they happen in.
7. Calibration. Nine points, 5 clicks each. If the measured window is at least 40 cm wide, 13 points are used instead (larger screens need more points). The number is logged as a `calibration_points` event.
8. Validation. Five different points, look only. The server computes accuracy and precision in px and degrees, then decides:
   - continue, if mean accuracy ≤ `FACEWAG_VALIDATION_THRESHOLD_DEG` (default 4.5°), every point produced data, and the sampling rate is at least 10 Hz;
   - recalibrate, up to `FACEWAG_MAX_RECALIBRATIONS` times;
   - exclude the session.
9. Instructions. They tell participants that the photos are hard and to answer by intuition.
10. Practice. Two practice images (`stimuli/practice/`), each in the same flow as a trial and labelled "אימון" / "Practice", with no right or wrong feedback. Nothing about them is recorded or sent: no answers and no gaze. They do not count towards trial progress, drift checks or breaks. A short screen then says that the study itself starts.
11. Trials. Each trial shows a fixation cross (1 s), then the dog image, displayed large, for 5 s while gaze is recorded. The participant then answers:
   - "What do you think is the dog's emotional state?": positive or negative (stored as `positive` / `negative`);
   - confidence on a 1–5 scale;
   - which facial regions they relied on.
12. A short drift check every 10 trials (fails lead to recalibration) and a break every 20 trials.
13. Open questions. After the last trial the camera is turned off, and two optional free-text questions ask what indicates a positive and a negative state in a dog (up to 1000 characters each). A note asks participants not to write names or identifying details. Saving them completes the session.
14. End screen. The camera is released, and the participant gets a personal code (for example `K7QM-2XPA-9CRT`). The same code is shown on the screen for excluded participants.

A "withdraw and delete my data" button is visible throughout. After the session, the participant can delete their data by entering the personal code at `/?withdraw`. Each screen is in Hebrew (default) or English. The language toggle keeps form answers, and the chosen language is saved with every trial.

### Stimuli and model outputs

`stimuli/stimuli.json` is the only place ground truth lives. It is **never served to participants**: the client receives only image ids and URLs in the participant's order. Each entry:

```json
{
  "id": "f0123",
  "file": "images/f0123.png",
  "dog_id": "dog07",
  "true_state": "positive",
  "model_prediction": "negative",
  "model_confidence": 0.71,
  "model_unseen_dog": true,
  "source": "Bremhorst2019/dog07/trial3/frame412",
  "aoi_polygons": {"eyes": [[[0.31, 0.37], [0.69, 0.37], [0.69, 0.50], [0.31, 0.50]]], "ears": [], "forehead": [], "nose_mouth": []},
  "model_aoi_attention": {"eyes": 0.42, "ears": 0.21, "forehead": 0.07, "nose_mouth": 0.30}
}
```

- **Coordinates:** AOI polygons are in normalized image coordinates (0–1).
- **Model attention:** `model_aoi_attention` holds the share of the EigenCAM map that falls inside each AOI.
- **Unseen dogs:** `model_unseen_dog` must be `true` for real data. Predictions must come from a model that did not see that dog in training, otherwise "model correct / wrong" is not meaningful.
- **Placeholders:** the repository ships 8 placeholder images (`placeholder: true`). Regenerate them with `python scripts/make_placeholder_stimuli.py`, or replace the folder with the real set.
- **Practice images:** every image file in `stimuli/practice/` (`.jpg`, `.jpeg`, `.png`, `.webp`, `.svg`) is shown before the trials, in file name order. They are not in `stimuli.json` and have no labels. The repository ships two placeholders. The server refuses to start if a practice image has the same content as an experiment image.

**Stimulus order.** Each participant gets a seeded random order, stored so it can be reproduced, with these constraints:
- the same dog is never shown twice in a row;
- no more than 3 trials in a row share a true state or a model outcome.

If a factor is unbalanced, its run limit is raised to the smallest feasible value.

### Data export

Set `FACEWAG_ADMIN_TOKEN`, then download each table as a UTF-8 CSV file that opens in Excel:

```
curl -H "Authorization: Bearer $FACEWAG_ADMIN_TOKEN" http://localhost:8000/api/admin/export/trials.csv -o trials.csv
```

| Table | Content |
|---|---|
| `participants` | Session, status, exclusion reason, screen, px/cm, stimulus order, recruitment link |
| `demographics` | Background answers (`age_range`, `years_range`, `labrador_owner`, `body_language_familiarity`) and assigned group. Rows from before the last two questions have them empty |
| `validations` | Every validation and drift check: accuracy and precision (deg and px), sampling rate, pass/fail |
| `trials` | Answer, confidence, self-reported AOIs, reaction time, ground truth, model prediction, outcome category (`both_correct`, `model_only_correct`, `human_only_correct`, `both_wrong`), quality flags |
| `gaze` | Long format, one row per sample: time from image onset, screen px, image-normalized coordinates, AOI |
| `events` | Full-screen exits, tab switches, camera errors |
| `open_answers` | One row per participant who reached the open questions: `positive_signs`, `negative_signs` (empty if left blank). Answers that start with `=`, `+`, `-` or `@` get a leading `'`, so Excel does not read them as formulas |
| `lab_runs` | Admin Lab: one row per accuracy run, with setup and scores |
| `lab_points` | Admin Lab: one row per key press, with target, estimated gaze and error |

`GET /api/admin/summary` shows recruitment progress per group.

### Admin Lab: measuring gaze accuracy

`/admin` is a Hebrew, researchers-only page that measures how accurate webcam gaze is on a given device. It needs `FACEWAG_ADMIN_TOKEN`. Its data lives in two tables of its own (`lab_runs`, `lab_points`), has no link to participants, and stays in the local database, which git ignores.

One run: describe the device, screen, distance and lighting; camera check; the participants' calibration and 5-point check; a 3 x 3 correction grid; then the test, a grid of rectangles (3 x 3 by default, adjustable, for example to 5 x 4). Rectangles light up one at a time in random order. Look at the dot in the lit rectangle and press SPACE or ENTER. Leaving full screen ends the run without saving it.

- **Gaze estimate:** the mean of the samples in the 500 ms before the press (adjustable). A press is accepted only when the whole window lies at least 300 ms after the rectangle lit up. With fewer than 3 samples the press counts as a miss and is left out of the error averages.
- **Bias correction:** the 9 correction rectangles are used only to fit an affine map from estimated gaze to true position (least squares), and are never scored. Every test press is scored on raw and on corrected gaze (`corrected_*` columns). The correction is rejected, and corrected results equal raw ones, with fewer than 6 valid points (`too_few_points`), gaze at one spot or along one line (`degenerate`), or a scale outside 0.5-2 or a cross term above 0.5 (`extreme`). The reason is saved in `correction_status` and logged. The participant flow does not use the correction.
- **Centimetres and degrees:** gaze is measured in CSS pixels. The scale is the full-screen diagonal in CSS pixels divided by the screen size, so Windows display scaling is accounted for. A credit card held to the screen can replace it.
- **Required AOI size:** the radius that contains 85% of the single gaze samples around their targets.
- **Device comparison:** the mean of the run means with a 95% t-interval, per device and screen size. An estimate is marked stable with at least 3 runs and an interval within 0.5 degrees each side. Runs with `?gaze=mouse` are listed but left out. The effect of the correction is the mean per-run drop in error; rejected corrections count as no change.

### Running locally

Requires Python 3.11+.

```
python -m venv .venv
.venv\Scripts\activate            # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements-dev.txt
python scripts/fetch_webgazer.py  # downloads WebGazer 3.5.3 (checksum verified)
set FACEWAG_ADMIN_TOKEN=change-me # macOS/Linux: export FACEWAG_ADMIN_TOKEN=change-me
uvicorn backend.app.main:create_app --factory --reload
```

Open http://localhost:8000. The camera works only on `localhost` or over HTTPS.

The page accepts these URL parameters:
- `?lang=en` sets the starting language.
- `?group=lay` or `?group=professional` marks the recruitment link.
- `?src=<tag>` records the recruitment source.
- `?gaze=mouse` simulates gaze with the mouse, for development. Such sessions are recorded as `gaze_provider=mouse` and must be excluded from analysis.
- `?debug=1` turns on the debug view: the camera preview with the face overlay stays on, the live gaze dot is shown, and a panel shows face detection, samples per second, the last accuracy check, and a small map of each check target against the mean gaze. Such sessions are recorded as `gaze_provider=webgazer_debug` and must be excluded from analysis.

Run the tests with `pytest`.

### Configuration

| Variable | Default | Meaning |
|---|---|---|
| `FACEWAG_DATABASE_URL` | `sqlite:///data/facewag.db` | Database (any SQLAlchemy URL) |
| `FACEWAG_ADMIN_TOKEN` | empty, export disabled | Token for `/api/admin/*` |
| `FACEWAG_STIMULI_DIR` | `stimuli/` | Folder with `stimuli.json` and `images/` |
| `FACEWAG_VALIDATION_THRESHOLD_DEG` | 4.5 | Maximum mean validation error, in degrees |
| `FACEWAG_MAX_RECALIBRATIONS` | 2 | Recalibrations allowed before exclusion |
| `FACEWAG_DRIFT_CHECK_EVERY` | 10 | Trials between drift checks (0 = off) |
| `FACEWAG_VIEWING_DISTANCE_CM` | 60 | Assumed viewing distance |
| `FACEWAG_MIN_SAMPLING_HZ` | 10 | Minimum gaze sampling rate |
| `FACEWAG_FIXATION_MS` / `FACEWAG_STIMULUS_MS` | 1000 / 5000 | Trial timing |
| `FACEWAG_BREAK_EVERY` | 20 | Trials between breaks (0 = off) |
| `FACEWAG_MIN_PROFESSIONAL_YEARS` | 3 | Minimum years for the professional group |

### Project layout

```
backend/app/    FastAPI app: api.py (participant flow), export.py (researcher CSV),
                metrics.py (accuracy/precision), design.py (stimulus order),
                lab.py (Admin Lab),
                stimuli.py (manifest + AOI mapping), models.py, schemas.py, config.py
frontend/       index.html, css/, js/ (app.js flow, calibration.js, gaze.js providers, debug.js debug view, i18n.js texts),
                admin/ with js/lab.js, js/lab-run.js and css/lab.css (Admin Lab)
stimuli/        stimuli.json + images/, practice/ (practice images, no labels)
scripts/        fetch_webgazer.py, make_placeholder_stimuli.py
tests/          pytest suite
```

**Swapping the gaze tracker.** To use MediaPipe directly or another tracker, implement the small provider interface at the top of `frontend/js/gaze.js` and register it in `createProvider()`.

### Privacy and security

- **What is stored:** no names, e-mails, IP addresses, images or video. A participant is a random server-generated id.
- **Ranges, not exact values:** age and years of experience could identify people in a small professional pool. The server uses the exact values only to assign the group, then stores ranges:
  - age: `18-24`, `25-34`, `35-44`, `45-54`, `55-64`, `65+`;
  - years of experience: `none`, `under_3`, `3-5`, `6-10`, `11-20`, `21+` (each range includes its lower bound, so `3-5` means 3 to under 6).

  Databases from older versions are converted on the next start, and their exact columns are dropped.
- **Older databases:** new tables and new demographics and Admin Lab columns are added on server start. Existing rows keep their values and get empty new columns.
- **Free text:** the open questions ask participants not to write names or identifying details. Read the answers before sharing the export.
- **Withdrawal:** withdrawing deletes the participant's demographics (including the newer background answers), trials, validations, events and open answers.
- **Withdrawal after the session:** each session gets a random 12-character code, shown to the participant at the end. The server keeps only its SHA-256 hash, in `withdrawal_codes`. Entering the code at `/?withdraw` (`POST /api/withdraw-by-code`) deletes the data the same way. A code works once.
- **No IP addresses in logs:** the app turns off Uvicorn's access log, which would print every client's IP address. When deploying, check that the reverse proxy or hosting platform in front of the app does not keep IP addresses either. Most do by default.
- **Hidden labels:** ground truth and model outputs are never sent to the browser.
- **Self-hosted assets:** all scripts and model files are served from this server, under a strict Content-Security-Policy, and no third-party hosts are contacted. The camera is allowed only for this origin.
- **Input checks:** all input is validated and size-limited. Trials must match the participant's assigned order, and steps cannot be skipped.

### Not yet done

- **Analysis pipeline:** fixation detection, AOI dwell time, and overlap with model attention against center-bias and shuffled baselines.
- **Tobii validation:** simultaneous Tobii Pro Spark recording for the validation subset.
- **Researcher dashboard:** a dashboard page for researchers.
- **Deployment:** a hosted deployment with HTTPS.
- **Real stimuli:** real stimuli, model predictions and EigenCAM maps.
- **Ethics:** ethics-approved consent text.

### License note

WebGazer.js is GPL-3.0-or-later. It is downloaded at setup and not committed. If the platform is distributed, the GPL terms apply to the combined work.
