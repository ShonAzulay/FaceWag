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
let step = null; // current entry of STEPS, shown in the progress bar

// Progress bar stages, in order.
const STEPS = ["welcome", "consent", "about", "setup", "calibration", "task", "done"];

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

const SVG_NS = "http://www.w3.org/2000/svg";
function s(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  el.append(...children);
  return el;
}

// Line icons on a 24px grid (static markup, no user data).
const ICONS = {
  paw: '<g fill="currentColor" stroke="none"><ellipse cx="5.5" cy="10.5" rx="2" ry="2.6"/><ellipse cx="9.5" cy="5.8" rx="2" ry="2.6"/><ellipse cx="14.5" cy="5.8" rx="2" ry="2.6"/><ellipse cx="18.5" cy="10.5" rx="2" ry="2.6"/><path d="M12 11c-3 0-6 3.6-6 6.3 0 1.8 1.5 2.8 3.2 2.3 1-.3 1.8-.6 2.8-.6s1.8.3 2.8.6c1.7.5 3.2-.5 3.2-2.3C18 14.6 15 11 12 11z"/></g>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/>',
  laptop: '<rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 19h20"/>',
  camera: '<path d="M15 10l5-3v10l-5-3z"/><rect x="3" y="6" width="12" height="12" rx="2"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  shield: '<path d="M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  doc: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>',
  ruler: '<rect x="2" y="7" width="20" height="10" rx="2"/><path d="M6 7v4M10 7v3M14 7v4M18 7v3"/>',
  expand: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
  target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>',
  eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  list: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
  coffee: '<path d="M4 9h12v5a5 5 0 01-5 5H9a5 5 0 01-5-5z"/><path d="M16 10h2a2 2 0 010 4h-2M8 3v3M12 3v3"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7"/>',
  alert: '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.5"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  minus: '<path d="M5 12h14"/>',
};

function icon(name) {
  const tpl = document.createElement("template");
  tpl.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name]}</svg>`;
  return tpl.content.firstChild;
}

// Card header: round icon badge + title. `kind` is "", "ok" or "warn".
function head(iconName, title, kind = "") {
  return h("div", { class: "card-head" },
    h("span", { class: `badge ${kind}` }, icon(iconName)),
    h("h1", { tabindex: -1 }, title));
}

function card(iconName, title, ...children) {
  return h("section", { class: "card" }, head(iconName, title), ...children);
}

function note(text) {
  return h("p", { class: "note" }, icon("info"), h("span", {}, text));
}

function primary(label, attrs = {}) {
  return h("button", { class: "primary", type: "button", ...attrs }, label, icon("arrow"));
}

function paragraphs(key) {
  return t(key).map((p) => h("p", {}, p));
}

// Render a screen; re-rendered on language change with form values kept.
// `stepName` moves the progress bar; omit it to keep the current step.
function show(render, stepName) {
  if (stepName !== undefined) setStep(stepName);
  rerender = render;
  const el = render();
  el.classList.add("screen");
  app.replaceChildren(el);
  app.querySelector("h1")?.focus?.();
}

function setStep(name) {
  if (name === step) return;
  step = name;
  renderChrome();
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
  app.querySelectorAll("input, select, textarea").forEach((el) => {
    if (!el.name) return;
    if (el.type === "radio" || el.type === "checkbox") {
      if (el.checked) (values[el.name] ||= []).push(el.value);
    } else values[el.name] = el.value;
  });
  return values;
}

function restoreForm(values) {
  app.querySelectorAll("input, select, textarea").forEach((el) => {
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

function stepper() {
  const idx = STEPS.indexOf(step);
  if (idx < 0) return "";
  return h(
    "ol", { class: "stepper", "aria-label": t("progressLabel") },
    STEPS.map((name, i) => h(
      "li",
      { class: i < idx ? "done" : i === idx ? "current" : "", "aria-current": i === idx ? "step" : null },
      h("span", {}, t(`step_${name}`)),
    )),
  );
}

function renderChrome() {
  const bar = document.getElementById("topbar");
  const banners = [];
  if (config?.placeholder_stimuli) banners.push(h("div", { class: "banner" }, icon("info"), t("placeholderBanner")));
  if (providerName === "mouse") banners.push(h("div", { class: "banner" }, icon("info"), t("mouseBanner")));
  bar.replaceChildren(
    h("span", { class: "brand" }, h("span", { class: "logo" }, icon("paw")), "FaceWag"),
    h("button", { class: "lang-toggle", type: "button", lang: otherLang(), onclick: () => setLang(otherLang()) }, icon("globe"), t("switchTo")),
    stepper(),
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
    step = null;
    renderChrome();
    show(() => card("check", t("withdrawnTitle"), h("p", {}, t("withdrawnBody"))));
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
      h("div", { class: "card" },
        h("span", { class: "badge" }, icon("expand")),
        h("p", {}, t("fullscreenLost")),
        primary(t("fullscreenEnter"), {
          onclick: async () => {
            await document.documentElement.requestFullscreen().catch(() => {});
            overlay.remove();
            resolve();
          },
        })),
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
      return card("laptop", t("welcomeTitle"), h("p", { class: "error" }, t("mobileBlocked")));
    }
    const btn = primary(t("start"), { class: "primary big" });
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
    const [lead, ...more] = t("welcomeBody");
    const tile = (name, text) => h("div", { class: "tile" }, h("span", { class: "badge" }, icon(name)), h("span", {}, text));
    const chip = (name, text) => h("span", { class: "chip" }, icon(name), text);
    return h(
      "section", { class: "card hero" },
      h("div", { class: "hero-logo" }, icon("paw")),
      h("p", { class: "eyebrow" }, t("welcomeEyebrow")),
      h("h1", { tabindex: -1 }, t("welcomeTitle")),
      h("p", { class: "lead" }, lead),
      h("div", { class: "chips" }, chip("clock", t("chipTime")), chip("shield", t("chipPrivate"))),
      h("div", { class: "tiles" },
        tile("laptop", t("reqDesktop")), tile("camera", t("reqCamera")), tile("sun", t("reqLight"))),
      more.map((p) => h("p", { class: "lead" }, p)),
      btn,
    );
  }, "welcome");
}

function consent() {
  show(() => {
    const box = h("input", { type: "checkbox", id: "agree", name: "agree", value: "yes" });
    const btn = primary(t("next"), { disabled: true });
    box.addEventListener("input", () => (btn.disabled = !box.checked));
    btn.addEventListener("click", () => guarded(btn, async () => {
      await api.consent(config.consent_version);
      demographics();
    }));
    return card(
      "doc", t("consentTitle"),
      note(t("consentDraft")),
      h("ul", { class: "consent-list" }, t("consentBody").map((p) => h("li", {}, p))),
      h("label", { class: "check", for: "agree" }, box, t("consentAgree")),
      h("div", { class: "actions" }, btn),
    );
  }, "consent");
}

function radioGroup(name, options, required = true) {
  return h(
    "div", { class: "options", role: "radiogroup" },
    options.map(([value, label]) =>
      h("label", { class: "option" }, h("input", { type: "radio", name, value, required }), label),
    ),
  );
}

// 1-5 rating with labels at both ends.
function scale(name, lowLabel, highLabel) {
  return h("div", { class: "conf" },
    h("span", { class: "end" }, lowLabel),
    h("div", { class: "conf-pts", role: "radiogroup" },
      [1, 2, 3, 4, 5].map((n) => h("label", { class: "conf-pt" }, h("input", { type: "radio", name, value: n, required: true }), n))),
    h("span", { class: "end" }, highLabel));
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
      head("user", t("demoTitle")),
      field(t("age"), h("input", { type: "number", name: "age", min: 18, max: 120, required: true, inputmode: "numeric" })),
      field(t("gender"), radioGroup("gender", ["female", "male", "other", "prefer_not"].map((g) => [g, t(`gender_${g}`)]))),
      field(t("dogOwner"), radioGroup("dog_owner", ["current", "past", "never"].map((g) => [g, t(`dog_${g}`)]))),
      field(t("labrador"), radioGroup("labrador", ["yes", "no"].map((g) => [g, t(g)]))),
      field(t("profession"), radioGroup("profession", ["none", "veterinarian", "trainer", "other_dog_related"].map((g) => [g, t(`prof_${g}`)]))),
      yearsField,
      field(t("bodyLanguage"), scale("body_language", t("bodyLanguage1"), t("bodyLanguage5"))),
      field(t("vision"), radioGroup("vision", ["none", "glasses", "lenses"].map((g) => [g, t(`vision_${g}`)]))),
      field(t("country"), h("input", { type: "text", name: "country", maxlength: 64, autocomplete: "country-name" })),
      h("div", { class: "actions" }, h("button", { class: "primary", type: "submit" }, t("next"), icon("arrow"))),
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
      const ok = age >= 18 && fd.get("gender") && fd.get("dog_owner") && fd.get("labrador") && prof
        && fd.get("body_language") && fd.get("vision") && (prof === "none" || fd.get("years") !== "");
      if (!ok) {
        form.querySelector(".error")?.remove();
        btn.parentElement.before(errorBox(t("required")));
        return;
      }
      guarded(btn, async () => {
        const res = await api.demographics({
          age,
          gender: fd.get("gender"),
          dog_owner: fd.get("dog_owner"),
          labrador_owner: fd.get("labrador"),
          body_language_familiarity: Number(fd.get("body_language")),
          profession: prof,
          years_experience: prof === "none" ? 0 : Number(fd.get("years")),
          vision_corrected: fd.get("vision"),
          country: (fd.get("country") || "").trim() || null,
        });
        if (res.group === "ineligible") {
          show(() => card("info", t("demoTitle"), h("p", {}, t("ineligibleNote")),
            h("div", { class: "actions" }, primary(t("next"), { onclick: screenSize }))));
        } else screenSize();
      });
    });
    return form;
  }, "about");
}

// ID-1 card (credit card) is 85.60 x 53.98 mm.
const CARD_W_CM = 8.56;
const CARD_RATIO = 53.98 / 85.6;

function screenSize() {
  show(() => {
    const cardBox = h("div", { class: "card-outline" });
    // Always left-to-right, so dragging right makes the rectangle bigger.
    const slider = h("input", { type: "range", min: 150, max: 700, value: 320, name: "cardwidth", dir: "ltr", "aria-label": t("screenTitle") });
    const resize = () => {
      cardBox.style.width = `${slider.value}px`;
      cardBox.style.height = `${slider.value * CARD_RATIO}px`;
    };
    slider.addEventListener("input", resize);
    resize();
    const submit = (pxPerCm, measured) => async () => {
      await api.screen({ px_per_cm: pxPerCm, screen: screenInfo() });
      windowWidthCm = innerWidth / pxPerCm;
      if (!measured) api.event("screen_not_measured");
      camera();
    };
    const next = primary(t("next"));
    next.addEventListener("click", () => guarded(next, submit(Number(slider.value) / CARD_W_CM, true)));
    const skip = h("button", { class: "link", type: "button" }, t("screenNoCard"));
    // 96 CSS px per inch is the CSS reference density.
    skip.addEventListener("click", () => guarded(skip, submit(96 / 2.54, false)));
    return card(
      "ruler", t("screenTitle"),
      h("p", {}, t("screenBody")),
      h("div", { class: "card-area", dir: "ltr" }, cardBox),
      slider,
      note(t("distanceBody")),
      h("div", { class: "actions" }, skip, next),
    );
  }, "setup");
}

function camera() {
  show(() => {
    const status = h("p", { class: "status", "aria-live": "polite" }, t("cameraWaiting"));
    const next = primary(t("next"), { disabled: true });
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
    return card(
      "camera", t("cameraTitle"),
      h("p", {}, t("cameraBody")),
      h("div", { class: "camera-slot" }),
      status,
      h("div", { class: "actions" }, next),
    );
  }, "setup");
}

function fullscreenStep() {
  show(() => {
    const btn = primary(t("fullscreenEnter"));
    btn.addEventListener("click", async () => {
      await document.documentElement.requestFullscreen?.().catch(() => {});
      inExperiment = true;
      calibrate("initial");
    });
    return card("expand", t("fullscreenTitle"), h("p", {}, t("fullscreenBody")), h("div", { class: "actions" }, btn));
  }, "setup");
}

const INTRO_ICONS = { calibTitle: "target", validTitle: "eye", driftTitle: "eye" };

function intro(titleKey, bodyKey, onGo, stepName) {
  show(() => {
    const btn = primary(t("start"));
    btn.addEventListener("click", async () => {
      await ensureFullscreen();
      rerender = null;
      app.replaceChildren();
      onGo();
    });
    return card(INTRO_ICONS[titleKey] || "target", t(titleKey), h("p", {}, t(bodyKey)), h("div", { class: "actions" }, btn));
  }, stepName);
}

// kind: "initial" | "recalibration". Resolves when validation passed.
function calibrate(kind, afterTrial = null) {
  // Recalibration after a failed drift check happens mid-task.
  const stepName = afterTrial === null ? "calibration" : "task";
  return new Promise((resolveFlow) => {
    const doValidate = () => intro("validTitle", "validBody", async () => {
      const points = await runValidation(provider, "validation");
      await submitValidation(kind, points, afterTrial, resolveFlow);
    }, stepName);
    intro("calibTitle", "calibBody", async () => {
      const calibPoints = calibrationPoints(windowWidthCm);
      api.event("calibration_points", { n: calibPoints.length, window_width_cm: Math.round(windowWidthCm) });
      await runCalibration(provider, calibPoints);
      doValidate();
    }, stepName);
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
    const btn = primary(t("next"));
    btn.addEventListener("click", () => calibrate("recalibration", afterTrial).then(onPass));
    return h(
      "section", { class: "card" },
      h("div", { class: "card-head" }, h("span", { class: "badge warn" }, icon("alert")), h("h1", { tabindex: -1 }, t("validTitle"))),
      h("p", {}, t("validFail")),
      note(t("validFailLeft", { n: res.recalibrations_left + 1 })),
      h("div", { class: "actions" }, btn),
    );
  });
}

function driftCheck(afterTrial) {
  return new Promise((resolve) => {
    intro("driftTitle", "driftBody", async () => {
      const points = await runValidation(provider, "drift");
      await submitValidation("drift", points, afterTrial, resolve);
    }, "task");
  });
}

function excluded() {
  stopEverything();
  step = null;
  renderChrome();
  show(() => card("info", t("excludedTitle"), h("p", {}, t("excludedBody")), withdrawalCodeBox()));
}

// The personal code that lets a participant delete their data later.
function withdrawalCodeBox() {
  if (!api.withdrawalCode) return "";
  const copy = h("button", { class: "secondary", type: "button" }, t("copyCode"));
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(api.withdrawalCode);
      copy.textContent = t("copied");
    } catch {
      /* clipboard blocked: the code is still on screen to write down */
    }
  });
  return h(
    "div", { class: "code-box" },
    h("p", { class: "code-title" }, icon("shield"), t("codeTitle")),
    h("div", { class: "code-row" }, h("code", { dir: "ltr" }, api.withdrawalCode), copy),
    h("p", { class: "hint" }, t("codeBody", { url: `${location.origin}/?withdraw` })),
  );
}

// Reached via /?withdraw: delete data later with the personal code.
function withdrawByCode() {
  show(() => {
    const input = h("input", {
      type: "text", name: "code", dir: "ltr", maxlength: 32, autocomplete: "off", spellcheck: "false",
      placeholder: "XXXX-XXXX-XXXX", "aria-label": t("codeTitle"), class: "code-input",
    });
    const btn = primary(t("deleteMyData"));
    btn.addEventListener("click", () => {
      app.querySelector(".error")?.remove();
      if (!input.value.trim()) return btn.before(errorBox(t("codeUnknown")));
      if (!confirm(t("withdrawConfirm"))) return;
      guarded(btn, async () => {
        try {
          await api.withdrawByCode(input.value);
        } catch (e) {
          if (!(e instanceof ApiError && e.status === 404)) throw e;
          btn.disabled = false;
          btn.before(errorBox(t("codeUnknown")));
          return;
        }
        show(() => card("check", t("withdrawnTitle"), h("p", {}, t("withdrawnByCodeBody"))));
      });
    });
    return card(
      "shield", t("withdrawLaterTitle"),
      h("p", {}, t("withdrawLaterBody")),
      field(t("codeTitle"), input),
      h("div", { class: "actions" }, btn),
    );
  });
}

function instructions() {
  show(() => {
    const btn = primary(t("start"), { class: "primary big" });
    btn.addEventListener("click", () => guarded(btn, runTrials));
    return card(
      "list", t("instrTitle"),
      h("ol", { class: "steps-list" }, t("instrBody").map((p) => h("li", {}, p))),
      note(t("instrHard")),
      h("div", { class: "actions" }, btn),
    );
  }, "task");
}

// ---------------------------------------------------------------- trials

async function preload(urls) {
  await Promise.all(urls.map((u) => new Promise((resolve) => {
    const img = new Image();
    img.onload = img.onerror = () => resolve();
    img.src = u;
  })));
}

// With `practiceLabel`, the label stays on screen and no gaze is recorded.
async function presentStimulus(item, practiceLabel = null) {
  const stage = h("div", { class: "trial-stage" });
  const cross = h("div", { class: "fixation", "aria-hidden": "true" }, "+");
  stage.appendChild(cross);
  if (practiceLabel) stage.appendChild(h("div", { class: "stage-label" }, practiceLabel));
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
  if (practiceLabel) {
    await sleep(config.stimulus_ms);
    stage.remove();
    return null;
  }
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

// Schematic dog face; each AOI is a clickable region tied to a checkbox.
// Shapes are on a 200 x 220 canvas.
const FACE_REGIONS = {
  ears: [
    ["path", { d: "M50 66 C20 56 12 122 30 152 C44 142 52 112 60 90 Z" }],
    ["path", { d: "M150 66 C180 56 188 122 170 152 C156 142 148 112 140 90 Z" }],
  ],
  forehead: [["rect", { x: 66, y: 56, width: 68, height: 38, rx: 18 }]],
  eyes: [["rect", { x: 56, y: 98, width: 88, height: 30, rx: 15 }]],
  nose_mouth: [["ellipse", { cx: 100, cy: 162, rx: 36, ry: 32 }]],
};

function aoiMap(aois, form) {
  const regions = [];
  const map = s("svg", { viewBox: "0 0 200 220", class: "aoi-map", role: "group", "aria-label": t("selfReport") },
    // Drawing
    s("path", { class: "base", d: "M50 66 C20 56 12 122 30 152 C44 142 52 112 60 90 Z" }),
    s("path", { class: "base", d: "M150 66 C180 56 188 122 170 152 C156 142 148 112 140 90 Z" }),
    s("ellipse", { class: "base", cx: 100, cy: 124, rx: 62, ry: 76 }),
    s("ellipse", { class: "base", cx: 100, cy: 162, rx: 34, ry: 30 }),
    s("circle", { class: "feature", cx: 78, cy: 113, r: 6.5 }),
    s("circle", { class: "feature", cx: 122, cy: 113, r: 6.5 }),
    s("ellipse", { class: "feature", cx: 100, cy: 150, rx: 11, ry: 7.5 }),
    s("path", { d: "M86 170 Q100 182 114 170", fill: "none", stroke: "currentColor", "stroke-width": 2.5, class: "feature-line" }),
  );
  for (const aoi of aois) {
    for (const [tag, attrs] of FACE_REGIONS[aoi] || []) {
      const el = s(tag, { ...attrs, class: "region", "data-aoi": aoi, tabindex: 0, role: "checkbox", "aria-checked": "false" },
        s("title", {}, t(`aoi_${aoi}`)));
      const toggle = () => {
        const box = form.querySelector(`input[name=aoi][value="${aoi}"]`);
        box.checked = !box.checked;
        box.dispatchEvent(new Event("input", { bubbles: true }));
      };
      el.addEventListener("click", toggle);
      el.addEventListener("keydown", (e) => {
        if (e.key === " " || e.key === "Enter") {
          e.preventDefault();
          toggle();
        }
      });
      regions.push(el);
      map.append(el);
    }
  }
  const sync = () => {
    for (const el of regions) {
      const on = !!form.querySelector(`input[name=aoi][value="${el.dataset.aoi}"]:checked`);
      el.classList.toggle("on", on);
      el.setAttribute("aria-checked", String(on));
    }
  };
  return { map, sync };
}

// `practice`: same questions, labelled as practice and without the trial meter.
function askResponse(index, total, practice = false) {
  return new Promise((resolve) => {
    const shownAt = performance.now();
    let rtMs = null;
    show(() => {
      const next = h("button", { class: "primary", type: "submit", disabled: true }, t("next"), icon("arrow"));
      const choice = (value, iconName, label) => h(
        "label", { class: "choice" },
        h("input", { type: "radio", name: "state", value, required: true }),
        h("span", { class: "badge" }, icon(iconName)),
        h("span", {}, label),
      );
      const form = h("form", { class: practice ? "card response practice" : "card response" });
      const { map, sync } = aoiMap(config.aois, form);
      form.append(
        h("div", { class: "progress-row" },
          h("p", { class: "progress" }, t(practice ? "practiceProgress" : "trialProgress", { n: index + 1, total })),
          practice ? "" : h("div", { class: "meter", "aria-hidden": "true" }, h("i", { style: `width: ${((index + 1) / total) * 100}%` }))),
        field(t("questionState"), h("div", { class: "choices", role: "radiogroup" },
          choice("positive", "plus", t("statePositive")),
          choice("negative", "minus", t("stateNegative")))),
        field(t("confidence"), scale("confidence", t("conf1"), t("conf5"))),
        field(t("selfReport"), h("div", { class: "aoi-picker" },
          map,
          h("div", { class: "aoi-side" },
            h("p", { class: "hint" }, t("aoiHint")),
            h("div", { class: "options" },
              [...config.aois, "whole_face", "other"].map((a) =>
                h("label", { class: "option" }, h("input", { type: "checkbox", name: "aoi", value: a }), t(`aoi_${a}`))))))),
        h("div", { class: "actions" }, next),
      );
      form.addEventListener("input", (e) => {
        if (e.target.name === "state" && rtMs === null) rtMs = performance.now() - shownAt;
        const fd = new FormData(form);
        next.disabled = !(fd.get("state") && fd.get("confidence"));
        sync();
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
    }, "task");
  });
}

// Two optional open questions after the last trial; saving them also
// completes the session.
function openQuestions() {
  return new Promise((resolve) => {
    show(() => {
      const area = (name) => h("textarea", { name, maxlength: 1000, rows: 4 });
      const btn = primary(t("next"));
      btn.addEventListener("click", () => guarded(btn, async () => {
        await api.openAnswers({
          positive_signs: app.querySelector("textarea[name=positive_signs]").value,
          negative_signs: app.querySelector("textarea[name=negative_signs]").value,
        });
        await api.complete();
        resolve();
      }));
      return card(
        "doc", t("openTitle"),
        h("p", {}, t("openBody")),
        note(t("openHint")),
        field(t("openPositive"), area("positive_signs")),
        field(t("openNegative"), area("negative_signs")),
        h("div", { class: "actions" }, btn),
      );
    }, "task");
  });
}

function breakScreen() {
  return new Promise((resolve) => {
    show(() => card("coffee", t("breakTitle"), h("p", {}, t("breakBody")),
      h("div", { class: "actions" }, primary(t("next"), { onclick: resolve }))), "task");
  });
}

// Practice images: same flow as a trial, but nothing is sent to the server
// and nothing counts towards trials, drift checks or breaks.
async function runPractice() {
  const urls = config.practice_images;
  if (!urls.length) return;
  await preload(urls);
  for (let i = 0; i < urls.length; i++) {
    await ensureFullscreen();
    rerender = null;
    app.replaceChildren();
    await presentStimulus({ url: urls[i] }, t("practiceProgress", { n: i + 1, total: urls.length }));
    await askResponse(i, urls.length, true); // answer discarded
  }
  await new Promise((resolve) => {
    show(() => card("check", t("practiceDoneTitle"), h("p", {}, t("practiceDoneBody")),
      h("div", { class: "actions" }, primary(t("start"), { onclick: resolve }))), "task");
  });
}

async function runTrials() {
  const items = await api.stimuli();
  await preload(items.map((i) => i.url));
  await runPractice();
  const total = items.length;
  for (let i = 0; i < total; i++) {
    const item = items[i];
    await ensureFullscreen();
    rerender = null;
    app.replaceChildren();
    const presented = await presentStimulus(item);
    const answer = await askResponse(i, total);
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
  stopEverything(); // camera off and full screen left before the open questions
  await openQuestions();
  renderChrome();
  show(() => h(
    "section", { class: "card hero" },
    h("div", { class: "hero-logo" }, icon("check")),
    h("h1", { tabindex: -1 }, t("doneTitle")),
    h("p", { class: "lead" }, t("doneBody")),
    withdrawalCodeBox(),
  ), "done");
}

// ---------------------------------------------------------------- start

initLang(params.get("lang"));
if (debug) startDebugPanel(provider, () => providerStarted);
renderChrome();
if (params.has("withdraw")) withdrawByCode();
else welcome();
