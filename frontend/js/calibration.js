// Calibration (click-based) and validation (look-only) procedures.

import { t } from "./i18n.js";

const CLICKS_PER_POINT = 5;

// Fractions of the viewport. 9-point grid for calibration.
const CALIB_POINTS = [
  [0.1, 0.1], [0.5, 0.1], [0.9, 0.1],
  [0.1, 0.5], [0.5, 0.5], [0.9, 0.5],
  [0.1, 0.9], [0.5, 0.9], [0.9, 0.9],
];
// Validation targets differ from calibration targets, so validation measures
// generalization rather than memorized points.
const VALID_POINTS = [[0.5, 0.5], [0.25, 0.25], [0.75, 0.25], [0.25, 0.75], [0.75, 0.75]];
const DRIFT_POINTS = [[0.5, 0.5], [0.3, 0.3], [0.7, 0.7]];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function shuffle(a) {
  const arr = a.slice();
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
  return arr;
}

function makeStage() {
  const stage = document.createElement("div");
  stage.className = "stage";
  document.body.appendChild(stage);
  return stage;
}

function makeDot(stage, x, y, cls = "") {
  const dot = document.createElement("button");
  dot.type = "button";
  dot.className = `dot ${cls}`;
  dot.style.left = `${x}px`;
  dot.style.top = `${y}px`;
  stage.appendChild(dot);
  return dot;
}

export async function runCalibration(provider) {
  provider.clearCalibration();
  const stage = makeStage();
  const label = document.createElement("div");
  label.className = "stage-label";
  stage.appendChild(label);
  const points = shuffle(CALIB_POINTS);
  try {
    for (let i = 0; i < points.length; i++) {
      label.textContent = t("calibProgress", { n: i + 1, total: points.length });
      const [fx, fy] = points[i];
      const x = fx * innerWidth;
      const y = fy * innerHeight;
      const dot = makeDot(stage, x, y, "calib");
      await new Promise((resolve) => {
        let clicks = 0;
        dot.addEventListener("click", () => {
          // Train on the dot centre, not the click position: the participant
          // is asked to look at the centre.
          provider.train(x, y);
          clicks++;
          dot.style.setProperty("--progress", clicks / CLICKS_PER_POINT);
          if (clicks >= CLICKS_PER_POINT) resolve();
        });
      });
      dot.remove();
    }
  } finally {
    stage.remove();
  }
}

/**
 * Show targets one at a time and collect gaze samples while the participant
 * looks at them. The first `settleMs` of each target are discarded (saccade
 * and fixation onset).
 */
export async function runValidation(provider, kind) {
  const targets = kind === "drift" ? DRIFT_POINTS : VALID_POINTS;
  const holdMs = kind === "drift" ? 1200 : 1500;
  const settleMs = 500;
  const stage = makeStage();
  const result = [];
  try {
    await sleep(600);
    for (const [fx, fy] of targets) {
      const x = fx * innerWidth;
      const y = fy * innerHeight;
      const dot = makeDot(stage, x, y, "valid");
      dot.disabled = true;
      provider.startRecording();
      const shownAt = performance.now();
      await sleep(holdMs);
      const samples = provider.stopRecording().filter((s) => s[0] - shownAt >= settleMs);
      result.push({
        target_x: x,
        target_y: y,
        samples: samples.map((s) => [s[0] - shownAt, s[1], s[2]]).filter((s) => s.every(Number.isFinite)),
      });
      dot.remove();
      await sleep(250);
    }
  } finally {
    stage.remove();
  }
  return result;
}
