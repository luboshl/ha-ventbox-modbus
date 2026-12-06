// The drawing supplies the hardware. All readouts use the selected device's entities.
const CARD = "ventbox-ventilation-card";
const DOMAIN = "ventbox_modbus";
const SVG = "http://www.w3.org/2000/svg";
const artwork = new URL("./ventbox.webp", import.meta.url).href;
const labels = {
  en: {
    output: "Ventilation output", te1: ["Outdoor", "intake"], ti2: ["Outdoor", "exhaust"],
    ti1: ["Extract", "from home"], te2: ["Supply", "to home"], te1p: "After preheater",
    m1_output: "M1 output", m2_output: "M2 output", m1_speed: "M1 speed", m2_speed: "M2 speed",
    on: ["Preheater", "active"], off: ["Preheater", "off"], unknown: ["State", "unknown"],
    choose: "Select a Ventbox device in the card settings.",
  },
  cs: {
    output: "Výkon větrání", te1: ["Nasávání", "zvenku"], ti2: ["Výfuk", "ven"],
    ti1: ["Odtah", "z domu"], te2: ["Přívod", "do domu"], te1p: "Za předehřevem",
    m1_output: "M1 výkon", m2_output: "M2 výkon", m1_speed: "M1 otáčky", m2_speed: "M2 otáčky",
    on: ["Předehřev", "aktivní"], off: ["Předehřev", "vypnutý"], unknown: ["Stav", "neznámý"],
    choose: "V nastavení karty vyberte zařízení Ventbox.",
  },
};

function svg(parent, tag, attributes) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  parent.append(node);
  return node;
}

function text(parent, x, y, size, content, fill = "white") {
  const node = svg(parent, "text", { x, y, "font-size": size, fill });
  node.textContent = content;
  return node;
}

class VentboxCard extends HTMLElement {
  static getConfigForm() {
    return {
      schema: [{ name: "device_id", required: true, selector: { device: { filter: { integration: DOMAIN } } } }],
      computeLabel: (_, localize) => localize("ui.components.device-picker.device"),
    };
  }

  static getStubConfig(hass) {
    const devices = Object.values(hass.devices ?? {}).filter(device =>
      device.identifiers.some(([domain]) => domain === DOMAIN));
    return devices.length === 1 ? { device_id: devices[0].id } : {};
  }

  getCardSize() { return 5; }
  getGridOptions() { return { columns: 12, rows: "auto" }; }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `
      <style>
        svg { display: block; width: 100%; height: auto; font-family: Verdana, var(--ha-font-family-body, sans-serif);
          font-weight: 700; text-anchor: middle; }
        text { paint-order: stroke fill; stroke: #182126; stroke-width: 2; stroke-linejoin: round; }
        .exterior text { stroke-width: 4; }
        .exterior text[fill=white] { fill: var(--primary-text-color, white); stroke: none; }
        [hidden] { display: none; }
        p { padding: 16px; margin: 0; }
        g[role=button] { cursor: pointer; }
        g[role=button]:focus-visible rect { stroke: white; stroke-width: 4; }
      </style>
      <ha-card><p hidden></p><svg viewBox="0 0 1536 1024" role="group">
        <defs>
          <filter id="cabinet-interior" filterUnits="userSpaceOnUse" x="0" y="0" width="1536" height="1024"
            color-interpolation-filters="sRGB">
            <feComponentTransfer x="256" y="230" width="999" height="688" result="interior">
              <feFuncR type="table" tableValues="0 .169643 .25 .375 .5 .625 .75 .875 1"/>
              <feFuncG type="table" tableValues="0 .191964 .25 .375 .5 .625 .75 .875 1"/>
              <feFuncB type="table" tableValues="0 .28125 .3125 .375 .5 .625 .75 .875 1"/>
            </feComponentTransfer>
            <feMerge>
              <feMergeNode in="SourceGraphic"/>
              <feMergeNode in="interior"/>
            </feMerge>
          </filter>
        </defs>
        <image width="1536" height="1024" filter="url(#cabinet-interior)"></image>
        <g class="heat" pointer-events="none">
          <defs><linearGradient id="warm"><stop stop-color="#f9a016"/><stop offset=".45" stop-color="#fff5a2"/>
            <stop offset="1" stop-color="#ef8c09"/></linearGradient></defs>
        </g>
        <g stroke-linecap="round" pointer-events="none">
          <line x1="458" y1="427" x2="422" y2="362" stroke="#b8b8bc" stroke-width="4.6"/>
          <line x1="577" y1="432" x2="662" y2="330" stroke="#c1c3c7" stroke-width="3.5"/>
        </g>
        <g class="readouts"></g>
      </svg></ha-card>`;
    this.diagram = this.shadowRoot.querySelector("svg");
    this.diagram.querySelector("image").setAttribute("href", artwork);
    this.heat = this.diagram.querySelector(".heat");
    this.heat.style.display = "none";
    for (const x of [400, 418, 436, 454, 472, 490, 508]) {
      svg(this.heat, "rect", { x, y: 399, width: 12, height: 65, rx: 6, fill: "url(#warm)" });
    }
    this.layer = this.diagram.querySelector(".readouts");
    this.layer.addEventListener("click", event => this.openEntity(event));
    this.layer.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        this.openEntity(event);
      }
    });
    this.fields = new Map();
  }

  openEntity(event) {
    const key = event.target.closest("[data-key]")?.dataset.key;
    const entityId = this.ids?.get(key);
    if (entityId) this.dispatchEvent(new CustomEvent("hass-more-info", {
      bubbles: true, composed: true, detail: { entityId },
    }));
  }

  setConfig(config) {
    this.device = config.device_id;
    this.registry = undefined;
    if (this._hass) this.hass = this._hass;
  }

  // Coordinates use the hardware drawing's 1536 × 1024 viewBox.
  buildReadouts(t) {
    this.layer.replaceChildren();
    this.fields.clear();
    const makeField = (key, x, y, width, height) => {
      const group = svg(this.layer, "g", { "data-key": key });
      svg(group, "rect", { x, y, width, height, fill: "transparent" });
      this.fields.set(key, { group, value: null });
      return group;
    };
    const value = (key, x, y, size, color) => {
      const field = this.fields.get(key);
      field.value = text(field.group, x, y, size, "—", color);
    };

    const output = makeField("output", 470, 10, 596, 161);
    output.classList.add("exterior");
    text(output, 768, 83, 68, t.output);
    value("output", 768, 153, 71);
    for (const [key, code, cx, top, color] of [
      ["te1", "Te1", 119, 290, "#35caff"], ["ti2", "Ti2", 119, 567, "#35caff"],
      ["ti1", "Ti1", 1412, 290, "#ff5966"], ["te2", "Te2", 1412, 567, "#ff5966"],
    ]) {
      const group = makeField(key, cx - 100, top, 200, 180);
      group.classList.add("exterior");
      text(group, cx, top + 36, 34, t[key][0]);
      text(group, cx, top + 69, 34, t[key][1]);
      text(group, cx, top + 102, 33, `(${code})`);
      value(key, cx, top + 166, 47, color);
    }
    const probe = makeField("te1p", 580, 249, 344, 175);
    text(probe, 752, 301, 38, t.te1p);
    text(probe, 752, 345, 35, "(Te1p)");
    value("te1p", 752, 409, 46, "#35caff");
    const heater = makeField("preheat", 295, 249, 240, 121);
    this.statusLines = [text(heater, 415, 301, 38, ""), text(heater, 415, 345, 38, "")];
    for (const [motor, cx] of [["m2", 489], ["m1", 1015]]) {
      const output = motor + "_output";
      const speed = motor + "_speed";
      text(makeField(output, cx - 174, 736, 348, 96), cx, 777, 39, t[output]);
      value(output, cx, 823, 43);
      makeField(speed, cx - 174, 834, 348, 55);
      value(speed, cx, 871, 38);
    }
  }

  set hass(hass) {
    this._hass = hass;
    const language = hass.language?.startsWith("cs") ? "cs" : "en";
    const t = labels[language];
    if (this.language !== language) {
      this.buildReadouts(t);
      this.language = language;
      this.registry = undefined;
    }
    const message = this.shadowRoot.querySelector("p");
    message.hidden = Boolean(this.device);
    message.textContent = this.device ? "" : t.choose;
    this.diagram.style.display = this.device ? "" : "none";
    if (!this.device) return;
    if (this.registry !== hass.entities || !this.ids) {
      this.registry = hass.entities;
      this.ids = new Map();
      for (const entry of Object.values(hass.entities ?? {})) {
        if (entry.device_id === this.device && entry.platform === DOMAIN) {
          this.ids.set(entry.translation_key, entry.entity_id);
        }
      }
      for (const [key, field] of this.fields) {
        const enabled = this.ids.has(key);
        field.group.setAttribute("role", enabled ? "button" : "group");
        field.group.setAttribute("tabindex", enabled ? "0" : "-1");
      }
    }
    const device = hass.devices?.[this.device];
    this.diagram.setAttribute("aria-label", device?.name_by_user || device?.name || "Ventbox");
    for (const [key, field] of this.fields) {
      const state = hass.states[this.ids.get(key)];
      if (field.initialized && field.state === state && field.locale === hass.locale) continue;
      field.initialized = true;
      field.state = state;
      field.locale = hass.locale;
      let formatted;
      if (key === "preheat") {
        const status = ["on", "off"].includes(state?.state) ? state.state : "unknown";
        const lines = t[status];
        this.heat.style.display = status === "on" ? "" : "none";
        const fill = status === "on" ? "#f4bd4a" : "white";
        this.statusLines.forEach((node, i) => {
          node.textContent = lines[i];
          node.setAttribute("fill", fill);
        });
        formatted = lines.join(" ");
      } else {
        formatted = state && Number.isFinite(Number.parseFloat(state.state))
          ? hass.formatEntityState(state) : "—";
        if (language === "cs" && key.endsWith("_speed")) formatted = formatted.replace(/rpm$/i, "ot/min");
        field.value.textContent = formatted;
      }
      field.group.setAttribute("aria-label", [state?.attributes.friendly_name || key, formatted].join(", "));
    }
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, VentboxCard);
  window.customCards ??= [];
  window.customCards.push({ type: CARD, name: "Ventbox", preview: true,
    description: "Ventbox Modbus" });
}
