"""Real-browser tests for the pop-up system (welcome tour, dialogs, approval pop-up)."""
import json, threading, time, uuid, pytest
from werkzeug.serving import make_server
pytestmark = pytest.mark.chromium
PORT = 5098; BASE = f"http://127.0.0.1:{PORT}"

@pytest.fixture(scope="module")
def live():
    import app as appm
    srv = make_server("127.0.0.1", PORT, appm.app, threaded=True); threading.Thread(target=srv.serve_forever, daemon=True).start(); yield appm; srv.shutdown()
@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True); yield b; b.close()

class Ctx:
    def __init__(self, live, browser, welcome=True, **kw):
        self.live = live; self.errors = []; self.dialogs = []; live._used["launch"] = False
        self.ctx = browser.new_context(viewport=kw.pop("viewport", {"width": 1366, "height": 850}), **kw)
        if not welcome: self.ctx.add_init_script("localStorage.setItem('rb_welcome_off','1')")
        self.page = self.ctx.new_page(); self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("console", lambda m: self.errors.append(m.text) if m.type == "error" and "Failed to load" not in m.text else None)
        self.page.on("dialog", lambda d: (self.dialogs.append(d.message), d.dismiss()))
        self.page.goto(f"{BASE}/?token={live.LAUNCH_TOKEN}"); self.page.wait_for_selector("#nav a")
    def modal(self): return self.page.locator(".mo.in .mc")
    def close(self): self.ctx.close()
@pytest.fixture
def app_(live, browser):
    made = []
    def make(**kw): c = Ctx(live, browser, **kw); made.append(c); return c
    yield make
    for c in made: c.close()

def test_welcome_popup_opens_on_first_visit_with_preview_and_code(app_):
    c = app_(); c.page.wait_for_selector(".mo.in .wm-card", timeout=5000); m = c.modal()
    assert "Mission Control" in m.inner_text() and "Illustrative preview" in m.inner_text() and m.locator(".cw-code .ln").count() == 12
    assert c.page.get_attribute("#app", "aria-hidden") == "true" and "modal-open" in c.page.get_attribute("body", "class") and not c.errors

def test_esc_closes_and_does_not_reappear_on_reload_in_same_tab(app_):
    c = app_(); c.page.wait_for_selector(".mo.in .wm-card"); c.page.keyboard.press("Escape"); c.page.wait_for_selector(".mo", state="detached")
    assert c.page.get_attribute("#app", "aria-hidden") is None
    c.live._used["launch"] = False; c.page.reload(); c.page.wait_for_selector("#nav a"); c.page.wait_for_timeout(1200); assert c.page.locator(".mo").count() == 0

def test_dont_show_again_persists_for_new_tabs(app_):
    c = app_(); c.page.wait_for_selector(".mo.in .wm-card"); c.page.check("#wmOff"); c.page.click('[data-close="start"]'); c.page.wait_for_selector(".mo", state="detached")
    p2 = c.ctx.new_page(); p2.goto(BASE + "/"); p2.wait_for_selector("#nav a"); p2.wait_for_timeout(1200); assert p2.locator(".mo").count() == 0

def test_help_button_reopens_and_backdrop_click_closes(app_):
    c = app_(welcome=False); c.page.wait_for_timeout(800); assert c.page.locator(".mo").count() == 0
    c.page.click("#helpBtn"); c.page.wait_for_selector(".mo.in .wm-card"); c.page.mouse.click(8, 8); c.page.wait_for_selector(".mo", state="detached")
    c.page.click("#helpBtn"); c.page.wait_for_selector(".mo.in .wm-card"); c.page.click(".wm-title"); assert c.page.locator(".mo").count() == 1

def test_focus_is_trapped_inside_the_popup(app_):
    c = app_(); c.page.wait_for_selector(".mo.in .wm-card")
    for _ in range(25):
        c.page.keyboard.press("Tab"); assert c.page.evaluate("!!document.activeElement.closest('.mc')")
    for _ in range(25):
        c.page.keyboard.press("Shift+Tab"); assert c.page.evaluate("!!document.activeElement.closest('.mc')")

def test_focus_returns_to_the_opener_after_close(app_):
    c = app_(welcome=False); c.page.focus("#helpBtn"); c.page.keyboard.press("Enter"); c.page.wait_for_selector(".mo.in .wm-card"); c.page.keyboard.press("Escape"); c.page.wait_for_selector(".mo", state="detached")
    assert c.page.evaluate("document.activeElement.id") == "helpBtn"

def test_preview_tabs_switch_and_auto_cycle(app_):
    c = app_(); c.page.wait_for_selector(".mo.in .wm-card"); c.page.click('[data-scene="2"]'); c.page.wait_for_selector("#pvBody .fade"); assert "75%" in c.page.inner_text("#pvBody") and c.page.get_attribute('[data-scene="2"]', "aria-selected") == "true"
    c.page.mouse.move(5, 5); c.page.wait_for_function("document.querySelector('[data-scene=\"3\"]').getAttribute('aria-selected')==='true'", timeout=9000)

def test_reduced_motion_disables_cycling_and_animation(app_):
    c = app_(reduced_motion="reduce"); c.page.wait_for_selector(".mo.in .wm-card"); c.page.wait_for_timeout(4800)
    assert c.page.get_attribute('[data-scene="0"]', "aria-selected") == "true" and "Missions" in c.page.inner_text("#pvBody")

def test_copy_button_copies_the_code(app_):
    c = app_(permissions=["clipboard-read", "clipboard-write"]); c.page.wait_for_selector(".mo.in .wm-card"); c.page.click("[data-copy]"); c.page.wait_for_function("document.querySelector('[data-copy]').textContent==='Copied'")
    assert "g.add_edge" in c.page.evaluate("navigator.clipboard.readText()")

def test_popup_fits_a_phone_screen(app_):
    c = app_(viewport={"width": 390, "height": 780}); c.page.wait_for_selector(".mo.in .wm-card"); box = c.page.evaluate("(()=>{const r=document.querySelector('.mc').getBoundingClientRect();return [r.width,r.height,innerWidth,innerHeight,document.documentElement.scrollWidth]})()")
    assert box[0] <= box[2] and box[1] <= box[3] and box[4] <= box[2] + 1
    inner = c.page.evaluate("(()=>{const m=document.querySelector('.mc');return {top:m.scrollTop,over:m.scrollWidth-m.clientWidth,closeVisible:document.querySelector('.mx').getBoundingClientRect().top>=0}})()")
    assert inner['top'] == 0 and inner['over'] <= 1 and inner['closeVisible'], inner
    c.page.click(".mx"); c.page.wait_for_selector(".mo", state="detached")

def test_fork_uses_a_popup_form_not_a_browser_prompt(app_):
    c = app_(welcome=False); p = c.page; p.click('#nav a[data-view="research"]'); p.fill("#rPrompt", "Research 3 AI startups in India"); p.click("#rGo"); p.wait_for_selector('[data-act="cancel"]')
    p.click('[data-act="cancel"]'); p.wait_for_selector('[data-act="fork"]'); p.click('[data-act="fork"]'); p.wait_for_selector(".mo.in .mform")
    p.fill('.mform textarea[name="prompt"]', ""); p.click(".mform .btn.pri"); assert "required" in p.inner_text("[data-err]")
    p.fill('.mform textarea[name="prompt"]', "Research 3 AI startups in India"); p.fill('.mform input[name="assumptions"]', "India only"); p.click(".mform .btn.pri")
    p.wait_for_function("document.querySelector('#mdetail')&&document.querySelector('#mdetail').innerText.includes('India only')", timeout=6000); assert c.dialogs == [] and not c.errors

def test_memory_delete_asks_in_a_popup_and_respects_cancel(app_, live):
    with live.db() as cx: cx.execute("delete from mem")
    c = app_(welcome=False); p = c.page; p.click('#nav a[data-view="settings"]'); p.wait_for_selector("#memAdd"); p.fill("#memIn", "short answers please"); p.click("#memAdd"); p.wait_for_selector("#memList .mem")
    p.click("#memClear"); p.wait_for_selector(".mo.in .mc.sm"); p.click('[data-close="cancel"]'); p.wait_for_selector(".mo", state="detached"); assert p.locator("#memList .mem").count() == 1
    p.click("#memClear"); p.wait_for_selector(".mo.in .mc.sm"); p.click('[data-close="ok"]'); p.wait_for_function("document.querySelector('#memList').innerText.includes('No memory saved')"); assert c.dialogs == []

def test_busted_correction_needs_confirmation(app_):
    c = app_(welcome=False); p = c.page; p.click('#nav a[data-view="busted"]'); p.click("#bDemo"); p.wait_for_selector("#applyFix"); p.click("#applyFix"); p.wait_for_selector(".mo.in .mc.sm")
    p.click('[data-close="cancel"]'); p.wait_for_selector(".mo", state="detached"); assert "100%" not in p.inner_text("#bOut")
    p.click("#applyFix"); p.click('[data-close="ok"]'); p.wait_for_function("document.querySelector('#bOut').innerText.includes('100%')", timeout=6000)

def test_agent_approval_popup_appears_from_any_page_and_allow_releases_the_agent(app_, live):
    mid = uuid.uuid4().hex[:8]
    with live.db() as cx: cx.execute("insert into missions(id,name,prompt,status,plan,log,artifact,created,owner) values(?,?,?,?,?,?,?,?,?)", (mid, "Order form (agent)", "submit the order", "awaiting_user", json.dumps({"kind": "agent", "pending": {"text": 'click "Reserve" on http://x.test/ - button inside a form (submits it)'}}), "[]", "", "t", "owner"))
    ev = threading.Event(); live.EVENTS[mid] = [ev, None]; c = app_(welcome=False); p = c.page; p.click('#nav a[data-view="bookmarks"]')
    p.wait_for_selector(".mo.in .mc.sm", timeout=8000); assert "Your approval is needed" in c.modal().inner_text() and "Reserve" in c.modal().inner_text()
    p.click('[data-close="allow"]'); assert ev.wait(5) and live.EVENTS[mid][1] is True

def test_agent_approval_deny_and_decide_later(app_, live):
    mid = uuid.uuid4().hex[:8]
    with live.db() as cx: cx.execute("insert into missions(id,name,prompt,status,plan,log,artifact,created,owner) values(?,?,?,?,?,?,?,?,?)", (mid, "Agent two", "do it", "awaiting_user", json.dumps({"kind": "agent", "pending": {"text": "Enter inside a form"}}), "[]", "", "t", "owner"))
    ev = threading.Event(); live.EVENTS[mid] = [ev, None]; c = app_(welcome=False); p = c.page; p.wait_for_selector(".mo.in .mc.sm", timeout=8000)
    p.click('[data-close="later"]'); p.wait_for_selector(".mo", state="detached"); p.wait_for_timeout(3500); assert p.locator(".mo").count() == 0 and not ev.is_set()
    c2 = app_(welcome=False); c2.page.wait_for_selector(".mo.in .mc.sm", timeout=8000); c2.page.click('[data-close="deny"]'); assert ev.wait(5) and live.EVENTS[mid][1] is False

@pytest.mark.parametrize("view", ["home", "browser", "research", "busted", "missions", "settings"])
def test_no_horizontal_overflow_on_a_phone(app_, view):
    c = app_(welcome=False, viewport={"width": 390, "height": 780}); c.page.click(f'#nav a[data-view="{view}"]'); c.page.wait_for_timeout(300)
    assert c.page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), c.page.evaluate("document.documentElement.scrollWidth")

def test_stale_approval_never_shows_a_popup(app_, live):
    mid = uuid.uuid4().hex[:8]; live.EVENTS.pop(mid, None)
    with live.db() as cx: cx.execute("insert into missions(id,name,prompt,status,plan,log,artifact,created,owner) values(?,?,?,?,?,?,?,?,?)", (mid, "Stale agent", "x", "awaiting_user", json.dumps({"kind": "agent", "pending": {"text": "ghost"}}), "[]", "", "t", "owner"))
    c = app_(welcome=False); c.page.wait_for_timeout(3800); assert c.page.locator(".mo").count() == 0 and live.get_m(mid)["status"] == "failed"

@pytest.mark.parametrize("scene", [0, 1, 2, 3])
def test_preview_content_never_overflows_its_window_on_a_phone(app_, scene):
    c = app_(viewport={"width": 390, "height": 780}); c.page.wait_for_selector(".mo.in .wm-card"); c.page.click(f'[data-scene="{scene}"]'); c.page.wait_for_selector("#pvBody .fade")
    over = c.page.evaluate("(()=>{const w=document.querySelector('.pv').getBoundingClientRect().right;return [...document.querySelectorAll('#pvBody *')].filter(e=>e.getBoundingClientRect().right>w+1).map(e=>e.className||e.tagName)})()")
    assert over == [], over
