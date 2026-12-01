// Debug view (?debug=1): shows what happens behind the scenes, for
// developers and demos. Sessions run with it are recorded as
// gaze_provider="webgazer_debug" and must be excluded from analysis,
// because the visible gaze dot changes where people look.

let panel = null;
let lastValidation = "-";

export function startDebugPanel(provider, isStarted) {
  document.body.classList.add("debug");
  panel = document.createElement("div");
  panel.id = "debug-panel";
  panel.dir = "ltr";
  const info = document.createElement("pre");
  const map = document.createElement("canvas");
  map.width = 192;
  map.height = 108;
  panel.append(info, map);
  document.body.appendChild(panel);
  setInterval(() => {
    const started = isStarted();
    info.textContent = [
      "DEBUG MODE - not for real participants",
      `face:   ${started ? (provider.faceDetected() ? "detected" : "NOT detected") : "camera off"}`,
      `rate:   ${started ? provider.liveRate() : 0} samples/s`,
      `check:  ${lastValidation}`,
    ].join("\n");
  }, 300);
}

/**
 * Show the last accuracy check on a small map of the screen: each target
 * (red ring) is joined to the mean gaze recorded for it (blue dot).
 */
export function showValidation(points, res) {
  if (!panel) return;
  lastValidation = res.accuracy_deg == null
    ? "no data"
    : `${res.accuracy_deg.toFixed(1)} deg (${Math.round(res.accuracy_px)} px) -> ${res.action}`;
  const canvas = panel.querySelector("canvas");
  const ctx = canvas.getContext("2d");
  const sx = canvas.width / innerWidth;
  const sy = canvas.height / innerHeight;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = "#888";
  ctx.strokeRect(0.5, 0.5, canvas.width - 1, canvas.height - 1);
  for (const p of points) {
    const tx = p.target_x * sx;
    const ty = p.target_y * sy;
    ctx.strokeStyle = "#e53935";
    ctx.beginPath();
    ctx.arc(tx, ty, 4, 0, 2 * Math.PI);
    ctx.stroke();
    if (!p.samples.length) continue;
    const mx = (p.samples.reduce((a, s) => a + s[1], 0) / p.samples.length) * sx;
    const my = (p.samples.reduce((a, s) => a + s[2], 0) / p.samples.length) * sy;
    ctx.strokeStyle = "#90caf9";
    ctx.beginPath();
    ctx.moveTo(tx, ty);
    ctx.lineTo(mx, my);
    ctx.stroke();
    ctx.fillStyle = "#42a5f5";
    ctx.beginPath();
    ctx.arc(mx, my, 3, 0, 2 * Math.PI);
    ctx.fill();
  }
}
