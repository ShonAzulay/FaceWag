// Admin Lab (/admin): start accuracy runs, see their results, compare devices.
// For researchers, in Hebrew. Shares no state with the participant app.
//
//   #            dashboard
//   #new         setup for a new run
//   #run=<id>    results of one run
//   ?gaze=mouse  development: gaze follows the mouse; such runs are left out of the averages

import { measure } from "./lab-run.js";

const TOKEN_KEY = "facewag-lab-token"; // sessionStorage: forgotten when the tab closes
const NOTICE_KEY = "facewag-lab-notice"; // sessionStorage: shown once after a reload
const SETUP_KEY = "facewag-lab-setup-2"; // localStorage: last setup, for quick repeats. Renamed so a saved 5 x 4 grid does not hide the 3 x 3 default
const CARD_W_CM = 8.56; // credit card, 85.60 x 53.98 mm
const CARD_H_CM = 5.398;
const LIGHTING = { day: "אור יום", night: "לילה", lamp: "מנורה" };
// Limits between the error colours, in degrees. Fixed, so maps of different runs compare.
const HEAT_LIMITS = [1, 2, 3, 4, 5];

const app = document.getElementById("app");
const providerName = new URLSearchParams(location.search).get("gaze") === "mouse" ? "mouse" : "webgazer";
let running = false;

// ---------------------------------------------------------------- helpers

function build(el, attrs, children) {
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...children.flat(2).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

const h = (tag, attrs = {}, ...children) => build(document.createElement(tag), attrs, children);
const s = (tag, attrs = {}, ...children) => build(document.createElementNS("http://www.w3.org/2000/svg", tag), attrs, children);

// Numbers with units stay left-to-right inside Hebrew text.
const ltr = (text) => h("bdi", { dir: "ltr" }, text);
const num = (v, digits = 1) => (v === null ? "-" : v.toFixed(digits));
const percent = (v) => `${Math.round(v * 100)}%`;
// The server stores UTC; SQLite returns it without a time zone.
const when = (iso) => new Date(/(Z|[+-]\d\d:\d\d)$/.test(iso) ? iso : `${iso}Z`)
  .toLocaleString("he-IL", { dateStyle: "short", timeStyle: "short" });

class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === "string" ? detail : JSON.stringify(detail));
    this.status = status;
  }
}

async function api(path, body) {
  const headers = { Authorization: `Bearer ${sessionStorage.getItem(TOKEN_KEY) || ""}` };
  if (body) headers["Content-Type"] = "application/json";
  const res = await fetch(`/api/admin/${path}`, { method: body ? "POST" : "GET", headers, body: body && JSON.stringify(body) });
  if (!res.ok) throw new ApiError(res.status, (await res.json().catch(() => null))?.detail ?? res.statusText);
  return res;
}

function show(...children) {
  app.replaceChildren(...children);
  scrollTo(0, 0);
}

const errorBox = (text) => h("p", { class: "error", role: "alert" }, text);

function table(headers, rows) {
  return h("div", { class: "table-wrap" }, h("table", {},
    h("thead", {}, h("tr", {}, headers.map((x) => h("th", { scope: "col" }, x)))),
    h("tbody", {}, rows.map((cells) => h("tr", {}, cells.map((c) => h("td", {}, c)))))));
}

// ---------------------------------------------------------------- login

function login(error) {
  const input = h("input", { type: "password", id: "token", autocomplete: "current-password", dir: "ltr" });
  const onsubmit = (e) => {
    e.preventDefault();
    sessionStorage.setItem(TOKEN_KEY, input.value.trim());
    route();
  };
  show(h("form", { class: "card", onsubmit },
    h("h1", {}, "מעבדת דיוק"),
    h("label", { class: "label", for: "token" }, "קוד מנהל"),
    h("div", {}, input),
    error && errorBox(error),
    h("button", { class: "primary", type: "submit" }, "כניסה")));
  input.focus();
}

// ---------------------------------------------------------------- setup

function loadSetup() {
  try {
    return JSON.parse(localStorage.getItem(SETUP_KEY)) || {};
  } catch {
    return {};
  }
}

function browserName() {
  const known = [["Edge", /Edg\/(\d+)/], ["Firefox", /Firefox\/(\d+)/], ["Chrome", /Chrome\/(\d+)/], ["Safari", /Version\/(\d+)/]];
  for (const [name, re] of known) {
    const m = navigator.userAgent.match(re);
    if (m) return `${name} ${m[1]}`;
  }
  return "unknown";
}

function setup(devices, notice) {
  const saved = loadSetup();
  const field = (label, ...control) => h("div", { class: "field" }, h("div", { class: "label" }, label), ...control);
  const number = (name, value, min, max, step, label) =>
    h("input", { type: "number", name, value, min, max, step, required: true, dir: "ltr", "aria-label": label });
  const radios = (name, options, checked) => h("div", { class: "options" }, options.map(([value, label]) =>
    h("label", { class: "option" }, h("input", { type: "radio", name, value, checked: value === checked, required: true }), label)));

  const size = saved.screen_inches;
  const listed = ["14", "21", "27"].includes(String(size));
  const otherSize = h("input", {
    type: "number", name: "other_inches", min: 5, max: 100, step: 0.1, dir: "ltr",
    "aria-label": "גודל מסך אחר, באינץ׳", value: listed ? null : size,
  });
  const cardBox = h("div", { class: "card-outline" });
  const slider = h("input", { type: "range", min: 150, max: 700, dir: "ltr", "aria-label": "רוחב הכרטיס על המסך" });
  const scaleNote = h("p", { class: "hint" });
  const errors = h("div");
  const resolution = `${Math.round(screen.width * devicePixelRatio)} x ${Math.round(screen.height * devicePixelRatio)}`;

  const form = h("form", { class: "card" },
    h("h1", {}, "הרצה חדשה"),
    notice && errorBox(notice),
    field("שם המכשיר",
      h("input", { type: "text", name: "device", value: saved.device, maxlength: 64, required: true, list: "devices", "aria-label": "שם המכשיר" }),
      h("datalist", { id: "devices" }, devices.map((d) => h("option", { value: d })))),
    field("גודל המסך באינץ׳",
      radios("screen", [["14", "14"], ["21", "21"], ["27", "27"], ["other", "אחר"]], listed ? String(size) : size && "other"), otherSize),
    field("מרחק מהמסך בסנטימטרים", number("distance_cm", saved.distance_cm ?? 60, 25, 150, 1, "מרחק מהמסך")),
    field("תאורה", radios("lighting", Object.entries(LIGHTING), saved.lighting)),
    field("מספר מלבנים: לרוחב ולגובה", h("div", { class: "row" },
      number("grid_cols", saved.grid_cols ?? 3, 2, 12, 1, "מלבנים לרוחב"), number("grid_rows", saved.grid_rows ?? 3, 2, 12, 1, "מלבנים לגובה"))),
    field("חלון הדגימה לפני הלחיצה, באלפיות שנייה", number("window_ms", saved.window_ms ?? 500, 100, 3000, 50, "חלון הדגימה")),
    h("p", { class: "hint" }, "נרשמים לבד: רזולוציה ", ltr(resolution), ", הגדלת תצוגה ", ltr(percent(devicePixelRatio)), ", דפדפן ", ltr(browserName())),
    h("details", { open: Boolean(saved.card_px) },
      h("summary", {}, "בדיקת קנה המידה עם כרטיס אשראי (מומלץ פעם אחת לכל מסך)"),
      h("p", {}, "הצמד כרטיס למסך. אם המלבן לא בגודל הכרטיס, תקן עם הפס."),
      h("div", { class: "card-area", dir: "ltr" }, cardBox), slider, scaleNote,
      h("button", { class: "link", type: "button", onclick: () => { cardPx = null; sync(); } }, "חזרה לחישוב לפי גודל המסך")),
    errors,
    h("div", { class: "actions" }, h("a", { class: "link", href: "#" }, "לכל ההרצות"),
      h("button", { class: "primary big", type: "submit" }, "הפעלת המצלמה והתחלה")));
  const value = (name) => form.elements[name].value;

  // Card width on screen in CSS px, once the slider was used. It holds only
  // for the same screen and the same display scaling.
  let cardPx = saved.card_dpr === devicePixelRatio ? saved.card_px ?? null : null;
  const inches = () => Number(value("screen") === "other" ? otherSize.value : value("screen")) || null;
  const sync = () => {
    otherSize.hidden = value("screen") !== "other";
    const bySize = inches() && (Math.hypot(screen.width, screen.height) / (inches() * 2.54)) * CARD_W_CM;
    const width = cardPx ?? bySize ?? 320;
    slider.value = width;
    cardBox.style.width = `${width}px`;
    cardBox.style.height = `${(width * CARD_H_CM) / CARD_W_CM}px`;
    const diff = cardPx && bySize ? Math.round((cardPx / bySize - 1) * 100) : 0;
    scaleNote.textContent = !cardPx ? "קנה המידה מחושב לפי גודל המסך."
      : Math.abs(diff) <= 4 ? "החישוב ישתמש בכרטיס."
        : `הכרטיס שונה ב־${Math.abs(diff)}% מהחישוב לפי גודל המסך. בדוק שגודל המסך נכון. החישוב ישתמש בכרטיס.`;
  };
  form.addEventListener("input", (e) => {
    if (e.target === slider) cardPx = Number(slider.value);
    else if (["screen", "other_inches", "device"].includes(e.target.name)) cardPx = null;
    sync();
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const details = {
      device: value("device").trim(),
      screen_inches: inches(),
      distance_cm: Number(value("distance_cm")),
      lighting: value("lighting"),
      grid_cols: Number(value("grid_cols")),
      grid_rows: Number(value("grid_rows")),
      window_ms: Number(value("window_ms")),
    };
    if (!details.device || !details.screen_inches) return errors.replaceChildren(errorBox("חסר שם מכשיר או גודל מסך."));
    localStorage.setItem(SETUP_KEY, JSON.stringify({ ...details, card_px: cardPx, card_dpr: devicePixelRatio }));
    // Must come first: browsers allow full screen only right after a click.
    try {
      await document.documentElement.requestFullscreen();
    } catch {
      return errors.replaceChildren(errorBox("הדפדפן לא אישר מסך מלא, ובלעדיו אי אפשר למדוד."));
    }
    run(details, cardPx && cardPx / CARD_W_CM);
  });
  show(form);
  sync();
}

// ---------------------------------------------------------------- run

// Each run starts from a fresh page, which also releases the camera and the tracker.
function reloadAt(hash, notice) {
  running = false;
  if (notice) sessionStorage.setItem(NOTICE_KEY, notice);
  history.replaceState(null, "", `#${hash}`);
  location.reload();
}

document.addEventListener("fullscreenchange", () => {
  // Everything moves on screen, so the run cannot go on.
  if (running && !document.fullscreenElement) reloadAt("new", "ההרצה נעצרה כי יצאת ממסך מלא. היא לא נשמרה.");
});

async function run(details, cardPxPerCm) {
  running = true;
  document.body.classList.add("lab-running");
  const status = h("p", { class: "status", "aria-live": "polite" }, "המצלמה נדלקת. בפעם הראשונה זה לוקח כמה שניות.");
  show(h("section", { class: "card" }, h("h1", {}, "מצלמה"), h("div", { class: "camera-slot" }), status));
  await new Promise((r) => setTimeout(r, 500)); // let the window reach its full-screen size
  let measured;
  try {
    measured = await measure({
      providerName,
      // In full screen the viewport is the whole screen, in CSS px.
      pxPerCm: cardPxPerCm ?? Math.hypot(innerWidth, innerHeight) / (details.screen_inches * 2.54),
      cols: details.grid_cols,
      rows: details.grid_rows,
      windowMs: details.window_ms,
      setStatus: (text, ok) => {
        status.textContent = text;
        status.classList.toggle("ok", ok);
      },
    });
  } catch (e) {
    console.error(e);
    return reloadAt("new", `ההרצה נעצרה בגלל תקלה. בדוק שהדפדפן מורשה להשתמש במצלמה. (${e.name}: ${e.message})`);
  }
  running = false;
  document.body.classList.remove("lab-running");
  document.exitFullscreen().catch(() => {});
  const body = { ...details, ...measured, browser: browserName(), card_px_per_cm: cardPxPerCm };
  const save = async () => {
    show(h("section", { class: "card" }, h("p", {}, "שומר...")));
    try {
      const saved = await (await api("lab/runs", body)).json();
      reloadAt(`run=${saved.id}`);
    } catch (e) {
      console.error(e);
      show(h("section", { class: "card" }, errorBox(`השמירה נכשלה: ${e.message}`),
        h("button", { class: "primary", type: "button", onclick: save }, "ניסיון נוסף")));
    }
  };
  save();
}

// ---------------------------------------------------------------- results

const heatStep = (deg) => HEAT_LIMITS.filter((limit) => deg >= limit).length;

// `view` is "" for raw gaze or "corrected_" for gaze after the bias correction.
function heatmap(run, view) {
  const { viewport_width: W, viewport_height: H } = run;
  const unit = W / 100; // marks keep their size whatever the screen is
  const cells = [];
  const arrows = [];
  const labels = []; // drawn last, in the corner, so arrows do not hide them
  for (const p of run.points) {
    const [deg, cm, hit] = [p[`${view}error_deg`], p[`${view}error_cm`], p[`${view}hit`]];
    const lost = deg === null;
    const place = `שורה ${p.row + 1}, עמודה ${p.col + 1}`;
    const label = lost ? `${place}: לא נקלט מבט`
      : `${place}: ${num(deg)} מעלות, ${num(cm)} ס״מ, ${hit ? "בתוך המלבן" : "מחוץ למלבן"}`;
    cells.push(s("g", { class: lost ? "heat lost" : `heat heat-${heatStep(deg)}`, tabindex: 0, "aria-label": label },
      s("title", {}, label),
      s("rect", { x: p.target_x - p.width / 2, y: p.target_y - p.height / 2, width: p.width, height: p.height, rx: unit / 2 })));
    labels.push(s("text", {
      x: p.target_x - p.width / 2 + unit, y: p.target_y - p.height / 2 + unit * 2.3, "font-size": unit * 1.8,
      class: lost ? "lost" : heatStep(deg) > 2 ? "high" : null,
    }, lost ? "אין" : `${num(deg)}°`));
    if (lost) continue;
    const line = { x1: p.target_x, y1: p.target_y, x2: p[`${view}gaze_x`], y2: p[`${view}gaze_y`] };
    arrows.push(s("line", { ...line, class: "arrow-halo", "stroke-width": unit * 0.7 }),
      s("line", { ...line, class: "arrow", "stroke-width": unit * 0.3, "marker-end": "url(#tip)" }));
  }
  return s("svg", { viewBox: `0 0 ${W} ${H}`, class: "heatmap", role: "group", "aria-label": "מפת השגיאה על פני המסך" },
    s("defs", {}, s("marker", { id: "tip", viewBox: "0 0 8 8", refX: 6, refY: 4, markerWidth: 5, markerHeight: 5, orient: "auto" },
      s("path", { d: "M0 0 L8 4 L0 8 z", class: "arrow-tip" }))),
    cells, arrows, labels);
}

function heatLegend() {
  return h("div", { class: "legend" }, h("span", {}, "שגיאה במעלות:"),
    h("div", { class: "legend-steps", dir: "ltr" }, ["0-1", "1-2", "2-3", "3-4", "4-5", "5+"].map((l, i) =>
      h("span", {}, h("i", { class: `swatch heat-${i}` }), l))));
}

const FALLBACK_REASONS = {
  too_few_points: "במלבני התיקון לא נקלט מספיק מבט",
  degenerate: "נקודות המבט בשלב התיקון היו צמודות או על קו אחד",
  extreme: "התיקון שיצא קיצוני מדי ולא אמין",
};

// One number, or the same number before and after the correction.
function tile(label, values) {
  return h("div", { class: "stat" }, h("div", { class: "stat-label" }, label),
    h("div", { class: "stat-pair" }, values.map(([value, sub], i) => h("div", {},
      values.length > 1 && h("div", { class: "stat-when" }, i ? "אחרי תיקון" : "לפני תיקון"),
      h("div", { class: "stat-value" }, ltr(value)), h("div", { class: "stat-sub" }, sub)))));
}

function correctionNote(run) {
  if (!run.correction_status) return h("p", { class: "hint" }, "ההרצה הזאת נעשתה לפני שנוסף שלב התיקון.");
  if (run.correction_status !== "ok") {
    return errorBox(`התיקון לא הופעל: ${FALLBACK_REASONS[run.correction_status]}. לכן התוצאות לפני ואחרי זהות.`);
  }
  const [a, , , , e] = run.correction_coefficients;
  return h("p", { class: "hint" }, `התיקון חושב מ־${run.correction_n_valid} מתוך 9 מלבנים נפרדים. מתיחה לרוחב: `, ltr(`x${num(a, 2)}`),
    ", לגובה: ", ltr(`x${num(e, 2)}`), ". מעל 1 פירושו שהמבט הנמדד היה מכווץ.");
}

// The heatmap and the weakest place, for raw or corrected gaze.
function heatView(run, view) {
  const key = `${view}error_deg`;
  const worst = run.points.filter((p) => p[key] !== null).sort((a, b) => b[key] - a[key])[0];
  return [
    worst && h("p", {}, `המקום החלש ביותר: שורה ${worst.row + 1} מלמעלה, עמודה ${worst.col + 1} משמאל. השגיאה שם ${num(worst[key])} מעלות.`),
    heatmap(run, view),
  ].filter(Boolean);
}

function results(run) {
  const views = run.correction_status ? ["", "corrected_"] : [""];
  const lost = run.n_points - run.n_valid;
  const unit = (v, u) => (v === null ? "-" : `${num(v)}${u}`);
  const each = (make) => views.map((v) => make((key) => run[v + key], v));
  const heat = h("div", {}, heatView(run, views.at(-1)));
  const toggle = views.length > 1 && h("div", { class: "options", role: "radiogroup", "aria-label": "איזה מבט להציג במפה" },
    [["", "לפני תיקון"], ["corrected_", "אחרי תיקון"]].map(([value, label]) => h("label", { class: "option" },
      h("input", { type: "radio", name: "view", value, checked: value !== "", onchange: () => heat.replaceChildren(...heatView(run, value)) }), label)));
  const yes = (hit) => (hit ? "כן" : "לא");
  show(
    h("section", { class: "card wide" },
      h("h1", {}, `תוצאות: ${run.device}`),
      h("p", { class: "hint" }, when(run.created_at), " · ", ltr(`${run.screen_inches}"`), " · ", ltr(`${run.resolution_width} x ${run.resolution_height}`),
        " · ", ltr(run.browser), ` · מרחק ${run.distance_cm} ס״מ · ${LIGHTING[run.lighting]} · מלבנים: `, ltr(`${run.grid_cols} x ${run.grid_rows}`),
        run.gaze_provider === "mouse" && " · מצב עכבר"),
      h("div", { class: "stats" },
        tile("פגיעה בתוך המלבן", each((get, v) => [percent(get("hit_rate")), `${run.points.filter((p) => p[`${v}hit`]).length} מתוך ${run.n_points}`])),
        tile("שגיאה ממוצעת", each((get) => [unit(get("mean_error_deg"), "°"), `${num(get("mean_error_cm"))} ס״מ`])),
        tile("שגיאה חציונית", each((get) => [unit(get("median_error_deg"), "°"), `${num(get("median_error_cm"))} ס״מ`])),
        tile("גודל אזור נדרש", each((get) => [unit(get("aoi85_cm"), " cm"), "רדיוס ל־85% מהדגימות"]))),
      correctionNote(run),
      h("p", { class: "hint" }, `בדיקת 5 הנקודות, לפני תיקון: ${num(run.validation_deg)} מעלות · ${Math.round(run.sampling_hz)} דגימות בשנייה`,
        ` · קנה המידה ${run.px_per_cm_source === "card" ? "נמדד עם כרטיס" : "חושב מגודל המסך"}`),
      lost > 0 && errorBox(`לחיצות שבהן לא נקלט מבט: ${lost}. הן נספרות כהחטאה, אבל לא נכנסות לחישוב השגיאה.`)),
    h("section", { class: "card wide" },
      h("h2", {}, "איפה המדידה טובה ואיפה לא"),
      toggle, heat, heatLegend(),
      h("p", { class: "hint" }, "כל חץ יוצא ממרכז המלבן אל המקום שבו המערכת חשבה שהסתכלת. אם כל החצים פונים לאותו כיוון, יש הסטה קבועה."),
      h("details", {}, h("summary", {}, "כל הלחיצות בטבלה"),
        table(["סדר", "שורה", "עמודה משמאל", "שגיאה בפיקסלים", "ס״מ", "מעלות", "בתוך המלבן",
          ...(views.length > 1 ? ["מעלות אחרי תיקון", "בתוך המלבן אחרי תיקון"] : []), "דגימות"], run.points.map((p) =>
          [p.order_index + 1, p.row + 1, p.col + 1, num(p.error_px, 0), num(p.error_cm, 2), num(p.error_deg, 2), yes(p.hit),
            ...(views.length > 1 ? [num(p.corrected_error_deg, 2), yes(p.corrected_hit)] : []), p.n_samples].map(String))))),
    h("div", { class: "lab-head" }, h("a", { class: "link", href: "#" }, "לכל ההרצות"), h("a", { class: "primary", href: "#new" }, "הרצה נוספת")));
}

// ---------------------------------------------------------------- dashboard

const deviceName = (r) => [r.device, " ", ltr(`${r.screen_inches}"`)];

function stabilityTag(d) {
  if (d.stable) return h("span", { class: "tag ok" }, "✓ יציב");
  const more = d.runs_needed === 1 ? "עוד הרצה אחת" : `עוד ${d.runs_needed} הרצות`;
  return h("span", { class: "tag todo" }, `${d.n_runs < 3 ? "לפחות" : "בערך"} ${more}`);
}

// Mean error per device with its 95% confidence interval, on one shared axis.
function comparison(devices) {
  const top = Math.max(...devices.map((d) => d.mean_error_deg + (d.ci_half_width_deg ?? 0)));
  // Two very different runs can give a huge interval; it is cut at the axis end.
  const max = Math.min(Math.max(4, Math.ceil(top / 4) * 4), Math.max(12, Math.ceil(Math.max(...devices.map((d) => d.mean_error_deg)) / 4) * 4));
  const x = (deg) => `${(Math.min(Math.max(deg, 0), max) / max) * 100}%`;
  const ticks = [0, 1, 2, 3, 4].map((i) => (max * i) / 4);
  return h("div", { class: "compare" },
    devices.map((d) => {
      const ci = d.ci_half_width_deg;
      const text = `${num(d.mean_error_deg, 2)}°${ci === null ? "" : ` ± ${num(ci, 2)}`}`;
      return h("div", { class: "compare-row" },
        h("div", {}, deviceName(d)),
        h("div", { class: "compare-plot", dir: "ltr", title: text },
          ticks.map((t) => h("i", { class: "grid-line", style: `left:${x(t)}` })),
          ci !== null && h("i", { class: "ci", style: `left:${x(d.mean_error_deg - ci)};right:calc(100% - ${x(d.mean_error_deg + ci)})` }),
          h("i", { class: "mean", style: `left:${x(d.mean_error_deg)}` })),
        h("div", {}, ltr(text)));
    }),
    h("div", { class: "compare-row axis" }, h("div"),
      h("div", { class: "compare-plot", dir: "ltr" }, ticks.map((t) => h("span", { style: `left:${x(t)}` }, `${t}°`))), h("div")));
}

// Average effect of the bias correction per device. "←" reads right to left: before ← after.
function correctionSection(devices) {
  const rows = devices.filter((d) => d.correction);
  const change = (before, after) => [ltr(before), " ← ", ltr(after)];
  return h("section", { class: "card wide" },
    h("h2", {}, "השפעת התיקון"),
    !rows.length ? h("p", {}, "עוד אין הרצות עם שלב התיקון.") : [
      h("p", { class: "hint" }, "ממוצע על פני ההרצות שכללו את שלב התיקון. משמאל לחץ: אחרי התיקון."),
      table(["מכשיר", "הרצות", "שיפור בשגיאה", "רווח סמך 95%", "שגיאה ממוצעת", "פגיעה", "אזור נדרש (רדיוס)"], rows.map((d) => {
        const c = d.correction;
        return [
          deviceName(d), c.n_fallback ? `${c.n_runs}, מהן ${c.n_fallback} שבהן התיקון נפסל` : String(c.n_runs),
          ltr(`${num(c.improvement_deg, 2)}°`), c.ci_half_width_deg === null ? "-" : ltr(`± ${num(c.ci_half_width_deg, 2)}°`),
          change(`${num(c.mean_error_deg, 2)}°`, `${num(c.corrected_mean_error_deg, 2)}°`),
          change(percent(c.hit_rate), percent(c.corrected_hit_rate)),
          change(`${num(c.aoi85_cm)} cm`, `${num(c.corrected_aoi85_cm)} cm`),
        ];
      })),
      h("p", { class: "hint" }, "שיפור חיובי פירושו שהשגיאה קטנה. אם רווח הסמך גדול מהשיפור עצמו, עוד אי אפשר לדעת שהתיקון באמת עוזר. הרצה שבה התיקון נפסל נספרת כשיפור אפס."),
    ]);
}

async function download(name) {
  const url = URL.createObjectURL(await (await api(`export/${name}.csv`)).blob());
  h("a", { href: url, download: `facewag_${name}.csv` }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

function dashboard({ runs: allRuns, devices: allDevices, stable_within_deg: limit }) {
  const newRun = h("a", { class: "primary", href: "#new" }, "הרצה חדשה");
  if (!allRuns.length) return show(h("section", { class: "card" }, h("h1", {}, "מעבדת דיוק"), h("p", {}, "עוד אין הרצות."), newRun));
  const select = (label, values) => h("select", { "aria-label": label, onchange: () => draw() },
    h("option", { value: "" }, label), [...new Set(values)].map((v) => h("option", { value: v }, String(v))));
  const device = select("כל המכשירים", allRuns.map((r) => r.device).sort());
  const size = select("כל גודלי המסך", allRuns.map((r) => r.screen_inches).sort((a, b) => a - b));
  const body = h("div");
  const draw = () => {
    const match = (r) => (!device.value || r.device === device.value) && (!size.value || String(r.screen_inches) === size.value);
    const devices = allDevices.filter(match);
    const runs = allRuns.filter(match);
    body.replaceChildren(
      h("section", { class: "card wide" },
        h("h2", {}, "השוואת מכשירים"),
        !devices.length ? h("p", {}, "אין הרצות מצלמה שמתאימות לסינון.") : [
          h("p", { class: "hint" }, "שגיאה ממוצעת במעלות לפני תיקון, עם רווח סמך של 95%. נמוך יותר זה טוב יותר."),
          comparison(devices),
          table(["מכשיר", "הרצות", "שגיאה ממוצעת", "רווח סמך 95%", "ס״מ", "פגיעה", "אזור נדרש (רדיוס)", "כמה עוד צריך"], devices.map((d) => [
            deviceName(d), String(d.n_runs), ltr(`${num(d.mean_error_deg, 2)}°`),
            d.ci_half_width_deg === null ? "-" : ltr(`± ${num(d.ci_half_width_deg, 2)}°`),
            num(d.mean_error_cm, 2), percent(d.hit_rate), ltr(`${num(d.aoi85_cm)} cm`), stabilityTag(d),
          ])),
          h("p", { class: "hint" }, `הערכה נחשבת יציבה כשיש לפחות 3 הרצות ורווח הסמך הוא עד ${limit} מעלות לכל כיוון. היא מתארת רק את מי שנבדק. אחוז הפגיעה תלוי גם בגודל המלבנים.`),
        ]),
      correctionSection(devices),
      h("section", { class: "card wide" },
        h("h2", {}, `כל ההרצות (${runs.length})`),
        h("p", { class: "hint" }, "לחיצה על התאריך פותחת את התוצאות."),
        table(["מתי", "מכשיר", "רזולוציה", "דפדפן", "מרחק", "תאורה", "מלבנים", "פגיעה", "ממוצע", "חציון", "אזור נדרש", "אחרי תיקון"], runs.map((r) => [
          h("a", { href: `#run=${r.id}` }, when(r.created_at)), [...deviceName(r), r.gaze_provider === "mouse" && h("span", { class: "tag" }, "עכבר")].filter(Boolean),
          ltr(`${r.resolution_width} x ${r.resolution_height}`), ltr(r.browser), `${r.distance_cm} ס״מ`, LIGHTING[r.lighting],
          ltr(`${r.grid_cols} x ${r.grid_rows}`), percent(r.hit_rate), ltr(`${num(r.mean_error_deg)}° / ${num(r.mean_error_cm)} cm`),
          ltr(`${num(r.median_error_deg)}° / ${num(r.median_error_cm)} cm`), ltr(`${num(r.aoi85_cm)} cm`),
          !r.correction_status ? "-" : r.correction_status !== "ok" ? "נפסל" : ltr(`${num(r.corrected_mean_error_deg)}° / ${percent(r.corrected_hit_rate)}`),
        ]))));
  };
  show(
    h("div", { class: "lab-head" }, h("h1", {}, "מעבדת דיוק"), newRun),
    h("div", { class: "filters" }, device, size,
      h("button", { class: "link", type: "button", onclick: () => download("lab_runs") }, "הורדת ההרצות כ־CSV"),
      h("button", { class: "link", type: "button", onclick: () => download("lab_points") }, "הורדת הלחיצות כ־CSV")),
    body);
  draw();
}

// ---------------------------------------------------------------- routing

async function route() {
  if (running) return;
  const hash = location.hash.slice(1);
  try {
    if (hash.startsWith("run=")) return results(await (await api(`lab/runs/${Number(hash.slice(4))}`)).json());
    const data = await (await api("lab/runs")).json();
    if (hash !== "new") return dashboard(data);
    const notice = sessionStorage.getItem(NOTICE_KEY);
    sessionStorage.removeItem(NOTICE_KEY);
    setup([...new Set(data.runs.map((r) => r.device))], notice);
  } catch (e) {
    if (e.status === 401) return login(sessionStorage.getItem(TOKEN_KEY) && "הקוד שגוי.");
    if (e.status === 403) return login("השרת הופעל בלי קוד מנהל. צריך להגדיר FACEWAG_ADMIN_TOKEN ולהפעיל אותו מחדש.");
    console.error(e);
    show(h("section", { class: "card" }, errorBox(`הטעינה נכשלה: ${e.message}`), h("a", { class: "link", href: "#" }, "לכל ההרצות")));
  }
}

document.getElementById("topbar").append(
  h("a", { class: "brand", href: "#" }, "FaceWag"),
  h("span", { class: "hint" }, "מעבדת דיוק, לא חלק מהניסוי"),
  ...(providerName === "mouse" ? [h("div", { class: "banner" }, "מצב עכבר: המבט מדומה, וההרצות לא נכנסות לממוצעים.")] : []));
addEventListener("hashchange", route);
route();
