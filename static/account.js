/* account.js - shows the signed-in user in the sidebar and adds a Log out button. Loaded by index.html after popup.js. Does nothing when accounts are off. */
(async () => {
  try {
    const r = await fetch("/api/auth/me", { credentials: "same-origin", headers: { "X-RB": "1" } }); if (!r.ok) return;
    const { user } = await r.json(), box = document.querySelector(".sidefoot .user, #side .user"); if (!box) return;
    const e = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    box.innerHTML = `<div class="av">${user.picture ? `<img src="${e(user.picture)}" alt="" referrerpolicy="no-referrer" style="width:100%;height:100%;border-radius:50%;object-fit:cover">` : e((user.name || "?")[0].toUpperCase())}</div><div style="min-width:0;flex:1"><b style="display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${e(user.name)}</b><small style="display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${e(user.email)}</small></div><button class="ib" id="logoutBtn" title="Log out" aria-label="Log out" style="font-size:18px">&#x2192;</button>`;
    document.getElementById("logoutBtn").onclick = async () => {
      const ok = typeof confirmBox === "function" ? await confirmBox({ title: "Log out?", message: "You will need to sign in again to use Robot Browser AI.", confirmLabel: "Log out" }) : confirm("Log out?");
      if (!ok) return; try { await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin", headers: { "X-RB": "1" } }); } finally { location.replace("/"); }
    };
  } catch (err) { /* accounts disabled or offline: leave the sidebar as it is */ }
})();
