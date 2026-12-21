// Thin client for the FaceWag API, with retries for transient network errors.

export class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === "string" ? detail : JSON.stringify(detail));
    this.status = status;
    this.detail = detail;
  }
}

const RETRIES = 3;

async function request(method, path, body) {
  let lastError;
  for (let attempt = 0; attempt <= RETRIES; attempt++) {
    try {
      const res = await fetch(path, {
        method,
        headers: body === undefined ? {} : { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
        credentials: "same-origin",
      });
      if (res.status === 204) return null;
      const data = await res.json().catch(() => null);
      if (!res.ok) {
        const err = new ApiError(res.status, data?.detail ?? res.statusText);
        // 4xx are not transient: do not retry.
        if (res.status < 500) throw err;
        lastError = err;
      } else {
        return data;
      }
    } catch (e) {
      if (e instanceof ApiError && e.status < 500) throw e;
      lastError = e;
    }
    await new Promise((r) => setTimeout(r, 500 * 2 ** attempt));
  }
  throw lastError;
}

export class Api {
  constructor() {
    this.pid = null;
    this.withdrawalCode = null;
  }

  async createSession(payload) {
    const res = await request("POST", "/api/sessions", payload);
    this.pid = res.participant_id;
    this.withdrawalCode = res.withdrawal_code;
    return res;
  }

  withdrawByCode(code) {
    return request("POST", "/api/withdraw-by-code", { code });
  }

  #s(path) {
    return `/api/sessions/${this.pid}${path}`;
  }

  setLang(lang) {
    return this.pid ? request("POST", this.#s("/lang"), { lang }) : Promise.resolve();
  }
  consent(version) {
    return request("POST", this.#s("/consent"), { agreed: true, consent_version: version });
  }
  demographics(d) {
    return request("POST", this.#s("/demographics"), d);
  }
  screen(s) {
    return request("POST", this.#s("/screen"), s);
  }
  validation(v) {
    return request("POST", this.#s("/validations"), v);
  }
  stimuli() {
    return request("GET", this.#s("/stimuli"));
  }
  trial(tr) {
    return request("POST", this.#s("/trials"), tr);
  }
  openAnswers(a) {
    return request("POST", this.#s("/open-answers"), a);
  }
  complete() {
    return request("POST", this.#s("/complete"));
  }
  withdraw() {
    return request("POST", this.#s("/withdraw"));
  }
  event(type, data = null, trialIndex = null) {
    if (!this.pid) return Promise.resolve();
    // Events are best effort and must never break the experiment.
    return request("POST", this.#s("/events"), { type, data, trial_index: trialIndex }).catch(() => {});
  }
}
