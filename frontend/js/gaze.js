// Gaze providers. The rest of the app only uses this interface:
//
//   await provider.start(videoContainer)   start camera / model
//   provider.faceDetected()                 boolean, for the camera check
//   provider.setPreview(visible)            show or hide the camera preview
//   provider.train(x, y)                    add a calibration sample at (x, y)
//   provider.clearCalibration()             forget previous calibration
//   provider.startRecording() / stopRecording() -> [[t_ms, x, y], ...]
//   provider.stop()                         release the camera
//   provider.liveRate()                     gaze samples in the last second
//
// Timestamps are performance.now() milliseconds. Coordinates are viewport
// CSS pixels. To use a different tracker (MediaPipe, a team prototype),
// implement this interface and register it in createProvider().

class WebGazerProvider {
  name = "webgazer";
  #buffer = null;
  #lastSampleAt = 0;
  #nullStreak = 0;
  #recent = []; // sample times in the last second, for liveRate()
  #debug = false;

  constructor(debug = false) {
    this.#debug = debug;
    if (debug) this.name = "webgazer_debug";
  }

  async start() {
    const wg = window.webgazer;
    if (!wg) throw new Error("webgazer.js failed to load");
    wg.params.faceMeshSolutionPath = "/vendor/webgazer/mediapipe/face_mesh";
    wg.params.showGazeDot = false;
    wg.params.videoViewerWidth = 320;
    wg.params.videoViewerHeight = 240;
    // Never persist calibration data in the browser between sessions.
    wg.saveDataAcrossSessions(false);
    wg.applyKalmanFilter(true);
    wg.setRegression("ridge");
    wg.setGazeListener((data) => this.#onGaze(data));
    await wg.begin();
    // Calibration is driven explicitly via train(); clicks on answer
    // buttons must not silently retrain the model during trials.
    wg.removeMouseEventListeners();
    // Debug mode shows the live gaze dot; never in real sessions.
    wg.showPredictionPoints(this.#debug);
    if (this.#debug) this.setPreview(true);
    this.clearCalibration();
  }

  #onGaze(data) {
    const now = performance.now();
    if (!data) {
      this.#nullStreak++;
      return;
    }
    this.#nullStreak = 0;
    this.#lastSampleAt = now;
    this.#recent.push(now);
    while (this.#recent[0] < now - 1000) this.#recent.shift();
    if (this.#buffer) this.#buffer.push([now, data.x, data.y]);
  }

  faceDetected() {
    const tracker = window.webgazer?.getTracker?.();
    const pos = tracker?.getPositions?.();
    return Array.isArray(pos) && pos.length > 0;
  }

  // True while predictions keep arriving (used to flag face loss in trials).
  isTracking() {
    return performance.now() - this.#lastSampleAt < 1000 && this.#nullStreak < 10;
  }

  liveRate() {
    const now = performance.now();
    return this.#recent.filter((t) => t >= now - 1000).length;
  }

  setPreview(visible) {
    // In debug mode the camera preview stays on for the whole session.
    if (this.#debug) visible = true;
    window.webgazer.showVideoPreview(visible);
    window.webgazer.showFaceOverlay(visible);
    window.webgazer.showFaceFeedbackBox(visible);
  }

  train(x, y) {
    window.webgazer.recordScreenPosition(x, y, "click");
  }

  clearCalibration() {
    window.webgazer.clearData?.();
  }

  startRecording() {
    this.#buffer = [];
  }

  stopRecording() {
    const out = this.#buffer || [];
    this.#buffer = null;
    return out;
  }

  stop() {
    try {
      window.webgazer.stopVideo?.();
      window.webgazer.end();
    } catch {
      /* already stopped */
    }
  }
}

// Development / testing only: "gaze" follows the mouse with webcam-like
// noise and rate. Sessions record gaze_provider="mouse" so they are easy to
// exclude from analysis.
class MouseProvider {
  name = "mouse";
  #x = innerWidth / 2;
  #y = innerHeight / 2;
  #buffer = null;
  #timer = null;

  async start() {
    addEventListener("mousemove", (e) => {
      this.#x = e.clientX;
      this.#y = e.clientY;
    });
    this.#timer = setInterval(() => {
      if (!this.#buffer) return;
      const noise = () => (Math.random() - 0.5) * 40;
      this.#buffer.push([performance.now(), this.#x + noise(), this.#y + noise()]);
    }, 1000 / 30);
  }
  faceDetected() {
    return true;
  }
  isTracking() {
    return true;
  }
  liveRate() {
    return 30;
  }
  setPreview() {}
  train() {}
  clearCalibration() {}
  startRecording() {
    this.#buffer = [];
  }
  stopRecording() {
    const out = this.#buffer || [];
    this.#buffer = null;
    return out;
  }
  stop() {
    clearInterval(this.#timer);
  }
}

export function createProvider(name, { debug = false } = {}) {
  return name === "mouse" ? new MouseProvider() : new WebGazerProvider(debug);
}
