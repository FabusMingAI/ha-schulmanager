/* Karten von „Eltern Portal Manager Bavaria“ für Home Assistant – Aufgaben und Mitteilungen pro Kind.
 * Wird von der Integration automatisch geladen. Verwendung im Dashboard:
 *   type: custom:eltern-portal-schulmanager-card         # Aufgaben & Mitteilungen
 *   type: custom:eltern-portal-schulmanager-termine      # Termine & Fristen mit Legende
 *   type: custom:eltern-portal-schulmanager-stundenplan  # Stundenplan mit Vertretungen
 *   type: custom:eltern-portal-schulmanager-header       # Kopfzeile: letzter Abruf, Version, Einstellungen
 *   child: anna          # optional, ohne Angabe: alle Kinder
 *   view: week           # nur Stundenplan: mit Wochenansicht starten (Standard: Tag)
 */
(() => {
  const VERSION = "0.22.0";
  // Domain der Integration (bis 0.13: „schulmanager“, umbenannt wegen Namensgleichheit mit „Schulmanager Online“)
  const DOMAIN = "eltern_portal_schulmanager";
  const NAME = "Eltern Portal Manager Bavaria";
  const esc = (v) =>
    String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const fmtDate = (iso) => {
    if (!iso) return "";
    const [y, m, d] = iso.slice(0, 10).split("-");
    return `${d}.${m}.${y}`;
  };
  const fmtShort = (iso) => (iso ? `${iso.slice(8, 10)}.${iso.slice(5, 7)}.` : "");
  // Erscheinungsdatum im Portal: „29.09.“, mit Jahr in Dialogen und für frühere Schuljahre
  const schoolYear = (iso) => {
    const y = Number(iso.slice(0, 4));
    return Number(iso.slice(5, 7)) >= 8 ? y : y - 1;
  };
  const todayIso = () => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  };
  const fmtPub = (iso, full) => {
    if (!iso) return "";
    return full || schoolYear(iso) !== schoolYear(todayIso()) ? fmtDate(iso) : fmtShort(iso);
  };
  const datedTitle = (iso, title, full) => (iso ? `${fmtPub(iso, full)} · ${title}` : title);
  const daysText = (days) => {
    if (days === null || days === undefined) return "";
    if (days === 0) return "heute";
    if (days === 1) return "morgen";
    if (days === -1) return "seit gestern";
    if (days < 0) return `seit ${-days} Tagen`;
    return `in ${days} Tagen`;
  };
  const dueClass = (t) => {
    if (t.status === "erledigt" || t.days === null || t.days === undefined) return "";
    if (t.days < 0) return "over";
    if (t.days <= 1) return "soon";
    if (t.days <= 7) return "week";
    return "";
  };
  const STATUS = [
    ["offen", "Offen", "mdi:checkbox-blank-circle-outline"],
    ["in_arbeit", "In Arbeit", "mdi:progress-clock"],
    ["erledigt", "Erledigt", "mdi:check-circle"],
  ];
  const AMPEL = { rot: "Dringend", gelb: "Etwas offen", gruen: "Alles erledigt" };
  const LANG_ORDER = ["de", "en", "es", "ca"];
  const LANG_NAMES = { de: "Deutsch", en: "English", es: "Español", ca: "Català" };
  // Knöpfe „In Kalender eintragen“ (.ics für iPhone/Outlook/…) und „Google Kalender“ (#12)
  const calButtons = (l) =>
    l && l.ics
      ? `<a class="btn sm" href="${esc(l.ics)}" target="_blank" rel="noopener" title="Termin als .ics-Datei öffnen – Apple Kalender, Outlook und die meisten Kalender-Apps">📅 In Kalender eintragen</a>` +
        (l.google ? `<a class="btn sm" href="${esc(l.google)}" target="_blank" rel="noopener" title="Termin im Google Kalender anlegen (z. B. auf Android)">Google Kalender</a>` : "")
      : "";
  // In die Zwischenablage kopieren – auch ohne HTTPS (dort fehlt navigator.clipboard)
  const copyText = async (text) => {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (e) {
      /* weiter mit dem Fallback */
    }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.cssText = "position:fixed;top:0;left:0;opacity:0;";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (e) {
      ok = false;
    }
    ta.remove();
    return ok;
  };
  const navigate = (path) => {
    history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  };
  const isPdf = (f) => (f.content_type || "").includes("pdf") || String(f.name || "").toLowerCase().endsWith(".pdf");

  const STYLE = `
    :host { display:block; }
    ha-card { padding: 12px 0 4px; overflow:hidden; }
    .child + .child { border-top: 1px solid var(--divider-color); margin-top: 8px; padding-top: 12px; }
    .head { display:flex; align-items:center; gap:10px; padding: 0 16px 8px; }
    .dot { width:12px; height:12px; border-radius:50%; flex:none; }
    .dot.rot { background: var(--error-color, #db4437); }
    .dot.gelb { background: var(--warning-color, #ffa600); }
    .dot.gruen { background: var(--success-color, #43a047); }
    .name { font-size: 1.25em; font-weight: 500; }
    .sub { color: var(--secondary-text-color); font-size: .9em; }
    .chips { display:flex; flex-wrap:wrap; gap:6px; padding: 0 16px 8px; }
    .chip { font-size:.8em; padding:2px 8px; border-radius:10px; background: var(--secondary-background-color); color: var(--primary-text-color); }
    .chip.red { background: rgba(219,68,55,.15); color: var(--error-color,#db4437); }
    .tabs { display:flex; gap:4px; padding: 0 12px; border-bottom: 1px solid var(--divider-color); }
    .tab { background:none; border:none; padding:8px 10px; cursor:pointer; color: var(--secondary-text-color); font: inherit; border-bottom: 2px solid transparent; }
    .tab.on { color: var(--primary-color); border-bottom-color: var(--primary-color); font-weight:500; }
    .list { padding: 4px 0; }
    .row { display:flex; align-items:center; gap:10px; padding: 8px 16px; cursor:pointer; }
    .row:hover { background: var(--secondary-background-color); }
    .row .main { flex:1; min-width:0; }
    .row .t { white-space: nowrap; overflow:hidden; text-overflow: ellipsis; }
    .row .s { font-size:.82em; color: var(--secondary-text-color); white-space: nowrap; overflow:hidden; text-overflow: ellipsis; }
    .row.done .t { color: var(--secondary-text-color); }
    .row.task { cursor: default; padding-left: 6px; }
    .row.task .main { cursor: pointer; }
    .stb { flex:none; width:44px; height:44px; margin:-8px -4px -8px 0; padding:0; border:none; background:none; border-radius:50%; cursor:pointer; display:flex; align-items:center; justify-content:center; color: inherit; -webkit-tap-highlight-color: transparent; }
    .stb:hover { background: var(--divider-color); }
    .stb:focus-visible { outline: 2px solid var(--primary-color); }
    .stb[disabled] { opacity:.5; }
    .row.unread .t { font-weight: 600; }
    .due { font-size:.82em; white-space:nowrap; color: var(--secondary-text-color); text-align:right; }
    .due.over, .due.soon { color: var(--error-color,#db4437); font-weight:600; }
    .due.week { color: var(--warning-color,#ffa600); }
    .st { --mdc-icon-size: 22px; color: var(--secondary-text-color); flex:none; }
    .st.in_arbeit { color: var(--warning-color,#ffa600); }
    .st.erledigt { color: var(--success-color,#43a047); }
    .ud { width:8px; height:8px; border-radius:50%; background: var(--primary-color); flex:none; }
    .ud.read { background: transparent; }
    .empty { padding: 16px; color: var(--secondary-text-color); }
    .foot { padding: 4px 16px 8px; font-size:.8em; color: var(--secondary-text-color); display:flex; justify-content:space-between; gap:8px; }
    .foot a { color: var(--primary-color); cursor:pointer; text-decoration:none; }
    .foot .fl { display:flex; flex-wrap:wrap; gap:4px 16px; justify-content:flex-end; }

    .ov { position: fixed; inset: 0; background: rgba(0,0,0,.45); z-index: 9999; display:flex; align-items:center; justify-content:center; }
    .dlg { -webkit-user-select: text; user-select: text; -webkit-touch-callout: default; cursor: auto; }
    .dlg button, .dlg .seg, .dlg .ltabs, .dlg summary, .dlg .copy { -webkit-user-select: none; user-select: none; }
    .dlg { background: var(--card-background-color, #fff); color: var(--primary-text-color); width: min(760px, 96vw); max-height: 92vh; overflow:auto; border-radius: 12px; box-shadow: 0 10px 40px rgba(0,0,0,.4); }
    @media (max-width: 600px) {
      .dlg { width:100vw; max-height:100vh; height:100vh; height:100dvh; border-radius:0; }
      .dh { padding-top: calc(16px + env(safe-area-inset-top, 0px)); }
      .x { font-size: 2em; padding: 4px 10px; }
    }
    .df { position: sticky; bottom: 0; background: inherit; border-top:1px solid var(--divider-color); padding: 10px 16px calc(10px + env(safe-area-inset-bottom, 0px)); display:flex; justify-content:center; }
    .df .btn { flex:1; max-width: 420px; justify-content:center; padding:10px 14px; }
    .dh { display:flex; align-items:flex-start; gap:10px; padding: 16px 16px 8px; position: sticky; top:0; background: inherit; z-index:1; border-bottom:1px solid var(--divider-color); }
    .dh h2 { margin:0; font-size: 1.2em; font-weight:500; flex:1; line-height:1.35; }
    .x { background:none; border:none; cursor:pointer; color: var(--secondary-text-color); font-size: 1.6em; line-height:1; padding:0 4px; }
    .db { padding: 12px 16px 20px; }
    .sec { margin: 14px 0; }
    .lbl { font-size:.78em; text-transform: uppercase; letter-spacing:.04em; color: var(--secondary-text-color); margin-bottom:6px; }
    .seg { display:flex; border:1px solid var(--divider-color); border-radius: 8px; overflow:hidden; }
    .seg button { flex:1; padding:10px 6px; border:none; background:none; cursor:pointer; font: inherit; color: var(--primary-text-color); display:flex; align-items:center; justify-content:center; gap:6px; }
    .seg button + button { border-left:1px solid var(--divider-color); }
    .seg button.on.offen { background: var(--secondary-background-color); font-weight:600; }
    .seg button.on.in_arbeit { background: rgba(255,166,0,.18); font-weight:600; }
    .seg button.on.erledigt { background: rgba(67,160,71,.18); font-weight:600; }
    .grid { display:grid; grid-template-columns: max-content 1fr; gap: 4px 12px; font-size:.95em; }
    .grid .k { color: var(--secondary-text-color); }
    .grid > span { overflow-wrap:anywhere; min-width:0; }
    .copy { cursor:pointer; color: var(--primary-color); margin-left:6px; font-size:.85em; }
    .cpb { border:none; background:none; cursor:pointer; color: var(--primary-color); font: inherit; font-size:.82em; padding:2px 0; margin-top:4px; }
    input[type=date] { -webkit-appearance:none; appearance:none; display:block; min-height:42px; max-width:100%; }
    textarea, input[type=date] { width:100%; box-sizing:border-box; font: inherit; color: var(--primary-text-color); background: var(--secondary-background-color); border:1px solid var(--divider-color); border-radius:8px; padding:8px; }
    textarea { min-height: 80px; resize: vertical; }
    .btns { display:flex; flex-wrap:wrap; gap:8px; margin-top:8px; }
    .btn { border:1px solid var(--divider-color); background:none; border-radius: 18px; padding:6px 14px; cursor:pointer; font: inherit; color: var(--primary-text-color); text-decoration:none; display:inline-flex; align-items:center; gap:6px; }
    .btn.primary { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
    .src { border:1px solid var(--divider-color); border-radius:10px; padding:12px; }
    .src h3 { margin:0 0 4px; font-size:1.05em; font-weight:500; }
    .summary { background: var(--secondary-background-color); border-radius:8px; padding:8px 10px; margin:8px 0; }
    .ltabs { display:flex; gap:4px; margin:8px 0 -4px; flex-wrap:wrap; }
    .ltab { border:none; background:none; cursor:pointer; font: inherit; font-size:.85em; padding:4px 10px; border-radius:8px 8px 0 0; color: var(--secondary-text-color); }
    .ltab.on { background: var(--secondary-background-color); color: var(--primary-text-color); font-weight:600; }
    .ltabs + .summary { border-top-left-radius:0; }
    .pv.fs iframe { height: 100vh; border-radius:0; margin:0; }
    .row .stx { font-size:.8em; color: var(--warning-color,#e08a00); margin-left:4px; }
    .info.tr { padding-top: 0; }
    .bar2 { height:4px; border-radius:2px; background: var(--divider-color); margin-top:4px; overflow:hidden; }
    .bar2 i { display:block; height:100%; background: var(--primary-color); }
    .grp { padding: 10px 16px 2px; font-size:.8em; text-transform:uppercase; letter-spacing:.04em; color: var(--secondary-text-color); }
    pre { white-space: pre-wrap; word-wrap: break-word; font-family: inherit; font-size:.92em; margin: 6px 0 0; max-height: 50vh; overflow:auto; }
    iframe { width:100%; height: 65vh; border:1px solid var(--divider-color); border-radius:8px; margin-top:8px; background:#fff; }
    details summary { cursor:pointer; color: var(--primary-color); margin-top:8px; }
    .saved { color: var(--success-color,#43a047); font-size:.85em; margin-left:8px; }
    .warn { color: var(--warning-color,#ffa600); font-size:.85em; }
    .tip { position: fixed; z-index: 10000; max-width: min(360px, 90vw); background: var(--card-background-color, #fff); color: var(--primary-text-color); border:1px solid var(--divider-color); border-radius: 10px; box-shadow: 0 6px 24px rgba(0,0,0,.35); padding: 10px 12px; font-size: .9em; line-height:1.4; pointer-events:none; }
    .tip b { display:block; margin-bottom:4px; font-weight:600; }
    .tip .k { color: var(--secondary-text-color); font-size:.85em; margin-top:6px; }
    .day { padding: 10px 16px 2px; font-size:.8em; text-transform:uppercase; letter-spacing:.04em; color: var(--secondary-text-color); }
    .day.today { color: var(--primary-color); font-weight:600; }
    .day.over { color: var(--error-color,#db4437); font-weight:600; }
    .ev { display:flex; align-items:flex-start; gap:10px; padding: 6px 16px; cursor:pointer; }
    .ev:hover { background: var(--secondary-background-color); }
    .ev .ic { width: 1.6em; text-align:center; flex:none; font-size:1.05em; line-height:1.4; }
    .ev .tm { width: 3.2em; flex:none; font-size:.85em; color: var(--secondary-text-color); line-height:1.6; }
    .ev .main { flex:1; min-width:0; }
    .ev .t { line-height:1.4; }
    .ev .hv { display:none; font-size:.85em; color: var(--secondary-text-color); margin-top:2px; }
    .ev.open .hv { display:block; }
    .acts { display:flex; flex-wrap:wrap; gap:6px; margin-top:6px; }
    .lesson-pick { width:100%; min-height:44px; border:0; background:transparent; color:inherit; font:inherit; cursor:pointer; }
    .lesson-selected { outline:2px solid var(--primary-color); outline-offset:-2px; }
    .lesson-details { font-size:.85em; margin-top:6px; }
    .exam[data-cal], .chg.cal { cursor:pointer; }
    .chg .acts .btn, .exam .acts .btn { color: var(--primary-text-color); }
    .btn.sm { padding:3px 10px; font-size:.85em; border-radius:14px; }
    .ev .acts .btn.sm { font-size:1em; }
    .calw { font-size:.85em; color: var(--secondary-text-color); align-self:center; }
    .ev .arc { flex:none; width:1.9em; height:1.9em; padding:0; border:1px solid var(--divider-color); background: var(--card-background-color, #fff); border-radius:50%; font-size:.8em; line-height:1; cursor:pointer; visibility:visible; color:var(--error-color,#db4437); margin-top:1px; }
    .ev.archived .arc { visibility:visible; }
    .ev:hover .arc, .ev.open .arc, .ev .arc:focus { visibility:visible; }
    .ev .arc:hover { border-color: var(--primary-color); color: var(--primary-color); }
    @media (hover: none) { .ev .arc { visibility:visible; } }
    .ev.archived .t { color: var(--secondary-text-color); }
    .ev .who { font-size:.75em; padding:1px 7px; border-radius:9px; color:#fff; flex:none; margin-top:2px; }
    .ev.entfall .t { color: var(--error-color,#db4437); }
    .ev.vertretung .t, .ev.raum .t { color: var(--warning-color,#e08a00); }
    .legend { border-top:1px solid var(--divider-color); margin-top:8px; padding: 6px 16px; font-size:.8em; color: var(--secondary-text-color); }
    .legend > summary { cursor:pointer; text-transform:uppercase; letter-spacing:.04em; font-size:.9em; list-style:none; user-select:none; padding:2px 0; }
    .legend > summary::-webkit-details-marker { display:none; }
    .legend > summary::before { content:"▸"; display:inline-block; width:1.1em; }
    .legend[open] > summary::before { content:"▾"; }
    .legend .lb { display:flex; flex-wrap:wrap; gap:4px 14px; padding: 4px 0 2px; }
    .legend .lb > div { width:100%; }
    .legend span { white-space:nowrap; }
    .legend i { display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:4px; vertical-align:middle; }
    .bar { display:flex; gap:6px; padding: 0 16px 6px; flex-wrap:wrap; align-items:center; }
    .pill { border:1px solid var(--divider-color); background:none; border-radius:16px; padding:4px 12px; cursor:pointer; font: inherit; font-size:.85em; color: var(--primary-text-color); }
    .pill.on { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color,#fff); }
    .pill .n { display:inline-block; min-width:1.2em; margin-left:4px; border-radius:8px; background: var(--warning-color,#ffa600); color:#fff; font-size:.8em; padding:0 4px; }
    .pill.today { font-weight:600; }
    .les { display:flex; align-items:center; gap:10px; padding: 7px 16px; }
    .les + .les { border-top: 1px solid var(--divider-color); }
    .les .nr { width:1.8em; text-align:right; font-weight:600; flex:none; }
    .les .tm { width:6.6em; flex:none; font-size:.82em; color: var(--secondary-text-color); white-space:nowrap; }
    .les .main { flex:1; min-width:0; }
    .les .sj { font-weight:500; }
    .les .ln { font-size:.8em; color: var(--secondary-text-color); }
    .les .rm { font-size:.85em; color: var(--secondary-text-color); white-space:nowrap; }
    .les.now { background: rgba(3,169,244,.08); }
    .les.entfall .sj { text-decoration: line-through; color: var(--secondary-text-color); }
    .badge { display:inline-block; font-size:.75em; padding:1px 7px; border-radius:9px; margin-left:6px; vertical-align:middle; }
    .badge.entfall { background: rgba(219,68,55,.15); color: var(--error-color,#db4437); }
    .badge.vertretung, .badge.raum { background: rgba(255,166,0,.18); color: var(--warning-color,#e08a00); }
    .chg { font-size:.82em; color: var(--warning-color,#e08a00); margin-top:2px; }
    .les.entfall .chg { color: var(--error-color,#db4437); }
    .wkn { display:flex; align-items:center; gap:6px; padding: 0 16px 6px; font-size:.85em; }
    .wkn .lbl { flex:1; text-align:center; color: var(--secondary-text-color); text-transform:none; letter-spacing:normal; font-size:1em; margin:0; }
    .wkn .lbl b { color: var(--primary-text-color); font-weight:500; }
    .wkn .pill { padding:2px 10px; }
    .wk { overflow-x:auto; padding: 0 12px 4px; container-type: inline-size; }
    .wk table { border-collapse: collapse; width:100%; font-size:.82em; table-layout: fixed; }
    .wk th:first-child { width: 3.4em; }
    .wk td { overflow-wrap:break-word; hyphens:auto; }
    .wk .sh { display:none; }
    /* schmale Karten (z. B. halbe Spalte): kurze Fachnamen, kleinere Schrift – kein Querscrollen */
    @container (max-width: 640px) {
      .wk table { font-size:.74em; }
      .wk .lg { display:none; }
      .wk .sh { display:inline; }
      .wk th, .wk td { padding:3px 2px; }
      .wk th:first-child { width: 2.9em; }
    }
    @container (max-width: 380px) {
      .wk th .dt { display:none; }
    }
    .wk th, .wk td { border:1px solid var(--divider-color); padding:4px 5px; text-align:center; vertical-align:top; }
    .wk th { color: var(--secondary-text-color); font-weight:500; }
    .wk th.today { color: var(--primary-color); }
    .wk td.chg-entfall { background: rgba(219,68,55,.12); }
    .wk td.chg-vertretung, .wk td.chg-raum { background: rgba(255,166,0,.15); }
    .wk .r { color: var(--secondary-text-color); font-size:.9em; }
    .exam { margin: 4px 16px 6px; padding: 8px 10px; border-radius: 8px; background: rgba(142,36,170,.14); border-left: 3px solid #8e24aa; font-size:.9em; }
    .exam.test { background: rgba(30,136,229,.12); border-left-color: #1e88e5; }
    .exam b { font-weight:600; }
    .badge.exam-sa { background: rgba(142,36,170,.18); color: #ab47bc; }
    .badge.exam-test { background: rgba(30,136,229,.16); color: #42a5f5; }
    .les.has-exam { box-shadow: inset 3px 0 0 #8e24aa; }
    .les.has-test { box-shadow: inset 3px 0 0 #1e88e5; }
    .wk td.exam-sa { outline: 2px solid #8e24aa; outline-offset: -2px; }
    .wk td.exam-test { outline: 2px solid #1e88e5; outline-offset: -2px; }
    .pill .x { margin-left:2px; font-size:.8em; }
    .info { padding: 4px 16px 8px; font-size:.82em; color: var(--secondary-text-color); }
  `;

  let notificationRequest = null;

  class SchulmanagerCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._tab = {};
      this._data = null;
      this._dialog = null;
      this._notificationLocation = () => this._handleNotificationLink();
    }

    setConfig(config) {
      this._config = config || {};
    }

    static getStubConfig() {
      return {};
    }

    getCardSize() {
      return 8;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 6 };
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first) {
        this._load();
        this._subscribe();
      }
      this._handleNotificationLink();
    }

    connectedCallback() {
      window.addEventListener("location-changed", this._notificationLocation);
      window.addEventListener("popstate", this._notificationLocation);
      this._handleNotificationLink();
      if (this._hass && !this._unsub) this._subscribe();
    }

    disconnectedCallback() {
      window.removeEventListener("location-changed", this._notificationLocation);
      window.removeEventListener("popstate", this._notificationLocation);
      if (this._unsub) {
        this._unsub.then((u) => u && u()).catch(() => {});
        this._unsub = null;
      }
    }

    _subscribe() {
      if (this._unsub || !this._hass) return;
      this._unsub = this._hass.connection
        .subscribeMessage(() => {
          clearTimeout(this._deb);
          this._deb = setTimeout(() => this._load(true), 400);
        }, { type: `${DOMAIN}/subscribe` })
        .catch(() => {
          this._unsub = null;
          return null;
        });
    }

    async _ws(msg) {
      return this._hass.callWS(msg);
    }

    async _call(service, data) {
      await this._hass.callService(DOMAIN, service, data);
    }

    async _load(refreshDialog) {
      try {
        const msg = { type: `${DOMAIN}/data` };
        if (this._config.child) msg.child = this._config.child;
        this._data = await this._ws(msg);
        this._error = null;
        this._retries = 0;
      } catch (e) {
        this._error = e.message || String(e);
        // z. B. während Home Assistant noch startet: automatisch erneut versuchen
        clearTimeout(this._retry);
        const wait = Math.min(30000, 3000 * ((this._retries = (this._retries || 0) + 1)));
        this._retry = setTimeout(() => {
          this._load(refreshDialog);
          this._subscribe();
        }, wait);
      }
      this._render();
      this._handleNotificationLink();
      if (refreshDialog && this._dialog && !this._editing && !this._hasSelection()) this._reopen();
    }

    _openWidgetWeek(url) {
      const q = url.searchParams;
      const child = q.get("sm_child");
      const monday = q.get("sm_week");
      if (!child || !monday || q.has("sm_item") || q.has("sm_task") ||
          !/^\d{4}-\d{2}-\d{2}$/.test(monday) || !this._data?.today ||
          (this._config?.child && this._config.child !== child) ||
          !this._data.children.some(c => c.key === child)) return;
      const target = new Date(monday + "T00:00Z");
      const base = weekMonday(this._data.today);
      const offset = (target.getTime() - Date.parse(base + "T00:00Z")) / 604800000;
      if (!Number.isInteger(offset) || Math.abs(offset) > 54 ||
          target.toISOString().slice(0, 10) !== monday) return;
      const agenda = this.localName === "eltern-portal-schulmanager-agenda";
      if (agenda && this._agendaFilter !== "timetable") {
        this._agendaFilter = "timetable";
        this._render();
      }
      const plan = agenda ? this._planCards?.get(child) : this;
      if (!plan) return;
      plan._wkOff = {...plan._wkOff, [child]: offset};
      plan._week = {...plan._week, [child]: true};
      plan._render();
      q.delete("sm_child");
      q.delete("sm_week");
      history.replaceState(history.state, "", url.href);
      requestAnimationFrame(() => {
        if (plan.isConnected) plan.scrollIntoView({block: "start"});
      });
    }

    async _handleNotificationLink() {
      if (this.isConnected && this._hass && this._data && window.location.search.includes("sm_week=") &&
          ["eltern-portal-schulmanager-agenda", "eltern-portal-schulmanager-stundenplan"].includes(this.localName)) {
        this._openWidgetWeek(new URL(window.location.href));
      }
      if (!["eltern-portal-schulmanager-card", "eltern-portal-schulmanager-agenda"].includes(this.localName) || !this.isConnected || !this._data || !this._hass) return;
      const url = new URL(window.location.href);
      const child = url.searchParams.get("sm_child");
      const item = url.searchParams.get("sm_item");
      const task = url.searchParams.get("sm_task");
      if (!child || !(item || task) || (this._config.child && this._config.child !== child)
          || !this._data.children.some(c => c.key === child)) return;
      if (notificationRequest?.owner.isConnected) return;
      const request = notificationRequest = {owner: this, href: url.href};
      try {
        const opened = item ? await this._openItem(item) : await this._openTask(task);
        if (!this.isConnected || window.location.href !== request.href) return;
        if (!opened) this._showDialog("Eintrag nicht verfügbar",
          '<div class="sec">Der Eintrag konnte nicht geladen werden. Er wurde möglicherweise entfernt oder die Verbindung ist unterbrochen. Bitte die Mitteilungen oder Aufgaben im Dashboard prüfen.</div>', () => {});
        // Consume only our parameters. Reloads and data updates must not reopen it.
        for (const key of ["sm_child", "sm_item", "sm_task"]) url.searchParams.delete(key);
        window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
      } finally {
        if (notificationRequest === request) notificationRequest = null;
        if (window.location.href !== request.href) this._handleNotificationLink();
      }
    }

    // aufgeklappte Einträge („Kind:ID“)
    get _evOpen() {
      if (!this.__evOpen) this.__evOpen = new Set();
      return this.__evOpen;
    }

    // „In Kalender eintragen“ (#12): Links werden erst beim Aufklappen geholt
    // (signiert, 24 h gültig) und eine Stunde zwischengespeichert.
    _calLinks(child, uid) {
      const key = `${child}:${uid}`;
      this._links = this._links || {};
      const l = this._links[key];
      if (l && (l.pending || Date.now() - l.at < 3600e3)) return l.pending ? null : l;
      this._links[key] = { pending: true };
      this._ws({ type: `${DOMAIN}/event_links`, child, event_id: uid })
        .then((r) => {
          this._links[key] = { ...r, at: Date.now() };
          this._render();
        })
        .catch(() => {
          this._links[key] = { error: true, at: Date.now() - 3540e3 };
          this._render();
        });
      return null;
    }

    _calHtml(child, uid) {
      const l = this._calLinks(child, uid);
      if (!l) return `<span class="calw">📅 Kalender-Link wird geladen …</span>`;
      if (l.error) return `<span class="calw">📅 Kalender-Link nicht verfügbar</span>`;
      return calButtons(l);
    }

    // Einklappbare Legende (Standard: zu); der Zustand bleibt über Aktualisierungen erhalten.
    _legendHtml(id, body) {
      const open = (this._legendOpen || {})[id];
      return `<details class="legend" data-legend="${id}" ${open ? "open" : ""}><summary>Legende</summary><div class="lb">${body}</div></details>`;
    }

    _bindLegends(root) {
      root.querySelectorAll("details[data-legend]").forEach((el) =>
        el.addEventListener("toggle", () => {
          this._legendOpen = { ...(this._legendOpen || {}), [el.dataset.legend]: el.open };
        })
      );
    }

    // Inhalt der Karte ersetzen, ohne den offenen Dialog aus dem DOM zu nehmen –
    // sonst geht bei jeder Aktualisierung eine Textmarkierung im Dialog verloren.
    _setContent(html) {
      const root = this.shadowRoot;
      let c = root.getElementById("sm-c");
      if (!c) {
        const ov = root.querySelector(".ov");
        root.innerHTML = `<style>${STYLE}</style><div id="sm-c"></div>`;
        if (ov) root.appendChild(ov);
        c = root.getElementById("sm-c");
      }
      const stale = (this._data?.children || []).filter(child =>
        (!this._config.child || this._config.child === child.key) &&
        ["connection_failed", "auth_failed", "partial"].includes(child.portal_status));
      const warnings = stale.map(child => {
        const reason = child.portal_status === "auth_failed" ? "Anmeldung am Eltern-Portal erforderlich"
          : child.portal_status === "partial" ? "Eltern-Portal nur teilweise erreichbar" : "Eltern-Portal nicht erreichbar";
        const stamp = child.last_success ? new Date(child.last_success).toLocaleString("de-DE") : "unbekannt (älterer gespeicherter Stand)";
        return `<div class="info" role="status">⚠️ ${esc(child.name)}: ${reason}. Gespeicherte Daten werden angezeigt und können veraltet sein. Letzte vollständige Aktualisierung: ${esc(stamp)}.</div>`;
      }).join("");
      c.innerHTML = html.replace(/(<ha-card[^>]*>)/, tag => tag + warnings);
      return c;
    }

    // Ist im Dialog gerade Text markiert?
    _hasSelection() {
      const sel = (this.shadowRoot.getSelection && this.shadowRoot.getSelection()) || window.getSelection();
      return !!(sel && !sel.isCollapsed && String(sel).trim());
    }

    // ------------------------------------------------------------ Liste
    _render() {
      let html = `<ha-card>`;
      if (this._config.title) html += `<h1 class="card-header" style="margin:0;padding:0 16px 8px">${esc(this._config.title)}</h1>`;
      if (this._error) html += /unknown command|not.*(loaded|set ?up)|nicht eingerichtet/i.test(this._error) ? `<div class="empty">Eltern Portal Manager startet noch – die Daten erscheinen gleich automatisch …</div>` : `<div class="empty">${NAME}: ${esc(this._error)}</div>`;
      else if (!this._data) html += `<div class="empty">Lade …</div>`;
      else if (!this._data.children.length) html += `<div class="empty">Keine Kinder gefunden.</div>`;
      else {
        const tr = this._data.translation;
        if (tr && tr.total) html += `<div class="info tr">🌐 Zusammenfassungen werden übersetzt${tr.languages && tr.languages.length ? ` (${esc(tr.languages.join(", "))})` : ""}: ${tr.done} von ${tr.total}<div class="bar2"><i style="width:${Math.round((100 * tr.done) / tr.total)}%"></i></div></div>`;
        for (const c of this._data.children) html += this._childHtml(c);
      }
      html += `</ha-card>`;
      const root = this._setContent(html);
      root.querySelectorAll("[data-tab]").forEach((el) =>
        el.addEventListener("click", () => {
          this._tab[el.dataset.child] = el.dataset.tab;
          this._render();
        })
      );
      root.querySelectorAll("[data-task]").forEach((el) => {
        el.addEventListener("click", () => this._openTask(el.dataset.task));
        el.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            this._openTask(el.dataset.task);
          }
        });
      });
      this._bindToggles(root, () => this._render());
      root.querySelectorAll("[data-item]").forEach((el) =>
        el.addEventListener("click", () => this._openItem(el.dataset.item))
      );
      root.querySelectorAll("[data-readall]").forEach((el) =>
        el.addEventListener("click", (ev) => {
          ev.stopPropagation();
          this._call("mark_read", { child: el.dataset.readall });
        })
      );
      root.querySelectorAll("[data-doneall]").forEach((el) =>
        el.addEventListener("click", async (ev) => {
          ev.stopPropagation();
          const n = Number(el.dataset.n) || 0;
          if (!confirm(`${n} Mitteilung${n === 1 ? "" : "en"} als erledigt markieren? Sie wandern in den Reiter „Erledigt“ und lassen sich dort einzeln wieder öffnen.`)) return;
          await this._call("update_item", { child: el.dataset.doneall, status: "erledigt" });
          this._load();
        })
      );
    }

    // Status-Icon einer Aufgabe: Kreis/„In Arbeit“ → erledigt, Haken → wieder offen (#10)
    _bindToggles(root, after) {
      root.querySelectorAll("[data-toggle]").forEach((el) =>
        el.addEventListener("click", async (ev) => {
          ev.stopPropagation();
          ev.preventDefault();
          const id = el.dataset.toggle;
          const next = el.dataset.next;
          el.disabled = true;
          try {
            await this._call("update_task", { task_id: id, status: next });
          } catch (err) {
            el.disabled = false;
            alert(`${NAME}: ${err && err.message ? err.message : err}`);
            return;
          }
          // sofort umsortieren, die Daten vom Server folgen über das Abo
          for (const c of (this._data && this._data.children) || []) {
            const t = (c.tasks || []).find((x) => x.id === id);
            if (t) {
              t.status = next;
              t.status_label = next === "erledigt" ? "Erledigt" : "Offen";
            }
          }
          if (after) after();
        })
      );
    }

    _childHtml(c) {
      const tab = this._tab[c.key] || "aufgaben";
      const open = c.tasks.filter((t) => t.status !== "erledigt");
      const done = c.tasks.filter((t) => t.status === "erledigt");
      const activeItems = c.items.filter((i) => i.status !== "erledigt");
      const doneItems = c.items.filter((i) => i.status === "erledigt");
      const chips = [];
      if (c.overdue) chips.push(`<span class="chip red">${c.overdue} überfällig</span>`);
      if (open.length) chips.push(`<span class="chip">${open.length} offen</span>`);
      if (c.payments_text) chips.push(`<span class="chip">💶 ${esc(c.payments_text)} zu zahlen</span>`);
      if (c.unread) chips.push(`<span class="chip">📬 ${c.unread} ungelesen</span>`);
      let body = "";
      if (tab === "aufgaben") body = this._taskList(open, "Keine offenen Aufgaben 🎉");
      else if (tab === "erledigt") {
        body = !done.length && !doneItems.length ? `<div class="empty">Noch nichts erledigt.</div>` : "";
        if (done.length) body += `${doneItems.length ? `<div class="grp">Aufgaben</div>` : ""}${this._taskList(done, "")}`;
        if (doneItems.length) body += `<div class="grp">Mitteilungen</div>${this._itemList(doneItems)}`;
      } else body = this._itemList(activeItems);
      return `
        <div class="child">
          <div class="head">
            <span class="dot ${esc(c.ampel)}" title="${esc(AMPEL[c.ampel] || "")}"></span>
            <div><div class="name">${esc(c.name)}</div>
            <div class="sub">${c.classname ? "Klasse " + esc(c.classname) + " · " : ""}${esc(c.school || "")}</div></div>
          </div>
          <div class="chips">${chips.join("")}</div>
          <div class="tabs">
            <button class="tab ${tab === "aufgaben" ? "on" : ""}" data-child="${esc(c.key)}" data-tab="aufgaben">Aufgaben (${open.length})</button>
            <button class="tab ${tab === "mitteilungen" ? "on" : ""}" data-child="${esc(c.key)}" data-tab="mitteilungen">Mitteilungen${c.unread ? ` (${c.unread} neu)` : ""}</button>
            <button class="tab ${tab === "erledigt" ? "on" : ""}" data-child="${esc(c.key)}" data-tab="erledigt">Erledigt</button>
          </div>
          <div class="list">${body}</div>
          ${tab === "mitteilungen" && (c.unread || activeItems.length) ? `<div class="foot"><span></span><span class="fl">${c.unread ? `<a data-readall="${esc(c.key)}">Alle als gelesen markieren</a>` : ""}${activeItems.length ? `<a data-doneall="${esc(c.key)}" data-n="${activeItems.length}">Alle als erledigt markieren</a>` : ""}</span></div>` : ""}
        </div>`;
    }

    _taskList(tasks, emptyText) {
      if (!tasks.length) return `<div class="empty">${emptyText}</div>`;
      return tasks
        .map((t) => {
          const st = STATUS.find((s) => s[0] === t.status) || STATUS[0];
          const sub = [t.amount_text ? "💶 " + t.amount_text : "", t.comment ? "💬 " + t.comment : "", t.item_title ? "aus: " + t.item_title : ""]
            .filter(Boolean)
            .join(" · ");
          const due = t.due
            ? `<div class="due ${dueClass(t)}">${fmtShort(t.due)}<br>${t.status === "erledigt" ? "" : daysText(t.days)}</div>`
            : "";
          const next = t.status === "erledigt" ? "offen" : "erledigt";
          const hint = t.status === "erledigt" ? "Wieder öffnen" : "Als erledigt markieren";
          return `<div class="row task ${t.status === "erledigt" ? "done" : ""}">
              <button class="stb" data-toggle="${esc(t.id)}" data-next="${next}" title="${st[1]} – antippen: ${hint}" aria-label="${esc(t.title)}: ${hint}"><ha-icon class="st ${esc(t.status)}" icon="${st[2]}"></ha-icon></button>
              <div class="main" data-task="${esc(t.id)}" role="button" tabindex="0"><div class="t">${esc(t.icon)} ${esc(datedTitle(t.published, t.title))}${t.has_files ? " 📎" : ""}</div>
              ${sub ? `<div class="s">${esc(sub)}</div>` : ""}</div>${due}</div>`;
        })
        .join("");
    }

    _itemList(items) {
      if (!items.length) return `<div class="empty">Keine Mitteilungen.</div>`;
      return items
        .map(
          (i) => `<div class="row ${i.read ? "" : "unread"} ${i.status === "erledigt" ? "done" : ""}" data-item="${esc(i.uid)}">
            <span class="ud ${i.read ? "read" : ""}"></span>
            <div class="main"><div class="t">${i.urgency === "hoch" && i.status !== "erledigt" ? "🔴 " : ""}${esc(i.title)}${i.files ? " 📎" : ""}${i.status === "in_arbeit" ? `<span class="stx">⏳ In Arbeit</span>` : ""}</div>
            <div class="s">${esc(i.kind_label)}${i.sender ? " · " + esc(i.sender) : ""}${i.summary ? " · " + esc(i.summary) : ""}</div></div>
            <div class="due">${fmtShort(i.sent)}${i.tasks_open ? `<br>${i.tasks_open} Aufg.` : ""}</div></div>`
        )
        .join("");
    }

    // ------------------------------------------------------------ Dialoge
    _reopen() {
      if (!this._dialog) return;
      if (this._dialog.type === "task") this._openTask(this._dialog.id, true);
      else this._openItem(this._dialog.id, true);
    }

    _closeDialog() {
      this._dialog = null;
      this._editing = false;
      const ov = this.shadowRoot.querySelector(".ov");
      if (ov) ov.remove();
    }

    _showDialog(title, bodyHtml, bind) {
      let ov = this.shadowRoot.querySelector(".ov");
      const html = `<div class="dlg" role="dialog" aria-modal="true">
          <div class="dh"><h2>${title}</h2><button class="x" title="Schließen">×</button></div>
          <div class="db">${bodyHtml}</div>
          <div class="df"><button class="btn primary close2">Schließen</button></div></div>`;
      // unveränderter Inhalt: nichts neu zeichnen (Markierung, aufgeklappte Texte und PDF bleiben)
      if (ov && ov._html === html) return;
      const scroll = ov ? ov.querySelector(".dlg").scrollTop : 0;
      const opened = ov ? [...ov.querySelectorAll("details")].map((d) => d.open) : null;
      if (!ov) {
        ov = document.createElement("div");
        ov.className = "ov";
        this.shadowRoot.appendChild(ov);
      }
      ov.innerHTML = html;
      ov._html = html;
      if (opened) ov.querySelectorAll("details").forEach((d, i) => {
        if (i < opened.length) d.open = opened[i];
      });
      ov.querySelector(".dlg").scrollTop = scroll;
      // nur schließen, wenn Klick im dunklen Bereich beginnt und endet – nicht beim
      // Markieren von Text, das außerhalb des Dialogs losgelassen wird
      // (Block statt Ausdruck: ein Rückgabewert false würde das Markieren verhindern)
      ov.onmousedown = (ev) => {
        ov._down = ev.target === ov;
      };
      ov.onclick = (ev) => {
        if (ev.target === ov && ov._down !== false) this._closeDialog();
        ov._down = undefined;
      };
      ov.querySelector(".x").onclick = () => this._closeDialog();
      ov.querySelector(".close2").onclick = () => this._closeDialog();
      if (!this._escBound) {
        this._escBound = true;
        window.addEventListener("keydown", (ev) => {
          if (ev.key === "Escape" && this._dialog) this._closeDialog();
        });
      }
      ov.querySelectorAll("[data-copy]").forEach((el) =>
        el.addEventListener("click", async () => {
          const ok = await copyText(el.dataset.copy);
          el.textContent = ok ? "kopiert ✓" : "nicht möglich – bitte markieren";
        })
      );
      ov.querySelectorAll("[data-copyfrom]").forEach((el) =>
        el.addEventListener("click", async () => {
          const src = ov.querySelector(el.dataset.copyfrom);
          const text = src ? src.innerText.replace(/^🤖\s*/, "") : "";
          const ok = await copyText(text);
          el.textContent = ok ? "📋 kopiert ✓" : "📋 nicht möglich – bitte markieren";
        })
      );
      ov.querySelectorAll("[data-task]").forEach((el) =>
        el.addEventListener("click", () => {
          if (!this._hasSelection()) this._openTask(el.dataset.task);
        })
      );
      this._bindToggles(ov, () => {
        this._render();
        this._reopen();
      });
      ov.querySelectorAll("[data-preview]").forEach((el) =>
        el.addEventListener("click", () => {
          const box = ov.querySelector(".pv");
          box.innerHTML = `<iframe src="${esc(el.dataset.preview)}" title="Vorschau"></iframe>`;
        })
      );
      ov.querySelectorAll("[data-lang]").forEach((el) =>
        el.addEventListener("click", () => {
          this._lang = el.dataset.lang;
          ov.querySelectorAll("[data-lang]").forEach((t) => t.classList.toggle("on", t === el));
          ov.querySelectorAll("[data-langbox]").forEach((b) => (b.hidden = b.dataset.langbox !== this._lang));
        })
      );
      ov.querySelectorAll("[data-fs]").forEach((el) =>
        el.addEventListener("click", () => this._fullscreen(ov, el.dataset.fs))
      );
      ov.querySelectorAll("[data-print]").forEach((el) =>
        el.addEventListener("click", () => this._print(el.dataset.print))
      );
      if (bind) bind(ov);
    }

    _sourceHtml(item, opts = {}) {
      if (!item) return "";
      const files = item.files || [];
      const pdf = files.find(isPdf);
      const text = (item.body || "").trim();
      const fileText = (item.text || "").trim();
      return `<div class="src">
          <div class="lbl">${esc(item.kind_label)} · ${fmtDate(item.sent)}${item.sender ? " · " + esc(item.sender) : ""}</div>
          <h3>${esc(item.title)}</h3>
          ${this._summaryHtml(item)}
          ${(item.analysis_warnings || []).map(w => `<div class="info" role="note">⚠ ${esc(w)}</div>`).join("")}
          <div class="btns">
            ${files.map((f) => `<a class="btn" href="${esc(f.url)}" target="_blank" rel="noopener">📄 ${esc(f.name)}</a>${isPdf(f) ? `<button class="btn" data-print="${esc(f.url)}" title="${esc(f.name)} drucken">🖨 Drucken</button>` : ""}`).join("")}
            ${pdf ? `<button class="btn" data-preview="${esc(pdf.url)}">👁 PDF hier anzeigen</button><button class="btn" data-fs="${esc(pdf.url)}">⛶ Vollbild</button>` : ""}
            ${item.url ? `<a class="btn" href="${esc(item.url)}" target="_blank" rel="noopener">↗ Im Eltern-Portal</a>` : ""}
          </div>
          <div class="pv">${opts.preview && pdf ? `<iframe src="${esc(pdf.url)}" title="Vorschau"></iframe>` : ""}</div>
          ${text ? `<details ${opts.openText ? "open" : ""}><summary>Text der Mitteilung</summary><pre class="tx-body">${esc(text)}</pre><button class="cpb" data-copyfrom=".tx-body">📋 Text kopieren</button></details>` : ""}
          ${fileText ? `<details><summary>Text aus Anhängen</summary><pre class="tx-file">${esc(fileText)}</pre><button class="cpb" data-copyfrom=".tx-file">📋 Text kopieren</button></details>` : ""}
        </div>`;
    }

    // PDF im Vollbild; ohne Vollbild-Unterstützung (z. B. iPhone) in neuem Tab öffnen
    _fullscreen(ov, url) {
      const box = ov.querySelector(".pv");
      let frame = box.querySelector("iframe");
      if (!frame) {
        box.innerHTML = `<iframe src="${esc(url)}" title="Vorschau"></iframe>`;
        frame = box.querySelector("iframe");
      }
      const req = box.requestFullscreen || box.webkitRequestFullscreen;
      if (!req) {
        window.open(url, "_blank", "noopener");
        return;
      }
      const leave = () => {
        if (!(document.fullscreenElement || document.webkitFullscreenElement)) {
          box.classList.remove("fs");
          document.removeEventListener("fullscreenchange", leave);
          document.removeEventListener("webkitfullscreenchange", leave);
        }
      };
      box.classList.add("fs");
      document.addEventListener("fullscreenchange", leave);
      document.addEventListener("webkitfullscreenchange", leave);
      Promise.resolve(req.call(box)).catch(() => {
        box.classList.remove("fs");
        window.open(url, "_blank", "noopener");
      });
    }

    // PDF drucken: unsichtbar laden und den Druckdialog des Browsers öffnen
    _print(url) {
      const old = document.getElementById("eltern-portal-schulmanager-print");
      if (old) old.remove();
      const frame = document.createElement("iframe");
      frame.id = "eltern-portal-schulmanager-print";
      frame.style.cssText = "position:fixed;right:0;bottom:0;width:1px;height:1px;border:0;opacity:0;";
      frame.src = url;
      frame.onload = () => {
        try {
          frame.contentWindow.focus();
          frame.contentWindow.print();
        } catch (e) {
          window.open(url, "_blank", "noopener");
        }
      };
      document.body.appendChild(frame);
    }

    // KI-Zusammenfassung mit einem Reiter je Sprache (Einstellung „Sprachen der KI-Zusammenfassung“)
    _summaryHtml(item) {
      const langs = Object.keys(item.summaries || {}).sort((a, b) => LANG_ORDER.indexOf(a) - LANG_ORDER.indexOf(b));
      if (!langs.length) return item.summary ? `<div class="summary sm-only">🤖 ${esc(item.summary)}</div><button class="cpb" data-copyfrom=".sm-only">📋 Zusammenfassung kopieren</button>` : "";
      this._lang = this._lang && langs.includes(this._lang) ? this._lang : langs[0];
      const tabs = langs.length > 1
        ? `<div class="ltabs">${langs.map((l) => `<button class="ltab ${l === this._lang ? "on" : ""}" data-lang="${esc(l)}">${esc(LANG_NAMES[l] || l)}</button>`).join("")}</div>`
        : "";
      return `${tabs}${langs.map((l) => `<div class="summary" data-langbox="${esc(l)}" ${l === this._lang ? "" : "hidden"}>🤖 ${esc(item.summaries[l])}</div>`).join("")}<button class="cpb" data-copyfrom="[data-langbox]:not([hidden])">📋 Zusammenfassung kopieren</button>`;
    }

    async _openTask(id, silent) {
      let t;
      try {
        t = await this._ws({ type: `${DOMAIN}/task`, task_id: id });
      } catch (e) {
        if (!silent) console.error(`${NAME}:`, e);
        return;
      }
      this._dialog = { type: "task", id };
      const pay = t.amount_text
        ? `<div class="sec"><div class="lbl">Zahlung</div><div class="grid">
            <span class="k">Betrag</span><span><b>${esc(t.amount_text)}</b></span>
            ${t.payee ? `<span class="k">Empfänger</span><span>${esc(t.payee)}</span>` : ""}
            ${t.iban ? `<span class="k">IBAN</span><span>${esc(t.iban)}<span class="copy" data-copy="${esc(t.iban)}">kopieren</span></span>` : ""}
            ${t.reference ? `<span class="k">Verwendungszweck</span><span>${esc(t.reference)}<span class="copy" data-copy="${esc(t.reference)}">kopieren</span></span>` : ""}
          </div></div>`
        : "";
      const others = (t.item?.tasks || []).filter((o) => o.id !== t.id);
      const body = `
        <div class="sec"><div class="lbl">Status</div>
          <div class="seg">${STATUS.map(
            ([k, label, icon]) => `<button class="${k} ${t.status === k ? "on" : ""}" data-status="${k}"><ha-icon icon="${icon}"></ha-icon>${label}</button>`
          ).join("")}</div></div>
        <div class="sec"><div class="lbl">Fällig</div>
          <input type="date" class="due-in" value="${esc(t.due || "")}">
          ${t.due && t.status !== "erledigt" ? `<div class="sub" style="margin-top:4px">${daysText(t.days)}</div>` : ""}
          ${t.calendar ? `<div class="btns">${calButtons(t.calendar)}</div>` : ""}
        </div>
        ${pay}
        ${t.details ? `<div class="sec"><div class="lbl">Details</div><div>${esc(t.details)}</div></div>` : ""}
        ${t.source === "regeln" ? `<div class="warn">⚠️ Ohne KI erkannt – bitte prüfen.</div>` : ""}
        <div class="sec"><div class="lbl">Kommentar</div>
          <textarea class="cm" placeholder="z. B. „Überwiesen am 2.10.“ oder „Zettel liegt im Ranzen“">${esc(t.comment || "")}</textarea>
          <div class="btns"><button class="btn primary save-cm">Kommentar speichern</button><span class="saved-msg">${t.comment_at ? `<span class="sub">zuletzt ${fmtDate(t.comment_at)}</span>` : ""}</span></div>
        </div>
        ${t.item ? `<div class="sec"><div class="lbl">Quelle</div>${this._sourceHtml(t.item, { openText: !t.item.files.length })}</div>` : `<div class="sec sub">${t.source==='klassenbuch'?`Hausaufgabe aus dem Klassenbuch.${/^https?:\/\//.test(t.source_url||'')?` <a href="${esc(t.source_url)}" target="_blank" rel="noopener">Im Klassenbuch öffnen</a>`:''}`:'Eigene Aufgabe (ohne Mitteilung).'}</div>`}
        ${others.length ? `<div class="sec"><div class="lbl">Weitere Aufgaben aus dieser Mitteilung</div>${this._taskList(others, "")}</div>` : ""}
      `;
      this._showDialog(`${esc(t.icon)} ${esc(datedTitle(t.published, t.title, true))}${t.child_name ? ` <span class="sub">· ${esc(t.child_name)}</span>` : ""}`, body, (ov) => {
        ov.querySelectorAll("[data-status]").forEach((b) =>
          b.addEventListener("click", async () => {
            await this._call("update_task", { task_id: t.id, status: b.dataset.status });
            this._openTask(t.id, true);
          })
        );
        ov.querySelector(".due-in").addEventListener("change", async (ev) => {
          await this._call("update_task", { task_id: t.id, due: ev.target.value || null });
        });
        const ta = ov.querySelector(".cm");
        ta.addEventListener("focus", () => (this._editing = true));
        ta.addEventListener("blur", () => (this._editing = false));
        ov.querySelector(".save-cm").addEventListener("click", async () => {
          await this._call("update_task", { task_id: t.id, comment: ta.value });
          this._editing = false;
          ov.querySelector(".saved-msg").innerHTML = `<span class="saved">gespeichert ✓</span>`;
        });
      });
      return true;
    }

    async _openItem(uid, silent) {
      let i;
      try {
        i = await this._ws({ type: `${DOMAIN}/item`, item_id: uid });
      } catch (e) {
        if (!silent) console.error(`${NAME}:`, e);
        return;
      }
      this._dialog = { type: "item", id: uid };
      if (!i.read && !silent) {
        this._call("mark_read", { item_id: uid });
        i.read = true;
      }
      const status = i.status || "offen";
      const body = `
        <div class="sec"><div class="lbl">Status</div>
          <div class="seg">${STATUS.map(
            ([k, label, icon]) => `<button class="${k} ${status === k ? "on" : ""}" data-istatus="${k}"><ha-icon icon="${icon}"></ha-icon>${label}</button>`
          ).join("")}</div></div>
        ${this._sourceHtml(i, { openText: true })}
        <div class="sec"><div class="lbl">Aufgaben aus dieser Mitteilung</div>
          ${i.tasks.length ? this._taskList(i.tasks, "") : `<div class="sub">Keine – reine Information.</div>`}</div>
        <div class="btns">
          <button class="btn mark">${i.read ? "Als ungelesen markieren" : "Als gelesen markieren"}</button>
          <button class="btn re">🤖 Neu auswerten</button>
        </div>`;
      this._showDialog(`${i.urgency === "hoch" && status !== "erledigt" ? "🔴 " : ""}${esc(datedTitle(i.sent && i.sent.slice(0, 10), i.title, true))}`, body, (ov) => {
        ov.querySelectorAll("[data-istatus]").forEach((b) =>
          b.addEventListener("click", async () => {
            const next = b.dataset.istatus;
            await this._call("update_item", { item_id: uid, status: next });
            // erledigt: Mitteilung wandert in den Reiter „Erledigt“, Dialog schließen
            if (next === "erledigt") this._closeDialog();
            else this._openItem(uid, true);
          })
        );
        ov.querySelector(".mark").addEventListener("click", async () => {
          await this._call("mark_read", { item_id: uid, read: !i.read });
          this._openItem(uid, true);
        });
        ov.querySelector(".re").addEventListener("click", async (ev) => {
          await this._call("reanalyze", { item_id: uid });
          ev.target.textContent = "wird ausgewertet …";
        });
      });
      return true;
    }
  }


  // ================================================================
  // Gemeinsame Helfer für Termine und Stundenplan
  // ================================================================
  const WD = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
  const WD_LONG = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"];
  const CHILD_COLORS = ["#1e88e5", "#8e24aa", "#00897b", "#f4511e", "#6d4c41"];
  const isoDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const parseDay = (iso) => {
    const [y, m, d] = iso.split("-").map(Number);
    return new Date(y, m - 1, d);
  };
  const addDays = (iso, n) => {
    const d = parseDay(iso);
    d.setDate(d.getDate() + n);
    return isoDay(d);
  };
  // Montag der angezeigten Woche: aktuelle Woche, am Wochenende die nächste
  const weekMonday = (today, offset = 0) => {
    const wd = parseDay(today).getDay() || 7;
    return addDays(today, (wd >= 6 ? 8 - wd : 1 - wd) + 7 * offset);
  };
  // ISO-Kalenderwoche
  const isoWeek = (iso) => {
    const d = parseDay(iso);
    const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
    t.setUTCDate(t.getUTCDate() + 4 - (t.getUTCDay() || 7));
    const y0 = new Date(Date.UTC(t.getUTCFullYear(), 0, 1));
    return Math.ceil(((t - y0) / 864e5 + 1) / 7);
  };
  const dayLabel = (iso, today) => {
    const d = parseDay(iso);
    const base = `${WD[d.getDay()]} ${fmtShort(iso)}`;
    if (iso === today) return `Heute · ${base}`;
    if (iso === addDays(today, 1)) return `Morgen · ${base}`;
    if (iso === addDays(today, -1)) return `Gestern · ${base}`;
    return base;
  };
  // Fächer-Kürzel bayerischer Schulen -> Klartext (nur zur Anzeige)
  const SUBJECTS = {
    D: "Deutsch", M: "Mathematik", E: "Englisch", F: "Französisch", L: "Latein", Sp: "Spanisch", Spa: "Spanisch", It: "Italienisch", Gr: "Griechisch",
    Ku: "Kunst", Mu: "Musik", Geo: "Geographie", G: "Geschichte", B: "Biologie", C: "Chemie", Ph: "Physik", Inf: "Informatik", NuT: "Natur und Technik",
    WR: "Wirtschaft und Recht", Sk: "Sozialkunde", PuG: "Politik und Gesellschaft", Ev: "Ev. Religion", K: "Kath. Religion", Eth: "Ethik",
    Sm: "Sport (Jungen)", Sw: "Sport (Mädchen)", S: "Sport", Smw: "Sport", IntÜ: "Intensivierung", Int: "Intensivierung", Ch: "Chor", Orch: "Orchester",
    Wi: "Wirtschaftsinformatik", Chor: "Chor", TTennis: "Tischtennis", Schwim: "Schwimmen", Fussball: "Fußball", Stimm: "Stimmbildung", Schach: "Schach", Big: "Big Band", Theater: "Theater", MbO: "Berufsorientierung", BO: "Berufsorientierung", P: "Profilfach", PSem: "P-Seminar", WSem: "W-Seminar", KR: "Klassenleiterstunde", KLS: "Klassenleiterstunde",
  };
  // Kürzel -> Klartext, z. B. "B" -> "Biologie", "MInt" -> "Mathematik (Intensivierung)",
  // "Sm/Sw" -> "Sport", "Ev/K/Eth" -> "Religion / Ethik", "Ku_Wahl_Foto" -> "Kunst (Wahlfach)"
  const SUFFIX = [[/Wahl/i, "Wahlfach"], [/^Int|_Int/, "Intensivierung"], [/(^|_)F[öo]/, "Förderunterricht"]];
  const SPORT = new Set(["Sm", "Sw", "S", "Smw"]);
  const RELIGION = new Set(["Ev", "K", "Eth"]);
  const partName = (p) => {
    if (SPORT.has(p)) return "Sport";
    if (SUBJECTS[p]) return SUBJECTS[p];
    // iF / iL = Intensivierung, PhÜ = Übung
    if (/^i[A-ZÄÖÜ]/.test(p) && SUBJECTS[p.slice(1)]) return `${SUBJECTS[p.slice(1)]} (Intensivierung)`;
    if (/Ü$/.test(p) && SUBJECTS[p.slice(0, -1)]) return `${SUBJECTS[p.slice(0, -1)]} (Übung)`;
    // Fach + Zusatz direkt angehängt (MInt) oder mit Unterstrich (D_Fö, Ku_Wahl_Foto, NuT_NWw)
    const m = p.match(/^([A-ZÄÖÜ][a-zäöü]*?)_?((?:Int|Wahl|F[öo])\w*)?(?:_(.*))?$/);
    const pieces = p.split("_");
    for (const [base, rest] of [[pieces[0], pieces.slice(1).join("_")], [m && m[1], m && (m[2] || "")]]) {
      if (!base || !(SUBJECTS[base] || SPORT.has(base))) continue;
      const name = SPORT.has(base) ? "Sport" : SUBJECTS[base];
      const extra = SUFFIX.find(([re]) => re.test(rest || ""));
      if (base === "Big" && /^Band/.test(rest || "")) return /Wahl/i.test(rest) ? "Big Band (Wahlfach)" : "Big Band";
      return extra ? `${name} (${extra[1]})` : name;
    }
    const wahl = p.match(/^(.*?)_Wahl/i);
    if (wahl) return `${wahl[1].replace(/_/g, " ")} (Wahlfach)`;
    return p.replace(/_/g, " ");
  };
  const fullName = (s) => {
    if (!s) return "";
    const parts = String(s).split("/").map((x) => x.trim()).filter(Boolean);
    if (parts.length > 1 && parts.every((x) => RELIGION.has(x))) return "Religion / Ethik";
    return [...new Set(parts.map(partName))].join(" / ");
  };
  // Kurzform für die Wochenansicht in schmalen Karten, z. B. "Mathematik (Intensivierung)" -> "Mathe Int."
  const SHORT = [
    [/\s*\(Intensivierung\)/g, " Int."], [/\s*\(Übung\)/g, " Ü"], [/\s*\(Wahlfach\)/g, " (W)"], [/\s*\(Förderunterricht\)/g, " Förd."],
    [/Mathematik/g, "Mathe"], [/Englisch/g, "Engl."], [/Französisch/g, "Franz."], [/Spanisch/g, "Span."], [/Italienisch/g, "Ital."],
    [/Griechisch/g, "Griech."], [/Biologie/g, "Bio"], [/Geschichte/g, "Gesch."], [/Geographie/g, "Geo"], [/Informatik/g, "Info"],
    [/Natur und Technik/g, "NuT"], [/Religion \/ Ethik/g, "Reli/Eth"], [/Ev\. Religion/g, "Ev. Reli"], [/Kath\. Religion/g, "Kath. Reli"],
    [/Berufsorientierung/g, "BO"], [/Wirtschaft und Recht/g, "WR"], [/Wirtschaftsinformatik/g, "WIn"], [/Sozialkunde/g, "Sozi"],
    [/Politik und Gesellschaft/g, "PuG"], [/Klassenleiterstunde/g, "KL-Std."], [/Intensivierung/g, "Int."], [/Stimmbildung/g, "Stimmb."],
    [/Tischtennis/g, "TT"], [/Schwimmen/g, "Schwimm."], [/Orchester/g, "Orch."], [/Profilfach/g, "Profil"],
  ];
  const shortName = (s) => SHORT.reduce((t, [re, r]) => t.replace(re, r), fullName(s)).replace(/\s*\/\s*/g, "/");
  const lessonNums = (txt) => {
    const nums = String(txt || "").match(/\d+/g) || [];
    if (nums.length === 2 && /-|–|bis/.test(txt)) {
      const out = [];
      for (let i = Number(nums[0]); i <= Number(nums[1]); i++) out.push(String(i));
      return out;
    }
    return nums;
  };
  const clip = (t, n = 280) => {
    const v = String(t || "").replace(/\s+/g, " ").trim();
    return v.length > n ? v.slice(0, n - 1).trimEnd() + " …" : v;
  };
  const room = (r) => String(r || "").replace(/^\/+|\/+$/g, "");
  // Änderung in Klartext, ohne Kürzel und ohne Stundennummer (steht schon in der Zeile)
  const changeText = (e) => {
    const subj = fullName(e.subject || e.old_subject || "");
    const info = String(e.info || "").trim();
    const r = room(e.room);
    let t;
    if (e.kind === "entfall") {
      t = `${subj ? subj + " " : ""}entfällt`;
      if (info && !/^entf[aä]llt\.?$/i.test(info)) t += ` – ${info}`;
      return t;
    }
    if (e.kind === "raum") {
      t = `Raumänderung${r ? ": Raum " + (e.original_room ? room(e.original_room) + " → " : "") + r : ""}`;
      if (info && !/^raum(änderung|wechsel)\.?$/i.test(info)) t += ` – ${info}`;
      return t;
    }
    t = `Vertretung${subj ? ": " + subj : ""}${e.substitute ? " bei " + (e.substitute_label || e.substitute) : ""}${r ? ", Raum " + r : ""}`;
    if (e.old_subject) t += ` (statt ${fullName(e.old_subject)})`;
    if (info) t += ` – ${info}`;
    return t;
  };
  // Schulaufgaben/Tests einem Fach im Stundenplan zuordnen (Wortanfang, 6 Buchstaben)
  const stems = (txt) =>
    String(txt || "").toLowerCase().replace(/[^a-zäöüß]+/g, " ").split(" ").filter((w) => w.length >= 4).map((w) => w.slice(0, 6));
  const sameSubject = (examSubject, lessonSubject) => {
    const a = stems(examSubject);
    const b = stems(fullName(lessonSubject) + " " + lessonSubject);
    return a.some((x) => b.includes(x));
  };
  const EXAM_LABEL = { schulaufgabe: ["📝", "Schulaufgabe", "exam-sa"], test: ["✏️", "Test", "exam-test"] };
  const KIND_LABEL = { entfall: "entfällt", vertretung: "Vertretung", raum: "Raum" };
  const KIND_SHORT = { entfall: "entfällt", vertretung: "Vertr.", raum: "Raum" };
  const EXAM_SHORT = { schulaufgabe: "SA", test: "Test" };

  class SchulmanagerTermineCard extends SchulmanagerCard {
    getCardSize() {
      return 6;
    }


    _render() {
      let html = `<ha-card>`;
      if (this._config.title) html += `<h1 class="card-header" style="margin:0;padding:0 16px 8px">${esc(this._config.title)}</h1>`;
      if (this._error) html += /unknown command|not.*(loaded|set ?up)|nicht eingerichtet/i.test(this._error) ? `<div class="empty">Eltern Portal Manager startet noch …</div>` : `<div class="empty">${NAME}: ${esc(this._error)}</div>`;
      else if (!this._data) html += `<div class="empty">Lade …</div>`;
      else html += this._agendaHtml();
      html += `</ha-card>`;
      this._setContent(html);
      this._bindAgenda();
    }

    _agendaHtml() {
      const d = this._data;
      const today = d.today || isoDay(new Date());
      const multi = d.children.length > 1;
      const colors = {};
      d.children.forEach((c, i) => (colors[c.key] = CHILD_COLORS[i % CHILD_COLORS.length]));
      this._events = {};
      let events = [];
      const archived = [];
      for (const c of d.children) for (const e of c.events || []) {
        const key = `${c.key}:${e.uid}`;
        this._events[key] = { ...e, child: c.key, child_name: c.name };
        (e.archived ? archived : events).push(this._events[key]);
      }
      const range = this._range || "2w";
      const archiveView = range === "archive";
      const limit = range === "2w" ? addDays(today, 14) : addDays(today, 400);
      const shown = archiveView ? archived.slice() : events.filter((e) => e.date <= limit);
      const hidden = archiveView ? 0 : events.length - shown.length;
      shown.sort((a, b) => (a.date + (a.time || "")).localeCompare(b.date + (b.time || "")) || a.title.localeCompare(b.title));
      const groups = [];
      const over = archiveView ? [] : shown.filter((e) => (e.until || e.date) < today && e.task_id);
      if (over.length) groups.push(["over", "Überfällig", over]);
      const byDay = {};
      for (const e of shown) {
        if (!archiveView && (e.until || e.date) < today && e.task_id) continue;
        const day = e.date < today && e.until ? today : e.date;
        (byDay[day] = byDay[day] || []).push(e);
      }
      for (const day of Object.keys(byDay).sort()) groups.push([day, dayLabel(day, today), byDay[day]]);
      let html = `<div class="bar">
          <button class="pill ${range === "2w" ? "on" : ""}" data-range="2w">Nächste 2 Wochen</button>
          <button class="pill ${range === "all" ? "on" : ""}" data-range="all">Alle${range === "2w" && hidden ? ` (+${hidden})` : ""}</button>
          <button class="pill ${archiveView ? "on" : ""}" data-range="archive" title="Archivierte Termine und Fristen anzeigen">🗃️ Archiv${archived.length ? ` (${archived.length})` : ""}</button>
        </div>`;
      if (!groups.length) html += archiveView
        ? `<div class="empty">Das Archiv ist leer. Einträge lassen sich mit dem roten × hierher schieben.</div>`
        : `<div class="empty">Keine Termine ${range === "2w" ? "in den nächsten zwei Wochen" : "geplant"} 🎉</div>`;
      for (const [key, label, list] of groups) {
        html += `<div class="day ${key === today ? "today" : key === "over" ? "over" : ""}">${esc(label)}</div>`;
        for (const e of list) {
          const sub = e.category === "entfall" || e.category === "vertretung" || e.category === "raum" ? e.category : "";
          const time = e.time ? e.time : e.until ? "bis " + fmtShort(e.until) : "";
          const rawKey = e.child + ":" + e.uid;
          const evKey = esc(rawKey);
          const isOpen = this._evOpen.has(rawKey);
          const detail = e.task_id ? "Aufgabe öffnen ›" : e.item_uid ? "Mitteilung öffnen ›" : "";
          const acts = isOpen
            ? `<div class="acts">${detail ? `<button class="btn sm" data-open="${evKey}">${detail}</button>` : ""}${this._calHtml(e.child, e.uid)}</div>`
            : "";
          html += `<div class="ev ${sub} ${e.archived ? "archived" : ""} ${isOpen ? "open" : ""}" data-ev="${evKey}" aria-expanded="${isOpen}">
              <span class="ic">${esc(e.icon)}</span>
              <span class="tm">${esc(time)}</span>
              <div class="main"><div class="t">${esc(e.title)}</div>
                <div class="hv">${e.hover ? `<div>${esc(clip(e.hover))}</div>` : ""}${acts}</div></div>
              ${multi ? `<span class="who" style="background:${colors[e.child]}">${esc(e.child_name)}</span>` : ""}
              <button class="arc" data-arc="${evKey}" title="${e.archived ? "Reaktivieren: zurück in die Termine & Fristen" : "Ins Archiv verschieben"}" aria-label="${e.archived ? "Reaktivieren" : "Ins Archiv verschieben"}">${e.archived ? "↩️" : "×"}</button>
            </div>`;
        }
      }
      // Legende: alle Kategorien, die in der Liste vorkommen
      const legend = d.legend || {};
      const cats = [...new Set(shown.map((e) => e.category))];
      const order = Object.keys(legend);
      cats.sort((a, b) => order.indexOf(a) - order.indexOf(b));
      if (cats.length || multi) {
        let body = "";
        for (const c of cats) {
          const [icon, label] = legend[c] || ["📅", c];
          body += `<span>${esc(icon)} ${esc(label)}</span>`;
        }
        if (multi) for (const c of d.children) body += `<span><i style="background:${colors[c.key]}"></i>${esc(c.name)}</span>`;
        body += `<div>Maus auf einen Eintrag halten zeigt die Kurzbeschreibung. Antippen bzw. Klicken klappt ihn auf und wieder zu – mit Details und „📅 In Kalender eintragen“.</div>`;
        html += this._legendHtml("termine", body);
      }
      return html;
    }

    _bindAgenda() {
      const root = this.shadowRoot.getElementById("sm-c");
      this._bindLegends(root);
      root.querySelectorAll("[data-range]").forEach((el) =>
        el.addEventListener("click", () => {
          this._range = el.dataset.range;
          this._render();
        })
      );
      root.querySelectorAll("[data-arc]").forEach((el) =>
        el.addEventListener("click", (m) => {
          m.stopPropagation();
          this._hideTip();
          this._toggleArchive(el.dataset.arc, el);
        })
      );
      root.querySelectorAll("[data-open]").forEach((el) =>
        el.addEventListener("click", (m) => {
          m.stopPropagation();
          this._hideTip();
          const ev = this._events[el.dataset.open];
          if (!ev) return;
          if (ev.task_id) this._openTask(ev.task_id);
          else if (ev.item_uid) this._openItem(ev.item_uid);
        })
      );
      // Alle Einträge gleich (#15): Antippen/Klicken klappt auf und zu; der Zustand
      // bleibt beim Aktualisieren der Karte erhalten. Die Kurzbeschreibung als
      // schwebender Hinweis nur mit Maus – auf Touch-Geräten blieb sie sonst stehen.
      root.querySelectorAll("[data-ev]").forEach((el) => {
        const key = el.dataset.ev;
        const ev = this._events[key];
        if (!ev) return;
        el.addEventListener("pointerenter", (m) => {
          if (m.pointerType === "mouse" && !this._evOpen.has(key)) this._showTip(ev, m);
        });
        el.addEventListener("pointermove", (m) => {
          if (m.pointerType === "mouse") this._moveTip(m);
        });
        el.addEventListener("pointerleave", () => this._hideTip());
        el.addEventListener("click", (m) => {
          if (m.target.closest("a, button")) return;
          if (this._hasSelection && this._hasSelection()) return;
          this._hideTip();
          if (this._evOpen.has(key)) this._evOpen.delete(key);
          else this._evOpen.add(key);
          this._render();
        });
      });
    }

    async _toggleArchive(key, btn) {
      const ev = this._events && this._events[key];
      if (!ev) return;
      const archive = !ev.archived;
      if (btn) btn.disabled = true;
      try {
        await this._call(archive ? "archive_event" : "unarchive_event", { child: ev.child, event_id: ev.uid });
        // sofort umsortieren, die Daten vom Server folgen über das Abo
        const c = this._data && this._data.children.find((x) => x.key === ev.child);
        const e = c && (c.events || []).find((x) => x.uid === ev.uid);
        if (e) e.archived = archive;
        this._render();
      } catch (err) {
        if (btn) btn.disabled = false;
        alert(`${NAME}: ${err && err.message ? err.message : err}`);
      }
    }

    _showTip(ev, m) {
      this._hideTip();
      const legend = (this._data && this._data.legend) || {};
      const cat = legend[ev.category];
      const tip = document.createElement("div");
      tip.className = "tip";
      const when = `${dayLabel(ev.date, this._data.today)}${ev.time ? ", " + ev.time + (ev.time_end && ev.time_end !== ev.time ? "–" + ev.time_end : "") : ""}${ev.until ? " bis " + fmtShort(ev.until) : ""}`;
      tip.innerHTML = `<b>${esc(ev.icon)} ${esc(ev.title)}</b>
        ${ev.hover ? `<div>${esc(clip(ev.hover))}</div>` : ""}
        <div class="k">${esc(when)}${ev.location ? " · " + esc(ev.location) : ""}${cat ? " · " + esc(cat[1]) : ""}${this._data.children.length > 1 ? " · " + esc(ev.child_name) : ""}</div>
        <div class="k">Klicken zum Aufklappen${ev.task_id || ev.item_uid ? " (Details, In Kalender eintragen)" : " (In Kalender eintragen)"}</div>`;
      this.shadowRoot.appendChild(tip);
      this._tip = tip;
      this._moveTip(m);
    }

    _moveTip(m) {
      const tip = this._tip;
      if (!tip) return;
      const pad = 14;
      let x = m.clientX + pad;
      let y = m.clientY + pad;
      const r = tip.getBoundingClientRect();
      if (x + r.width > window.innerWidth - 8) x = Math.max(8, m.clientX - r.width - pad);
      if (y + r.height > window.innerHeight - 8) y = Math.max(8, m.clientY - r.height - pad);
      tip.style.left = `${x}px`;
      tip.style.top = `${y}px`;
    }

    _hideTip() {
      if (this._tip) this._tip.remove();
      this._tip = null;
    }
  }

  class SchulmanagerStundenplanCard extends SchulmanagerCard {
    getCardSize() {
      return 7;
    }

    _render() {
      let html = `<ha-card><style>
        ha-card {overflow:clip}
        .week-return {position:sticky;top:var(--header-height,56px);z-index:2;padding:8px 16px;background:var(--ha-card-background,var(--card-background-color,#fff))}
        .week-return button {min-height:44px;padding:0 14px;border:1px solid var(--primary-color);color:var(--primary-color);font-weight:600}
        .wk th:first-child {width:6.4em}
        .wk th .r {white-space:nowrap}
        .pause-row th,.pause-row td,.day-pause {background:color-mix(in srgb,var(--card-background-color,#fff) 92%,#44966b);color:var(--secondary-text-color)}
        .pause-row th,.pause-row td {vertical-align:middle}
        .pause-row th .r {font-size:.88em}
        .pause-label {display:flex;align-items:center;justify-content:center;gap:12px;min-height:22px;font-size:11px;font-weight:500;letter-spacing:.02em}
        .pause-label::before,.pause-label::after {content:"";height:1px;background:color-mix(in srgb,var(--divider-color) 70%,#44966b);flex:1;max-width:110px}
        .pause-long .pause-label {min-height:34px}
        .pause-mark {font-size:12px;font-weight:700}
        .day-pause {display:flex;align-items:center;gap:16px;border-block:1px solid var(--divider-color);padding:5px 16px}
        .day-pause .pause-time {font-size:11px;white-space:nowrap;width:124px;flex:none}
        .day-pause .pause-label {flex:1}
        .pause-row .pause-label {gap:6px;flex-wrap:wrap}
        .lesson-change-form{display:grid;gap:8px;margin-top:10px}.lesson-change-form label{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.lesson-change-form input[type=date]{min-height:40px;max-width:100%;font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:5px}.lesson-change-form input[type=checkbox]{min-width:20px;min-height:20px}.lesson-change-source{font-size:.85em;line-height:1.5;overflow-wrap:anywhere}
        .schedule-entry {padding:10px;margin:6px 0;border-left:4px solid var(--primary-color);background:var(--secondary-background-color);overflow-wrap:anywhere}
        .schedule-entry.holiday {border-color:#44966b}
        .schedule-entry.proposed {border-color:#db9b21}
        .schedule-entry button,.schedule-settings button {min-height:44px;max-width:100%;white-space:normal}
        .schedule-settings {margin:8px 0;display:flex;gap:6px;flex-wrap:wrap}
        .schedule-source {font-size:.85em;color:var(--secondary-text-color)}
        .holiday-cell {background:var(--secondary-background-color)}
        .week-appointment {display:flex;align-items:flex-start;gap:3px;width:100%;max-width:100%;min-width:0;min-height:28px;padding:3px;margin:2px 0;border:0;border-left:2px solid var(--primary-color);border-radius:3px;background:var(--secondary-background-color);color:var(--primary-text-color);font:inherit;line-height:18px;text-align:left;cursor:pointer;overflow:hidden}
        .week-appointment .appointment-icon {flex:none}
        .week-appointment .appointment-title {display:-webkit-box;min-width:0;max-height:36px;overflow:hidden;-webkit-box-orient:vertical;-webkit-line-clamp:2;line-clamp:2;white-space:normal;overflow-wrap:anywhere}
        .week-appointment.proposed {border-left-color:#db9b21}
        .week-appointment.holiday {border-left-color:#44966b}
      </style>`;
      if (this._config.title) html += `<h1 class="card-header" style="margin:0;padding:0 16px 8px">${esc(this._config.title)}</h1>`;
      if (this._error) html += /unknown command|not.*(loaded|set ?up)|nicht eingerichtet/i.test(this._error) ? `<div class="empty">Eltern Portal Manager startet noch …</div>` : `<div class="empty">${NAME}: ${esc(this._error)}</div>`;
      else if (!this._data) html += `<div class="empty">Lade …</div>`;
      else if (!this._data.children.length) html += `<div class="empty">Keine Kinder gefunden.</div>`;
      else for (const c of this._data.children) html += this._planHtml(c);
      html += `</ha-card>`;
      const root = this._setContent(html);
      root.querySelectorAll("[data-schedule-day]").forEach(el => el.addEventListener("click", () => {
        const child = el.dataset.child;
        this._rememberWeek(child, el);
        this._sel = {...this._sel,[child]:el.dataset.scheduleDay};
        this._week = {...this._week,[child]:false};
        this._scheduleOpen = `${child}:${el.dataset.uid}:${el.dataset.scheduleDay}`;
        this._render();
        const selected = [...this.shadowRoot.querySelectorAll("[data-schedule-open]")].find(button => button.dataset.scheduleOpen === this._scheduleOpen);
        selected?.scrollIntoView({block:"nearest"});
      }));
      root.querySelectorAll("[data-schedule-open]").forEach(el => el.addEventListener("click", () => {
        this._scheduleOpen = this._scheduleOpen === el.dataset.scheduleOpen ? null : el.dataset.scheduleOpen;
        this._render();
      }));
      root.querySelectorAll("[data-daylesson]").forEach(el => el.addEventListener("click", () => {
        this._selectedLesson = {child:el.dataset.child,lesson:el.dataset.daylesson};
        this._render();
      }));
      root.querySelectorAll(".lesson-change-form").forEach(form=>form.addEventListener("submit",event=>event.preventDefault()));
      root.querySelectorAll("[data-schedule-action]").forEach(el => el.addEventListener("click", async (event) => {
        event.stopPropagation();
        el.disabled = true;
        try {
          const data={child:el.dataset.child,event_id:el.dataset.uid,action:el.dataset.scheduleAction};
          const form=el.closest('.lesson-change-form');
          if(form && data.action==='confirm'){
            if(!form.reportValidity()){el.disabled=false;return;}
            data.start=form.querySelector('[data-change-start]').value;
            const end=form.querySelector('[data-change-end]').value;if(end)data.end=end;
            data.lesson_uids=[...form.querySelectorAll('[data-change-lesson]:checked')].map(input=>input.value);
          }
          await this._call("timetable_entry", data);
          await this._load();
        } catch (err) { this._error = err.message || String(err); }
        this._render();
      }));
      root.querySelectorAll("[data-schedule-option]").forEach(el => el.addEventListener("click", async () => {
        const c = this._data.children.find(c => c.key === el.dataset.child);
        const options = {messages:true,holidays:true,...c.schedule_options};
        options[el.dataset.scheduleOption] = !options[el.dataset.scheduleOption];
        try { await this._call("timetable_options", {child:c.key,...options}); await this._load(); }
        catch (err) { this._error = err.message || String(err); }
        this._render();
      }));
      root.querySelectorAll("[data-schedule-manage]").forEach(el => el.addEventListener("click", () => {
        this._manageSchedule = {...this._manageSchedule,[el.dataset.scheduleManage]:!this._manageSchedule?.[el.dataset.scheduleManage]};
        this._render();
      }));
      root.querySelectorAll("[data-schedule-rescan]").forEach(el => el.addEventListener("click", async () => {
        el.disabled = true;
        try { await this._call("rescan_schedule", {}); await this._load(); }
        catch (err) { this._error = err.message || String(err); }
        this._render();
      }));
      root.querySelectorAll("[data-day]").forEach((el) =>
        el.addEventListener("click", () => {
          this._rememberWeek(el.dataset.child, el);
          this._sel = { ...(this._sel || {}), [el.dataset.child]: el.dataset.day };
          this._week = { ...(this._week || {}), [el.dataset.child]: false };
          this._render();
        })
      );
      root.querySelectorAll("[data-week]").forEach((el) =>
        el.addEventListener("click", () => {
          if (!this._isWeek(el.dataset.week)) this._returnToWeek(el.dataset.week);
          else {
            this._week = { ...(this._week || {}), [el.dataset.week]: false };
            this._render();
          }
        })
      );
      root.querySelectorAll("[data-week-return]").forEach(el =>
        el.addEventListener("click", () => this._returnToWeek(el.dataset.weekReturn))
      );
      root.querySelectorAll("[data-wkoff]").forEach((el) =>
        el.addEventListener("click", () => {
          const k = el.dataset.child;
          const off = el.dataset.wkoff === "0" ? 0 : ((this._wkOff || {})[k] || 0) + Number(el.dataset.wkoff);
          this._wkOff = { ...(this._wkOff || {}), [k]: off };
          this._render();
        })
      );
      root.querySelectorAll("[data-cal]").forEach((el) =>
        el.addEventListener("click", (m) => {
          if (m.target.closest("a, button")) return;
          const key = el.dataset.cal;
          if (this._evOpen.has(key)) this._evOpen.delete(key);
          else this._evOpen.add(key);
          this._render();
        })
      );
      root.querySelectorAll("[data-lesson]").forEach((el) => el.addEventListener("click", () => {
        this._rememberWeek(el.dataset.child, el);
        this._sel = { ...(this._sel || {}), [el.dataset.child]: el.dataset.date };
        this._week = { ...(this._week || {}), [el.dataset.child]: false };
        this._selectedLesson = { child: el.dataset.child, lesson: el.dataset.lesson };
        this._render();
        const chosen = this.shadowRoot.querySelector(".lesson-selected");
        chosen?.scrollIntoView({ block: "nearest" });
        chosen?.focus({ preventScroll: true });
      }));
      this._bindLegends(root);
    }

    // Remember the dashboard's scrolling containers across the day-view rerender,
    // including Home Assistant containers outside this card's shadow root.
    _rememberWeek(key, trigger) {
      if (!this._isWeek(key)) return;
      const scroll = [];
      for (let el = this; el; el = el.parentElement || el.getRootNode()?.host) {
        if (el.scrollHeight > el.clientHeight || el.scrollWidth > el.clientWidth)
          scroll.push({el, top:el.scrollTop, left:el.scrollLeft});
      }
      this._weekReturn = {...this._weekReturn, [key]: {
        offset:this._wkOff?.[key] || 0, trigger:{...trigger.dataset}, scroll,
      }};
    }

    _returnToWeek(key) {
      const saved = this._weekReturn?.[key];
      this._week = {...this._week, [key]:true};
      if (saved) this._wkOff = {...this._wkOff, [key]:saved.offset};
      this._render();
      const candidates = this.shadowRoot.querySelectorAll("[data-lesson], [data-schedule-day], [data-day], [data-week]");
      const target = saved && [...candidates].find(el =>
        Object.entries(saved.trigger).every(([name,value]) => el.dataset[name] === value));
      (target || [...candidates].find(el => el.dataset.week === key))?.focus({preventScroll:true});
      if (saved) {
        delete this._weekReturn[key];
        requestAnimationFrame(() => {
          if (!this._isWeek(key) || !this.isConnected) return;
          for (const {el,top,left} of saved.scroll) if (el.isConnected)
            el.scrollTo({top,left,behavior:"instant"});
        });
      }
    }

    // Änderung aus dem Vertretungsplan; antippen zeigt „In Kalender eintragen“ (#12)
    _chgHtml(c, e) {
      const has = e.uid && (c.events || []).some((x) => x.uid === `vertretung-${e.uid}`);
      const uid = `vertretung-${e.uid}`;
      let html=has?`<div class="chg cal" data-cal="${esc(c.key + ":" + uid)}" title="Antippen: In Kalender eintragen">${esc(changeText(e))}${this._calRow(c.key, uid)}</div>`:`<div class="chg">${esc(changeText(e))}</div>`;
      if(e.lesson_change_uid){
        const source=(e.sources||[]).map(s=>/^https?:\/\//.test(s.url||'')?`<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title||'Mitteilung')}</a>`:esc(s.title||'Mitteilung')).join(' · ');
        html+=`<div class="lesson-change-source">Aus: ${source} ${this._scheduleButton(c,e.lesson_change_uid,'hide','Unterrichtsänderung entfernen')}</div>`;
      }
      return html;
    }

    _calRow(child, uid) {
      return this._evOpen.has(`${child}:${uid}`) ? `<div class="acts">${this._calHtml(child, uid)}</div>` : "";
    }

    // Wochenansicht aktiv? Ohne Klick gilt die Einstellung `view: week` der Karte.
    _isWeek(key) {
      const w = (this._week || {})[key];
      return w === undefined ? this._config.view === "week" : w;
    }

    // Datum des nächsten (oder heutigen) Tages mit diesem Wochentag
    _dateFor(weekday, today) {
      const t = parseDay(today);
      let diff = weekday - (t.getDay() || 7);
      if (diff < 0) diff += 7;
      return addDays(today, diff);
    }

    _defaultDay(c, today) {
      const now = new Date();
      const wd = parseDay(today).getDay();
      const todays = c.timetable.filter((l) => l.weekday === wd);
      const last = todays.length ? todays[todays.length - 1].end : null;
      const hhmm = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
      if (wd >= 1 && wd <= 5 && todays.length && (!last || hhmm < last)) return today;
      // sonst: nächster Schultag
      for (let i = 1; i <= 7; i++) {
        const iso = addDays(today, i);
        const w = parseDay(iso).getDay();
        if (w >= 1 && w <= 5 && (c.timetable.some((l) => l.weekday === w) || !c.timetable.length)) return iso;
      }
      return today;
    }

    _planHtml(c) {
      const today = this._data.today || isoDay(new Date());
      const subst = c.substitutions || { days: [] };
      const byDate = {};
      for (const d of subst.days || []) byDate[d.date] = d.entries;
      const sel = (this._sel || {})[c.key] || this._defaultDay(c, today);
      const multi = this._data.children.length > 1;
      const exams = {};
      for (const e of c.events || []) if (EXAM_LABEL[e.category]) (exams[e.date] = exams[e.date] || []).push(e);
      this._exams = exams;
      let html = `<div class="child">`;
      const options = {messages:true,holidays:true,...c.schedule_options};
      html += `<div class="schedule-settings"><button class="pill" data-child="${esc(c.key)}" data-schedule-option="messages" aria-pressed="${options.messages}">Mitteilungstermine ${options.messages ? "an" : "aus"}</button><button class="pill" data-child="${esc(c.key)}" data-schedule-option="holidays" aria-pressed="${options.holidays}">Ferien ${options.holidays ? "an" : "aus"}</button><button class="pill" data-schedule-manage="${esc(c.key)}" aria-expanded="${!!this._manageSchedule?.[c.key]}">Archiv</button></div>`;
      const progress = this._data.schedule_progress;
      if (progress) html += `<div class="info">Archivprüfung: ${progress.total - progress.pending} / ${progress.total} Mitteilungen · ${progress.failed} fehlgeschlagen${progress.fallback ? ` · ${progress.fallback} mit lokalen Terminvorschlägen` : ""} · ${progress.unreadable} mit Anhängen ohne auslesbaren Text <button class="pill" data-schedule-rescan>Archiv erneut prüfen</button></div>`;
      if (options.holidays && (today < "2024-07-29" || today > "2030-09-09")) html += `<div class="info">Ferien außerhalb Juli 2024 bis September 2030 sind noch nicht hinterlegt.</div>`;
      const pending = options.messages ? (c.schedule || []).filter(e => !e.hidden && e.status === "proposed" && (e.kind==='lesson_change' ? (!e.end || e.end>=today) : (e.repeat_until || e.end || e.date) >= today)) : [];
      if (pending.length) {
        html += `<div class="day">Relevanz bestätigen · ${esc(c.name)}</div><div class="info">${pending.some(e=>e.kind==='lesson_change')?'Bitte betroffenen Unterricht und Zeitraum prüfen. Ohne Bestätigung bleiben unklare Unterrichtsänderungen wirkungslos.':`Mitteilungen können Angebote für die ganze Klasse enthalten. Bitte bestätige, welche Termine für ${esc(c.name)} relevant sind.`}</div>`;
        for (const e of pending) html += this._scheduleEntry(c, e, null);
      }
      if (this._manageSchedule?.[c.key]) {
        const entries = (c.schedule || []).filter(e => e.kind !== "holiday" || e.hidden);
        const inactive = e => this._scheduleInactive(e, today) || (e.kind === "holiday" ? !options.holidays : !options.messages);
        const archivedEntries = entries.filter(e => inactive(e) && !this._scheduleEnded(e, today));
        const hiddenLessons = (c.timetable || []).filter(l => l.hidden);
        html += `<div class="day">Archiv (${archivedEntries.length+hiddenLessons.length})</div>`;
        if(!archivedEntries.length && !hiddenLessons.length) html += `<div class="info">Keine archivierten Einträge.</div>`;
        for (const e of archivedEntries) html += this._scheduleEntry(c, e, null, true);
        for (const l of hiddenLessons) html += `<div class="schedule-entry">${esc(fullName(l.subject))} · ${esc(WD[l.weekday])} · Stunde ${esc(l.lesson)} ${this._scheduleButton(c, l.schedule_uid, "restore", "Wiederherstellen")}</div>`;
      }

      if (multi || this._config.show_name) html += `<div class="head"><div class="name">${esc(c.name)}</div>${c.classname ? `<div class="sub">Klasse ${esc(c.classname)}</div>` : ""}</div>`;
      // Tagesauswahl Mo–Fr (+ Tage aus dem Vertretungsplan)
      html += `<div class="bar">`;
      for (let wd = 1; wd <= 5; wd++) {
        const iso = this._dateFor(wd, today);
        const n = (byDate[iso] || []).length;
        const ex = (exams[iso] || []).map((e) => EXAM_LABEL[e.category][0]).join("");
        const tip = [`${WD_LONG[wd]} ${fmtShort(iso)}`, ...(exams[iso] || []).map((e) => e.title)].join("\n");
        html += `<button class="pill ${iso === sel && !this._isWeek(c.key) ? "on" : ""} ${iso === today ? "today" : ""}" data-child="${esc(c.key)}" data-day="${iso}" title="${esc(tip)}">${WD[wd]}${ex ? `<span class="x">${ex}</span>` : ""}${n ? `<span class="n">${n}</span>` : ""}</button>`;
      }
      html += `<button class="pill ${this._isWeek(c.key) ? "on" : ""}" data-week="${esc(c.key)}">Woche</button></div>`;

      const soon = Object.keys(exams).filter((d) => d >= today && d <= addDays(today, 13)).sort();
      if (soon.length) {
        html += `<div class="info">${soon.map((d) => exams[d].map((e) => `${EXAM_LABEL[e.category][0]} ${dayLabel(d, today).split(" · ")[0]}: ${esc(e.subject ? fullName(e.subject) : e.title)}`).join(" · ")).join(" · ")}</div>`;
      }
      if (this._isWeek(c.key)) html += this._weekHtml(c, today, byDate);
      else html += this._dayHtml(c, sel, today, byDate[sel] || [], byDate.hasOwnProperty(sel));

      // Vertretungsplan-Überblick
      const days = (subst.days || []).filter((d) => d.date >= today);
      if (!subst.available && !days.length) {
        html += `<div class="info">Vertretungsplan: im Portal nicht verfügbar oder noch nicht abgerufen.</div>`;
      } else {
        const parts = days.map((d) => `${dayLabel(d.date, today).split(" · ")[0]}: ${d.entries.length ? d.entries.length + " Änderung" + (d.entries.length > 1 ? "en" : "") : "keine Änderungen"}`);
        html += `<div class="info">🔁 Vertretungsplan${subst.stand ? ` (Stand ${esc(subst.stand)})` : ""}: ${esc(parts.join(" · ") || "keine Einträge")}</div>`;
      }
      html += `</div>`;
      return html;
    }

    _participation(l) {
      if (!l.optional) return "";
      return {registered: "Optional · angemeldet", not_registered: "Optional · nicht angemeldet"}[l.participation] || "Optional · Teilnahme ungeklärt";
    }

    _scheduleButton(c, uid, action, label) {
      return `<button type="button" class="pill" data-child="${esc(c.key)}" data-uid="${esc(uid)}" data-schedule-action="${action}">${label}</button>`;
    }

    _scheduleOn(c, iso) {
      const options = {messages:true,holidays:true,...c.schedule_options};
      return (c.schedule || []).filter(e => {
        if (e.kind === "lesson_change" || e.hidden || e.status === "cancelled" || e.status === "proposed" || (e.kind === "holiday" ? !options.holidays : !options.messages)) return false;
        if (iso < e.date || iso > (e.repeat_until || e.end || e.date)) return false;
        if (e.weekday && e.repeat_until && (c.schedule || []).some(h => h.kind === "holiday" && h.date <= iso && h.end >= iso)) return false;
        return !e.weekday || !e.repeat_until || (parseDay(iso).getDay() || 7) === e.weekday;
      });
    }

    _scheduleEnded(e, today) {
      const lastDay = e.repeat_until || e.end || (e.kind === 'lesson_change' ? null : e.date);
      return !!(lastDay && lastDay < today);
    }

    _scheduleInactive(e, today) {
      return !!(e.hidden || e.status === 'cancelled' || this._scheduleEnded(e, today));
    }

    _scheduleEntry(c, e, iso, archived = false) {
      const key = `${c.key}:${e.uid}:${iso || "manage"}`;
      const open = this._scheduleOpen === key;
      const proposed = e.status === "proposed";
      const sources = (e.sources || []).map(s => /^https?:\/\//.test(s.url || "") ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title || "Mitteilung")}</a>` : esc(s.title || "Mitteilung")).join(" · ");
      const title = `${e.kind === "holiday" ? "🌴" : e.kind==='lesson_change'?'📋':"📅"} ${e.title}${e.subjects?' · '+e.subjects.map(fullName).join(', '):''}${proposed ? " · Vorschlag" : ""}`;
      let html = `<div class="schedule-entry ${esc(e.kind)} ${proposed ? "proposed" : ""}"><button class="lesson-pick" data-schedule-open="${esc(key)}" aria-expanded="${open}"><b>${esc(title)}</b><div class="r">${!iso ? esc(fmtDate(e.date)) + (e.end ? "–" + esc(fmtDate(e.end)) : "") + " · " : ""}${e.time ? esc(e.time) + (e.time_end ? "–" + esc(e.time_end) : "") : "ganztägig"}</div></button>`;
      if (open) {
        if (iso && !proposed && e.time && c.timetable.some(l => !l.hidden && l.weekday === (parseDay(iso).getDay() || 7) && l.start && l.end && e.time < l.end && (!e.time_end || e.time_end > l.start))) html += `<div class="info">Überschneidung mit Unterricht</div>`;
        html += `<div class="schedule-source">${sources || (e.kind === "holiday" ? `<a href="${esc(e.source_url)}" target="_blank" rel="noopener">Amtliche Ferienordnung Bayern</a>` : "")}${e.location ? `<br>${esc(e.location)}` : ""}${e.details ? `<br>${esc(e.details)}` : ""}${!iso ? `<br>${esc(fmtDate(e.date))}` : ""}</div>`;
        const ended = this._scheduleEnded(e, this._data.today || isoDay(new Date()));
        if (e.hidden && (!archived || (!ended && e.status !== 'cancelled'))) html += this._scheduleButton(c,e.uid,"restore","Wiederherstellen");
        else if (!archived) {
          if (!proposed) html += this._scheduleButton(c,e.uid,"hide",e.weekday && e.repeat_until ? "Serie entfernen" : "Entfernen");
        }
      }
      if (proposed && !e.hidden && !archived) {
        if(e.kind==='lesson_change'){
          const lessons=(c.timetable||[]).filter(l=>(e.lesson_uids||[]).includes(l.schedule_uid));
          html+=`<form class="lesson-change-form"><label>Ab <input type="date" data-change-start required value="${esc(e.date)}" aria-label="Unterrichtsänderung ab"></label><label>Bis einschließlich <input type="date" data-change-end ${e.effect==='cancel'?'required':''} value="${esc(e.end||'')}" aria-label="Unterrichtsänderung bis"></label><div>Betroffener Unterricht:</div>${lessons.map(l=>`<label><input type="checkbox" data-change-lesson value="${esc(l.schedule_uid)}" ${(e.subjects||[]).length===1?'checked':''}>${esc(fullName(l.subject))} · ${esc(WD[l.weekday])} · ${esc(l.lesson)}. Stunde</label>`).join('')}${e.needs_period?'<div class="info">Der Zeitraum ist aus der Mitteilung nicht eindeutig. Bitte Anfang und Ende prüfen.</div>':''}${this._scheduleButton(c,e.uid,'confirm','Unterrichtsänderung übernehmen')}</form>`;
        }else{
          html += `<div class="info">Ist dieser Termin für ${esc(c.name)} relevant?</div>`;
          html += this._scheduleButton(c,e.uid,"confirm",e.cancelled ? "Absage übernehmen" : "Ja, relevant");
        }
        html += this._scheduleButton(c,e.uid,"hide","Nein, nicht relevant");
      }
      return html + "</div>";
    }

    _weekAppointment(c, e, iso) {
      const icon = e.kind === "holiday" ? "🌴" : "📅";
      const label = `${e.title}${e.time ? " · " + e.time : ""} · Tagesansicht öffnen`;
      return `<button class="week-appointment ${esc(e.kind)} ${e.status === "proposed" ? "proposed" : ""}" data-child="${esc(c.key)}" data-uid="${esc(e.uid)}" data-schedule-day="${esc(iso)}" title="${esc(label)}" aria-label="${esc(label)}"><span class="appointment-icon" aria-hidden="true">${icon}</span><span class="appointment-title" aria-hidden="true">${esc(e.title)}</span></button>`;
    }

    _teacherSource(l) {
      const source = l.teacher_source;
      if (!source) return "";
      const title = esc(source.title || "Mitteilung");
      const label = /^https?:\/\//.test(source.url || "") ? `<a href="${esc(source.url)}" target="_blank" rel="noopener">${title}</a>` : title;
      return `<br>Lehrkraft laut: ${label}${source.sent ? ` (${esc(fmtDate(source.sent.slice(0, 10)))})` : ""}`;
    }

    _lessonBreak(previous, next) {
      const valid = value => /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(value || "");
      if (!previous || !next || !valid(previous.end) || !valid(next.start)) return null;
      const minutes = time => Number(time.slice(0,2))*60 + Number(time.slice(3,5));
      const duration = minutes(next.start) - minutes(previous.end);
      return duration > 0 ? {start:previous.end,end:next.start,duration} : null;
    }

    _pauseLabel(pause) {
      return `<span class="pause-label"><span class="pause-mark" aria-hidden="true">Ⅱ</span><span>Pause · ${pause.duration} Min.</span></span>`;
    }

    _dayHtml(c, iso, today, entries, known) {
      const wd = parseDay(iso).getDay();
      const schedule = this._scheduleOn(c, iso);
      const holiday = schedule.some(e => e.kind === "holiday");
      const lessons = c.timetable.filter((l) => l.weekday === wd && !l.hidden && !holiday);
      const used = new Set();
      const changes = (nr, lesson) =>
        entries.filter((e, i) => {
          const hit = lessonNums(e.lesson).includes(String(nr)) && (!e.lesson_uid || e.lesson_uid === lesson.schedule_uid);
          if (hit) used.add(i);
          return hit;
        });
      const now = new Date();
      const hhmm = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
      let html = `<div class="week-return"><button class="pill" data-week-return="${esc(c.key)}"><span aria-hidden="true">← </span>Zur Wochenansicht</button></div>`;
      html += `<div class="day ${iso === today ? "today" : ""}">${esc(dayLabel(iso, today))}${known && !entries.length ? " · keine Vertretungen" : ""}</div>`;
      html += `<div class="bar"><button class="pill" data-child="${esc(c.key)}" data-day="${addDays(iso,-1)}" aria-label="Tag zurück">‹</button><button class="pill" data-child="${esc(c.key)}" data-day="${today}">Heute</button><button class="pill" data-child="${esc(c.key)}" data-day="${addDays(iso,1)}" aria-label="Tag vor">›</button></div>`;
      const additions = schedule.filter(e => e.time).sort((a,b) => a.time.localeCompare(b.time));
      for (const e of schedule.filter(e => !e.time)) html += this._scheduleEntry(c,e,iso);
      const dayExams = (this._exams || {})[iso] || [];
      for (const e of dayExams) {
        const [icon, label] = EXAM_LABEL[e.category];
        html += `<div class="exam ${e.category === "test" ? "test" : ""}" data-cal="${esc(c.key + ":" + e.uid)}" title="Antippen: In Kalender eintragen">${icon} <b>${label}</b>: ${esc(e.title)}${this._calRow(c.key, e.uid)}</div>`;
      }
      const examFor = (subject) => dayExams.find((e) => e.subject && sameSubject(e.subject, subject));
      if (!c.timetable.length) html += `<div class="empty">Noch kein Stundenplan abgerufen.</div>`;
      else if (!lessons.length) html += `<div class="empty">${holiday ? "Ferien · regulärer Unterricht pausiert." : "Kein Unterricht laut Stundenplan."}</div>`;
      let previousLesson = null;
      for (const l of lessons) {
        const pause = this._lessonBreak(previousLesson, l);
        if (pause) {
          while (additions.length && additions[0].time <= pause.start) html += this._scheduleEntry(c,additions.shift(),iso);
          html += `<div class="day-pause ${pause.duration >= 30 ? "pause-long" : ""}"><span class="pause-time">${esc(pause.start)}–${esc(pause.end)}</span>${this._pauseLabel(pause)}</div>`;
        }
        previousLesson = l;
        while (additions.length && l.start && additions[0].time <= l.start) html += this._scheduleEntry(c,additions.shift(),iso);
        const ch = changes(l.lesson, l);
        const kind = ch.some((e) => e.kind === "entfall") ? "entfall" : ch.length ? ch[0].kind : "";
        const isNow = iso === today && l.start && l.end && hhmm >= l.start && hhmm < l.end;
        const long = fullName(l.subject);
        const ex = examFor(l.subject);
        const exCls = ex ? (ex.category === "test" ? "has-test" : "has-exam") : "";
        const exBadge = ex ? `<span class="badge ${EXAM_LABEL[ex.category][2]}">${EXAM_LABEL[ex.category][0]} ${EXAM_LABEL[ex.category][1]}</span>` : "";
        html += `<div tabindex="0" data-child="${esc(c.key)}" data-daylesson="${esc(l.lesson)}" class="les ${kind} ${exCls} ${isNow ? "now" : ""} ${this._selectedLesson?.child === c.key && String(this._selectedLesson.lesson) === String(l.lesson) ? "lesson-selected" : ""}">
            <span class="nr">${esc(l.lesson)}.</span>
            <span class="tm">${l.start ? esc(l.start) + "–" + esc(l.end || "") : ""}</span>
            <div class="main"><div class="sj" title="${esc(l.subject)}">${esc(long)}${kind ? `<span class="badge ${kind}">${KIND_LABEL[kind] || kind}</span>` : ""}${exBadge}</div>
              <div class="lesson-details">Reguläre Lehrkraft: ${esc(l.teacher_label || l.teacher || "nicht angegeben")}${this._teacherSource(l)}${l.optional ? `<br>${esc(this._participation(l))}` : ""}<br>
              ${ch.map((e) => `Status: ${esc(KIND_LABEL[e.kind] || e.kind || "Änderung")}${e.teacher_label || e.teacher ? `<br>Ursprüngliche Lehrkraft: ${esc(e.teacher_label || e.teacher)}` : ""}${e.substitute_label || e.substitute ? `<br>Vertretungslehrkraft: ${esc(e.substitute_label || e.substitute)}` : ""}${e.room ? `<br>Raumänderung: ${esc(room(l.room))} → ${esc(room(e.room))}` : ""}${e.info ? `<br>Hinweis: ${esc(e.info)}` : ""}`).join("<br>") || (l.optional && l.participation !== "registered" ? "Status: optionales Klassenangebot" : "Status: regulärer Unterricht")}
              ${l.info ? `<br>Hinweis: ${esc(l.info)}` : ""}${l.optional && l.schedule_uid && this._selectedLesson?.child === c.key && String(this._selectedLesson.lesson) === String(l.lesson) ? this._scheduleButton(c,l.schedule_uid,"hide","Optionalen Eintrag entfernen") : ""}</div>
              ${ch.map((e) => this._chgHtml(c, e)).join("")}</div>
            <span class="rm">${esc(room(l.room))}</span>
          </div>`;
      }
      for (const e of additions) html += this._scheduleEntry(c,e,iso);
      const rest = entries.filter((e, i) => !used.has(i));
      if (rest.length) {
        html += `<div class="day">Weitere Änderungen</div>`;
        for (const e of rest) html += `<div class="les ${e.kind}"><span class="nr">${e.lesson ? esc(e.lesson) + "." : esc(e.start ? e.start.slice(11, 16) : "")}</span><div class="main"><div class="sj">${esc(fullName(e.subject || e.old_subject || ""))}<span class="badge ${e.kind}">${KIND_LABEL[e.kind] || e.kind}</span></div>${this._chgHtml(c, e)}</div><span class="rm">${esc(e.room || "")}</span></div>`;
      }
      return html;
    }

    _weekHtml(c, today, byDate) {
      const off = this._wkOff?.[c.key] || 0;
      const mon = weekMonday(today,off);
      const dates = [0,1,2,3,4].map(i => addDays(mon,i));
      const additions = dates.map(iso => this._scheduleOn(c,iso));
      const nums = [...new Set(c.timetable.map(l => l.lesson))].sort((a,b) => Number(a)-Number(b));
      const lessonRows = nums.map(nr => {
        const sample = c.timetable.find(l => l.lesson === nr);
        return {lesson:nr,start:sample?.start || "",end:sample?.end || ""};
      });
      // Only gaps between regular lessons are breaks; an evening appointment
      // must not create a break lasting several hours after school.
      lessonRows.sort((a,b) => (a.start || "99:"+a.lesson).localeCompare(b.start || "99:"+b.lesson));
      const rows = [];
      lessonRows.forEach((row,index) => {
        const previous = lessonRows[index-1];
        const pause = this._lessonBreak(previous,row);
        if (pause) {
          const pauses = dates.map((iso,i) => {
            if (additions[i].some(e => e.kind === "holiday")) return null;
            const dayLessons = c.timetable.filter(l => !l.hidden && l.weekday === i+1);
            return this._lessonBreak(dayLessons.find(l => l.lesson === previous.lesson),dayLessons.find(l => l.lesson === row.lesson));
          });
          if (pauses.some(Boolean)) rows.push({...pause,pause:true,pauses});
        }
        rows.push(row);
      });
      for (const event of additions.flat().filter(e => e.time)) {
        if (!rows.some(r => r.start && event.time >= r.start && event.time < r.end)) {
          if (!rows.some(r => r.start === event.time)) rows.push({start:event.time,end:event.time_end || ""});
        }
      }
      rows.sort((a,b) => (a.start || "99:"+a.lesson).localeCompare(b.start || "99:"+b.lesson));
      const eventRow = e => rows.findIndex(r => e.time && r.start && e.time >= r.start && (e.time < r.end || e.time === r.start));
      const k = esc(c.key);
      let html = `<div class="wkn"><button class="pill" data-child="${k}" data-wkoff="-1" aria-label="Woche zurück">‹</button><span class="lbl"><b>KW ${isoWeek(mon)}</b> · ${fmtShort(dates[0])}–${fmtShort(dates[4])}</span>${off ? `<button class="pill" data-child="${k}" data-wkoff="0">Heute</button>` : ""}<button class="pill" data-child="${k}" data-wkoff="1" aria-label="Woche vor">›</button></div>`;
      html += `<div class="wk"><table lang="de"><tr><th>Stunde / Zeit</th>`;
      html += dates.map((iso,i) => `<th class="${iso === today ? "today" : ""}">${WD[i+1]} <span class="dt">${fmtShort(iso)}</span></th>`).join("") + "</tr>";
      if (additions.some(events => events.some(e => !e.time))) {
        html += `<tr class="schedule-all-day"><th>Ganztägig</th>` + additions.map((events,i) => `<td>${events.filter(e => !e.time).map(e => this._weekAppointment(c,e,dates[i])).join("")}</td>`).join("") + "</tr>";
      }
      rows.forEach((row,index) => {
        if (row.pause) {
          const events = additions.map(day => day.filter(e => e.time && eventRow(e) === index));
          html += `<tr class="pause-row ${row.duration >= 30 ? "pause-long" : ""}"><th><div class="r">${esc(row.start)}–${esc(row.end)}</div></th>`;
          for (let i = 0; i < dates.length;) {
            const pause = row.pauses[i];
            let end = i + 1;
            // Merge adjacent days with the same break, even if school has
            // already ended on another day. Appointments keep their own cell.
            if (pause && !events[i].length) {
              while (end < dates.length && !events[end].length &&
                row.pauses[end]?.start === pause.start && row.pauses[end]?.end === pause.end) end++;
            }
            const label = pause ? (pause.start !== row.start || pause.end !== row.end ? `<div class="r">${esc(pause.start)}–${esc(pause.end)}</div>` : "") + this._pauseLabel(pause) : "";
            html += `<td${end - i > 1 ? ` colspan="${end - i}"` : ""}>${label}${events[i].map(e => this._weekAppointment(c,e,dates[i])).join("")}</td>`;
            i = end;
          }
          html += "</tr>";
          return;
        }
        html += `<tr><th>${row.lesson ? esc(row.lesson)+"." : ""}<div class="r">${esc(row.start)}${row.start && row.end ? "–" : ""}${esc(row.end)}</div></th>`;
        dates.forEach((iso,i) => {
          const holiday = additions[i].some(e => e.kind === "holiday");
          const lesson = !holiday && row.lesson && c.timetable.find(l => !l.hidden && l.weekday === i+1 && l.lesson === row.lesson);
          const changes = (byDate[iso] || []).filter(e => row.lesson && lessonNums(e.lesson).includes(String(row.lesson)) && (!e.lesson_uid || e.lesson_uid === lesson?.schedule_uid));
          const kind = changes.some(e => e.kind === "entfall") ? "entfall" : changes[0]?.kind || "";
          const exam = lesson && (this._exams?.[iso] || []).find(e => e.subject && sameSubject(e.subject,lesson.subject));
          html += `<td class="${kind ? "chg-"+kind : ""} ${exam ? EXAM_LABEL[exam.category][2] : ""}">`;
          if (lesson) html += `<button class="lesson-pick" data-child="${k}" data-lesson="${esc(row.lesson)}" data-date="${iso}"><span class="lg">${esc(fullName(lesson.subject))}</span><span class="sh">${esc(shortName(lesson.subject))}</span><div class="r">${esc(room(lesson.room))}</div>${lesson.optional ? `<div class="r">${esc(this._participation(lesson))}</div>` : ""}</button>`;
          if (kind) html += `<div class="r">${esc(KIND_LABEL[kind] || kind)}</div>`;
          if (exam) html += `<div class="r">${EXAM_LABEL[exam.category][0]} ${EXAM_LABEL[exam.category][1]}</div>`;
          html += additions[i].filter(e => e.time && eventRow(e) === index).map(e => this._weekAppointment(c,e,iso)).join("");
          html += "</td>";
        });
        html += "</tr>";
      });
      html += "</table></div>";
      const unmatched = dates.flatMap(iso => (byDate[iso] || []).filter(e => !lessonNums(e.lesson).some(nr => nums.includes(String(nr)))).map(e => `<div class="info">${esc(dayLabel(iso,today))} · ${esc(e.text || changeText(e))}</div>`));
      if (unmatched.length) html += `<div class="day">Weitere Änderungen</div>${unmatched.join("")}`;
      return html + this._legendHtml("woche", `<div>Farbig: Änderungen laut Vertretungsplan. Zusätzliche Termine stehen an ihrer Uhrzeit im Raster. Antippen öffnet Details und Bearbeitung.</div>`);
    }

  }


  // ================================================================
  // Kopfzeile der Übersicht: Titel, letzter Abruf, Version, Einstellungen
  // ================================================================
  const HEADER_STYLE = `
    .hd { padding: 12px 0 4px; }
    .top { display:flex; align-items:center; gap:12px; padding: 0 16px 8px; flex-wrap:wrap; }
    .top img { width:40px; height:40px; flex:none; }
    .top .tt { flex: 1 1 14em; min-width:0; }
    .top .ttl { font-size:1.5em; font-weight:500; line-height:1.2; }
    .top .meta { margin-left:auto; text-align:right; font-size:.85em; color: var(--secondary-text-color); display:flex; flex-wrap:wrap; gap:4px 12px; justify-content:flex-end; align-items:center; }
    .top .meta a { color: var(--primary-color); text-decoration:none; cursor:pointer; }
    .top .meta a:hover { text-decoration:underline; }
    .top .meta .err { color: var(--error-color,#db4437); }
    .rf { border:none; background:none; cursor:pointer; color: var(--primary-color); font: inherit; padding:8px; min-width:44px; min-height:44px; }
    @media (max-width: 600px) {
      .top .meta { margin-left:0; justify-content:flex-start; text-align:left; width:100%; }
    }
  `;

  class SchulmanagerHeaderCard extends SchulmanagerCard {
    getCardSize() {
      return 1;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 6 };
    }

    _stamp(iso) {
      if (!iso) return "noch kein Abruf";
      const d = new Date(iso);
      if (isNaN(d)) return "";
      const hm = `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
      const day = isoDay(d);
      const today = isoDay(new Date());
      if (day === today) return `heute ${hm}`;
      if (day === addDays(today, -1)) return `gestern ${hm}`;
      return `${fmtShort(day)} ${hm}`;
    }

    _render() {
      const cfg = this._config;
      const d = this._data;
      const isAdmin = !this._hass || !this._hass.user || this._hass.user.is_admin;
      const meta = [];
      if (d) {
        const errs = d.errors || [];
        meta.push(
          `<span title="Letzter Abrufversuch, auch bei Fehlern">Abrufversuch: ${esc(this._stamp(d.last_update))}` +
            `<button class="rf" data-refresh aria-label="Portale jetzt abrufen" title="Portale jetzt abrufen">${this._refreshing ? "…" : "↻"}</button></span>`
        );
        if (errs.length) meta.push(`<span class="err" title="${esc(errs.join("\n"))}">⚠️ ${errs.length} Fehler beim Abruf</span>`);
        if (d.version) {
          const url = `${d.repo_url || "https://github.com/FabusMingAI/ha-schulmanager"}/releases/tag/v${d.version}`;
          meta.push(`<a href="${esc(url)}" target="_blank" rel="noopener" title="${NAME} auf GitHub">v${esc(d.version)} ↗</a>`);
        }
      }
      if (isAdmin && cfg.settings_path !== false) meta.push(`<a href="${esc(cfg.settings_path || `/config/integrations/integration/${DOMAIN}`)}" data-nav="${esc(cfg.settings_path || `/config/integrations/integration/${DOMAIN}`)}">⚙️ Einstellungen</a>`);
      const html = `<style>${HEADER_STYLE}</style><ha-card class="hd"><div class="top">
          <div class="meta">${meta.join("")}</div>
        </div></ha-card>`;
      const root = this._setContent(html);
      root.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", (event) => { event.preventDefault(); navigate(el.dataset.nav); }));
      root.querySelectorAll("[data-refresh]").forEach((el) =>
        el.addEventListener("click", async () => {
          if (this._refreshing) return;
          this._refreshing = true;
          this._render();
          try {
            await this._call("refresh", {});
          } finally {
            this._refreshing = false;
            this._load();
          }
        })
      );
    }
  }
  // 0.10.0 hieß die Kopfzeile „…-heute“ – Name bleibt für bestehende Dashboards gültig
  class SchulmanagerHeuteCard extends SchulmanagerHeaderCard {}

  // Reuse the timetable UI and the agenda's single data subscription. Preserve
  // day/week selection across tab switches without starting a second poller.
  class SchulmanagerAgendaPlan extends SchulmanagerStundenplanCard {
    _subscribe() {}
    async _load(refreshDialog) { return this._agenda?._load(refreshDialog); }
    updateFromAgenda(agenda, child) {
      this._agenda = agenda;
      this._hass = agenda._hass;
      this._data = {...agenda._data, children: [child]};
      this._render();
    }
  }

  const SchulmanagerAgendaCard = (() => {
    const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const shortDate = day => day ? `${day.slice(8,10)}.${day.slice(5,7)}.` : '';
    const addDays = (day,n) => { const d = new Date(day+'T12:00:00'); d.setDate(d.getDate()+n); return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-'); };
    const label = (day,today) => day===today ? 'Heute' : day===addDays(today,1) ? 'Morgen' : new Date(day+'T12:00:00').toLocaleDateString('de-DE',{weekday:'long',day:'2-digit',month:'2-digit',...(day.slice(0,4)!==today.slice(0,4)?{year:'numeric'}:{})});
    const taskIcons={zahlung:'mdi:cash',unterschrift:'mdi:draw',mitbringen:'mdi:bag-personal',rueckmeldung:'mdi:reply',lesen:'mdi:book-open-page-variant'};
    const eventIcons={schulaufgabe:'mdi:pencil-box-outline',test:'mdi:pencil-outline',portal:'mdi:school-outline',krank:'mdi:emoticon-sick-outline',vertretung:'mdi:swap-horizontal',entfall:'mdi:calendar-remove',raum:'mdi:door-open'};
    const css = `
      :host{container-type:inline-size}.ag-plans{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin-top:20px}.ag-plans.single{grid-template-columns:1fr}.ag-plan{min-width:0}.ag-plan h2{font-size:17px;margin:0 0 10px}.ag-tools [hidden]{display:none!important}@container (max-width:720px){.ag-plans{grid-template-columns:1fr}}
      .ag-shortcuts{display:flex;flex-wrap:wrap;gap:0 14px;padding:0 16px 4px}.ag-shortcuts button{min-height:44px;padding:4px 0;border:0;background:none;color:var(--secondary-text-color);font:inherit;font-size:12px;cursor:pointer}.ag-shortcuts strong{color:var(--primary-text-color);font-weight:600}.ag-shortcuts button:hover{color:var(--primary-color)}
      .ag-summary{color:var(--secondary-text-color);margin-top:5px;font-size:.88em}
      .ag-tools{padding:12px 16px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}.ag-tools select{font:inherit;font-size:.88em;max-width:100%;padding:8px;border:1px solid var(--divider-color);border-radius:8px;background:var(--card-background-color);color:var(--primary-text-color)}
      .ag-filters{display:flex;gap:5px;flex-wrap:wrap}.ag-pill{font:inherit;font-size:.88em;border:1px solid var(--divider-color);border-radius:20px;padding:8px 12px;min-height:40px;background:transparent;color:var(--primary-text-color);cursor:pointer}.ag-pill.on{background:var(--primary-color);border-color:var(--primary-color);color:var(--text-primary-color,#fff)}
      .ag-group{margin:4px 0 14px}.ag-heading{padding:10px 16px 7px;margin:0;font-size:.88em;font-weight:600;color:var(--secondary-text-color)}.ag-group[data-group=overdue]>.ag-heading{color:var(--error-color,#db4437)}.ag-group[data-group=today]>.ag-heading{color:var(--primary-color)}
      .ag-entry{border-top:1px solid var(--divider-color);padding:9px 12px}.ag-line{display:flex;gap:8px;align-items:center}.ag-status,.ag-event-icon{flex:none;width:40px;min-height:44px;display:flex;align-items:center;justify-content:center;font-size:23px}.ag-status{border:0;background:none;color:var(--secondary-text-color);cursor:pointer}.ag-status.done{color:var(--success-color,#43a047)}.ag-status.progress{color:var(--warning-color,#ffa600)}
      .ag-open{flex:1;min-width:0;text-align:left;font:inherit;background:none;border:0;color:var(--primary-text-color);padding:4px 0;cursor:pointer}.ag-title ha-icon{--mdc-icon-size:18px;vertical-align:-3px;margin-right:4px}.ag-status ha-icon,.ag-event-icon ha-icon{--mdc-icon-size:23px}.ag-title{display:block;line-height:1.4;overflow-wrap:anywhere;font-weight:500}.ag-meta{display:flex;flex-wrap:wrap;gap:4px 8px;color:var(--secondary-text-color);font-size:.8em;margin-top:4px}.ag-who{font-weight:600;color:var(--primary-color)}.ag-time{font-size:.8em;color:var(--secondary-text-color);flex:none;text-align:right;max-width:95px}.ag-over{color:var(--error-color,#db4437)}
      .ag-details{margin:8px 0 0 48px;font-size:.9em;line-height:1.5;overflow-wrap:anywhere}.ag-detail-text{white-space:pre-wrap}.ag-actions{display:flex;flex-wrap:wrap;gap:7px;margin-top:10px}.ag-note{padding:0 16px 12px;color:var(--secondary-text-color);font-size:.8em}.ag-more{padding:0 16px 14px}.ag-empty{padding:18px 16px;color:var(--secondary-text-color)}
      button:focus-visible,select:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}.ag-entry.done .ag-title{color:var(--secondary-text-color)}
      @media(max-width:450px){.ag-entry{padding:8px}.ag-details{margin-left:44px}.ag-time{max-width:75px}.ag-tools{padding-left:12px;padding-right:12px}.ag-pill{padding:8px 10px}}
    `;

    class CombinedSchoolAgenda extends SchulmanagerTermineCard {
      _entries() {
        const entries=[];
        this._events={};
        for(const child of this._data.children || []) {
          if(this._config.child && this._config.child!==child.key) continue;
          const tasks=new Set((child.tasks || []).map(t=>t.id));
          for(const task of child.tasks || []) entries.push({kind:'task',child:child.key,name:child.name,key:`task:${child.key}:${task.id}`,date:task.due || '',task});
          for(const item of child.items || [])entries.push({kind:'message',child:child.key,name:child.name,key:`message:${child.key}:${item.uid}`,date:(item.sent||'').slice(0,10),title:item.title,item});
          for(const event of child.events || []) {
            // The task record owns its deadline/status. Never add its calendar copy.
            if(event.task_id && tasks.has(event.task_id)) continue;
            const entry={...event,date:event.task_id?(event.until||event.date):event.date,kind:event.task_id?'deadline':'event',child:child.key,name:child.name,key:`event:${child.key}:${event.uid}`};
            entries.push(entry);
            this._events[`${child.key}:${event.uid}`]={...event,child:child.key,child_name:child.name};
          }
        }
        return entries;
      }

      _render() {
        if(!this._config) return;
        const today=this._data?.today || new Date().toLocaleDateString('sv-SE');
        const view=this._agendaView || 'upcoming';
        const filter=this._agendaFilter || 'timetable';
        const timetable=filter==='timetable';
        const all=this._data?this._entries():[];
        const isTask=e=>e.kind==='task'||e.kind==='deadline';
        const ended=e=>(e.until||e.date||today)<today;
        let selected=all.filter(e=>{
          if(view==='unread')return e.kind==='message'&&!e.item.read&&e.item.status!=='erledigt';
          if(view==='done')return e.kind==='task'?e.task.status==='erledigt':e.kind==='message'&&e.item.status==='erledigt';
          if(view==='hidden')return e.kind!=='task'&&e.kind!=='message'&&e.archived;
          if(e.kind==='message')return e.item.status!=='erledigt';
          return e.kind==='task'?e.task.status!=='erledigt':!e.archived&&(!ended(e)||e.kind==='deadline');
        });
        const counts={all:selected.length,tasks:selected.filter(isTask).length,events:selected.filter(e=>!isTask(e)&&e.kind!=='message').length,messages:selected.filter(e=>e.kind==='message').length};
        selected=selected.filter(e=>filter==='tasks'?isTask(e):filter==='events'?!isTask(e)&&e.kind!=='message':filter==='messages'?e.kind==='message':true);
        const later=view==='upcoming'&&!this._agendaAllDates?selected.filter(e=>e.date>addDays(today,14)):[];
        if(later.length) selected=selected.filter(e=>!later.includes(e));
        const groups=new Map();
        const put=(key,title,entry)=>{if(!groups.has(key))groups.set(key,{title,list:[]});groups.get(key).list.push(entry);};
        if(view==='upcoming') {
          for(const e of selected) {
            if(isTask(e)&&e.date&&e.date<today) put('overdue','Überfällig',e);
            else if(!e.date) put('undated','Ohne Frist',e);
            else {const day=e.kind==='message'?e.date:e.date<today?today:e.date;put(day===today?'today':day,label(day,today),e);}
          }
        } else for(const e of selected) put(view,view==='done'?'Erledigt':view==='unread'?'Ungelesene Mitteilungen':'Ausgeblendete Termine',e);
        const rank=key=>key==='overdue'?'0':key==='today'?'1':key==='undated'?'2':'3'+key;
        const sorted=[...groups].sort((a,b)=>rank(a[0]).localeCompare(rank(b[0])));
        const openTasks=all.filter(e=>e.kind==='task'&&e.task.status!=='erledigt').length;
        const upcomingEvents=all.filter(e=>e.kind==='event'&&!e.archived&&!ended(e)&&e.date<=addDays(today,14)).length;
        const unread=all.filter(e=>e.kind==='message'&&!e.item.read&&e.item.status!=='erledigt').length;
        let html=`<style>${css}</style><ha-card><nav class="ag-shortcuts" aria-label="Schnellzugriff">${[[openTasks,'offene Aufgaben','tasks'],[upcomingEvents,'Termine','events'],[unread,'ungelesene Mitteilungen','unread']].map(([n,text,key])=>`<button data-ag-shortcut="${key}"${key==='events'?' title="Termine der nächsten 14 Tage"':''}><strong>${n}</strong> ${text}</button>`).join('')}</nav>`;
        if(this._error) html+=`<div class="ag-empty" role="alert">Daten konnten nicht aktualisiert werden: ${esc(this._error)}</div>`;
        if(!this._data) html+='<div class="ag-empty">Lade …</div>';
        else {
          html+=`<div class="ag-tools"><div class="ag-filters" role="group" aria-label="Einträge filtern">${[['timetable','Stundenplan'],['all','Alle'],['tasks','Aufgaben'],['events','Termine'],['messages','Mitteilungen']].map(([key,text])=>`<button class="ag-pill ${filter===key?'on':''}" data-ag-filter="${key}" aria-pressed="${filter===key}">${text}${key==='timetable'?'':` (${counts[key]})`}</button>`).join('')}</div><label${timetable?' hidden':''}><span class="ag-summary">Ansicht </span><select aria-label="Ansicht" data-ag-view>${[['upcoming','Aktuell'],['unread','Ungelesene Mitteilungen'],['done','Erledigt'],['hidden','Ausgeblendete Termine']].map(([key,text])=>`<option value="${key}" ${view===key?'selected':''}>${text}</option>`).join('')}</select></label></div>`;
          if(!timetable&&!selected.length) html+=`<div class="ag-empty">${view==='done'?'Noch nichts erledigt.':view==='unread'?'Keine ungelesenen Mitteilungen.':view==='hidden'?'Keine ausgeblendeten Termine.':'Hier steht gerade nichts an.'}</div>`;
          for(const [key,group] of timetable?[]:sorted) {
            group.list.sort((a,b)=>(a.date+(a.time||'')).localeCompare(b.date+(b.time||''))||(a.task?.title||a.title).localeCompare(b.task?.title||b.title));
            html+=`<section class="ag-group" data-group="${esc(key)}"><h2 class="ag-heading">${esc(group.title)} <span>(${group.list.length})</span></h2>${group.list.map(e=>e.kind==='task'?this._taskRow(e,today):e.kind==='message'?this._messageRow(e):this._eventRow(e,today)).join('')}</section>`;
          }
          if(!timetable&&view==='upcoming') html+=`<div class="ag-more"><button class="ag-pill" data-ag-dates>${this._agendaAllDates?'Nächste 2 Wochen':'Spätere Einträge'+(later.length?` (${later.length})`:'')}</button></div>`;
        }
        html+='</ha-card>';
        const children=(this._data?.children||[]).filter(c=>!this._config.child||c.key===this._config.child);
        if(timetable)html+=`<div class="ag-plans${children.length===1?' single':''}">${children.map(c=>`<section class="ag-plan"><h2>Stundenplan ${esc(c.name)}${c.classname?' · '+esc(c.classname):''}</h2><div data-ag-plan="${esc(c.key)}"></div></section>`).join('')}</div>`;
        const root=this._setContent(html);
        this._planCards ||= new Map();
        for(const key of this._planCards.keys())if(!children.some(c=>c.key===key))this._planCards.delete(key);
        if(timetable)for(const child of children){
          let plan=this._planCards.get(child.key);
          if(!plan){plan=document.createElement('eltern-portal-schulmanager-agenda-plan');plan.setConfig({child:child.key,view:'week'});this._planCards.set(child.key,plan);}
          const target=[...root.querySelectorAll('[data-ag-plan]')].find(el=>el.dataset.agPlan===child.key);
          target.appendChild(plan);plan.updateFromAgenda(this,child);
        }
        this._bindToggles(root,()=>this._render());
        root.querySelectorAll('[data-ag-shortcut]').forEach(el=>el.onclick=()=>{const key=el.dataset.agShortcut;this._agendaView=key==='unread'?'unread':'upcoming';this._agendaFilter=key==='unread'?'messages':key;this._agendaAllDates=false;this._render();const target=this.shadowRoot.querySelector('[data-ag-filter].on');target?.focus({preventScroll:true});});
        root.querySelectorAll('[data-ag-filter]').forEach(el=>el.onclick=()=>{this._agendaFilter=el.dataset.agFilter;this._render();this.shadowRoot.querySelector('[data-ag-filter].on')?.focus({preventScroll:true});});
        root.querySelector('[data-ag-view]')?.addEventListener('change',e=>{this._agendaView=e.target.value;this._agendaFilter='all';this._render();});
        root.querySelector('[data-ag-dates]')?.addEventListener('click',()=>{this._agendaAllDates=!this._agendaAllDates;this._render();});
        root.querySelectorAll('[data-item]').forEach(el=>el.onclick=()=>this._openItem(el.dataset.item));
        root.querySelectorAll('[data-task]').forEach(el=>el.onclick=()=>this._openTask(el.dataset.task));
        root.querySelectorAll('[data-ag-open]').forEach(el=>el.onclick=()=>{const key=el.dataset.agOpen;this._evOpen.has(key)?this._evOpen.delete(key):this._evOpen.add(key);this._render();});
        root.querySelectorAll('[data-ag-archive]').forEach(el=>el.onclick=()=>this._toggleArchive(el.dataset.agArchive,el));
        root.querySelectorAll('[data-ag-source]').forEach(el=>el.onclick=()=>this._openItem(el.dataset.agSource));
      }

      _messageRow(e) {
        const i=e.item;
        return `<article class="ag-entry" data-ag-entry="${esc(e.key)}"><div class="ag-line"><span class="ag-event-icon" aria-hidden="true"><ha-icon icon="mdi:email${i.read?'-open':''}-outline">${i.read?'✉':'●'}</ha-icon></span><button class="ag-open" data-item="${esc(i.uid)}"><span class="ag-title"${i.read?'':' style="font-weight:700"'}>${i.urgency==='hoch'?'🔴 ':''}${esc(i.title)}${i.files?' 📎':''}</span><span class="ag-meta"><span>Mitteilung${i.read?'':' · Ungelesen'}${i.status==='in_arbeit'?' · In Arbeit':''}</span><span class="ag-who">${esc(e.name)}</span>${i.sender?`<span>${esc(i.sender)}</span>`:''}</span>${i.summary?`<span class="ag-meta">${esc(i.summary)}</span>`:''}</button><span class="ag-time">${shortDate(e.date)}</span></div></article>`;
      }

      _taskRow(e,today) {
        const t=e.task;const done=t.status==='erledigt';const progress=t.status==='in_arbeit';const next=done?'offen':'erledigt';
        const meta=[e.name,t.amount_text,t.comment?'Kommentar vorhanden':'',t.published?`${t.source==='klassenbuch'?'Klassenbuch vom':t.source==='manuell'?'Angelegt am':'Mitteilung vom'} ${shortDate(t.published)}`:''].filter(Boolean);
        return `<article class="ag-entry ${done?'done':''}" data-ag-entry="${esc(e.key)}"><div class="ag-line"><button class="ag-status ${done?'done':progress?'progress':''}" data-toggle="${esc(t.id)}" data-next="${next}" aria-label="${esc(t.title)}: ${done?'Wieder öffnen':'Als erledigt markieren'}" title="${done?'Erledigt':progress?'In Arbeit':'Offen'}"><ha-icon icon="${done?'mdi:check-circle':progress?'mdi:progress-clock':'mdi:checkbox-blank-circle-outline'}" aria-hidden="true">${done?'✓':progress?'◷':'○'}</ha-icon></button><button class="ag-open" data-task="${esc(t.id)}"><span class="ag-title"><ha-icon icon="${taskIcons[t.type]||'mdi:clipboard-check-outline'}" aria-hidden="true">${esc(t.icon||'✅')}</ha-icon>${esc(t.title)}${t.has_files?' 📎':''}</span><span class="ag-meta"><span>Aufgabe${progress?' · In Arbeit':''}</span>${meta.map((m,i)=>`<span class="${i===0?'ag-who':''}">${esc(m)}</span>`).join('')}</span></button><span class="ag-time ${e.date&&e.date<today&&!done?'ag-over':''}">${e.date?'bis '+shortDate(e.date):'ohne Frist'}</span></div></article>`;
      }

      _eventRow(e,today) {
        const key=`${e.child}:${e.uid}`;const open=this._evOpen.has(key);const legend=this._data.legend?.[e.category]?.[1] || (e.kind==='deadline'?'Frist':'Termin');
        const time=e.time?`${e.time}${e.time_end&&e.time_end!==e.time?'–'+e.time_end:''}`:'ganztägig';
        const date=e.until?`${shortDate(e.date)}–${shortDate(e.until)}`:'';
        return `<article class="ag-entry" data-ag-entry="${esc(e.key)}"><div class="ag-line"><span class="ag-event-icon" aria-hidden="true"><ha-icon icon="${eventIcons[e.category]||'mdi:calendar-outline'}" aria-hidden="true">${esc(e.icon||'📅')}</ha-icon></span><button class="ag-open" data-ag-open="${esc(key)}" aria-expanded="${open}"><span class="ag-title">${esc(e.title)}</span><span class="ag-meta"><span>${esc(legend)}</span><span class="ag-who">${esc(e.name)}</span>${date?`<span>${esc(date)}</span>`:''}${e.location?`<span>${esc(e.location)}</span>`:''}</span></button><span class="ag-time">${esc(time)}</span></div>${open?`<div class="ag-details"><div class="ag-detail-text">${esc(e.hover||'Keine weiteren Angaben.')}</div><div class="ag-actions">${e.task_id?`<button class="btn sm" data-task="${esc(e.task_id)}">Aufgabe öffnen</button>`:''}${e.item_uid?`<button class="btn sm" data-ag-source="${esc(e.item_uid)}">Mitteilung öffnen</button>`:''}${this._calHtml(e.child,e.uid)}<button class="btn sm" data-ag-archive="${esc(key)}">${e.archived?'Wieder anzeigen':'Termin ausblenden'}</button></div></div>`:''}</article>`;
      }
    }

    return CombinedSchoolAgenda;
  })();

  const define = (tag, cls, name, description, picker = true) => {
    if (customElements.get(tag)) return;
    customElements.define(tag, cls);
    if (!picker) return;
    window.customCards = window.customCards || [];
    window.customCards.push({ type: tag, name, description, preview: false });
  };
  const P = "eltern-portal-schulmanager";
  define(`${P}-card`, SchulmanagerCard, NAME, "Aufgaben und Mitteilungen aus dem Eltern-Portal – klickbar mit Status, Kommentar und PDF.");
  define(`${P}-agenda`, SchulmanagerAgendaCard, `${NAME}: Übersicht`, "Aufgaben, Termine und Mitteilungen in einer gemeinsamen Liste mit kompakten Schnellzugriffen.");
  define(`${P}-termine`, SchulmanagerTermineCard, `${NAME}: Termine`, "Termine, Fristen und Vertretungen mit KI-Kurzbeschreibung und Legende.");
  define(`${P}-header`, SchulmanagerHeaderCard, `${NAME}: Kopfzeile`, "Titel mit letztem Abruf aus dem Eltern-Portal, Version und Link zu den Einstellungen.");
  define(`${P}-heute`, SchulmanagerHeuteCard, "", "", false);
  define(`${P}-agenda-plan`, SchulmanagerAgendaPlan, "", "", false);
  define(`${P}-stundenplan`, SchulmanagerStundenplanCard, `${NAME}: Stundenplan`, "Stundenplan mit Vertretungen und Ausfällen.");
  console.info(`%c ELTERN-PORTAL-SCHULMANAGER-CARD %c ${VERSION} `, "background:#03a9f4;color:#fff", "");
})();
