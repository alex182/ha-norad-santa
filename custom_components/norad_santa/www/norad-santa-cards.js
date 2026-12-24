/*
 * NORAD Tracks Santa – dashboard cards.
 * Loaded automatically by the norad_santa integration. No build step, no dependencies.
 *
 *   type: custom:norad-santa-card        Night-sky scene with the sleigh, status and stats
 *   type: custom:norad-santa-gifts-card  Live, ticking presents counter
 *   type: custom:norad-santa-eta-card    Countdown to Santa reaching the stop nearest you
 *
 * Entities are found automatically from the integration. Override any of them with
 * `entities: { status: sensor.x, presents: sensor.y, ... }`.
 */

const VERSION = "1.1.0";
const PLATFORM = "norad_santa";

// translation_key in the integration -> short name used here
const KEYS = {
  status: "status",
  presents: "presents_delivered",
  last: "last_stop",
  next: "next_stop",
  nextArrival: "next_stop_arrival",
  remaining: "time_to_next_stop",
  visited: "stops_visited",
  distance: "distance_from_home",
  speed: "speed",
  eta: "arrival_estimate",
  prep: "preparations",
  flying: "in_flight",
  tracker: "santa",
};

const DEFAULT_IDS = {
  status: "sensor.santa_status",
  presents: "sensor.santa_presents_delivered",
  last: "sensor.santa_last_stop",
  next: "sensor.santa_next_stop",
  nextArrival: "sensor.santa_next_stop_arrival",
  remaining: "sensor.santa_time_to_next_stop",
  visited: "sensor.santa_stops_visited",
  distance: "sensor.santa_distance_from_home",
  speed: "sensor.santa_speed",
  eta: "sensor.santa_estimated_arrival_near_home",
  prep: "sensor.santa_north_pole_update",
  flying: "binary_sensor.santa_in_flight",
  tracker: "device_tracker.santa",
};

const STATUS_TEXT = {
  notstarted: "Getting ready at the North Pole",
  preparing: "Preparing for takeoff",
  flying: "Delivering presents",
  stopped: "Back at the North Pole",
};

const REDUCED_MOTION =
  typeof window !== "undefined" &&
  window.matchMedia &&
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---------------------------------------------------------------- helpers

function resolveEntities(hass, overrides = {}) {
  const found = {};
  const reg = hass && hass.entities ? hass.entities : {};
  const byKey = {};
  for (const [short, tk] of Object.entries(KEYS)) byKey[tk] = short;
  for (const entry of Object.values(reg)) {
    if (entry.platform !== PLATFORM) continue;
    const short = byKey[entry.translation_key];
    if (short && !found[short]) found[short] = entry.entity_id;
  }
  const out = {};
  for (const short of Object.keys(KEYS)) {
    out[short] = overrides[short] || found[short] || DEFAULT_IDS[short];
  }
  return out;
}

function st(hass, id) {
  const s = hass && id ? hass.states[id] : undefined;
  if (!s || s.state === "unavailable" || s.state === "unknown") return undefined;
  return s;
}

function lang(hass) {
  return (hass && hass.locale && hass.locale.language) || (hass && hass.language) || undefined;
}

function fmtInt(hass, n) {
  return new Intl.NumberFormat(lang(hass), { maximumFractionDigits: 0 }).format(n);
}

function fmtTime(hass, date) {
  return new Intl.DateTimeFormat(lang(hass), { hour: "numeric", minute: "2-digit" }).format(date);
}

function fmtDateTime(hass, date) {
  return new Intl.DateTimeFormat(lang(hass), {
    weekday: "short",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function countdown(ms) {
  if (ms <= 0) return "0s";
  const s = Math.floor(ms / 1000);
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  if (d) return `${d}d ${h}h ${m}m`;
  if (h) return `${h}h ${String(m).padStart(2, "0")}m ${String(sec).padStart(2, "0")}s`;
  if (m) return `${m}m ${String(sec).padStart(2, "0")}s`;
  return `${sec}s`;
}

function statusText(hass, stateObj) {
  if (!stateObj) return "Waiting for NORAD…";
  if (hass.formatEntityState) {
    const t = hass.formatEntityState(stateObj);
    if (t && t !== stateObj.state) return t;
  }
  return STATUS_TEXT[stateObj.state] || stateObj.state;
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
  );
}

/** Presents shown right now: last value + rate × time since it was computed. */
function livePresents(stateObj) {
  if (!stateObj) return undefined;
  const base = Number(stateObj.state);
  if (!Number.isFinite(base)) return undefined;
  const rate = Number(stateObj.attributes.presents_per_second) || 0;
  const asOf = Date.parse(stateObj.attributes.as_of || stateObj.last_updated);
  const dt = Number.isFinite(asOf) ? Math.max(0, (Date.now() - asOf) / 1000) : 0;
  return base + rate * Math.min(dt, 120); // never run more than 2 min ahead of HA
}

// ---------------------------------------------------------------- artwork
// All original vector art.

const STARS = (() => {
  // deterministic pseudo-random stars
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  let out = "";
  for (let i = 0; i < 46; i++) {
    const x = (rnd() * 400).toFixed(1);
    const y = (rnd() * 120).toFixed(1);
    const r = (0.4 + rnd() * 1.1).toFixed(2);
    const d = (1.5 + rnd() * 3).toFixed(2);
    out += `<circle class="star" cx="${x}" cy="${y}" r="${r}" style="animation-delay:-${d}s;animation-duration:${d}s"/>`;
  }
  return out;
})();

const REINDEER = (lead) => `
  <g class="deer">
    <path class="leg" d="M7 3 l6 4 M5 3 l4 7 M-7 3 l-7 2 M-5 3 l-5 6"/>
    <ellipse cx="0" cy="0" rx="11" ry="5"/>
    <path d="M7 -2 L12 -9 L16 -8.5 L11 1 Z"/>
    <ellipse cx="16" cy="-9.5" rx="4.4" ry="2.6"/>
    <path class="antler" d="M13 -11.5 l-2 -6 m1 3 l-3.2 -1 M15.4 -11.6 l1.2 -6 m-0.6 3 l3 -1.4"/>
    <path d="M-10.5 -1.5 l-3 -2.5 l1 3.5 Z"/>
    ${lead ? '<circle class="nose" cx="20.3" cy="-9.4" r="1.5"/>' : ""}
  </g>`;

const SLEIGH = `
  <g class="sleigh-art">
    <path class="trail" d="M-70 -2 Q-40 -12 -8 -6" />
    <path class="rein" d="M27 -15 Q55 -22 78 -6 M27 -15 Q75 -20 110 -7"/>
    <g transform="translate(80 -4)">${REINDEER(false)}</g>
    <g transform="translate(112 -6)">${REINDEER(true)}</g>
    <circle class="sack" cx="7" cy="-17" r="6.5"/>
    <path class="sack-tie" d="M4 -22.5 q3 -3 6 0"/>
    <circle class="santa-body" cx="20" cy="-15" r="6.5"/>
    <circle class="skin" cx="21" cy="-23.5" r="3.4"/>
    <path class="beard" d="M18 -22.5 q3 6 6.6 0 q-3 2 -6.6 0 Z"/>
    <path class="santa-body" d="M17.6 -25.6 L24.6 -25.6 L28.5 -31 Z"/>
    <path class="fur" d="M17.2 -25.8 h7.8" />
    <circle class="fur-fill" cx="28.7" cy="-31" r="1.4"/>
    <path class="sleigh-body" d="M-2 -2 Q-6 -16 3 -18 L6 -11 L30 -11 Q32 -20 40 -19 Q44 -7 35 -1 Z"/>
    <path class="trim" d="M1 -12 L31 -12"/>
    <path class="runner" d="M-6 6 L36 6 Q45 6 44 -1 M4 -1 L4 6 M28 -1 L28 6"/>
  </g>`;

const SCENE = `
<svg class="scene" viewBox="0 0 400 200" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#050b24"/>
      <stop offset="0.55" stop-color="#132a5e"/>
      <stop offset="1" stop-color="#2e5291"/>
    </linearGradient>
    <radialGradient id="moonglow">
      <stop offset="0" stop-color="#fff6cf" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#fff6cf" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="aurora" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#3cf2a5" stop-opacity="0"/>
      <stop offset="0.4" stop-color="#3cf2a5" stop-opacity="0.35"/>
      <stop offset="0.7" stop-color="#7a6cff" stop-opacity="0.25"/>
      <stop offset="1" stop-color="#7a6cff" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect width="400" height="200" fill="url(#sky)"/>
  <path class="aurora" d="M-20 60 C 80 10, 160 90, 260 30 S 380 40, 430 10 L430 40 C 360 70, 300 60, 250 70 S 90 50, -20 95 Z" fill="url(#aurora)"/>
  ${STARS}
  <circle cx="318" cy="52" r="58" fill="url(#moonglow)"/>
  <circle cx="318" cy="52" r="27" fill="#fdf1c2"/>
  <circle cx="309" cy="45" r="4" fill="#efdca0"/><circle cx="326" cy="61" r="5.5" fill="#efdca0"/><circle cx="330" cy="42" r="2.5" fill="#efdca0"/>

  <g class="flight"${REDUCED_MOTION ? ' transform="translate(170 85)"' : ""}>
    ${REDUCED_MOTION ? "" : '<animateMotion dur="16s" repeatCount="indefinite" path="M -170 120 C 40 40, 210 150, 560 40"/>'}
    <g class="bob">${SLEIGH}</g>
  </g>


  <path d="M0 150 Q60 128 120 146 T240 140 T400 134 L400 200 L0 200 Z" fill="#1d3a6e"/>
  <path d="M0 166 Q80 146 170 162 T400 156 L400 200 L0 200 Z" fill="#dfe9f7"/>
  <g class="town">
    <g transform="translate(86 152)">
      <rect x="0" y="0" width="26" height="18" fill="#26385e"/>
      <path d="M-3 1 L13 -12 L29 1 Z" fill="#f4f8ff"/>
      <rect x="18" y="-13" width="5" height="9" fill="#26385e"/>
      <rect x="5" y="6" width="6" height="6" class="win"/><rect x="15" y="6" width="6" height="6" class="win"/>
    </g>
    <g transform="translate(318 146)">
      <rect x="0" y="0" width="34" height="22" fill="#2a3f68"/>
      <path d="M-4 1 L17 -15 L38 1 Z" fill="#f4f8ff"/>
      <rect x="25" y="-15" width="6" height="10" fill="#2a3f68"/>
      <path class="smoke" d="M28 -18 q-4 -5 0 -9 q4 -4 0 -9" />
      <rect x="6" y="7" width="8" height="8" class="win"/><rect x="20" y="7" width="8" height="8" class="win"/>
    </g>
    <g transform="translate(370 160)" fill="#16305a">
      <path d="M0 0 L10 -26 L20 0 Z"/><path d="M2 -9 L10 -32 L18 -9 Z"/><rect x="8" y="0" width="4" height="5"/>
    </g>
    <g transform="translate(176 166)" fill="#16305a">
      <path d="M0 0 L8 -20 L16 0 Z"/><path d="M2 -7 L8 -25 L14 -7 Z"/>
    </g>
  </g>
  <g class="parked" transform="translate(206 160) scale(0.72)">${SLEIGH}</g>
  <g class="snow">
    ${Array.from({ length: 28 }, (_, i) => {
      const x = (i * 53) % 400;
      const d = 6 + ((i * 7) % 9);
      const r = 0.8 + ((i * 3) % 4) * 0.35;
      return `<circle cx="${x}" cy="-6" r="${r}" style="animation-duration:${d}s;animation-delay:-${(i * 1.37) % d}s"/>`;
    }).join("")}
  </g>
</svg>`;

const GIFT_SVG = `
<svg viewBox="0 0 64 64" class="gift" aria-hidden="true">
  <rect x="8" y="26" width="48" height="32" rx="3" fill="#d63b3b"/>
  <rect x="5" y="18" width="54" height="12" rx="3" fill="#ee5050"/>
  <rect x="28" y="18" width="8" height="40" fill="#f6c945"/>
  <rect x="5" y="22" width="54" height="4" fill="#d9ac2a" opacity="0.5"/>
  <path d="M32 18 C 22 4, 10 10, 18 17 Z M32 18 C 42 4, 54 10, 46 17 Z" fill="#f6c945"/>
  <circle cx="32" cy="18" r="3.5" fill="#e0b22f"/>
</svg>`;

const HOUSE_SVG = `
<svg viewBox="0 0 160 100" class="house" aria-hidden="true">
  <defs>
    <linearGradient id="eta-sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#0a1736"/><stop offset="1" stop-color="#284b86"/>
    </linearGradient>
  </defs>
  <rect width="160" height="100" fill="url(#eta-sky)"/>
  <circle cx="22" cy="18" r="1" fill="#fff"/><circle cx="60" cy="10" r="0.8" fill="#fff"/>
  <circle cx="138" cy="22" r="1.1" fill="#fff"/><circle cx="104" cy="8" r="0.7" fill="#fff"/>
  <circle cx="130" cy="20" r="9" fill="#fdf1c2"/>
  <path d="M0 80 Q80 70 160 80 L160 100 L0 100 Z" fill="#e8f0fb"/>
  <rect x="50" y="52" width="60" height="32" fill="#a0442e"/>
  <path d="M44 54 L80 26 L116 54 Z" fill="#6b2a1e"/>
  <path d="M44 54 L80 26 L116 54 L112 54 L80 30 L48 54 Z" fill="#f4f8ff"/>
  <rect x="92" y="28" width="9" height="18" fill="#7a3324"/>
  <rect x="90" y="26" width="13" height="4" fill="#f4f8ff"/>
  <path class="smoke" d="M96 22 q-5 -5 0 -9 q5 -4 0 -9" />
  <rect x="58" y="60" width="13" height="11" fill="#ffd66b"/><path d="M64.5 60 v11 M58 65.5 h13" stroke="#a0442e" stroke-width="1.4"/>
  <rect x="88" y="62" width="12" height="22" fill="#5a2418"/><circle cx="97" cy="74" r="1" fill="#f6c945"/>
  <g transform="translate(128 84)">
    <path d="M0 0 L9 -24 L18 0 Z" fill="#1f6b45"/><path d="M2 -9 L9 -30 L16 -9 Z" fill="#27824f"/>
    <circle cx="6" cy="-6" r="1.4" fill="#f6c945"/><circle cx="12" cy="-12" r="1.4" fill="#ff6b6b"/><circle cx="8" cy="-19" r="1.3" fill="#7ad0ff"/>
    <path d="M9 -33 l1.2 2.6 2.8 0.3 -2.1 1.9 0.6 2.8 -2.5 -1.4 -2.5 1.4 0.6 -2.8 -2.1 -1.9 2.8 -0.3 Z" fill="#f6c945"/>
  </g>
  <g class="tiny-sleigh" transform="translate(16 30) scale(0.32)">${SLEIGH}</g>
</svg>`;

const BASE_CSS = `
  :host { display: block; }
  ha-card { overflow: hidden; height: 100%; box-sizing: border-box; }
  .muted { color: var(--secondary-text-color); }
  .row { display: flex; align-items: center; gap: 8px; }
  .label { font-size: 0.8rem; color: var(--secondary-text-color); text-transform: uppercase; letter-spacing: 0.04em; }
  .value { font-size: 1.05rem; font-weight: 500; color: var(--primary-text-color); }
  .smoke { fill: none; stroke: #ffffff; stroke-opacity: 0.55; stroke-width: 2; stroke-linecap: round; }
  .deer { fill: #8b5a3c; }
  .deer .leg, .deer .antler { fill: none; stroke: #6d4329; stroke-width: 1.8; stroke-linecap: round; }
  .deer .antler { stroke: #d9b48a; stroke-width: 1.3; }
  .nose { fill: #ff3b3b; filter: drop-shadow(0 0 2px #ff6b6b); }
  .rein { fill: none; stroke: #f2c14e; stroke-width: 0.8; }
  .trail { fill: none; stroke: #fff2a8; stroke-width: 1.6; stroke-dasharray: 2 4; stroke-linecap: round; opacity: 0.8; }
  .sack { fill: #7b5230; } .sack-tie { fill: none; stroke: #f2c14e; stroke-width: 1.2; }
  .santa-body { fill: #d62f2f; } .skin { fill: #f5c9a8; } .beard, .fur-fill { fill: #ffffff; }
  .fur { stroke: #ffffff; stroke-width: 2.2; stroke-linecap: round; }
  .sleigh-body { fill: #b3202a; } .trim { stroke: #f2c14e; stroke-width: 1.4; }
  .runner { fill: none; stroke: #f2c14e; stroke-width: 2; stroke-linecap: round; }
`;

// ---------------------------------------------------------------- base class

class SantaBase extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    this._built = false;
  }

  set hass(hass) {
    this._hass = hass;
    this._ids = resolveEntities(hass, (this._config && this._config.entities) || {});
    if (!this._built) {
      this.attachShadow({ mode: "open" });
      this._build();
      this._built = true;
    }
    this._update();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    this._timer = setInterval(() => this._hass && this._tick(), this._tickMs || 1000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
  }

  _tick() {
    this._update();
  }

  _s(key) {
    return st(this._hass, this._ids[key]);
  }

  _openMoreInfo(key) {
    const entityId = this._ids[key];
    if (!entityId) return;
    this.dispatchEvent(
      new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true })
    );
  }
}

// ---------------------------------------------------------------- hero card

class NoradSantaCard extends SantaBase {
  static getStubConfig() {
    return {};
  }

  getCardSize() {
    return 7;
  }

  getGridOptions() {
    return { columns: 12, rows: "auto", min_columns: 6 };
  }

  _build() {
    const title = this._config.title;
    this.shadowRoot.innerHTML = `
      <style>
        ${BASE_CSS}
        .hero { position: relative; aspect-ratio: 2 / 1; min-height: 160px; background: #0a1736; cursor: pointer; }
        .scene { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
        .star { fill: #fff; animation: twinkle ease-in-out infinite alternate; }
        @keyframes twinkle { from { opacity: 0.25 } to { opacity: 1 } }
        .win { fill: #ffd66b; }
        .aurora { opacity: 0.9; animation: aurora 12s ease-in-out infinite alternate; transform-origin: center; }
        @keyframes aurora { from { transform: translateX(-12px) scaleY(0.9) } to { transform: translateX(12px) scaleY(1.1) } }
        .snow circle { fill: #fff; opacity: 0.85; animation: fall linear infinite; }
        @keyframes fall { from { transform: translate(0, 0) } to { transform: translate(-18px, 215px) } }
        .bob { animation: bob 1.6s ease-in-out infinite alternate; }
        @keyframes bob { from { transform: translateY(-2px) } to { transform: translateY(3px) } }
        .flight, .parked { display: none; }
        .hero[data-status="flying"] .flight { display: inline; }
        .hero[data-status="preparing"] .parked,
        .hero[data-status="notstarted"] .parked,
        .hero[data-status="stopped"] .parked { display: inline; }
        .hero[data-status="preparing"] .parked .trail,
        .hero[data-status="notstarted"] .parked .trail,
        .hero[data-status="stopped"] .parked .trail { display: none; }
        .overlay { position: absolute; left: 14px; right: 14px; top: 12px; display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
        .chip { background: rgba(5, 11, 36, 0.6); color: #fff; padding: 4px 10px; border-radius: 999px; font-size: 0.85rem; font-weight: 500; backdrop-filter: blur(4px); display: inline-flex; align-items: center; gap: 6px; }
        .dot { width: 8px; height: 8px; border-radius: 50%; background: #9aa7c7; }
        .hero[data-status="flying"] .dot { background: #4ade80; box-shadow: 0 0 6px #4ade80; animation: pulse 1.4s ease-in-out infinite; }
        .hero[data-status="preparing"] .dot { background: #fbbf24; }
        @keyframes pulse { 50% { opacity: 0.35 } }
        .title { color: #fff; font-size: 1.2rem; font-weight: 600; text-shadow: 0 1px 4px rgba(0,0,0,0.6); }
        .big .num { font-size: clamp(1.6rem, 6vw, 2.3rem); font-weight: 700; font-variant-numeric: tabular-nums; line-height: 1.1; color: var(--primary-text-color); }
        .body { padding: 14px 16px 16px; display: grid; gap: 12px; }
        .route { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 10px; }
        .route .to { text-align: right; }
        .arrow { color: var(--primary-color); font-size: 1.4rem; }
        .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(96px, 1fr)); gap: 10px; }
        .stat { background: var(--secondary-background-color, rgba(127,127,127,0.08)); border-radius: 10px; padding: 8px 10px; }
        .bar { height: 8px; border-radius: 4px; background: var(--divider-color, rgba(127,127,127,0.25)); overflow: hidden; }
        .bar > div { height: 100%; width: 0; background: linear-gradient(90deg, #d62f2f, #f2c14e); border-radius: 4px; transition: width 0.8s ease; }
        .message { font-style: italic; }
        [hidden] { display: none !important; }
        @media (prefers-reduced-motion: reduce) {
          .star, .aurora, .snow circle, .bob, .dot { animation: none !important; }
        }
      </style>
      <ha-card>
        <div class="hero" data-status="">
          ${SCENE}
          <div class="overlay">
            <span class="title">${esc(title || "")}</span>
            <span class="chip"><span class="dot"></span><span id="status"></span></span>
          </div>
        </div>
        <div class="body">
          <div class="big">
            <div class="num" id="presents">—</div>
            <div class="label">presents delivered</div>
          </div>
          <div class="route" id="route">
            <div><div class="label">Last stop</div><div class="value" id="last">—</div></div>
            <div class="arrow">➜</div>
            <div class="to"><div class="label">Next stop</div><div class="value" id="next">—</div></div>
          </div>
          <div class="message muted" id="message" hidden></div>
          <div class="stats">
            <div class="stat" id="stat-countdown"><div class="label" id="countdown-label">Next stop in</div><div class="value" id="countdown">—</div></div>
            <div class="stat"><div class="label">From you</div><div class="value" id="distance">—</div></div>
            <div class="stat" id="stat-speed"><div class="label">Speed</div><div class="value" id="speed">—</div></div>
          </div>
          <div>
            <div class="row" style="justify-content:space-between"><span class="label">Stops visited</span><span class="muted" id="visited-text">—</span></div>
            <div class="bar"><div id="bar"></div></div>
          </div>
        </div>
      </ha-card>`;
    const $ = (id) => this.shadowRoot.getElementById(id);
    this._el = {
      hero: this.shadowRoot.querySelector(".hero"),
      status: $("status"), presents: $("presents"), last: $("last"), next: $("next"),
      route: $("route"), message: $("message"), countdown: $("countdown"),
      countdownLabel: $("countdown-label"), distance: $("distance"), speed: $("speed"),
      statSpeed: $("stat-speed"), visited: $("visited-text"), bar: $("bar"),
    };
    this._el.hero.addEventListener("click", () => this._openMoreInfo("tracker"));
    this._tickMs = 200;
  }

  _update() {
    const h = this._hass;
    const e = this._el;
    const status = this._s("status");
    const code = status ? status.state : "";
    e.hero.dataset.status = code;
    e.status.textContent = statusText(h, status);

    const p = livePresents(this._s("presents"));
    e.presents.textContent = p === undefined ? "—" : fmtInt(h, Math.floor(p));

    const last = this._s("last");
    const next = this._s("next");
    const flying = code === "flying";
    e.route.hidden = !flying;
    e.last.textContent = last ? last.state : "—";
    e.next.textContent = next ? next.state : "—";

    const prep = this._s("prep");
    let message = "";
    if (code === "preparing" && prep) message = prep.state;
    else if (code === "stopped") message = "Santa's sleigh is empty and the reindeer are resting. Merry Christmas!";
    e.message.hidden = !message;
    e.message.textContent = message;

    // countdown: next stop while flying, takeoff before
    const takeoff = status && status.attributes.takeoff ? Date.parse(status.attributes.takeoff) : NaN;
    if (flying) {
      e.countdownLabel.textContent = "Next stop in";
      const arr = this._s("nextArrival");
      const t = arr ? Date.parse(arr.state) : NaN;
      e.countdown.textContent = Number.isFinite(t) ? countdown(t - Date.now()) : "—";
    } else if (Number.isFinite(takeoff) && takeoff > Date.now()) {
      e.countdownLabel.textContent = "Takeoff in";
      e.countdown.textContent = countdown(takeoff - Date.now());
    } else {
      e.countdownLabel.textContent = code === "stopped" ? "Landed" : "Takeoff";
      const landing = status && status.attributes.landing ? Date.parse(status.attributes.landing) : NaN;
      const when = code === "stopped" ? landing : takeoff;
      e.countdown.textContent = Number.isFinite(when) ? fmtDateTime(h, new Date(when)) : "—";
    }

    const dist = this._s("distance");
    e.distance.textContent = dist
      ? `${fmtInt(h, Number(dist.state))} ${dist.attributes.unit_of_measurement || "km"}`
      : "—";
    const speed = this._s("speed");
    e.statSpeed.hidden = !flying;
    e.speed.textContent = speed
      ? `${fmtInt(h, Number(speed.state))} ${speed.attributes.unit_of_measurement || "km/h"}`
      : "—";

    const visited = this._s("visited");
    const total = visited ? Number(visited.attributes.total_gift_stops) : 0;
    const done = visited ? Number(visited.state) : 0;
    e.visited.textContent = total ? `${fmtInt(h, done)} of ${fmtInt(h, total)}` : "—";
    e.bar.style.width = total ? `${Math.min(100, (done / total) * 100)}%` : "0";
  }
}

// ---------------------------------------------------------------- gifts card

class NoradSantaGiftsCard extends SantaBase {
  static getStubConfig() {
    return {};
  }

  getCardSize() {
    return 2;
  }

  getGridOptions() {
    return { columns: 6, rows: 2, min_columns: 4 };
  }

  _build() {
    this.shadowRoot.innerHTML = `
      <style>
        ${BASE_CSS}
        ha-card { display: flex; align-items: center; gap: 14px; padding: 14px 16px; cursor: pointer;
          background: linear-gradient(135deg, rgba(214,47,47,0.14), rgba(242,193,78,0.12)), var(--ha-card-background, var(--card-background-color)); }
        .gift { width: 58px; height: 58px; flex: none; }
        .flying .gift { animation: wiggle 1.8s ease-in-out infinite; transform-origin: 50% 90%; }
        @keyframes wiggle { 0%,100% { transform: rotate(0) } 25% { transform: rotate(-5deg) } 75% { transform: rotate(5deg) } }
        .num { font-size: clamp(1.3rem, 4vw, 1.9rem); font-weight: 700; font-variant-numeric: tabular-nums; color: var(--primary-text-color); line-height: 1.15; }
        @media (prefers-reduced-motion: reduce) { .flying .gift { animation: none; } }
      </style>
      <ha-card>
        ${GIFT_SVG}
        <div>
          <div class="label">${esc(this._config.title || "Presents delivered")}</div>
          <div class="num" id="num">—</div>
          <div class="muted" id="rate"></div>
        </div>
      </ha-card>`;
    this._card = this.shadowRoot.querySelector("ha-card");
    this._num = this.shadowRoot.getElementById("num");
    this._rate = this.shadowRoot.getElementById("rate");
    this._card.addEventListener("click", () => this._openMoreInfo("presents"));
    this._tickMs = 100;
  }

  _update() {
    const s = this._s("presents");
    const status = this._s("status");
    const p = livePresents(s);
    this._num.textContent = p === undefined ? "—" : fmtInt(this._hass, Math.floor(p));
    const rate = s ? Number(s.attributes.presents_per_second) || 0 : 0;
    const flying = status && status.state === "flying";
    this._card.classList.toggle("flying", !!flying && !REDUCED_MOTION);
    this._rate.textContent = flying && rate
      ? `${fmtInt(this._hass, rate)} every second`
      : status && status.state === "stopped"
        ? "All delivered!"
        : "Starts at takeoff";
  }
}

// ---------------------------------------------------------------- ETA card

class NoradSantaEtaCard extends SantaBase {
  static getStubConfig() {
    return {};
  }

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 6, rows: "auto", min_columns: 4 };
  }

  _build() {
    this.shadowRoot.innerHTML = `
      <style>
        ${BASE_CSS}
        ha-card { cursor: pointer; }
        .house { display: block; width: 100%; height: auto; aspect-ratio: 16 / 10; }
        .tiny-sleigh { display: none; }
        .flying .tiny-sleigh { display: inline; }
        .body { padding: 12px 16px 16px; }
        .num { font-size: clamp(1.4rem, 4.5vw, 2rem); font-weight: 700; font-variant-numeric: tabular-nums; color: var(--primary-text-color); line-height: 1.2; }
      </style>
      <ha-card>
        ${HOUSE_SVG}
        <div class="body">
          <div class="label" id="label">Santa reaches your area in</div>
          <div class="num" id="num">—</div>
          <div class="muted" id="sub"></div>
        </div>
      </ha-card>`;
    const $ = (id) => this.shadowRoot.getElementById(id);
    this._card = this.shadowRoot.querySelector("ha-card");
    this._label = $("label");
    this._num = $("num");
    this._sub = $("sub");
    this._card.addEventListener("click", () => this._openMoreInfo("eta"));
  }

  _update() {
    const h = this._hass;
    const eta = this._s("eta");
    const status = this._s("status");
    this._card.classList.toggle("flying", !!status && status.state === "flying");
    if (!eta) {
      this._label.textContent = "Santa reaches your area";
      this._num.textContent = "—";
      this._sub.textContent = "Waiting for the route from NORAD";
      return;
    }
    const t = Date.parse(eta.state);
    const stop = eta.attributes.nearest_stop;
    const km = eta.attributes.nearest_stop_distance_km;
    const near = stop ? `${stop}${km != null ? ` · ${fmtInt(h, km)} km from you` : ""}` : "";
    if (t > Date.now()) {
      this._label.textContent = "Santa reaches your area in";
      this._num.textContent = countdown(t - Date.now());
      this._sub.textContent = `${near}${near ? " · " : ""}around ${fmtTime(h, new Date(t))}`;
    } else {
      this._label.textContent = "Santa has visited your area";
      this._num.textContent = "Check under the tree!";
      this._sub.textContent = `${near}${near ? " · " : ""}at ${fmtTime(h, new Date(t))}`;
    }
  }
}

// ---------------------------------------------------------------- register

const CARDS = [
  ["norad-santa-card", NoradSantaCard, "Santa tracker", "Night-sky scene with Santa's sleigh, status, route and stats."],
  ["norad-santa-gifts-card", NoradSantaGiftsCard, "Santa presents counter", "Live, ticking count of presents delivered."],
  ["norad-santa-eta-card", NoradSantaEtaCard, "Santa arrival near you", "Countdown to Santa reaching the stop nearest your home."],
];

window.customCards = window.customCards || [];
for (const [tag, cls, name, description] of CARDS) {
  if (!customElements.get(tag)) customElements.define(tag, cls);
  if (!window.customCards.some((c) => c.type === tag)) {
    window.customCards.push({ type: tag, name, description, preview: true });
  }
}

console.info(`%c NORAD-SANTA-CARDS %c ${VERSION} `, "color:#fff;background:#b3202a;font-weight:700", "color:#b3202a;background:#fff");
