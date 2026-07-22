'use strict';

/* ---------- Protocol / parameter matrix (drives the manual add form) ---------- */
// Field builders return {key, label, hint, type?, options?}.
const F = {
  houseAP:       { key: 'house', label: 'House code', hint: 'A letter A–P set on the device' },
  houseNum:      (min, max) => ({ key: 'house', label: 'House code', hint: `Number, ${min}–${max}` }),
  houseTristate: { key: 'house', label: 'House code', hint: '8 tri-state dip positions using the characters 1, 0 and -, e.g. 10-110-0' },
  houseLoose:    { key: 'house', label: 'House code', hint: 'House / group code (unverified — capture with Listen)' },
  unit:          (min, max) => ({ key: 'unit',  label: 'Unit / button', hint: `Number, ${min}–${max}` }),
  unitLoose:     { key: 'unit', label: 'Unit / button', hint: 'Unit number (unverified — capture with Listen)' },
  code:          { key: 'code', label: 'Code', hint: 'Ten binary digits (0/1), e.g. 0100110001' },
  system:        { key: 'system', label: 'System', hint: 'System code, 1–16' },
  units:         { key: 'units',  label: 'Units', hint: 'Comma-separated unit list, 1–10, e.g. 1,2,3' },
  fade:          { key: 'fade', label: 'Fade', hint: 'Smooth dimming', type: 'select', options: ['', 'true', 'false'] },
};

// protocol -> label + either models{ model -> [fields] } (model dropdown shown)
// or fields[...] (no model; `model` is omitted from the POST body).
const MATRIX = {
  arctech: {
    label: 'Arctech (Nexa, Proove, Anslut, Intertechno, CoCo)',
    models: {
      'codeswitch':           [F.houseAP, F.unit(1, 16)],
      'selflearning-switch':  [F.houseNum(1, 67108863), F.unit(1, 16)],
      'selflearning-dimmer':  [F.houseNum(1, 67108863), F.unit(1, 16)],
      'bell':                 [F.houseAP],
    },
  },
  everflourish: { label: 'Everflourish', fields: [F.houseNum(0, 16383), F.unit(1, 4)] },
  brateck: { label: 'Brateck', fields: [F.houseTristate] },
  comen: { label: 'Comen', fields: [F.houseLoose, F.unitLoose] },
  fuhaote: { label: 'Fuhaote', fields: [F.code] },
  hasta: { label: 'Hasta (blinds)', models: {
    'selflearning': [F.houseNum(1, 65536), F.unit(1, 15)],
  }},
  ikea: { label: 'Ikea (Koppla)', fields: [F.system, F.units, F.fade] },
  kangtai: { label: 'Kangtai', fields: [F.houseLoose, F.unitLoose] },
  risingsun: { label: 'Risingsun', models: {
    'codeswitch':    [F.houseNum(1, 4), F.unit(1, 4)],
    'selflearning':  [F.houseNum(1, 33554432), F.unit(1, 16)],
  }},
  sartano: { label: 'Sartano', models: {
    'codeswitch': [F.code],
  }},
  silvanchip: { label: 'Silvanchip', models: {
    'ecosavers': [F.houseNum(1, 1048575), F.unit(1, 4)],
    'kp100':     [F.houseNum(1, 1048575)],
  }},
  waveman: { label: 'Waveman', models: {
    'codeswitch': [F.houseAP, F.unit(1, 16)],
  }},
  x10: { label: 'X10', models: {
    'codeswitch': [F.houseAP, F.unit(1, 16)],
  }},
  yidong: { label: 'Yidong', fields: [F.unit(1, 4)] },
};

// Model list for a protocol (empty when the protocol has no model).
function protoModels(protocol) {
  const p = MATRIX[protocol];
  return p && p.models ? Object.keys(p.models) : [];
}

// Field list for a protocol/model (falls back to a model-less field list).
function protoFields(protocol, model) {
  const p = MATRIX[protocol];
  if (!p) return [];
  if (p.models) return p.models[model] || [];
  return p.fields || [];
}

/* ---------- Small helpers ---------- */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') n.className = v;
    else if (k === 'text') n.textContent = v;
    else if (k === 'html') n.innerHTML = v;
    else if (k.startsWith('on') && typeof v === 'function') n.addEventListener(k.slice(2), v);
    else if (v === true) n.setAttribute(k, '');
    else if (v !== false && v != null) n.setAttribute(k, v);
  }
  for (const kid of kids) if (kid != null) n.append(kid);
  return n;
}

async function api(path, opts) {
  const res = await fetch(path, opts);   // RELATIVE — served under ingress prefix
  let body = null;
  const txt = await res.text();
  if (txt) { try { body = JSON.parse(txt); } catch (_) { body = null; } }
  if (!res.ok) {
    const msg = (body && body.error) || `${res.status} ${res.statusText}`;
    throw new Error(msg);
  }
  return body;
}

function toast(msg, kind = 'ok') {
  const t = el('div', { class: `toast ${kind}`, text: msg });
  $('#toasts').append(t);
  setTimeout(() => t.remove(), kind === 'err' ? 5000 : 3000);
}

// Copy text to the clipboard. Ingress may be served over plain http where the
// async Clipboard API is unavailable, so fall back to a hidden textarea +
// execCommand('copy'). Never throws; returns whether the copy succeeded.
async function copyText(text) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (_) { /* fall through to the execCommand path */ }
  try {
    const ta = el('textarea', { 'aria-hidden': 'true' });
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.top = '-1000px';
    ta.style.opacity = '0';
    document.body.append(ta);
    ta.focus();
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  } catch (_) { return false; }
}

// A small monospace chip showing an HA entity id; clicking copies it.
function entityChip(id) {
  return el('button', {
    class: 'entity-chip', type: 'button',
    title: 'Home Assistant entity id — click to copy',
    onclick: async () => {
      const ok = await copyText(id);
      toast(ok ? 'Copied' : `Copy manually: ${id}`);
    },
  }, el('span', { text: id }));
}

function timeAgo(ts) {
  const s = Math.max(0, Math.floor(Date.now() / 1000 - ts));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  return `${Math.floor(s / 3600)}h ago`;
}

/* ---------- Tabs & mode switching ---------- */
$$('.tab').forEach(btn => btn.addEventListener('click', () => {
  $$('.tab').forEach(b => b.setAttribute('aria-selected', b === btn));
  ['devices', 'add', 'events'].forEach(id =>
    $(`#tab-${id}`).hidden = (id !== btn.dataset.tab));
}));

$$('.mode').forEach(btn => btn.addEventListener('click', () => {
  $$('.mode').forEach(b => b.setAttribute('aria-selected', b === btn));
  $('#mode-listen').hidden = btn.dataset.mode !== 'listen';
  $('#mode-manual').hidden = btn.dataset.mode !== 'manual';
  if (btn.dataset.mode === 'manual') openForm();   // fresh manual form
  else hideForm();
}));

/* ---------- Status / banner ---------- */
async function loadStatus() {
  try {
    const s = await api('api/status');
    $('#status').textContent =
      `v${s.version}${s.mock ? ' · mock' : ''} · ${s.controllers} controller(s)`;
    const banner = $('#banner');
    if (s.save === 'memory') {
      banner.textContent = 'Changes are live but could not be saved to the ' +
        'add-on configuration — they will be lost on restart.';
      banner.hidden = false;
    } else {
      banner.hidden = true;
    }
    const mqttBanner = $('#mqtt-banner');
    if (s.mqtt && s.mqtt !== 'connected') {
      mqttBanner.textContent = 'Devices will not appear in Home Assistant ' +
        'until an MQTT broker is available — install the Mosquitto broker ' +
        'add-on.';
      mqttBanner.hidden = false;
    } else {
      mqttBanner.hidden = true;
    }
  } catch (e) { /* status is best-effort */ }
}

/* ---------- Devices ---------- */
let confirmingDelete = null;   // id currently awaiting delete confirmation

function paramSummary(d) {
  const p = d.parameters || {};
  const parts = [];
  for (const k of ['house', 'unit', 'code', 'system', 'units', 'fade']) {
    if (p[k] != null && p[k] !== '') parts.push(`${k} ${p[k]}`);
  }
  return parts.join(' · ');
}

function renderDevices(devices) {
  const wrap = $('#devices');
  wrap.textContent = '';
  $('#devices-empty').hidden = devices.length > 0;

  for (const d of devices) {
    const m = d.methods || {};
    const st = d.state || {};
    const meta = `#${d.id} · ` + [d.protocol, d.model].filter(Boolean).join(' / ') +
      (paramSummary(d) ? ' — ' + paramSummary(d) : '');

    const actions = el('div', { class: 'card-actions' });
    if (m.on)  actions.append(el('button', { class: 'btn', text: 'On',  onclick: () => act(d.id, 'on') }));
    if (m.off) actions.append(el('button', { class: 'btn', text: 'Off', onclick: () => act(d.id, 'off') }));

    if (m.dim) {
      const val = el('span', { class: 'dimval', text: String(st.dimvalue ?? 0) });
      const slider = el('input', { type: 'range', min: '0', max: '255', value: String(st.dimvalue ?? 0) });
      slider.addEventListener('input', () => { val.textContent = slider.value; });
      slider.addEventListener('change', () => act(d.id, 'dim', Number(slider.value)));
      actions.append(el('div', { class: 'dimrow' }, slider, val));
    }
    if (m.learn) actions.append(el('button', { class: 'btn', text: 'Learn', onclick: () => act(d.id, 'learn') }));
    actions.append(el('button', { class: 'btn', text: 'Edit', onclick: () => editDevice(d) }));

    // Inline delete confirm
    if (confirmingDelete === d.id) {
      actions.append(el('button', { class: 'danger-btn', text: 'Confirm delete', onclick: () => removeDevice(d.id) }));
      actions.append(el('button', { class: 'ghost', text: 'Cancel', onclick: () => { confirmingDelete = null; renderDevices(devices); } }));
    } else {
      actions.append(el('button', { class: 'danger-btn', text: 'Delete', onclick: () => { confirmingDelete = d.id; renderDevices(devices); } }));
    }

    const stateTxt = st.lastcmd
      ? `Last: ${st.lastcmd}${st.lastcmd === 'dim' && st.dimvalue != null ? ` (${st.dimvalue})` : ''}`
      : '';

    wrap.append(el('div', { class: 'card' },
      el('div', { class: 'cname', text: d.name }),
      el('div', { class: 'cmeta', text: meta }),
      d.entity_id ? el('div', { class: 'centity' }, entityChip(d.entity_id)) : null,
      actions,
      stateTxt ? el('div', { class: 'cstate', text: stateTxt }) : null,
    ));
  }
}

async function act(id, action, value) {
  try {
    const body = { action };
    if (value != null) body.value = value;
    await api(`api/devices/${id}/action`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    if (action === 'learn') toast('Learn command sent');
    else if (action !== 'dim') toast(`Turned ${action}`);
    loadDevices();
  } catch (e) { toast(e.message, 'err'); }
}

async function removeDevice(id) {
  try {
    await api(`api/devices/${id}`, { method: 'DELETE' });
    confirmingDelete = null;
    toast('Device deleted');
    loadDevices();
  } catch (e) { toast(e.message, 'err'); }
}

async function loadDevices() {
  try {
    const data = await api('api/devices');
    knownDevices = data.devices || [];
    renderDevices(knownDevices);
    renderListen();   // matcher depends on the device list
  } catch (e) { /* transient poll error, stay quiet */ }
}

/* ---------- Add / Edit form ---------- */
function fillProtocols() {
  const sel = $('#f-protocol');
  if (sel.options.length) return;   // build once
  sel.append(el('option', { value: '', text: '— choose —' }));
  Object.keys(MATRIX).sort().forEach(p =>
    sel.append(el('option', { value: p, text: MATRIX[p].label })));
}

function fillModels(protocol, selected) {
  const sel = $('#f-model');
  sel.textContent = '';
  const models = protoModels(protocol);
  $('#f-model-wrap').hidden = models.length === 0;
  for (const m of models) {
    sel.append(el('option', { value: m, text: m, selected: m === selected }));
  }
  renderFields(protocol, sel.value);
}

function renderFields(protocol, model, values = {}) {
  const box = $('#f-fields');
  box.textContent = '';
  const fields = protoFields(protocol, model);
  for (const f of fields) {
    let input;
    if (f.type === 'select') {
      input = el('select', { id: `field-${f.key}`, 'data-key': f.key });
      for (const o of f.options) input.append(el('option', { value: o, text: o || '(default)' }));
      if (values[f.key] != null) input.value = values[f.key];
    } else {
      input = el('input', { type: 'text', id: `field-${f.key}`, 'data-key': f.key,
        value: values[f.key] != null ? values[f.key] : '' });
    }
    box.append(el('label', { text: f.label },
      input,
      el('span', { class: 'fhint', text: f.hint })));
  }
}

$('#f-protocol').addEventListener('change', e => fillModels(e.target.value));
$('#f-model').addEventListener('change', e => renderFields($('#f-protocol').value, e.target.value));

function openForm(prefill = {}) {
  fillProtocols();
  $('#learn-prompt').hidden = true;
  $('#f-id').value = prefill.id || '';
  $('#f-name').value = prefill.name || '';
  $('#form-title').textContent = prefill.id ? `Edit device #${prefill.id}` : 'New device';
  $('#f-submit').textContent = prefill.id ? 'Save changes' : 'Add device';

  const proto = prefill.protocol && MATRIX[prefill.protocol] ? prefill.protocol : '';
  $('#f-protocol').value = proto;
  fillModels(proto, prefill.model);
  if (proto) renderFields(proto, $('#f-model').value, prefill.parameters || {});

  $('#dev-form').hidden = false;
}

function hideForm() { $('#dev-form').hidden = true; }

function editDevice(d) {
  // Switch to Add tab + manual mode, load device into form
  $('.tab[data-tab="add"]').click();
  $('.mode[data-mode="manual"]').setAttribute('aria-selected', 'true');
  $('.mode[data-mode="listen"]').setAttribute('aria-selected', 'false');
  $('#mode-listen').hidden = true;
  $('#mode-manual').hidden = false;
  openForm(d);
}

$('#f-cancel').addEventListener('click', hideForm);

$('#dev-form').addEventListener('submit', async e => {
  e.preventDefault();
  const id = $('#f-id').value;
  const protocol = $('#f-protocol').value;
  if (!protocol) { toast('Choose a protocol', 'err'); return; }

  const parameters = {};
  $$('#f-fields [data-key]').forEach(inp => {
    if (inp.value !== '') parameters[inp.getAttribute('data-key')] = inp.value;
  });

  const payload = {
    name: $('#f-name').value.trim(),
    protocol,
    model: $('#f-model-wrap').hidden ? undefined : $('#f-model').value,
    parameters,
  };

  const submit = $('#f-submit');
  submit.disabled = true;
  try {
    let res;
    if (id) {
      res = await api(`api/devices/${id}`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
      });
      toast('Device updated');
      hideForm();
    } else {
      res = await api('api/devices', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
      });
      toast('Device added');
      hideForm();
      maybePromptLearn(res.device);
    }
    loadDevices();
  } catch (err) {
    toast(err.message, 'err');
  } finally {
    submit.disabled = false;
  }
});

// After adding a self-learning device, offer to send the learn command.
function maybePromptLearn(device) {
  if (!device || !device.methods || !device.methods.learn) return;
  const prompt = $('#learn-prompt');
  prompt.hidden = false;
  $('#learn-btn').onclick = () => act(device.id, 'learn');
  $('#learn-done').onclick = () => { prompt.hidden = true; };
}

/* ---------- Listen mode (from api/events) ---------- */
const RECENT_WINDOW = 120;      // seconds; signals last seen within this go in "Recent"
// signature -> {event, count, firstSeen, lastSeen} (timestamps are epoch seconds)
const listenSeen = new Map();
let knownDevices = [];          // latest api/devices list, for the added-matcher
let listenAddedOpen = false;    // open state of the "Already added" listen section

function eventSig(ev) {
  return [ev.protocol, ev.model, ev.house, ev.unit, ev.code].map(x => x ?? '').join('|');
}

// The configured device a received signal already belongs to, or null. A match
// means same protocol and equal house/unit/code (trimmed strings); model is
// ignored because remotes often report a different model variant than the
// configured device.
function matchedDevice(ev) {
  const norm = v => (v == null ? '' : String(v).trim());
  for (const d of knownDevices) {
    if (norm(d.protocol) !== norm(ev.protocol)) continue;
    const p = d.parameters || {};
    if (norm(p.house) === norm(ev.house) &&
        norm(p.unit) === norm(ev.unit) &&
        norm(p.code) === norm(ev.code)) {
      return d;
    }
  }
  return null;
}

// Fold an event into the listen model. The DOM is (re)built by renderListen().
function addListenRow(ev) {
  if (!ev.protocol) return;   // need at least a protocol to prefill
  const sig = eventSig(ev);
  const ts = ev.ts || Math.floor(Date.now() / 1000);
  const seen = listenSeen.get(sig);
  if (seen) {
    seen.count += (ev.count || 1);
    seen.event = ev;
    seen.lastSeen = Math.max(seen.lastSeen, ts);
    return;
  }
  listenSeen.set(sig, { event: ev, count: ev.count || 1, firstSeen: ts, lastSeen: ts });
}

function listenRowNode(entry, device) {
  const ev = entry.event;
  const bits = [];
  if (ev.house != null) bits.push(`house ${ev.house}`);
  if (ev.unit != null) bits.push(`unit ${ev.unit}`);
  if (ev.code != null) bits.push(`code ${ev.code}`);
  if (ev.method) bits.push(ev.method);

  const title = [ev.protocol, ev.model].filter(Boolean).join(' / ');
  const clock = new Date(entry.lastSeen * 1000).toLocaleTimeString();
  const inner = el('div', {},
    el('div', { text: title }),
    el('div', { class: 'lmeta', text: bits.join(' · ') || 'signal' }),
    el('div', { class: 'lseen', text: `${timeAgo(entry.lastSeen)} · ${clock}` }));
  if (device) {
    inner.append(el('div', { class: 'lmatch', text: `→ ${device.name} #${device.id}` }));
  }
  return el('button', { class: 'listen-row', type: 'button',
    onclick: () => prefillFromEvent(ev) },
    inner,
    el('span', { class: 'badge', text: `×${entry.count}` }));
}

// Rebuild the listen list: newest-first, grouped into Recent / Older, with
// signals that already match a configured device tucked into a collapsed
// "Already added" section at the bottom.
function renderListen() {
  const list = $('#listen-list');
  list.textContent = '';
  const entries = Array.from(listenSeen.values()).sort((a, b) => b.lastSeen - a.lastSeen);
  $('#listen-empty').hidden = entries.length > 0;

  const added = [];
  const fresh = [];
  for (const entry of entries) {
    const device = matchedDevice(entry.event);
    if (device) added.push({ entry, device });
    else fresh.push(entry);
  }

  const now = Math.floor(Date.now() / 1000);
  const groups = [
    { label: 'Recent', rows: fresh.filter(e => now - e.lastSeen <= RECENT_WINDOW) },
    { label: 'Older',  rows: fresh.filter(e => now - e.lastSeen > RECENT_WINDOW) },
  ];
  for (const g of groups) {
    if (!g.rows.length) continue;
    list.append(el('div', { class: 'listen-group', text: g.label }));
    for (const entry of g.rows) list.append(listenRowNode(entry));
  }

  if (added.length) {
    const body = el('div', { class: 'listen-list' });
    for (const m of added) body.append(listenRowNode(m.entry, m.device));
    const details = el('details', { class: 'added-details' },
      el('summary', { text: `Already added (${added.length})` }),
      body);
    details.open = listenAddedOpen;
    details.addEventListener('toggle', () => { listenAddedOpen = details.open; });
    list.append(details);
  }
}

function prefillFromEvent(ev) {
  // Only keep params meaningful for a manual entry.
  const parameters = {};
  ['house', 'unit', 'code'].forEach(k => { if (ev[k] != null) parameters[k] = String(ev[k]); });
  // Choose a model that exists for this protocol, defaulting to the first.
  let model;
  if (MATRIX[ev.protocol]) {
    const models = protoModels(ev.protocol);
    model = (ev.model && models.includes(ev.model)) ? ev.model : models[0];
  }
  // Switch to manual view so the form shows, then populate.
  $('.mode[data-mode="manual"]').setAttribute('aria-selected', 'true');
  $('.mode[data-mode="listen"]').setAttribute('aria-selected', 'false');
  $('#mode-listen').hidden = true;
  $('#mode-manual').hidden = false;
  openForm({ protocol: MATRIX[ev.protocol] ? ev.protocol : '', model, parameters });
  $('#f-name').focus();
}

/* ---------- Events & sensors feed ---------- */
let eventCursor = 0;
const feedMax = 200;

function renderEvents(events) {
  if (!events.length) return;
  $('#events-empty').hidden = true;
  const feed = $('#event-feed');
  for (const ev of events) {
    const meta = ['protocol', 'model', 'house', 'unit', 'code', 'method', 'group']
      .filter(k => ev[k] != null && ev[k] !== '')
      .map(k => `${k}=${ev[k]}`).join(' ');
    feed.prepend(el('div', { class: 'event-row' },
      el('span', { class: 'ets', text: new Date(ev.ts * 1000).toLocaleTimeString() }),
      el('span', { text: meta || ev.raw || ev.class || 'event' }),
      ev.count > 1 ? el('span', { class: 'ecount', text: `×${ev.count}` }) : null));
    addListenRow(ev);
  }
  while (feed.children.length > feedMax) feed.lastChild.remove();
  renderListen();
}

async function loadEvents() {
  try {
    const data = await api(`api/events?since=${eventCursor}`);
    if (typeof data.last === 'number') eventCursor = data.last;
    renderEvents(data.events || []);
  } catch (e) { /* transient */ }
}

// Sensors are only exposed to Home Assistant when the user explicitly adds
// them with a name; the table below drives that opt-in workflow.
let lastSensors = [];              // cache so UI toggles re-render without a poll
let sensorEditKey = null;          // key with an open add/rename name form
let confirmingSensorRemove = null; // key awaiting remove confirmation
let sensorsAddedOpen = false;      // open state of the "Already added" sensors section

// Stable UI key + wire identity ((protocol, model, sensor_id)) for a sensor.
function sensorKey(s) {
  return [s.protocol, s.model ?? '', s.sensor_id].join('|');
}
function sensorIdent(s) {
  const ident = { protocol: s.protocol, sensor_id: s.sensor_id };
  if (s.model != null && s.model !== '') ident.model = s.model;
  return ident;
}

function refreshSensors() { renderSensors(lastSensors); }

// Inline name form (input + confirm + cancel) shared by Add and Rename.
function sensorNameForm(value, confirmLabel, onConfirm) {
  const input = el('input', { type: 'text', class: 'sensor-name-input',
    placeholder: 'Name in Home Assistant', value });
  const submit = () => {
    const name = input.value.trim();
    if (!name) { toast('Enter a name', 'err'); input.focus(); return; }
    onConfirm(name);
  };
  const cancel = () => { sensorEditKey = null; refreshSensors(); };
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter') { e.preventDefault(); submit(); }
    else if (e.key === 'Escape') { e.preventDefault(); cancel(); }
  });
  setTimeout(() => input.focus(), 0);
  return el('div', { class: 'sensor-nameform' }, input,
    el('button', { class: 'btn', text: confirmLabel, onclick: submit }),
    el('button', { class: 'ghost', text: 'Cancel', onclick: cancel }));
}

function sensorHaCell(s) {
  const key = sensorKey(s);
  const cell = el('td', { class: 'sha' });

  if (!s.added) {
    if (sensorEditKey === key) {
      cell.append(sensorNameForm('', 'Add', name => addSensor(s, name)));
    } else {
      cell.append(el('button', { class: 'btn', text: 'Add to HA',
        onclick: () => { sensorEditKey = key; confirmingSensorRemove = null; refreshSensors(); } }));
    }
    return cell;
  }

  if (sensorEditKey === key) {
    cell.append(sensorNameForm(s.name || '', 'Save', name => renameSensor(s, name)));
    return cell;
  }

  cell.append(el('div', { class: 'sname', text: s.name || '' }));
  const actions = el('div', { class: 'sha-actions' });
  actions.append(el('button', { class: 'btn', text: 'Rename',
    onclick: () => { sensorEditKey = key; confirmingSensorRemove = null; refreshSensors(); } }));
  if (confirmingSensorRemove === key) {
    actions.append(el('button', { class: 'danger-btn', text: 'Confirm remove', onclick: () => removeSensor(s) }));
    actions.append(el('button', { class: 'ghost', text: 'Cancel',
      onclick: () => { confirmingSensorRemove = null; refreshSensors(); } }));
  } else {
    actions.append(el('button', { class: 'danger-btn', text: 'Remove from HA',
      onclick: () => { confirmingSensorRemove = key; refreshSensors(); } }));
  }
  cell.append(actions);
  return cell;
}

function sensorRow(s) {
  const d = s.data || {};
  const ids = s.entity_ids || {};
  const reading = (value, id) => {
    const cell = el('td', { class: 'sreading' }, el('div', { text: value }));
    if (id) cell.append(entityChip(id));
    return cell;
  };
  return el('tr', {},
    el('td', { text: [s.protocol, s.model].filter(Boolean).join(' / ') }),
    el('td', { text: s.sensor_id != null ? String(s.sensor_id) : '' }),
    reading(d.temperature != null ? `${d.temperature}°` : '—',
      d.temperature != null ? ids.temperature : null),
    reading(d.humidity != null ? `${d.humidity}%` : '—',
      d.humidity != null ? ids.humidity : null),
    el('td', { text: s.ts ? timeAgo(s.ts) : '' }),
    sensorHaCell(s));
}

function sensorsTable(rows) {
  const tbody = el('tbody', {});
  for (const s of rows) tbody.append(sensorRow(s));
  return el('table', { class: 'sensors' },
    el('thead', {}, el('tr', {},
      el('th', { text: 'Protocol / model' }),
      el('th', { text: 'ID' }),
      el('th', { text: 'Temp' }),
      el('th', { text: 'Humidity' }),
      el('th', { text: 'Updated' }),
      el('th', { text: 'Home Assistant' }))),
    tbody);
}

// Not-yet-added sensors fill the main table; sensors already added to HA move
// into a collapsed "Already added" section at the bottom.
function renderSensors(sensors) {
  const notAdded = sensors.filter(s => !s.added);
  const added = sensors.filter(s => s.added);

  const empty = $('#sensors-empty');
  empty.hidden = notAdded.length > 0;
  empty.textContent = sensors.length
    ? 'All seen sensors are added'
    : 'No sensor readings yet.';

  const tb = $('#sensor-rows');
  tb.textContent = '';
  for (const s of notAdded) tb.append(sensorRow(s));

  const wrap = $('#sensors-added');
  wrap.textContent = '';
  if (added.length) {
    const details = el('details', { class: 'added-details' },
      el('summary', { text: `Already added (${added.length})` }),
      sensorsTable(added));
    details.open = sensorsAddedOpen;
    details.addEventListener('toggle', () => { sensorsAddedOpen = details.open; });
    wrap.append(details);
  }
}

async function addSensor(s, name) {
  try {
    await api('api/sensors', { method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(Object.assign(sensorIdent(s), { name })) });
    sensorEditKey = null;
    toast('Added to Home Assistant');
    loadSensors();
  } catch (e) { toast(e.message, 'err'); }
}

async function renameSensor(s, name) {
  try {
    await api('api/sensors', { method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(Object.assign(sensorIdent(s), { name })) });
    sensorEditKey = null;
    toast('Sensor renamed');
    loadSensors();
  } catch (e) { toast(e.message, 'err'); }
}

async function removeSensor(s) {
  try {
    await api('api/sensors', { method: 'DELETE',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(sensorIdent(s)) });
    confirmingSensorRemove = null;
    toast('Removed from Home Assistant');
    loadSensors();
  } catch (e) { toast(e.message, 'err'); }
}

async function loadSensors() {
  try {
    const data = await api('api/sensors');
    lastSensors = data.sensors || [];
    if (sensorEditKey) return;   // keep an open name form from being wiped
    renderSensors(lastSensors);
  } catch (e) { /* transient */ }
}

/* ---------- Boot & polling ---------- */
loadStatus();
loadDevices();
loadEvents();
loadSensors();

setInterval(loadDevices, 2000);
setInterval(loadEvents, 2000);
setInterval(loadSensors, 5000);
setInterval(loadStatus, 10000);
setInterval(renderListen, 5000);   // keep ages + Recent/Older grouping live
