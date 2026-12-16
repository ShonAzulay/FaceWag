// Admin Lab: one accuracy run, from camera start to the last key press.
// Uses the participants' gaze provider, calibration and 5-point check as they are.

import { calibrationPoints, runCalibration, runValidation } from "./calibration.js";
import { createProvider } from "./gaze.js";

// Time for the eyes to reach a new rectangle. A press is accepted only once
// the whole sample window lies after this moment.
const SETTLE_MS = 300;
const FACE_MS = 1500;
const GAP_PX = 12;
const CORRECTION_GRID = 3; // rows and columns; also in backend/app/lab.py

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function div(className, text = "") {
  const el = document.createElement("div");
  el.className = className;
  el.textContent = text;
  return el;
}

function shuffled(items) {
  const arr = items.slice();
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
  return arr;
}

// Resolves with the time of the first SPACE / ENTER press at or after `from`.
function keyPress(from = 0) {
  return new Promise((resolve) => {
    const onKey = (e) => {
      if (e.code !== "Space" && e.key !== "Enter") return;
      e.preventDefault();
      const now = performance.now();
      if (e.repeat || now < from) return;
      removeEventListener("keydown", onKey);
      resolve(now);
    };
    addEventListener("keydown", onKey);
  });
}

async function message(title, lines, until) {
  const stage = div("stage lab-stage");
  const box = div("lab-message");
  box.append(div("lab-message-title", title), ...lines.map((l) => div("", l)));
  stage.append(box);
  document.body.append(stage);
  await until();
  stage.remove();
}

// The face must stay detected for FACE_MS before calibration starts.
async function waitForFace(provider, setStatus) {
  let since = null;
  while (since === null || performance.now() - since < FACE_MS) {
    const ok = provider.faceDetected();
    since = ok ? since ?? performance.now() : null;
    setStatus(ok ? "הפנים זוהו. הכיול מתחיל מיד." : "הפנים לא זוהו. התקרב לאור והסתכל ישר למסך.", ok);
    await sleep(200);
  }
}

async function runGrid(provider, cols, rows, windowMs) {
  const stage = div("stage lab-stage");
  const cellW = innerWidth / cols;
  const cellH = innerHeight / rows;
  const cells = [];
  for (let row = 0; row < rows; row++) {
    for (let col = 0; col < cols; col++) {
      const cell = {
        el: div("lab-cell"), row, col,
        target_x: (col + 0.5) * cellW, target_y: (row + 0.5) * cellH,
        width: cellW - GAP_PX, height: cellH - GAP_PX,
      };
      Object.assign(cell.el.style, {
        left: `${cell.target_x - cell.width / 2}px`, top: `${cell.target_y - cell.height / 2}px`,
        width: `${cell.width}px`, height: `${cell.height}px`,
      });
      stage.append(cell.el);
      cells.push(cell);
    }
  }
  document.body.append(stage);
  const points = [];
  for (const { el, ...cell } of shuffled(cells)) {
    await sleep(250);
    el.classList.add("on");
    provider.startRecording();
    const readyIn = SETTLE_MS + windowMs;
    setTimeout(() => el.classList.add("ready"), readyIn);
    const pressedAt = await keyPress(performance.now() + readyIn);
    const samples = provider.stopRecording()
      .filter((s) => s.every(Number.isFinite))
      .map((s) => [s[0] - pressedAt, s[1], s[2]].map((v) => Math.round(v * 10) / 10));
    el.classList.remove("on", "ready");
    points.push({ ...cell, samples });
  }
  stage.remove();
  return points;
}

/**
 * Run the whole test. Full screen must already be on. Returns the measured
 * part of the run; the caller adds the setup details.
 */
export async function measure({ providerName, pxPerCm, cols, rows, windowMs, setStatus }) {
  const provider = createProvider(providerName);
  await provider.start();
  provider.setPreview(true);
  document.body.classList.add("camera-check");
  await waitForFace(provider, setStatus);
  provider.setPreview(false);
  document.body.classList.remove("camera-check");

  const dots = calibrationPoints(innerWidth / pxPerCm);
  await message("כיול", [
    "הסתכל על מרכז כל נקודה ולחץ עליה 5 פעמים עם העכבר.",
    "להתחלה: רווח או Enter",
  ], () => keyPress());
  await runCalibration(provider, dots);

  await message("בדיקה קצרה", ["עכשיו רק מסתכלים על כל נקודה, בלי ללחוץ."], () => sleep(2500));
  const validation = await runValidation(provider, "validation");

  // Used only to fit the bias correction, never scored.
  await message("שלב התיקון", [
    "9 מלבנים, שמהם המערכת לומדת את ההסטה שלך. הם לא נכנסים לציון.",
    "בכל פעם יידלק מלבן אחד. הסתכל על הנקודה שבמרכז שלו ולחץ על רווח או Enter.",
    "חכה שהנקודה תתמלא. לחיצה לפני כן לא נספרת.",
    "הנח כבר עכשיו את האצבע על המקש, כדי שלא תצטרך להסתכל על המקלדת.",
    "להתחלה: רווח או Enter",
  ], () => keyPress());
  const correction = await runGrid(provider, CORRECTION_GRID, CORRECTION_GRID, windowMs);

  await message("מבחן המלבנים", [
    `עכשיו המבחן עצמו, באותה שיטה: ${cols * rows} מלבנים.`,
    "נסה לא להזיז את הראש מאז השלב הקודם.",
    "להתחלה: רווח או Enter",
  ], () => keyPress());
  const viewport = { viewport_width: innerWidth, viewport_height: innerHeight, device_pixel_ratio: devicePixelRatio };
  const points = await runGrid(provider, cols, rows, windowMs);
  provider.stop();
  return { ...viewport, gaze_provider: provider.name, calibration_points: dots.length, validation, correction_points: correction, points };
}
