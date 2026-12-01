// FaceWag participant app: screen flow and trial loop.
//
// URL parameters (for recruitment links and testing):
//   ?lang=he|en          initial language
//   ?group=lay|professional   which recruitment link was used
//   ?src=<tag>           recruitment source tag (e.g. vet-association)
//   ?gaze=mouse          development mode: simulate gaze with the mouse
//   ?debug=1             debug view: camera preview, live gaze dot, accuracy map

import { Api, ApiError } from "./api.js";
import { calibrationPoints, runCalibration, runValidation } from "./calibration.js";
import { showValidation, startDebugPanel } from "./debug.js";
import { createProvider } from "./gaze.js";
import { getLang, initLang, onLangChange, otherLang, setLang, t } from "./i18n.js";

const params = new URLSearchParams(location.search);
const api = new Api();
const providerName = params.get("gaze") === "mouse" ? "mouse" : "webgazer";
const debug = params.get("debug") === "1";
const provider = createProvider(providerName, { debug });

let config = null;
let providerStarted = false;
let inExperiment = false;
let currentTrialFlags = null; // Set while a stimulus is on screen
let windowWidthCm = 0; // from the credit-card measurement; picks 9 or 13 calibration points
let rerender = null;

const app = document.getElementById("app");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------------------------------------------------------------- helpers

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (v === true) el.setAttribute(k, "");
    else el.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

function paragraphs(key) {
  return t(key).map((p) => h("p", {}, p));
}

// Render a screen; re-rendered on language change with form values kept.
function show(render) {
  rerender = render;
  app.replaceChildren(render());
  app.querySelector("h1")?.focus?.();
}

onLangChange(async (lang) => {
  renderChrome();
  if (rerender) {
    const values = captureForm();
    app.replaceChildren(rerender());
    restoreForm(values);
  }
  api.setLang(lang).catch(() => {});
});

function captureForm() {
  const values = {};
  app.querySelectorAll("input, select").forEach((el) => {
    if (!el.name) return;
    if (el.type === "radio" || el.type === "checkbox") {
      if (el.checked) (values[el.name] ||= []).push(el.value);
    } else values[el.name] = el.value;
  });
  return values;
}

function restoreForm(values) {
  app.querySelectorAll("input, select").forEach((el) => {
    if (!(el.name in values)) return;
    const v = values[el.name];
    if (el.type === "radio" || el.type === "checkbox") el.checked = v.includes(el.value);
    else el.value = v;
    el.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

function errorBox(message) {
  return h("p", { class: "error", role: "alert" }, message);
}

async function guarded(button, fn) {
  button.disabled = true;
  app.querySelector(".error")?.remove();
  try {
    await fn();
  } catch (e) {
    console.error(e);
    const fatal = e instanceof ApiError && e.status === 409;
    button.after(errorBox(fatal ? t("errorReload") : t("errorGeneric")));
    button.disabled = false;
  }
}

// ---------------------------------------------------------------- chrome

function renderChrome() {
  const bar = document.getElementById("topbar");
  const banners = [];
  if (config?.placeholder_stimuli) banners.push(h("div", { class: "banner" }, t("placeholderBanner")));
  if (providerName === "mouse") banners.push(h("div", { class: "banner" }, t("mouseBanner")));
  bar.replaceChildren(
    h("span", { class: "brand" }, "FaceWag"),
    h("button", { class: "link", type: "button", lang: otherLang(), onclick: () => setLang(otherLang()) }, t("switchTo")),
    ...banners,
  );
  const foot = document.getElementById("footer");
  foot.replaceChildren(
    api.pid ? h("button", { class: "link danger", type: "button", onclick: withdraw }, t("withdraw")) : "",
  );
}

async function withdraw() {
  if (!confirm(t("withdrawConfirm"))) return;
  try {
    await api.withdraw();
  } finally {
    stopEverything();
    api.pid = null;
    renderChrome();
    show(() => h("section", { class: "card" }, h("h1", { tabindex: -1 }, t("withdrawnTitle")), h("p", {}, t("withdrawnBody"))));
  }
}

function stopEverything() {
  inExperiment = false;
  if (providerStarted) provider.stop();
  providerStarted = false;
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  document.querySelectorAll(".stage, .trial-stage").forEach((el) => el.remove());
}

// ---------------------------------------------------------------- monitoring

document.addEventListener("visibilitychange", () => {
  if (!inExperiment) return;
  if (document.hidden) {
    currentTrialFlags?.add("focus_lost");
    api.event("visibility_hidden");
  }
});

document.addEventListener("fullscreenchange", () => {
  if (inExperiment && !document.fullscreenElement) {
    currentTrialFlags?.add("fullscreen_exit");
    api.event("fullscreen_exit");
  }
});

async function ensureFullscreen() {
  if (document.fullscreenElement || !document.documentElement.requestFullscreen) return;
  await new Promise((resolve) => {
    const overlay = h(
      "div",
      { class: "overlay" },
      h("div", { class: "card" }, h("p", {}, t("fullscreenLost")),
        h("button", {
          class: "primary", type: "button",
          onclick: async () => {
            await document.documentElement.requestFullscreen().catch(() => {});
            overlay.remove();
            resolve();
          },
        }, t("fullscreenEnter"))),
    );
    document.body.appendChild(overlay);
  });
}

// ---------------------------------------------------------------- screens

function isMobile() {
  return matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 700;
}

function screenInfo() {
  return {
    screen_width: screen.width,
    screen_height: screen.height,
    window_width: innerWidth,
    window_height: innerHeight,
    device_pixel_ratio: devicePixelRatio || 1,
  };
}

function welcome() {
  show(() => {
    if (isMobile()) {
      return h("section", { class: "card" }, h("h1", { tabindex: -1 }, t("welcomeTitle")), h("p", { class: "error" }, t("mobileBlocked")));
    }
    const btn = h("button", { class: "primary", type: "button" }, t("start"));
    btn.addEventListener("click", () =>
      guarded(btn, async () => {
        const group = params.get("group");
        const res = await api.createSession({
          lang: getLang(),
          recruitment_group: ["lay", "professional"].includes(group) ? group : "unknown",
          recruitment_source: (params.get("src") || "").replace(/[^A-Za-z0-9_.-]/g, "").slice(0, 64) || null,
          user_agent: navigator.userAgent.slice(0, 512),
          screen: screenInfo(),
          gaze_provider: provider.name,
        });
        config = res.config;
        renderChrome();
        consent();
      }),
    );
    return h(
      "section", { class: "card" },
      h("h1", { tabindex: -1 }, t("welcomeTitle")),
      paragraphs("welcomeBody"),
      h("ul", { class: "reqs" }, h("li", {}, t("reqDesktop")), h("li", {}, t("reqCamera")), h("li", {}, t("reqLight"))),
      btn,
    );
  });
}

function consent() {
  show(() => {
    const box = h("input", { type: "checkbox", id: "agree", name: "agree", value: "yes" });
    const btn = h("button", { class: "primary", type: "button", disabled: true }, t("next"));
    box.addEventListener("input", () => (btn.disabled = !box.checked));
    btn.addEventListener("click", () => guarded(btn, async () => {
      await api.consent(config.consent_version);
      demographics();
    }));
    return h(
      "section", { class: "card" },
      h("h1", { tabindex: -1 }, t("consentTitle")),
      h("p", { class: "note" }, t("consentDraft")),
      paragraphs("consentBody"),
      h("label", { class: "check", for: "agree" }, box, t("consentAgree")),
      btn,
    );
  });
}

function radioGroup(name, options, required = true) {
  return h(
    "div", { class: "options", role: "radiogroup" },
    options.map(([value, label]) =>
      h("label", { class: "option" }, h("input", { type: "radio", name, value, required }), label),
    ),
  );
}

function field(label, control, hint) {
  return h("div", { class: "field" }, h("div", { class: "label" }, label), control, hint || "");
}

function demographics() {
  show(() => {
    const years = h("input", { type: "number", name: "years", min: 0, max: 80, step: 0.5, inputmode: "decimal" });
    const yearsField = field(t("years"), years);
    const form = h(
      "form", { class: "card", novalidate: true },
      h("h1", { tabindex: -1 }, t("demoTitle")),
      field(t("age"), h("input", { type: "number", name: "age", min: 18, max: 120, required: true, inputmode: "numeric" })),
      field(t("gender"), radioGroup("gender", ["female", "male", "other", "prefer_not"].map((g) => [g, t(`gender_${g}`)]))),
      field(t("dogOwner"), radioGroup("dog_owner", ["current", "past", "never"].map((g) => [g, t(`dog_${g}`)]))),
      field(t("profession"), radioGroup("profession", ["none", "veterinarian", "trainer", "other_dog_related"].map((g) => [g, t(`prof_${g}`)]))),
      yearsField,
      field(t("vision"), radioGroup("vision", ["none", "glasses", "lenses"].map((g) => [g, t(`vision_${g}`)]))),
      field(t("country"), h("input", { type: "text", name: "country", maxlength: 64, autocomplete: "country-name" })),
      h("button", { class: "primary", type: "submit" }, t("next")),
    );
    const syncYears = () => {
      const prof = form.querySelector("input[name=profession]:checked")?.value;
      yearsField.hidden = !prof || prof === "none";
    };
    form.addEventListener("input", syncYears);
    syncYears();
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const btn = form.querySelector("button[type=submit]");
      const fd = new FormData(form);
      const prof = fd.get("profession");
      const age = Number(fd.get("age"));
      const ok = age >= 18 && fd.get("gender") && fd.get("dog_owner") && prof && fd.get("vision")
        && (prof === "none" || fd.get("years") !== "");
      if (!ok) {
        form.querySelector(".error")?.remove();
        btn.before(errorBox(t("required")));
        return;
      }
      guarded(btn, async () => {
        const res = await api.demographics({
          age,
          gender: fd.get("gender"),
          dog_owner: fd.get("dog_owner"),
          profession: prof,
          years_experience: prof === "none" ? 0 : Number(fd.get("years")),
          vision_corrected: fd.get("vision"),
          country: (fd.get("country") || "").trim() || null,
        });
        if (res.group === "ineligible") {
          show(() => h("section", { class: "card" }, h("p", {}, t("ineligibleNote")),
            h("button", { class: "primary", type: "button", onclick: screenSize }, t("next"))));
        } else screenSize();
      });
    });
    return form;
  });
}

// ID-1 card (credit card) is 85.60 x 53.98 mm.
const CARD_W_CM = 8.56;
const CARD_RATIO = 53.98 / 85.6;

function screenSize() {
  show(() => {
    const card = h("div", { class: "card-outline" });
    const slider = h("input", { type: "range", min: 150, max: 700, value: 320, name: "cardwidth", "aria-label": t("screenTitle") });
    const resize = () => {
      card.style.width = `${slider.value}px`;
      card.style.height = `${slider.value * CARD_RATIO}px`;
    };
    slider.addEventListener("input", resize);
    resize();
    const submit = (pxPerCm, measured) => async () => {
      await api.screen({ px_per_cm: pxPerCm, screen: screenInfo() });
      windowWidthCm = innerWidth / pxPerCm;
      if (!measured) api.event("screen_not_measured");
      camera();
    };
    const next = h("button", { class: "primary", type: "button" }, t("next"));
    next.addEventListener("click", () => guarded(next, submit(Number(slider.value) / CARD_W_CM, true)));
    const skip = h("button", { class: "link", type: "button" }, t("screenNoCard"));
    // 96 CSS px per inch is the CSS reference density.
    skip.addEventListener("click", () => guarded(skip, submit(96 / 2.54, false)));
    return h(
      "section", { class: "card" },
      h("h1", { tabindex: -1 }, t("screenTitle")),
      h("p", {}, t("screenBody")),
      h("div", { class: "card-area", dir: "ltr" }, card),
      slider,
      h("p", { class: "note" }, t("distanceBody")),
      h("div", { class: "row" }, next, skip),
    );
  });
}

function camera() {
  show(() => {
    const status = h("p", { class: "status", "aria-live": "polite" }, t("cameraWaiting"));
    const next = h("button", { class: "primary", type: "button", disabled: true }, t("next"));
    next.addEventListener("click", () => {
      clearInterval(poll);
      provider.setPreview(false);
      document.body.classList.remove("camera-check");
      fullscreenStep();
    });
    let okSince = null;
    let poll = null;
    const begin = async () => {
      document.body.classList.add("camera-check");
      try {
        if (!providerStarted) {
          status.textContent = t("cameraLoading");
          await provider.start();
          providerStarted = true;
        }
        provider.setPreview(true);
      } catch (e) {
        console.error(e);
        status.textContent = t("cameraDenied");
        status.classList.add("error");
        api.event("camera_error", { name: e?.name || "unknown" });
        const retry = h("button", { class: "secondary", type: "button", onclick: () => camera() }, t("retry"));
        status.after(retry);
        return;
      }
      poll = setInterval(() => {
        if (!document.body.contains(status)) return clearInterval(poll);
        const ok = provider.faceDetected();
        okSince = ok ? okSince ?? performance.now() : null;
        status.textContent = ok ? t("faceOk") : t("faceMissing");
        status.classList.toggle("ok", ok);
        next.disabled = !(okSince && performance.now() - okSince > 1000);
      }, 300);
    };
    queueMicrotask(begin);
    return h(
      "section", { class: "card" },
      h("h1", { tabindex: -1 }, t("cameraTitle")),
      h("p", {}, t("cameraBody")),
      h("div", { class: "camera-slot" }),
      status,
      next,
    );
  });
}

function fullscreenStep() {
  show(() => {
    const btn = h("button", { class: "primary", type: "button" }, t("fullscreenEnter"));
    btn.addEventListener("click", async () => {
      await document.documentElement.requestFullscreen?.().catch(() => {});
      inExperiment = true;
      calibrate("initial");
    });
    return h("section", { class: "card" }, h("h1", { tabindex: -1 }, t("fullscreenTitle")), h("p", {}, t("fullscreenBody")), btn);
  });
}

function intro(titleKey, bodyKey, onGo) {
  show(() => {
    const btn = h("button", { class: "primary", type: "button" }, t("start"));
    btn.addEventListener("click", async () => {
      await ensureFullscreen();
      rerender = null;
      app.replaceChildren();
      onGo();
    });
    return h("section", { class: "card" }, h("h1", { tabindex: -1 }, t(titleKey)), h("p", {}, t(bodyKey)), btn);
  });
}

// kind: "initial" | "recalibration". Resolves when validation passed.
function calibrate(kind, afterTrial = null) {
  return new Promise((resolveFlow) => {
    const doValidate = () => intro("validTitle", "validBody", async () => {
      const points = await runValidation(provider, "validation");
      await submitValidation(kind, points, afterTrial, resolveFlow);
    });
    intro("calibTitle", "calibBody", async () => {
      const calibPoints = calibrationPoints(windowWidthCm);
      api.event("calibration_points", { n: calibPoints.length, window_width_cm: Math.round(windowWidthCm) });
      await runCalibration(provider, calibPoints);
      doValidate();
    });
  }).then(() => (kind === "initial" ? instructions() : undefined));
}

async function submitValidation(kind, points, afterTrial, onPass) {
  let res;
  try {
    res = await api.validation({ kind, after_trial: afterTrial, points });
    if (debug) showValidation(points, res);
  } catch (e) {
    console.error(e);
    show(() => h("section", { class: "card" }, errorBox(t("errorReload"))));
    return;
  }
  if (res.action === "continue") return onPass();
  if (res.action === "exclude") return excluded();
  show(() => {
    const btn = h("button", { class: "primary", type: "button" }, t("next"));
    btn.addEventListener("click", () => calibrate("recalibration", afterTrial).then(onPass));
    return h(
      "section", { class: "card" },
      h("p", { class: "error" }, t("validFail")),
      h("p", {}, t("validFailLeft", { n: res.recalibrations_left + 1 })),
      btn,
    );
  });
}

function driftCheck(afterTrial) {
  return new Promise((resolve) => {
    intro("driftTitle", "driftBody", async () => {
      const points = await runValidation(provider, "drift");
      await submitValidation("drift", points, afterTrial, resolve);
    });
  });
}

function excluded() {
  stopEverything();
  renderChrome();
  show(() => h("section", { class: "card" }, h("h1", { tabindex: -1 }, t("excludedTitle")), h("p", {}, t("excludedBody"))));
}

function instructions() {
  show(() => {
    const btn = h("button", { class: "primary", type: "button" }, t("start"));
    btn.addEventListener("click", () => guarded(btn, runTrials));
    return h("section", { class: "card" }, h("h1", { tabindex: -1 }, t("instrTitle")), h("ol", {}, t("instrBody").map((p) => h("li", {}, p))), btn);
  });
}

// ---------------------------------------------------------------- trials

async function preload(urls) {
  await Promise.all(urls.map((u) => new Promise((resolve) => {
    const img = new Image();
    img.onload = img.onerror = () => resolve();
    img.src = u;
  })));
}

async function presentStimulus(item) {
  const stage = h("div", { class: "trial-stage" });
  const cross = h("div", { class: "fixation", "aria-hidden": "true" }, "+");
  stage.appendChild(cross);
  document.body.appendChild(stage);
  await sleep(config.fixation_ms);

  const img = h("img", { class: "stimulus", src: item.url, alt: "", draggable: "false" });
  await img.decode().catch(() => {});
  // Display large (as required for webcam accuracy), keeping aspect ratio.
  const natW = img.naturalWidth || 800;
  const natH = img.naturalHeight || 800;
  const scale = Math.min((0.88 * innerHeight) / natH, (0.92 * innerWidth) / natW);
  img.width = Math.round(natW * scale);
  img.height = Math.round(natH * scale);
  cross.remove();
  stage.appendChild(img);
  // Wait for layout, then start recording at the first painted frame.
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  const flags = new Set();
  currentTrialFlags = flags;
  provider.startRecording();
  const onset = performance.now();
  const rect = img.getBoundingClientRect();
  const faceWatch = setInterval(() => {
    if (!provider.isTracking()) flags.add("face_lost");
  }, 250);
  await sleep(config.stimulus_ms);
  const raw = provider.stopRecording();
  const duration = performance.now() - onset;
  clearInterval(faceWatch);
  currentTrialFlags = null;
  stage.remove();
  return {
    gaze: raw
      .filter((s) => s[0] >= onset && s.every(Number.isFinite))
      .map((s) => [Math.round((s[0] - onset) * 10) / 10, Math.round(s[1] * 10) / 10, Math.round(s[2] * 10) / 10]),
    duration,
    flags: [...flags],
    image_rect: { left: rect.left, top: rect.top, width: rect.width, height: rect.height },
    viewport: { width: innerWidth, height: innerHeight },
  };
}

function askResponse(item, index, total) {
  return new Promise((resolve) => {
    const shownAt = performance.now();
    let rtMs = null;
    show(() => {
      const next = h("button", { class: "primary", type: "submit", disabled: true }, t("next"));
      const form = h(
        "form", { class: "card response" },
        h("p", { class: "progress" }, t("trialProgress", { n: index + 1, total })),
        field(t("questionState"), radioGroup("state", [["positive", t("statePositive")], ["negative", t("stateNegative")]])),
        field(t("confidence"), h("div", { class: "scale" },
          h("span", { class: "end" }, t("conf1")),
          [1, 2, 3, 4, 5].map((n) => h("label", { class: "scale-pt" }, h("input", { type: "radio", name: "confidence", value: n, required: true }), n)),
          h("span", { class: "end" }, t("conf5")))),
        field(t("selfReport"), h("div", { class: "options grid" },
          [...config.aois, "whole_face", "other"].map((a) =>
            h("label", { class: "option" }, h("input", { type: "checkbox", name: "aoi", value: a }), t(`aoi_${a}`))))),
        next,
      );
      form.addEventListener("input", (e) => {
        if (e.target.name === "state" && rtMs === null) rtMs = performance.now() - shownAt;
        const fd = new FormData(form);
        next.disabled = !(fd.get("state") && fd.get("confidence"));
      });
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const fd = new FormData(form);
        resolve({
          response: fd.get("state"),
          confidence: Number(fd.get("confidence")),
          self_report_aois: fd.getAll("aoi"),
          rt_ms: rtMs ?? performance.now() - shownAt,
          button: next,
        });
      });
      return form;
    });
  });
}

function breakScreen() {
  return new Promise((resolve) => {
    show(() => h("section", { class: "card" }, h("h1", { tabindex: -1 }, t("breakTitle")), h("p", {}, t("breakBody")),
      h("button", { class: "primary", type: "button", onclick: resolve }, t("next"))));
  });
}

async function runTrials() {
  const items = await api.stimuli();
  await preload(items.map((i) => i.url));
  const total = items.length;
  for (let i = 0; i < total; i++) {
    const item = items[i];
    await ensureFullscreen();
    rerender = null;
    app.replaceChildren();
    const presented = await presentStimulus(item);
    const answer = await askResponse(item, i, total);
    let res;
    for (;;) {
      try {
        answer.button.disabled = true;
        res = await api.trial({
          trial_index: item.trial_index,
          stimulus_id: item.stimulus_id,
          lang: getLang(),
          response: answer.response,
          confidence: answer.confidence,
          self_report_aois: answer.self_report_aois,
          rt_ms: answer.rt_ms,
          stimulus_duration_ms: presented.duration,
          image_rect: presented.image_rect,
          viewport: presented.viewport,
          gaze: presented.gaze,
          client_flags: presented.flags,
        });
        break;
      } catch (e) {
        console.error(e);
        if (e instanceof ApiError && e.status < 500) {
          show(() => h("section", { class: "card" }, errorBox(t("errorReload"))));
          return;
        }
        // Network still down after retries: let the participant try again
        // without losing the answer.
        await new Promise((resolve) => {
          app.querySelector(".error")?.remove();
          const retry = h("button", { class: "secondary", type: "button", onclick: resolve }, t("retry"));
          app.append(h("div", { class: "card" }, errorBox(t("errorGeneric")), retry));
        });
      }
    }
    const done = i + 1;
    if (res.drift_check_due) await driftCheck(i);
    if (!inExperiment) return; // excluded during a drift check
    if (config.break_every && done % config.break_every === 0 && done < total) await breakScreen();
  }
  await api.complete();
  stopEverything();
  renderChrome();
  show(() => h("section", { class: "card" }, h("h1", { tabindex: -1 }, t("doneTitle")), h("p", {}, t("doneBody"))));
}

// ---------------------------------------------------------------- start

initLang(params.get("lang"));
if (debug) startDebugPanel(provider, () => providerStarted);
renderChrome();
welcome();
