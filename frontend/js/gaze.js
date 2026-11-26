// Gaze providers. The rest of the app only uses this interface:
//
//   await provider.start(videoContainer)   start camera / model
//   provider.faceDetected()                 boolean, for the camera check
//   provider.setPreview(visible)            show or hide the camera preview
//   provider.train(x, y)                    add a calibration sample at (x, y)
//   provider.clearCalibration()             forget previous calibration
//   provider.startRecording() / stopRecording() -> [[t_ms, x, y], ...]
//   provider.stop()                         release the camera
//
// Timestamps are performance.now() milliseconds. Coordinates are viewport
// CSS pixels. To use a different tracker (MediaPipe, a team prototype),
// implement this interface and register it in createProvider().

class WebGazerProvider {
  name = "webgazer";
  #buffer = null;
  #lastSampleAt = 0;
  #nullStreak = 0;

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
    wg.showPredictionPoints(false);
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

  setPreview(visible) {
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

export function createProvider(name) {
  return name === "mouse" ? new MouseProvider() : new WebGazerProvider();
}
