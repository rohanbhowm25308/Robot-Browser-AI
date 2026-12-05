/* site.js - footer "Developed by ..." with social links. EDIT THE BLOCK BELOW to change the name or links.
   A link that is left empty ("") is simply not shown. Only https:// links are accepted. */
(() => {
  const SITE = Object.assign({
    developer: "Rohan Bhowmik",
    github: "https://github.com/rohanbhowm25308",
    instagram: "https://www.instagram.com/rohan_._.bhowmik.84",
    linkedin: "https://www.linkedin.com/in/rohan-bhowmik-b014473a1/"
  }, window.SITE || {});
  const ICON = {
    instagram: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.3" cy="6.7" r="1.1" fill="currentColor" stroke="none"/></svg>',
    linkedin: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9.5h3.6V20H4zM5.8 4a2.1 2.1 0 1 1 0 4.2 2.1 2.1 0 0 1 0-4.2zM10 9.5h3.4v1.5c.6-1 1.8-1.8 3.5-1.8 3.2 0 3.9 2.1 3.9 4.9V20h-3.6v-5.1c0-1.3 0-2.7-1.7-2.7s-1.9 1.3-1.9 2.6V20H10z" fill="currentColor" stroke="none"/></svg>',
    github: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2a10 10 0 0 0-3.2 19.5c.5.1.7-.2.7-.5v-1.8c-2.8.6-3.4-1.2-3.4-1.2-.5-1.2-1.1-1.5-1.1-1.5-.9-.6.1-.6.1-.6 1 .1 1.5 1 1.5 1 .9 1.5 2.4 1.1 3 .8.1-.7.4-1.1.6-1.4-2.2-.3-4.6-1.1-4.6-5 0-1.1.4-2 1-2.7-.1-.3-.4-1.3.1-2.7 0 0 .8-.3 2.8 1a9.600 9.600 0 0 1 5 0c1.900-1.300 2.800-1 2.800-1 .5 1.400.2 2.400.1 2.700.7.700 1 1.600 1 2.700 0 3.900-2.400 4.700-4.600 5 .4.300.7.900.7 1.800V21c0 .3.2.6.7.5A10 10 0 0 0 12 2z" fill="currentColor" stroke="none"/></svg>'
  };
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const safe = u => typeof u === "string" && /^https:\/\/[^\s"'<>]+$/i.test(u.trim());
  const label = { instagram: "Instagram", linkedin: "LinkedIn", github: "GitHub" };
  const links = ["instagram", "linkedin", "github"].filter(k => safe(SITE[k])).map(k => `<a class="soc-i" href="${esc(SITE[k].trim())}" target="_blank" rel="noopener noreferrer" aria-label="${label[k]} - ${esc(SITE.developer)}" title="${label[k]}">${ICON[k]}</a>`).join("");
  document.querySelectorAll("[data-site-footer]").forEach(f => { f.innerHTML = `<span>Developed by <b>${esc(SITE.developer)}</b></span><span class="site-tech">Built with Python · Flask · AI · Machine Learning · Intelligent Automation</span>${links ? `<span class="soc-row">${links}</span>` : ""}`; });
})();
