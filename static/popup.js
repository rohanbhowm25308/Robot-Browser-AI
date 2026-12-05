/* popup.js - premium modal system, welcome tour, approval pop-ups. Uses helpers from app.js ($, esc, api, post, go, icons, openMission, renderMission). */
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const Modals = [];
const store = { get(k, s) { try { return (s ? sessionStorage : localStorage).getItem(k); } catch (e) { return null; } }, set(k, v, s) { try { (s ? sessionStorage : localStorage).setItem(k, v); } catch (e) {} } };
function focusables(r) { return [...r.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]),textarea:not([disabled]),select:not([disabled]),[tabindex]:not([tabindex="-1"])')].filter(e => e.offsetParent !== null); }

function makeModal({ cls = "", label = "", content, dismissable = true, onClose }) {
  const ov = document.createElement("div"); ov.className = "mo";
  ov.innerHTML = `<div class="mc ${cls}" role="dialog" aria-modal="true" aria-label="${esc(label)}" tabindex="-1">${content}</div>`;
  const card = ov.firstElementChild, prev = document.activeElement; let done = false;
  const m = { el: card, ov, dismissable, close(result = null) {
    if (done) return; done = true; Modals.splice(Modals.indexOf(m), 1); ov.classList.remove("in"); setTimeout(() => ov.remove(), reduced ? 0 : 220);
    if (!Modals.length) { document.body.classList.remove("modal-open"); $("#app").removeAttribute("aria-hidden"); }
    try { prev && prev.focus && prev.focus(); } catch (e) {} onClose && onClose(result);
  } };
  ov.addEventListener("mousedown", e => { if (e.target === ov && m.dismissable) m.close(null); });
  card.addEventListener("click", e => { const c = e.target.closest("[data-close]"); if (c) m.close(c.dataset.close || null); });
  document.body.appendChild(ov); document.body.classList.add("modal-open"); $("#app").setAttribute("aria-hidden", "true"); Modals.push(m); icons();
  requestAnimationFrame(() => { ov.classList.add("in"); (card.querySelector("[data-autofocus]") || focusables(card)[0] || card).focus({ preventScroll: true }); card.scrollTop = 0; });
  return m;
}
document.addEventListener("keydown", e => {
  const m = Modals[Modals.length - 1]; if (!m) return;
  if (e.key === "Escape" && m.dismissable) { e.preventDefault(); m.close(null); }
  if (e.key === "Tab") {
    const f = focusables(m.el); if (!f.length) { e.preventDefault(); return; }
    const a = f[0], z = f[f.length - 1];
    if (!m.el.contains(document.activeElement)) { e.preventDefault(); a.focus(); }
    else if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
    else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
  }
});

function confirmBox({ title, message, confirmLabel = "Confirm", cancelLabel = "Cancel", danger = false }) {
  return new Promise(res => makeModal({ cls: "sm", label: title, onClose: r => res(r === "ok"),
    content: `<div class="mh"><h3>${esc(title)}</h3></div><div class="mb"><p>${esc(message)}</p></div><div class="mf"><button class="btn" data-close="cancel">${esc(cancelLabel)}</button><button class="btn ${danger ? "red" : "pri"}" data-close="ok" data-autofocus>${esc(confirmLabel)}</button></div>` }));
}
function errorBox(message, title = "Something went wrong") {
  return new Promise(res => makeModal({ cls: "sm", label: title, onClose: () => res(),
    content: `<div class="mh"><h3>${esc(title)}</h3></div><div class="mb"><div class="iss red">${esc(message)}</div></div><div class="mf"><button class="btn pri" data-close="ok" data-autofocus>OK</button></div>` }));
}
function formBox({ title, message = "", fields, submitLabel = "Save" }) {
  return new Promise(res => {
    const m = makeModal({ cls: "sm", label: title, onClose: r => res(r && typeof r === "object" ? r : null),
      content: `<form class="mform" novalidate><div class="mh"><h3>${esc(title)}</h3></div><div class="mb">${message ? `<p class="muted">${esc(message)}</p>` : ""}${fields.map((f, i) => `<label class="fl">${esc(f.label)}${f.type === "textarea" ? `<textarea name="${f.name}" rows="3" placeholder="${esc(f.placeholder || "")}" ${i == 0 ? "data-autofocus" : ""}>${esc(f.value || "")}</textarea>` : `<input type="text" name="${f.name}" value="${esc(f.value || "")}" placeholder="${esc(f.placeholder || "")}" ${i == 0 ? "data-autofocus" : ""}>`}</label>`).join("")}<p class="err" data-err></p></div><div class="mf"><button type="button" class="btn" data-close="cancel">Cancel</button><button class="btn pri">${esc(submitLabel)}</button></div></form>` });
    $("form", m.el).onsubmit = e => { e.preventDefault(); const d = Object.fromEntries(new FormData(e.target)); const bad = fields.find(f => f.required && !String(d[f.name] || "").trim()); if (bad) { $("[data-err]", m.el).textContent = bad.label + " is required"; return; } m.close(d); };
  });
}
function toast(msg, kind = "ok") {
  let box = $("#toasts"); if (!box) { box = document.createElement("div"); box.id = "toasts"; box.setAttribute("aria-live", "polite"); document.body.appendChild(box); }
  const t = document.createElement("div"); t.className = "toast " + kind; t.textContent = msg; box.appendChild(t); requestAnimationFrame(() => t.classList.add("in")); setTimeout(() => { t.classList.remove("in"); setTimeout(() => t.remove(), 250); }, 3200);
}

/* ---------- welcome tour (inspired by the dashboard-reel pop-up: title, animated preview, code window) ---------- */
const CODE = [
  'g = StateGraph(MS)',
  'g.add_node("collect", n_collect)   # open real pages',
  'g.add_node("critic", n_critic)     # challenge weak evidence',
  'g.add_node("revise", n_revise)',
  'g.add_node("ground", n_ground)',
  'g.add_node("verify", n_verify)     # re-read the Excel file',
  'g.set_entry_point("collect")',
  'g.add_conditional_edges("critic", route_critic,',
  '    {"revise": "revise", "ground": "ground"})',
  'g.add_edge("revise", "critic")     # loop until evidence holds',
  'g.add_edge("ground", "verify")',
  'return g.compile()'];
function hl(line) {
  const re = /(#.*$)|("[^"]*")|\b(def|return|import|from|if|else|for|in|and|not|None|True|False)\b|\b([A-Za-z_]\w*)(?=\()/g; let out = "", last = 0, m;
  while ((m = re.exec(line))) { out += esc(line.slice(last, m.index)); out += `<span class="${m[1] ? "c" : m[2] ? "s" : m[3] ? "k" : "f"}">${esc(m[0])}</span>`; last = m.index + m[0].length; }
  return out + esc(line.slice(last));
}
const SCENES = [
  { id: "missions", label: "Missions", html: `<div class="pv-h"><b>Missions</b><span class="chip g">1 verified</span></div><div class="pv-grid"><div class="pv-list">
    <div class="pr"><i class="dot ok"></i><div><b>AI Startup Research</b><small>3 of 3 sources opened · Excel re-read</small></div><span class="chip g">Completed</span></div>
    <div class="pr"><i class="dot run"></i><div><b>Competitor Analysis</b><small>Step 4 of 6 · Critic reviewing</small></div><span class="chip b">Running</span></div>
    <div class="pr"><i class="dot wait"></i><div><b>Order form (agent)</b><small>Waiting for your approval to submit</small></div><span class="chip y">Needs you</span></div></div>
    <div class="pv-card"><div class="ring" style="--p:100"><b>100%</b></div><small>Evidence verified</small></div></div>` },
  { id: "research", label: "Research", html: `<div class="pv-h"><b>Research to Excel</b><span class="chip b">Council: full</span></div><div class="pv-table">
    <div class="tr th"><span>Company</span><span>Pricing</span><span>Status</span></div>
    <div class="tr"><span>Acme Payroll</span><span>From $10</span><span class="chip g">Complete</span></div>
    <div class="tr"><span>Beta HR</span><span>Unknown</span><span class="chip y">Partial</span></div>
    <div class="tr"><span>Gamma Pay</span><span>$49 / mo</span><span class="chip g">Complete</span></div></div>
    <div class="pv-foot"><i class="dot ok"></i> research_ab12.xlsx · re-read and verified · unknown stays Unknown</div>` },
  { id: "busted", label: "BUSTED", html: `<div class="pv-h"><b>BUSTED AI</b><span class="chip y">Not an authenticity score</span></div><div class="pv-grid"><div class="pv-list">
    <div class="pr"><i class="dot bad"></i><div><b>Row 42 - Total mismatch</b><small>5 x 200 = 1,000, file says 1,500</small></div><span class="chip r">Error</span></div>
    <div class="pr"><i class="dot wait"></i><div><b>Unusual value in Quantity</b><small>Needs review, not proven wrong</small></div><span class="chip y">Review</span></div>
    <div class="pr"><i class="dot gray"></i><div><b>Authenticity</b><small>Cannot be established by checks</small></div><span class="chip n">Unknown</span></div></div>
    <div class="pv-card"><div class="ring" style="--p:75"><b>75%</b></div><small>Validation checks passed</small></div></div>` },
  { id: "code", label: "Code Surgeon", html: `<div class="pv-h"><b>Code Surgeon</b><span class="chip g">tests: fail → pass</span></div><div class="pv-diff">
    <div class="df"><span class="m">-</span>def add(a, b):</div><div class="df del"><span class="m">-</span>    return a - b</div><div class="df add"><span class="m">+</span>    return a + b</div></div>
    <div class="pv-foot"><i class="dot ok"></i> Verified: failed on the original, passes on the fix</div>` }];
const FEATURES = [["list-checks", "Research to Excel", "Plan, approve, then a verified file"], ["scroll-text", "Proof of work", "Every step and source is logged"], ["shield-check", "You stay in control", "Sensitive actions wait for approval"], ["shield-alert", "BUSTED AI", "Validation checks, never fake authenticity"], ["stethoscope", "Code Surgeon", "Fixes proven by real tests"], ["mic", "Voice and screenshots", "Speak or upload to start a task"]];

function showWelcome(manual) {
  if (Modals.some(x => x.el.classList.contains("wm-card"))) return;
  store.set("rb_welcome_seen", "1", true);
  const m = makeModal({ cls: "wm-card", label: "Welcome to Robot Browser AI", onClose: () => { clearInterval(timer); const off = $("#wmOff", m.el); if (off && off.checked) store.set("rb_welcome_off", "1"); },
    content: `<button class="mx" data-close="x" aria-label="Close welcome">&times;</button><div class="wm">
      <div class="wm-main"><h2 class="wm-title">Mission Control <span class="v">V1</span></h2><p class="wm-sub">Plan <i>→</i> Approve <i>→</i> Execute <i>→</i> Verify</p>
        <div class="pv" aria-label="Animated preview with sample data"><div class="pv-bar"><span class="pv-logo">R</span><nav class="pv-tabs" role="tablist">${SCENES.map((s, i) => `<button role="tab" data-scene="${i}" aria-selected="${i == 0}">${s.label}</button>`).join("")}</nav><span class="pv-av">R</span></div><div class="pv-body" id="pvBody" aria-live="off"></div><div class="pv-cap">Illustrative preview · sample data, nothing here is a real result</div></div>
        <div class="cw"><div class="cw-bar"><i class="r"></i><i class="y"></i><i class="g"></i><span>build_graph() · simplified excerpt of app.py</span><button class="cw-copy" type="button" data-copy>Copy</button></div><pre class="cw-code" id="cwCode">${CODE.map((l, i) => `<div class="ln" style="animation-delay:${i * 110}ms"><u>${i + 1}</u><code>${hl(l)}</code></div>`).join("")}</pre></div></div>
      <aside class="wm-side"><div class="who"><span class="av">R</span><div><b>Robot Browser AI</b><small>Autonomous AI browser workspace</small></div></div>
        <h3 id="wmH">Understands a goal, operates real pages, and proves the result.</h3>
        <ul class="feat">${FEATURES.map(f => `<li><i data-lucide="${f[0]}"></i><div><b>${f[1]}</b><small>${f[2]}</small></div></li>`).join("")}</ul>
        <button class="btn pri big" data-close="start" data-autofocus>Get started</button>
        <label class="wm-off"><input type="checkbox" id="wmOff"> Don't show this again</label><small class="muted">Reopen any time with the <b>?</b> button.</small></aside></div>` });
  const body = $("#pvBody", m.el); let cur = 0, token = 0, timer = null;
  function scene(i, instant) {
    cur = i; const t = ++token; $$(".pv-tabs button", m.el).forEach((b, k) => b.setAttribute("aria-selected", k == i));
    if (reduced || instant) { body.innerHTML = SCENES[i].html; return; }
    body.innerHTML = `<div class="sk"><i></i><i></i><i></i><i></i></div>`; setTimeout(() => { if (t === token && body.isConnected) { body.innerHTML = `<div class="fade">${SCENES[i].html}</div>`; } }, 520);
  }
  scene(0, true);
  const start = () => { if (reduced) return; clearInterval(timer); timer = setInterval(() => scene((cur + 1) % SCENES.length), 3800); };
  $(".pv-tabs", m.el).addEventListener("click", e => { const b = e.target.closest("[data-scene]"); if (b) { scene(+b.dataset.scene); start(); } });
  $(".pv", m.el).addEventListener("mouseenter", () => clearInterval(timer)); $(".pv", m.el).addEventListener("mouseleave", start); start();
  $("[data-copy]", m.el).onclick = async e => { try { await navigator.clipboard.writeText(CODE.join("\n")); e.target.textContent = "Copied"; } catch (er) { e.target.textContent = "Copy failed"; } setTimeout(() => e.target.textContent = "Copy", 1600); };
  m.el.addEventListener("click", e => { if (e.target.closest('[data-close="start"]')) setTimeout(() => { const i = $("#cmdIn"); i && i.offsetParent && i.focus(); }, 260); });
  return m;
}

/* ---------- approval pop-up: agent actions can never be missed, from any page ---------- */
const asked = new Set();
function decideBox(id, name, text) {
  const m = makeModal({ cls: "sm", label: "Approval needed", dismissable: true,
    content: `<div class="mh"><h3>Your approval is needed</h3><small class="muted">${esc(name)}</small></div><div class="mb"><div class="iss red">${esc(text)}</div><p class="muted">The agent is paused. Nothing happens until you choose.</p></div><div class="mf"><button class="btn red" data-close="deny">Deny</button><button class="btn" data-close="later">Decide later</button><button class="btn pri" data-close="allow" data-autofocus>Allow</button></div>`,
    onClose: async r => { if (r !== "allow" && r !== "deny") return; try { await post(`/api/missions/${id}/${r}`); toast(r === "allow" ? "Allowed - the agent continues" : "Denied - the action was blocked", r === "allow" ? "ok" : "warn"); if (typeof CUR !== "undefined" && CUR === id) renderMission(); } catch (e) { errorBox(e.message); } } });
  return m;
}
let approvalPollBusy=false;
async function watchApprovals() {
  if (document.hidden || Modals.length || approvalPollBusy) return;
  approvalPollBusy=true;
  try {
    const l = await api("/api/missions"); const w = l.find(x => x.status === "awaiting_user"); if (!w) return;
    const m = await api("/api/missions/" + w.id); const pend = m.plan && m.plan.pending; if (!pend) return;
    const key = w.id + "|" + pend.text; if (asked.has(key)) return; asked.add(key); decideBox(w.id, m.name, pend.text);
  } catch (e) {} finally { approvalPollBusy=false; }
}
setInterval(watchApprovals, 3500);

$("#helpBtn").onclick = () => showWelcome(true);
if (store.get("rb_welcome_off") !== "1" && store.get("rb_welcome_seen", true) !== "1" && !/[?&]nowelcome\b/.test(location.search)) setTimeout(() => showWelcome(false), 450);
