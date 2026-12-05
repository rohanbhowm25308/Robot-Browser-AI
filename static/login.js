/* Login page logic: mode switching with the morph animation, validation, strength meter, API calls, Google button. No dependencies. */
(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  document.body.classList.add("ready");   // buttons are inactive until this script is running (see login.css)
  const card = $("#authCard"), gc = $("#gc"), reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const store = { get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };
  const params = new URLSearchParams(location.search); let cfg = { google: false, reset_email: false }, busy = false, resetToken = params.get("reset") || "";
  const ERRORS = { google_denied: "Google sign-in was cancelled.", google_state: "That sign-in session expired. Please try again.", google_failed: "Google sign-in failed. Please try again.", google_unverified: "Your Google email address is not verified, so it can't be used.", google_config: "Google sign-in is not configured on this server." };

  async function call(path, body) {
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-RB": "1" }, body: JSON.stringify(body), credentials: "same-origin" });
    let j = {}; try { j = await r.json(); } catch (e) {} return { ok: r.ok, status: r.status, j };
  }
  fetch("/api/auth/config", { credentials: "same-origin" }).then(r => r.json()).then(c => { cfg = c; $$("[data-google]").forEach(b => { if (!c.google) { b.classList.add("off"); b.title = "Google sign-in is not configured on this server yet"; } }); }).catch(() => {});

  /* ---------- view switching (the morph) ---------- */
  const views = Object.fromEntries($$(".view").map(v => [v.dataset.view, v]));
  let mode = null;
  function setView(m) {
    Object.entries(views).forEach(([k, v]) => v.hidden = k !== m); mode = m; card.dataset.mode = m; document.title = ({ signup: "Create account", signin: "Sign in", forgot: "Reset password", reset: "New password" }[m]) + " - Robot Browser AI";
    try { history.replaceState(null, "", location.pathname + location.search + "#" + m); } catch (e) {}
  }
  function focusFirst() { const i = $("input:not([type=checkbox]):not([type=hidden])", views[mode]); if (i && !matchMedia("(pointer:coarse)").matches) i.focus({ preventScroll: true }); }
  function go(m, opts = {}) {
    if (m === mode || busy) return;
    clearAlerts();
    if (reduced || opts.instant) { setView(m); if (!opts.instant) focusFirst(); return; }
    busy = true; const h0 = card.offsetHeight; card.style.height = h0 + "px"; card.classList.add("morph");
    setTimeout(() => {
      setView(m); card.style.height = "auto"; const h1 = card.offsetHeight; card.style.height = h0 + "px"; void card.offsetHeight;
      card.classList.add("pulse"); card.style.height = h1 + "px";
      setTimeout(() => { card.classList.remove("morph"); focusFirst(); }, 520);
      setTimeout(() => { card.classList.remove("pulse"); card.style.height = ""; busy = false; }, 1050);
    }, 620);
  }
  document.addEventListener("click", e => { const a = e.target.closest("[data-go]"); if (a) { e.preventDefault(); const f = $("input[name=email]", views[mode]); const em = f ? f.value : ""; go(a.dataset.go); setTimeout(() => { const t = $("input[name=email]", views[a.dataset.go]); if (t && em && !t.value) t.value = em; }, reduced ? 0 : 650); } });

  /* ---------- helpers ---------- */
  const clearAlerts = () => { $$(".al").forEach(a => { a.hidden = true; a.className = "al"; a.textContent = ""; }); $$(".f.bad").forEach(f => f.classList.remove("bad")); $$(".fe").forEach(e => e.textContent = ""); };
  function fieldError(form, name, msg) { const fe = $(`.fe[data-for="${name}"]`, form); if (fe) fe.textContent = msg; const inp = form.elements[name]; if (inp && inp.closest(".f")) inp.closest(".f").classList.add("bad"); if (inp) inp.setAttribute("aria-invalid", "true"); }
  function alertBox(form, html, kind) { const a = $(".al", form); a.className = "al" + (kind ? " " + kind : ""); a.innerHTML = html; a.hidden = false; }
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const emailOk = v => /^[^@\s<>"']{1,64}@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/.test(v) && v.length <= 254;
  function strength(pw) { let s = 0; if (pw.length >= 8) s++; if (pw.length >= 12) s++; if (/[a-z]/.test(pw) && /[A-Z]/.test(pw) && /\d/.test(pw)) s++; if (/[^A-Za-z0-9]/.test(pw) || pw.length >= 16) s++; return pw ? Math.max(1, s) : 0; }
  $$(".meter").forEach(m => { const f = m.closest("form"); f.elements.password.addEventListener("input", e => { const l = strength(e.target.value); m.dataset.level = l; $("span", m).textContent = ["Password strength", "Weak", "Okay", "Good", "Strong"][l]; }); });
  $$(".eye").forEach(b => b.addEventListener("click", () => { const i = b.parentElement.querySelector("input"), show = i.type === "password"; i.type = show ? "text" : "password"; b.setAttribute("aria-pressed", show); b.setAttribute("aria-label", show ? "Hide password" : "Show password"); }));
  $$("input").forEach(i => i.addEventListener("input", () => { i.removeAttribute("aria-invalid"); const f = i.closest(".f"); if (f) f.classList.remove("bad"); const fe = i.closest("form") && $(`.fe[data-for="${i.name}"]`, i.closest("form")); if (fe) fe.textContent = ""; }));
  function setBusy(form, on) { const b = $(".btn", form); b.classList.toggle("busy", on); b.disabled = on; }
  const done = () => { store.set("rb_known", "1"); location.replace("/"); };

  /* ---------- forms ---------- */
  const handlers = {
    signup: async (form, d) => {
      let bad = false; const need = (n, m) => { fieldError(form, n, m); bad = true; };
      if (!d.name.trim()) need("name", "Enter your name."); if (!emailOk(d.email)) need("email", "Enter a valid email address.");
      if (d.password.length < 8) need("password", "Use at least 8 characters."); else if (d.password !== d.confirm) need("confirm", "Passwords do not match.");
      if (!form.elements.agree.checked) need("agree", "Please accept the Terms & Privacy Policy."); if (bad) return;
      const r = await call("/api/auth/signup", { name: d.name, email: d.email, password: d.password, confirm: d.confirm, agree: true, remember: true });
      if (r.ok) return done();
      if (r.j.code === "exists") { alertBox(form, `This email already has an account. <a href="#signin" data-go="signin">Sign in instead</a>`); setTimeout(() => { go("signin"); setTimeout(() => { const e = $("input[name=email]", views.signin); e.value = d.email; $("input[name=password]", views.signin).focus(); }, 700); }, 900); return; }
      if (r.j.code === "google") return alertBox(form, esc(r.j.error));
      if (r.j.fields) Object.entries(r.j.fields).forEach(([k, v]) => fieldError(form, k, v)); else alertBox(form, esc(r.j.error || "Something went wrong. Please try again."));
    },
    signin: async (form, d) => {
      let bad = false; if (!emailOk(d.email)) { fieldError(form, "email", "Enter a valid email address."); bad = true; } if (!d.password) { fieldError(form, "password", "Enter your password."); bad = true; } if (bad) return;
      const r = await call("/api/auth/login", { email: d.email, password: d.password, remember: form.elements.remember.checked });
      if (r.ok) return done();
      if (r.j.code === "bad") return alertBox(form, `Incorrect email or password. New here? <a href="#signup" data-go="signup">Create an account</a>`);
      alertBox(form, esc(r.j.error || "Something went wrong. Please try again."));
    },
    forgot: async (form, d) => {
      if (!emailOk(d.email)) return fieldError(form, "email", "Enter a valid email address.");
      const r = await call("/api/auth/forgot", { email: d.email });
      if (!r.ok) return alertBox(form, esc(r.j.error || "Something went wrong."));
      alertBox(form, r.j.configured ? "If an account exists for that email, a reset link is on its way. It is valid for 30 minutes." : "Password reset by email is not set up on this server. Please ask the site owner.", r.j.configured ? "ok" : "");
    },
    reset: async (form, d) => {
      if (d.password.length < 8) return fieldError(form, "password", "Use at least 8 characters."); if (d.password !== d.confirm) return fieldError(form, "confirm", "Passwords do not match.");
      const r = await call("/api/auth/reset", { token: resetToken, password: d.password, confirm: d.confirm });
      if (r.ok) return done();
      if (r.j.fields) Object.entries(r.j.fields).forEach(([k, v]) => fieldError(form, k, v)); else alertBox(form, esc(r.j.error || "Something went wrong.") + ` <a href="#forgot" data-go="forgot">Request a new link</a>`);
    }
  };
  $$("form[data-form]").forEach(form => form.addEventListener("submit", async e => {
    e.preventDefault(); if (busy) return; clearAlerts();
    const d = Object.fromEntries([...new FormData(form)].map(([k, v]) => [k, typeof v === "string" ? v : ""])); if (d.email) d.email = d.email.trim();
    setBusy(form, true);
    try { await handlers[form.dataset.form](form, d); } catch (err) { alertBox(form, "Can't reach the server. Check your connection and try again."); }
    setBusy(form, false);
  }));

  /* ---------- Google ---------- */
  $$("[data-google]").forEach(b => b.addEventListener("click", () => {
    if (!cfg.google) { alertBox($("form", views[mode]) || views[mode].querySelector("form"), "Google sign-in is not configured on this server yet. The site owner needs to add the Google client ID and secret."); return; }
    b.classList.add("busy"); location.href = "/auth/google/start";
  }));

  /* ---------- terms ---------- */
  const terms = $("#terms"); document.addEventListener("click", e => { if (e.target.closest("[data-terms]")) { e.preventDefault(); terms.showModal ? terms.showModal() : alert("Terms & Privacy: your data is stored on this server and only visible to your account."); } if (e.target.closest("[data-close-terms]")) terms.close(); });
  terms.addEventListener("click", e => { if (e.target === terms) terms.close(); });

  /* ---------- start ---------- */
  const hash = location.hash.slice(1), want = params.get("mode");
  let start = resetToken ? "reset" : ["signup", "signin", "forgot"].includes(want) ? want : ["signup", "signin", "forgot"].includes(hash) ? hash : (store.get("rb_known") === "1" ? "signin" : "signup");
  setView(start); history.replaceState(null, "", location.pathname + (resetToken ? "" : location.search) + "#" + mode);
  if (params.get("error")) { const f = $("form", views[mode]); alertBox(f, esc(ERRORS[params.get("error")] || "Sign-in failed. Please try again.")); params.delete("error"); history.replaceState(null, "", location.pathname + "#" + mode); }
  if (resetToken) history.replaceState(null, "", location.pathname + "#reset");
  if (!matchMedia("(pointer:coarse)").matches) setTimeout(() => { const i = $("input:not([type=checkbox]):not([type=hidden])", views[mode]); i && i.focus({ preventScroll: true }); }, 250);
})();
