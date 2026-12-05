/* pop.js - every box pops in (opening the site, switching sections, new results) + liquid-glass lens on the main cards.
   Depends on app.js (go). Respects prefers-reduced-motion. */
(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const SEL = ".fc,.card,.tr,.ghost,.iss,.idcard,.adal,.startpage,.cmd,.pills button,#sugg button,.msgs .m,.hero h1,.hero p,.sh h2,#nav a,#side .user,#addr,.site-foot";
  const LENS = ".fc,.card,.idcard,.cmd";
  let until = 0;
  /* areas that re-render themselves while polling (mission list / mission page): pop only when what they SHOW changes, not on every refresh */
  const POLLED = ["#mlist", "#mdetail"], sigs = new Map();
  const sigOf = c => [...c.querySelectorAll("h3,.badge,button,.tr b")].map(x => x.textContent.trim()).join("|");
  const lastPop = new Map();
  /* pop when the content changed, or when boxes were replaced while the previous ones were still animating (a quick double render) */
  const shouldPop = c => { const s = sigOf(c), t = performance.now(), fresh = sigs.get(c) !== s, recent = t - (lastPop.get(c) || -1e9) < 700; sigs.set(c, s); if (fresh) lastPop.set(c, t); return fresh || recent; };
  const boxOk = e => e.offsetParent !== null && !e.closest(".mo") && e.getBoundingClientRect().width > 8;
  function pop(els) {
    if (reduced) return;
    const list = [...els].filter(boxOk).map(e => { const r = e.getBoundingClientRect(); return { e, k: Math.min(14, Math.round(r.top / 90 + r.left / 280)) }; }).sort((a, b) => a.k - b.k);
    list.forEach(({ e, k }) => { e.style.setProperty("--i", k); e.classList.remove("pop"); void e.offsetWidth; e.classList.add("pop"); });
    lensify(list.map(x => x.e));
  }
  document.addEventListener("animationend", e => { if (e.animationName === "popIn") e.target.classList.remove("pop"); }, true);
  const popFor = ms => { until = performance.now() + ms; };

  /* new content that appears while the pop window is open (after a click / section switch) pops in too */
  const mo = new MutationObserver(muts => {
    if (performance.now() > until) return; const found = new Set();
    for (const m of muts) for (const n of m.addedNodes) { if (n.nodeType !== 1) continue; if (n.matches && n.matches(SEL)) found.add(n); n.querySelectorAll && n.querySelectorAll(SEL).forEach(x => found.add(x)); }
    for (const sel of POLLED) { const c = $(sel); if (!c) continue; const inside = [...found].filter(x => c.contains(x)); if (inside.length && !shouldPop(c)) inside.forEach(x => found.delete(x)); }
    if (found.size) pop(found);
  });
  ["#views", "#comp"].forEach(s => { const el = $(s); el && mo.observe(el, { childList: true, subtree: true }); });
  document.addEventListener("click", e => { if (e.target.closest("button,a,.fc,[data-m],[data-demo],[data-view],[data-go],label")) popFor(1500); }, true);
  const tabs = $("#ctabs"); tabs && tabs.addEventListener("click", () => requestAnimationFrame(() => pop($$(".tab.on .card,.tab.on .m,.tab.on .iss,.tab.on button", $("#comp")))));

  /* switching section: wrap app.js go() */
  if (typeof go === "function") { const orig = go; go = function (v) { const r = orig.apply(this, arguments); popFor(1600); requestAnimationFrame(() => { pop($$(SEL, $("#v-" + v) || document)); POLLED.forEach(s => { const c = $(s); if (c) { sigs.set(c, sigOf(c)); lastPop.set(c, performance.now()); } }); }); return r; }; }

  /* ---------- liquid glass: backdrop refraction through an SVG displacement map (Chromium only; others keep the frosted blur) ---------- */
  const lensOk = !!(window.CSS && CSS.supports && CSS.supports("backdrop-filter", "blur(1px)")) && /Chrome\/|Edg\/|Chromium/.test(navigator.userAgent) && !/Firefox/.test(navigator.userAgent);
  const NS = "http://www.w3.org/2000/svg"; let defs = null; const cache = new Map();
  function paintMap(w, h, radius, band, strength, scale) {
    const c = document.createElement("canvas"); c.width = w; c.height = h; const ctx = c.getContext("2d"), img = ctx.createImageData(w, h), px = img.data;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const cx = x + .5 - w / 2, cy = y + .5 - h / 2, qx = Math.abs(cx) - (w / 2 - radius), qy = Math.abs(cy) - (h / 2 - radius), out = Math.hypot(Math.max(qx, 0), Math.max(qy, 0));
      const depth = -(out + Math.min(Math.max(qx, qy), 0) - radius); let vx = 0, vy = 0;
      if (depth >= 0 && depth < band) {                                   // the rim is pushed along the normal, like a meniscus
        let nx, ny; if (out > 0) { nx = Math.sign(cx) * Math.max(qx, 0) / out; ny = Math.sign(cy) * Math.max(qy, 0) / out; } else if (qx > qy) { nx = Math.sign(cx); ny = 0; } else { nx = 0; ny = Math.sign(cy); }
        const t = 1 - depth / band, amp = Math.pow(t, 2.2) * Math.min(depth / 1.2, 1) * strength * scale * .5; vx += nx * amp; vy += ny * amp;
      }
      const k = (y * w + x) * 4; px[k] = Math.max(0, Math.min(255, 128 + (vx / scale) * 254)); px[k + 1] = Math.max(0, Math.min(255, 128 + (vy / scale) * 254)); px[k + 2] = 128; px[k + 3] = 255;
    }
    ctx.putImageData(img, 0, 0); return c.toDataURL();
  }
  function lensify(els) {
    if (!lensOk) return; let n = 0;
    for (const el of els) {
      if (n >= 14 || !el.matches || !el.matches(LENS) || el.closest(".mo")) continue; const r = el.getBoundingClientRect(), w = Math.round(r.width), h = Math.round(r.height);
      if (w < 90 || h < 40 || w > 900 || h > 520) continue; const rad = Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius) || 12, w / 2, h / 2), key = w + "x" + h + "x" + Math.round(rad);
      let id = cache.get(key);
      if (!id) {
        if (!defs) { const s = document.createElementNS(NS, "svg"); s.setAttribute("width", 0); s.setAttribute("height", 0); s.setAttribute("aria-hidden", "true"); s.style.cssText = "position:absolute;pointer-events:none"; defs = document.createElementNS(NS, "defs"); s.appendChild(defs); document.body.appendChild(s); }
        if (cache.size > 40) { defs.innerHTML = ""; cache.clear(); }
        id = "lg" + cache.size + "_" + w; const f = document.createElementNS(NS, "filter"); f.setAttribute("id", id); f.setAttribute("x", 0); f.setAttribute("y", 0); f.setAttribute("width", "100%"); f.setAttribute("height", "100%"); f.setAttribute("color-interpolation-filters", "sRGB");
        const im = document.createElementNS(NS, "feImage"), url = paintMap(w, h, rad, 18, 1, 26); im.setAttribute("href", url); im.setAttributeNS("http://www.w3.org/1999/xlink", "xlink:href", url); im.setAttribute("x", 0); im.setAttribute("y", 0); im.setAttribute("width", w); im.setAttribute("height", h); im.setAttribute("preserveAspectRatio", "none"); im.setAttribute("result", "m");
        const dm = document.createElementNS(NS, "feDisplacementMap"); dm.setAttribute("in", "SourceGraphic"); dm.setAttribute("in2", "m"); dm.setAttribute("scale", 26); dm.setAttribute("xChannelSelector", "R"); dm.setAttribute("yChannelSelector", "G");
        f.append(im, dm); defs.appendChild(f); cache.set(key, id);
      }
      el.style.backdropFilter = `blur(6px) url(#${id}) saturate(160%)`; el.dataset.lens = "1"; n++;
    }
  }
  let rz; addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(() => lensify($$(LENS).filter(boxOk)), 250); });

  /* opening the website: everything pops in as a wave from the top-left */
  const start = () => { popFor(1800); pop($$(SEL).filter(boxOk)); };
  document.readyState === "loading" ? addEventListener("DOMContentLoaded", () => setTimeout(start, 40)) : setTimeout(start, 40);
})();
