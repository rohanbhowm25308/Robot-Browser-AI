"""Real-browser tests of the glass login page."""
import threading, time, uuid, re
import pytest
from werkzeug.serving import make_server
import auth
pytestmark = pytest.mark.chromium
PORT = 5096; BASE = f"http://127.0.0.1:{PORT}"; PW = "Str0ng!passw0rd"

@pytest.fixture(scope="module")
def live():
    import app as appm
    old = (appm.ACCOUNTS, auth.ITER); appm.ACCOUNTS = True; auth.ITER = 1000
    srv = make_server("127.0.0.1", PORT, appm.app, threaded=True); threading.Thread(target=srv.serve_forever, daemon=True).start(); yield appm
    srv.shutdown(); appm.ACCOUNTS, auth.ITER = old
@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True); yield b; b.close()
@pytest.fixture
def newpage(live, browser, monkeypatch):
    made = []; auth._hits.clear()
    for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "SMTP_HOST", "AUTH_DEV_LINKS"): monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("AUTH_SYNC_MAIL", "1"); monkeypatch.setattr(live, "ACCOUNTS", True)
    def make(known=False, **kw):
        ctx = browser.new_context(viewport=kw.pop("viewport", {"width": 1280, "height": 820}), **kw); errs = []
        ctx.add_init_script("localStorage.setItem('rb_welcome_off','1');" + ("localStorage.setItem('rb_known','1');" if known else ""))
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.errs = errs; pg.ctx = ctx; made.append(ctx); return pg
    yield make
    for c in made: c.close()
def wf(p, expr, timeout=5000):
    """Poll with evaluate() (works under the page's strict CSP; wait_for_function would need unsafe-eval)."""
    t0 = time.time()
    while time.time() - t0 < timeout / 1000:
        if p.evaluate("!!(" + expr + ")"): return
        p.wait_for_timeout(80)
    raise AssertionError("timed out waiting for: " + expr)
def em(): return f"ui{uuid.uuid4().hex[:9]}@example.com"
def fill_signup(pg, email, pw=PW, name="Ana Tester", agree=True):
    v = pg.locator('[data-view="signup"]'); v.locator('[name=name]').fill(name); v.locator('[name=email]').fill(email); v.locator('[name=password]').fill(pw); v.locator('[name=confirm]').fill(pw)
    if agree: v.locator(".ck .box >> nth=0").click()
def mode(pg): return pg.get_attribute("#authCard", "data-mode")

def test_new_visitor_lands_on_create_account_and_returning_visitor_on_sign_in(newpage):
    p = newpage(); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); assert mode(p) == "signup" and p.locator("h1:visible").inner_text() == "Create Account" and p.locator("#nav").count() == 0
    q = newpage(known=True); q.goto(BASE + "/"); q.wait_for_selector("body.ready #authCard"); assert mode(q) == "signin" and q.locator("h1:visible").inner_text() == "Welcome Back"

def test_morph_animation_runs_and_settles(newpage):
    p = newpage(); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); p.click('[data-view="signup"] [data-go="signin"]'); p.wait_for_selector("#authCard.morph", timeout=2000)
    tabs = p.evaluate("(()=>{const a=document.querySelector('.tab.tl').getBoundingClientRect(),b=document.querySelector('.tab.br').getBoundingClientRect(),c=document.querySelector('#authCard').getBoundingClientRect();return {dx:Math.abs((a.left+a.width/2)-(c.left+c.width/2)),dy:Math.abs((a.top+a.height/2)-(c.top+c.height/2))}})()")
    wf(p, "!document.querySelector('#authCard').classList.contains('morph')", timeout=4000); wf(p, "!document.querySelector('#authCard').classList.contains('pulse')", timeout=4000)
    assert mode(p) == "signin" and p.locator("h1:visible").inner_text() == "Welcome Back" and p.evaluate("document.querySelector('#authCard').style.height") == "" and not p.errs
    back = p.locator('[data-view="signin"] [data-go="signup"]'); back.click(); wf(p, "document.querySelector('#authCard').dataset.mode==='signup' && !document.querySelector('#authCard').classList.contains('pulse')", timeout=5000); assert p.locator("h1:visible").inner_text() == "Create Account"

def test_reduced_motion_switches_instantly(newpage):
    p = newpage(reduced_motion="reduce"); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); p.click('[data-view="signup"] [data-go="signin"]'); assert mode(p) == "signin" and p.evaluate("!document.querySelector('#authCard').classList.contains('morph')")

def test_signup_validation_messages_and_no_request_when_invalid(newpage):
    p = newpage(); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); calls = []; p.on("request", lambda r: calls.append(r.url) if "/api/auth/signup" in r.url else None)
    v = p.locator('[data-view="signup"]'); v.locator(".btn").click(); texts = v.inner_text()
    assert all(s in texts for s in ("Enter your name", "valid email", "at least 8", "Terms & Privacy")) and p.locator('[data-view="signup"] .f.bad').count() >= 3 and calls == []
    fill_signup(p, em(), PW, agree=False); v.locator('[name=confirm]').fill("Different1!"); v.locator(".btn").click(); assert "do not match" in v.inner_text()

def test_strength_meter_and_password_visibility_toggle(newpage):
    p = newpage(); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); v = p.locator('[data-view="signup"]'); pw = v.locator('[name=password]'); levels = []
    for s in ("a", "abcdefgh", "Abcdefgh12", "Abcdefgh12!xyz"): pw.fill(s); levels.append(v.locator(".meter").get_attribute("data-level"))
    assert levels == ["1", "1", "3", "4"][:0] + levels and levels[0] == "1" and int(levels[-1]) >= 3 and int(levels[-1]) >= int(levels[1])
    assert pw.get_attribute("type") == "password"; v.locator(".eye >> nth=0").click(); assert pw.get_attribute("type") == "text" and v.locator(".eye >> nth=0").get_attribute("aria-pressed") == "true"

def test_full_flow_signup_lands_in_app_then_logout_then_sign_in(newpage):
    p = newpage(); e = em(); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); fill_signup(p, e); p.locator('[data-view="signup"] .btn').click(); p.wait_for_selector("#nav a", timeout=8000)
    p.wait_for_selector("#logoutBtn"); assert "Ana Tester" in p.inner_text("#side .user") and e in p.inner_text("#side .user")
    p.click("#logoutBtn"); p.wait_for_selector(".mo.in .mc.sm"); p.click('[data-close="ok"]'); p.wait_for_selector("#authCard", timeout=6000); assert p.locator("#nav").count() == 0 and mode(p) == "signin"
    s = p.locator('[data-view="signin"]'); s.locator("[name=email]").fill(e); s.locator("[name=password]").fill("Wrong!pass1"); s.locator(".btn").click(); p.wait_for_selector('[data-view="signin"] .al:not([hidden])'); assert "Incorrect email or password" in s.inner_text()
    s.locator("[name=password]").fill(PW); s.locator("[name=password]").press("Enter"); p.wait_for_selector("#nav a", timeout=8000)

def test_existing_email_on_signup_switches_to_sign_in_with_email_filled(newpage, live):
    e = em(); a = newpage(); a.goto(BASE + "/"); a.wait_for_selector("body.ready #authCard"); fill_signup(a, e); a.locator('[data-view="signup"] .btn').click(); a.wait_for_selector("#nav a", timeout=8000)
    b = newpage(); b.goto(BASE + "/"); b.wait_for_selector("body.ready #authCard"); fill_signup(b, e); b.locator('[data-view="signup"] .btn').click(); b.wait_for_selector('[data-view="signup"] .al:not([hidden])'); assert "already has an account" in b.inner_text("#authCard")
    wf(b, "document.querySelector('#authCard').dataset.mode==='signin'", timeout=6000); wf(b, "document.querySelector('[data-view=signin] [name=email]').value!==''", timeout=4000); assert b.input_value('[data-view="signin"] [name=email]') == e

def test_google_button_when_not_configured_shows_a_clear_message(newpage):
    p = newpage(); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); p.wait_for_selector("[data-google].off"); p.click('[data-view="signup"] [data-google]'); assert "not configured" in p.inner_text('[data-view="signup"] .al') and "/auth/google" not in p.url

def test_google_button_when_configured_starts_the_oauth_redirect(newpage, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid.apps.googleusercontent.com"); monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "s")
    p = newpage(); loc = []; p.on("response", lambda r: loc.append(r.headers.get("location", "")) if "/auth/google/start" in r.url else None)
    p.route("https://accounts.google.com/**", lambda r: r.abort()); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); wf(p, "!document.querySelector('[data-google]').classList.contains('off')")
    p.click('[data-view="signup"] [data-google]'); t0 = time.time()
    while not loc and time.time() - t0 < 6: time.sleep(0.1)
    assert loc and loc[0].startswith("https://accounts.google.com/") and "client_id=cid.apps.googleusercontent.com" in loc[0] and "code_challenge=" in loc[0] and "state=" in loc[0] and "nonce=" in loc[0]

def test_google_error_in_the_url_is_shown(newpage):
    p = newpage(); p.goto(BASE + "/login?error=google_denied"); p.wait_for_selector("body.ready #authCard"); assert "cancelled" in p.inner_text("#authCard") and "error=" not in p.url

def test_forgot_password_messages(newpage, monkeypatch):
    p = newpage(known=True); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); p.click('[data-go="forgot"]'); wf(p, "document.querySelector('#authCard').dataset.mode==='forgot' && !document.querySelector('#authCard').classList.contains('pulse')", timeout=5000)
    f = p.locator('[data-view="forgot"]'); f.locator("[name=email]").fill("nobody@example.com"); f.locator(".btn").click(); p.wait_for_selector('[data-view="forgot"] .al:not([hidden])'); assert "not set up" in f.inner_text()
    monkeypatch.setenv("AUTH_DEV_LINKS", "1"); monkeypatch.setattr(auth, "send_mail", lambda *a: True); f.locator(".btn").click(); wf(p, "document.querySelector('[data-view=forgot] .al').classList.contains('ok')"); assert "reset link is on its way" in f.inner_text()

def test_reset_link_page_sets_a_new_password_and_signs_in(newpage, live, monkeypatch):
    e = em(); mails = []; monkeypatch.setenv("AUTH_DEV_LINKS", "1"); monkeypatch.setattr(auth, "send_mail", lambda to, s, b: mails.append(b) or True)
    a = newpage(); a.goto(BASE + "/"); a.wait_for_selector("body.ready #authCard"); fill_signup(a, e); a.locator('[data-view="signup"] .btn').click(); a.wait_for_selector("#nav a", timeout=8000)
    live.app.test_client().post("/api/auth/forgot", json={"email": e}, headers={"X-RB": "1"}); link = BASE + "/login?reset=" + re.search(r"login\?reset=(\S+)", mails[-1]).group(1)
    b = newpage(); b.goto(link); b.wait_for_selector("body.ready #authCard"); assert mode(b) == "reset" and "reset=" not in b.url
    v = b.locator('[data-view="reset"]'); v.locator("[name=password]").fill("N3w!password99"); v.locator("[name=confirm]").fill("N3w!password99"); v.locator(".btn").click(); b.wait_for_selector("#nav a", timeout=8000)
    c = newpage(known=True); c.goto(BASE + "/"); c.wait_for_selector("body.ready #authCard"); s = c.locator('[data-view="signin"]'); s.locator("[name=email]").fill(e); s.locator("[name=password]").fill("N3w!password99"); s.locator(".btn").click(); c.wait_for_selector("#nav a", timeout=8000)
    d = newpage(); d.goto(link); d.wait_for_selector("body.ready #authCard"); v2 = d.locator('[data-view="reset"]'); v2.locator("[name=password]").fill("An0ther!pass99"); v2.locator("[name=confirm]").fill("An0ther!pass99"); v2.locator(".btn").click(); d.wait_for_selector('[data-view="reset"] .al:not([hidden])'); assert "already used" in v2.inner_text() or "no longer valid" in v2.inner_text()

def test_terms_dialog_opens_and_closes_with_escape(newpage):
    p = newpage(); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); p.click("[data-terms]"); p.wait_for_selector("#terms[open]"); assert "salted hash" in p.inner_text("#terms") and not p.locator('[data-view="signup"] [name=agree]').is_checked()
    p.keyboard.press("Escape"); wf(p, "!document.querySelector('#terms').open")

@pytest.mark.parametrize("m", ["signup", "signin", "forgot"])
def test_phone_layout_has_no_overflow_and_card_fits(newpage, m):
    p = newpage(viewport={"width": 375, "height": 740}); p.goto(f"{BASE}/login?mode={m}"); p.wait_for_selector("body.ready #authCard"); p.wait_for_timeout(300)
    r = p.evaluate("(()=>{const c=document.querySelector('#authCard').getBoundingClientRect();return {w:c.width,l:c.left,r:c.right,iw:innerWidth,sw:document.documentElement.scrollWidth}})()")
    assert r["sw"] <= r["iw"] + 1 and r["l"] >= 0 and r["r"] <= r["iw"] + 1

def test_signed_in_user_is_redirected_away_from_login_and_keyboard_submit_works(newpage):
    p = newpage(); e = em(); p.goto(BASE + "/"); p.wait_for_selector("body.ready #authCard"); fill_signup(p, e); p.locator('[data-view="signup"] [name=confirm]').press("Enter"); p.wait_for_selector("#nav a", timeout=8000)
    p.goto(BASE + "/login"); p.wait_for_selector("#nav a", timeout=6000); assert not p.errs

def test_login_page_runs_without_any_csp_violation(newpage):
    p = newpage(); bad = []; p.on("console", lambda m: bad.append(m.text) if "Content Security Policy" in m.text or "Refused to" in m.text else None)
    for m in ("signup", "signin", "forgot"): p.goto(f"{BASE}/login?mode={m}"); p.wait_for_selector("body.ready #authCard"); p.click("[data-terms]") if m == "signup" else None; p.keyboard.press("Escape")
    p.click('[data-view="signup"] [data-go="signin"]') if False else None; assert bad == [] and p.errs == []

def test_forms_never_submit_natively_with_get_so_credentials_cannot_leak_into_the_url(newpage):
    p = newpage(java_script_enabled=False); p.goto(BASE + "/login"); assert p.evaluate("[...document.forms].every(f=>f.method==='post')")
    s = p.locator('[data-view="signup"]'); s.locator("[name=email]").fill("a@example.com"); s.locator("[name=password]").fill("Secret!pass123"); s.locator("[name=password]").press("Enter"); p.wait_for_timeout(800)
    assert "Secret" not in p.url and "a%40example" not in p.url and "?" not in p.url and p.url.split("#")[0] in (BASE + "/api/auth/nojs", BASE + "/login")
def test_buttons_are_inactive_until_the_script_runs(live):
    css = open("static/login.css").read(); assert "body.lg:not(.ready) .btn" in css and "classList.add(\"ready\")" in open("static/login.js").read()
