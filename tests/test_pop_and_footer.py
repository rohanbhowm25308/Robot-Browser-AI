"""Pop-in effect, liquid glass, developer footer, and 'login is on by default'."""
import os, subprocess, sys, tempfile, threading, time
import pytest
from werkzeug.serving import make_server
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 5093; BASE = f"http://127.0.0.1:{PORT}"
LOG = "window.__pops=[];document.addEventListener('animationstart',e=>{if(e.animationName==='popIn')window.__pops.push({t:Math.round(performance.now()),c:(e.target.id||'')+'.'+String(e.target.className).replace(/\\s+/g,'.'),i:e.target.style.getPropertyValue('--i')})},true);"
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()

def test_login_is_on_by_default_without_any_setting():
    env = {k: v for k, v in os.environ.items() if k != "AUTH_ACCOUNTS"}; env["DATA_DIR"] = tempfile.mkdtemp()
    r = subprocess.run([sys.executable, "-c", "import app, sys; c = app.app.test_client(); r = c.get('/'); print(app.ACCOUNTS, r.status_code, b'id=\"authCard\"' in r.data, c.get('/api/health').status_code)"], cwd=ROOT, env=env, capture_output=True, text=True)
    assert r.stdout.split()[-4:] == ["True", "200", "True", "401"], r.stdout + r.stderr
def test_login_can_still_be_switched_off_for_development():
    env = {**os.environ, "AUTH_ACCOUNTS": "0", "DATA_DIR": tempfile.mkdtemp()}
    r = subprocess.run([sys.executable, "-c", "import app; print(app.ACCOUNTS)"], cwd=ROOT, env=env, capture_output=True, text=True); assert r.stdout.split()[-1] == "False"
def test_pages_and_deploy_files_reference_footer_pop_and_login():
    assert 'data-site-footer' in read("static/index.html") and 'data-site-footer' in read("static/login.html") and "/static/pop.js" in read("static/index.html") and "/static/site.js" in read("static/login.html")
    assert "AUTH_ACCOUNTS" in read("render.yaml") and "SECRET_KEY" in read("render.yaml")
def test_footer_config_is_documented_in_one_place():
    s = read("static/site.js"); assert 'developer: "Rohan Bhowmik"' in s and "github.com/rohanbhowm25308" in s and 'instagram: ""' in s and 'linkedin: ""' in s

@pytest.fixture(scope="module")
def live():
    import app as appm
    old = appm.ACCOUNTS; appm.ACCOUNTS = False
    srv = make_server("127.0.0.1", PORT, appm.app, threaded=True); threading.Thread(target=srv.serve_forever, daemon=True).start(); yield appm
    srv.shutdown(); appm.ACCOUNTS = old
@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True); yield b; b.close()
@pytest.fixture
def newpage(live, browser, monkeypatch):
    made = []
    def make(init="", **kw):
        live._used["launch"] = False; ctx = browser.new_context(viewport=kw.pop("viewport", {"width": 1366, "height": 850}), **kw); errs = []
        ctx.add_init_script("localStorage.setItem('rb_welcome_off','1');" + LOG + init); pg = ctx.new_page(); pg.errs = errs; pg.csp = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: pg.csp.append(m.text) if "Content Security Policy" in m.text or "Refused to" in m.text else None); made.append(ctx); return pg
    yield make
    for c in made: c.close()
def settled(p, timeout=8):
    """wait until every pop animation has finished (machines differ in speed)"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        if p.evaluate("document.querySelectorAll('.pop').length") == 0 and time.time() - t0 > 0.4: return
        p.wait_for_timeout(100)
    raise AssertionError("pop animations never settled")
def app_page(newpage, **kw):
    p = newpage(**kw); p.goto(f"{BASE}/?token={__import__('app').LAUNCH_TOKEN}"); p.wait_for_selector("#nav a"); return p

def test_every_box_pops_in_as_a_staggered_wave_when_the_site_opens(newpage):
    p = app_page(newpage); p.wait_for_timeout(1700); pops = p.evaluate("window.__pops"); assert len(pops) >= 18, len(pops)
    idx = [int(x["i"] or 0) for x in pops]; assert min(idx) <= 1 and max(idx) >= 6 and len(set(idx)) >= 6                       # staggered, not all at once
    names = " ".join(x["c"] for x in pops); assert "fc" in names and "idcard" in names and "cmd" in names and "adal" in names
    p.wait_for_timeout(2300); assert p.evaluate("document.querySelectorAll('.pop').length") == 0 and not p.errs                  # classes are cleaned up afterwards

def test_hover_lift_still_works_after_the_pop_finished(newpage):
    p = app_page(newpage); p.wait_for_timeout(2500); p.hover(".fc >> nth=0"); p.wait_for_timeout(450)
    assert p.evaluate("getComputedStyle(document.querySelector('.fc')).transform") != "none"

def test_switching_sections_pops_the_new_boxes(newpage):
    p = app_page(newpage); p.wait_for_timeout(2500); p.evaluate("window.__pops.length=0")
    for view, expect in (("research", "card"), ("missions", "card"), ("settings", "card"), ("home", "fc")):
        p.click(f'#nav a[data-view="{view}"]'); p.wait_for_timeout(1000); names = " ".join(x["c"] for x in p.evaluate("window.__pops")); assert expect in names, (view, names)
        p.wait_for_timeout(1500); p.evaluate("window.__pops.length=0")

def test_new_results_pop_in_but_polling_does_not_keep_re_animating(newpage):
    p = app_page(newpage); p.click('#nav a[data-view="research"]'); p.fill("#rPrompt", "Research 3 AI startups in India"); p.wait_for_timeout(2000); p.evaluate("window.__pops.length=0"); p.click("#rGo")
    p.wait_for_selector("#mdetail .ghost"); p.wait_for_timeout(1700); first = len([x for x in p.evaluate("window.__pops") if "ghost" in x["c"]]); assert first >= 1
    p.wait_for_timeout(4500); later = len([x for x in p.evaluate("window.__pops") if "ghost" in x["c"]]); assert later == first, (first, later)     # the mission page re-renders every 1.5 s without flickering

def test_history_rows_pop_in_when_they_load(newpage, live):
    live.new_mission("Research 2 payroll tools please"); p = app_page(newpage); p.wait_for_timeout(2400); p.evaluate("window.__pops.length=0"); p.click('#nav a[data-view="history"]'); p.wait_for_selector("#hist .tr"); p.wait_for_timeout(300)
    assert any("tr" in x["c"].split(".") for x in p.evaluate("window.__pops"))

def test_reduced_motion_disables_the_pop_animation(newpage):
    p = app_page(newpage, reduced_motion="reduce"); p.wait_for_timeout(700); p.click('#nav a[data-view="research"]'); p.wait_for_timeout(400)
    assert p.evaluate("window.__pops.length") == 0 and p.evaluate("document.querySelectorAll('.pop').length") == 0

def test_liquid_glass_lens_is_applied_to_the_main_cards(newpage):
    p = app_page(newpage); p.wait_for_timeout(1500)
    r = p.evaluate("(()=>({n:document.querySelectorAll('[data-lens]').length,bf:getComputedStyle(document.querySelector('.fc')).backdropFilter,dm:document.querySelectorAll('filter feDisplacementMap').length,im:document.querySelectorAll('filter feImage').length,text:getComputedStyle(document.querySelector('.fc b')).color}))()")
    assert 4 <= r["n"] <= 14 and "url(" in r["bf"] and "blur" in r["bf"] and r["dm"] >= 1 and r["dm"] == r["im"] and not p.errs
    p.click('#nav a[data-view="settings"]'); p.wait_for_timeout(700); assert p.evaluate("document.querySelectorAll('filter').length") <= 41

def test_footer_shows_developer_and_only_configured_https_links(newpage):
    p = app_page(newpage); f = p.locator(".site-foot"); assert "Developed by Rohan Bhowmik" in f.inner_text()
    links = p.evaluate("[...document.querySelectorAll('.site-foot a')].map(a=>[a.href,a.target,a.rel,a.getAttribute('aria-label')])"); assert links == [["https://github.com/rohanbhowm25308", "_blank", "noopener noreferrer", "GitHub - Rohan Bhowmik"]]
    q = app_page(newpage, init="window.SITE={instagram:'https://www.instagram.com/rohan',linkedin:'javascript:alert(1)',github:'http://insecure.example'};")
    got = q.evaluate("[...document.querySelectorAll('.site-foot a')].map(a=>a.getAttribute('aria-label'))"); assert got == ["Instagram - Rohan Bhowmik"]
    r = app_page(newpage, init="window.SITE={instagram:'https://www.instagram.com/rohan',linkedin:'https://www.linkedin.com/in/rohan',developer:'<b>X</b>'};"); assert r.evaluate("[...document.querySelectorAll('.site-foot a')].map(a=>a.getAttribute('aria-label').split(' ')[0])") == ["Instagram", "LinkedIn", "GitHub"] and r.evaluate("document.querySelectorAll('.site-foot b b').length") == 0

def test_footer_sits_at_the_bottom_and_fits_a_phone(newpage):
    p = app_page(newpage, viewport={"width": 390, "height": 780}); p.wait_for_timeout(600); settled(p)
    r = p.evaluate("(()=>{const b=document.querySelector('.site-foot').getBoundingClientRect();return {bottom:b.bottom,ih:innerHeight,sw:document.documentElement.scrollWidth,iw:innerWidth,vis:b.height>10}})()"); assert r["vis"] and abs(r["bottom"] - r["ih"]) < 4 and r["sw"] <= r["iw"] + 1
    p2 = app_page(newpage); p2.wait_for_timeout(600); settled(p2); b = p2.evaluate("document.querySelector('.site-foot').getBoundingClientRect().bottom"); assert abs(b - 850) < 4

def test_login_page_has_the_footer_and_no_csp_violations(newpage, live, monkeypatch):
    monkeypatch.setattr(live, "ACCOUNTS", True); p = newpage(); p.goto(BASE + "/login"); p.wait_for_selector("body.ready #authCard"); p.wait_for_selector(".site-foot a"); assert "Developed by Rohan Bhowmik" in p.inner_text(".site-foot") and p.csp == [] and p.errs == []
    assert p.evaluate("document.querySelector('.site-foot').getBoundingClientRect().bottom") <= 850.5
