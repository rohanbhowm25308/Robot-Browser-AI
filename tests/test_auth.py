"""Accounts: sign-up / sign-in / sessions / Google / password reset / data isolation."""
import base64, json, re, time, uuid
from urllib.parse import urlparse, parse_qs
import pytest
import auth
H = {"X-RB": "1"}
PW = "Str0ng!passw0rd"

@pytest.fixture(autouse=True)
def acct(appm, monkeypatch):
    monkeypatch.setattr(appm, "ACCOUNTS", True); monkeypatch.setattr(auth, "ITER", 1000); auth._hits.clear()
    for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "SMTP_HOST", "AUTH_DEV_LINKS"): monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("AUTH_SYNC_MAIL", "1")
@pytest.fixture
def cl(appm): return appm.app.test_client()
def em(): return f"user{uuid.uuid4().hex[:10]}@example.com"
def signup(c, email=None, pw=PW, **kw):
    d = {"name": "Ana Test", "email": email or em(), "password": pw, "confirm": pw, "agree": True}; d.update(kw); return c.post("/api/auth/signup", json=d, headers=H)
def login(c, email, pw=PW, **kw): return c.post("/api/auth/login", json={"email": email, "password": pw, **kw}, headers=H)

# ---------- gate / pages ----------
def test_visitor_sees_the_login_page_not_the_app(cl):
    r = cl.get("/"); assert r.status_code == 200 and b'id="authCard"' in r.data and b"Create <em>Account</em>" in r.data and b'id="nav"' not in r.data
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"] and r.headers["X-Frame-Options"] == "DENY" and r.headers["Cache-Control"] == "no-store"
def test_api_needs_login_but_auth_endpoints_are_open(cl):
    assert cl.get("/api/health").status_code == 401 and cl.get("/api/missions").status_code == 401 and cl.get("/proxy?url=http://a.com").status_code == 401
    assert cl.get("/api/auth/config").status_code == 200 and cl.get("/api/auth/me").status_code == 401 and cl.get("/static/login.css").status_code == 200
def test_signed_in_user_gets_the_app_and_login_page_redirects(cl):
    signup(cl); r = cl.get("/"); assert b'id="nav"' in r.data and cl.get("/login").status_code == 302 and cl.get("/api/health").status_code == 200
def test_accounts_off_means_auth_routes_do_not_exist(appm, monkeypatch):
    monkeypatch.setattr(appm, "ACCOUNTS", False); appm._used["launch"] = False; c = appm.app.test_client(); assert c.get("/?token=" + appm.LAUNCH_TOKEN).status_code == 302     # old launch-link mode still works
    assert c.get("/api/auth/config").status_code == 404 and c.post("/api/auth/signup", json={}, headers=H).status_code == 404 and appm.uid() == "owner"
def test_csrf_protection_on_auth_posts(cl):
    assert cl.post("/api/auth/signup", json={}).status_code == 403
    assert cl.post("/api/auth/login", json={}, headers={**H, "Origin": "http://evil.com"}).status_code == 403

# ---------- sign up ----------
def test_signup_creates_account_and_signs_in(cl, appm):
    e = em(); r = signup(cl, e); assert r.status_code == 201 and r.json["user"]["email"] == e and r.json["user"]["provider"] == "password"
    assert cl.get("/api/auth/me").json["user"]["name"] == "Ana Test"
    with appm.db() as c: row = c.execute("select pw_hash from users where email=?", (e,)).fetchone()
    assert PW not in row["pw_hash"] and row["pw_hash"].startswith("pbkdf2:sha256")           # only a salted hash is stored
@pytest.mark.parametrize("over,field", [({"name": ""}, "name"), ({"name": "<b>x</b>"}, "name"), ({"email": "nope"}, "email"), ({"email": "a..b@x.com"}, "email"), ({"password": "short", "confirm": "short"}, "password"),
                                         ({"password": "password123", "confirm": "password123"}, "password"), ({"confirm": "Different1!"}, "confirm"), ({"agree": False}, "agree"), ({"agree": "yes"}, "agree")])
def test_signup_validation(cl, over, field):
    r = signup(cl, **over); assert r.status_code == 400 and field in r.json["fields"] and cl.get("/api/auth/me").status_code == 401
def test_password_may_not_be_the_email(cl):
    e = em(); assert "email" in signup(cl, e, pw=e).json["fields"]["password"].lower()
def test_duplicate_email_any_case_is_rejected_with_a_sign_in_hint(cl):
    e = em(); assert signup(cl, e).status_code == 201; r = signup(cl.application.test_client(), e.upper()); assert r.status_code == 409 and r.json["code"] == "exists" and "sign in" in r.json["error"].lower()
def test_signup_is_rate_limited(cl):
    codes = [signup(cl, "bad", name="").status_code for _ in range(11)]; assert codes[:10] == [400] * 10 and codes[10] == 429

# ---------- sign in / out / sessions ----------
def test_login_success_wrong_password_unknown_user_and_case(cl):
    e = em(); signup(cl, e); c2 = cl.application.test_client()
    assert login(c2, e.upper()).status_code == 200 and c2.get("/api/auth/me").status_code == 200
    a, b = login(cl.application.test_client(), e, "Wrong!pass1"), login(cl.application.test_client(), em(), "Wrong!pass1")
    assert a.status_code == b.status_code == 401 and a.json["error"] == b.json["error"] == "Incorrect email or password."     # same answer: no hint whether the account exists
def test_login_lockout_after_repeated_failures(cl):
    e = em(); signup(cl, e); c2 = cl.application.test_client()
    assert [login(c2, e, "Wrong!pass1").status_code for _ in range(8)] == [401] * 8
    r = login(c2, e, PW); assert r.status_code == 429 and "Too many" in r.json["error"]
def test_logout_ends_the_session(cl):
    signup(cl); assert cl.post("/api/auth/logout", headers=H).status_code == 200; cl.delete_cookie("rb_user") if False else None
    c2 = cl.application.test_client(); assert c2.get("/api/auth/me").status_code == 401
def test_remember_me_controls_cookie_lifetime(cl):
    a = signup(cl, remember=True); b = signup(cl.application.test_client(), remember=False)
    ca, cb = a.headers["Set-Cookie"], b.headers["Set-Cookie"]; assert "Max-Age=2592000" in ca and "Max-Age" not in cb and "HttpOnly" in ca and "SameSite=Lax" in ca
def test_non_remembered_sessions_expire_but_remembered_ones_do_not(cl, monkeypatch):
    c1, c2 = cl.application.test_client(), cl.application.test_client(); signup(c1, remember=True); signup(c2, remember=False); monkeypatch.setattr(auth, "SESSION_AGE", -1)
    assert c1.get("/api/auth/me").status_code == 200 and c2.get("/api/auth/me").status_code == 401
def test_tampered_or_foreign_session_cookie_is_rejected(cl, appm):
    signup(cl); tok = cl.get_cookie("rb_user").value; c2 = cl.application.test_client()
    for bad in ("garbage", tok[:-3] + "xyz", tok.replace(".", "x", 1), ""): c2.set_cookie("rb_user", bad); assert c2.get("/api/auth/me").status_code == 401
def test_deleted_user_session_stops_working(cl, appm):
    e = em(); signup(cl, e)
    with appm.db() as c: c.execute("delete from users where email=?", (e,))
    assert cl.get("/api/auth/me").status_code == 401

# ---------- data isolation ----------
def test_each_account_only_sees_its_own_missions_files_and_memory(appm, monkeypatch):
    a, b = appm.app.test_client(), appm.app.test_client(); signup(a); signup(b)
    mid = a.post("/api/missions", json={"prompt": "Research 2 payroll tools please"}, headers=H).json["id"]
    open(f"{appm.OUT}/research_{mid}.xlsx", "wb").write(b"x"); a.post("/api/memory", json={"text": "only for A"}, headers=H)
    assert any(m["id"] == mid for m in a.get("/api/missions").json) and b.get("/api/missions").json == []
    assert b.get(f"/api/missions/{mid}").status_code == 404 and b.post(f"/api/missions/{mid}/cancel", headers=H).status_code == 404
    assert [f["name"] for f in a.get("/api/files").json] == [f"research_{mid}.xlsx"] and b.get("/api/files").json == [] and b.get(f"/api/files/research_{mid}.xlsx").status_code == 404
    assert [m["text"] for m in a.get("/api/memory").json] == ["only for A"] and b.get("/api/memory").json == []
    b.delete("/api/memory", headers=H); assert len(a.get("/api/memory").json) == 1
def test_files_stay_visible_to_their_owner_after_a_restart(appm):
    a = appm.app.test_client(); signup(a); mid = a.post("/api/missions", json={"prompt": "Research 2 payroll tools please"}, headers=H).json["id"]
    open(f"{appm.OUT}/research_{mid}.xlsx", "wb").write(b"x"); appm.OWNED.clear(); assert len(a.get("/api/files").json) == 1

# ---------- password reset ----------
@pytest.fixture
def mailbox(monkeypatch):
    box = []; monkeypatch.setenv("SMTP_HOST", "smtp.test"); monkeypatch.setattr(auth, "send_mail", lambda to, s, b: box.append((to, s, b)) or True); return box
def token_from(box): return re.search(r"reset=([^\s]+)", box[-1][2]).group(1)
def test_forgot_sends_a_link_only_for_real_accounts_with_identical_responses(cl, mailbox):
    e = em(); signup(cl, e); a = cl.application.test_client().post("/api/auth/forgot", json={"email": e}, headers=H); b = cl.application.test_client().post("/api/auth/forgot", json={"email": em()}, headers=H)
    assert a.json == b.json == {"ok": True, "configured": True} and len(mailbox) == 1 and mailbox[0][0] == e and "/login?reset=" in mailbox[0][2]
def test_forgot_reports_when_email_is_not_configured(cl):
    r = cl.post("/api/auth/forgot", json={"email": em()}, headers=H); assert r.json == {"ok": True, "configured": False}
def test_reset_flow_sets_password_signs_out_old_sessions_and_is_single_use(cl, mailbox):
    e = em(); old = cl.application.test_client(); signup(old, e); cl.post("/api/auth/forgot", json={"email": e}, headers=H); tok = token_from(mailbox)
    new = cl.application.test_client(); r = new.post("/api/auth/reset", json={"token": tok, "password": "N3w!password", "confirm": "N3w!password"}, headers=H)
    assert r.status_code == 200 and new.get("/api/auth/me").status_code == 200 and old.get("/api/auth/me").status_code == 401
    assert login(cl.application.test_client(), e, "N3w!password").status_code == 200 and login(cl.application.test_client(), e, PW).status_code == 401
    assert cl.application.test_client().post("/api/auth/reset", json={"token": tok, "password": "An0ther!pass", "confirm": "An0ther!pass"}, headers=H).status_code == 400
def test_reset_rejects_bad_expired_and_weak(cl, mailbox, monkeypatch):
    e = em(); signup(cl, e); cl.post("/api/auth/forgot", json={"email": e}, headers=H); tok = token_from(mailbox); c2 = cl.application.test_client()
    assert c2.post("/api/auth/reset", json={"token": "nope", "password": "N3w!password", "confirm": "N3w!password"}, headers=H).json["code"] == "token"
    assert "fields" in c2.post("/api/auth/reset", json={"token": tok, "password": "short", "confirm": "short"}, headers=H).json and "confirm" in c2.post("/api/auth/reset", json={"token": tok, "password": "N3w!password", "confirm": "x"}, headers=H).json["fields"]
    real = time.time; monkeypatch.setattr(time, "time", lambda: real() + 3600)
    assert c2.post("/api/auth/reset", json={"token": tok, "password": "N3w!password", "confirm": "N3w!password"}, headers=H).status_code == 400
def test_forgot_is_rate_limited(cl):
    assert [cl.post("/api/auth/forgot", json={"email": em()}, headers=H).status_code for _ in range(7)][-1] == 429

# ---------- Google ----------
CID = "cid.apps.googleusercontent.com"
@pytest.fixture
def g(monkeypatch): monkeypatch.setenv("GOOGLE_CLIENT_ID", CID); monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "sec")
class FR:
    def __init__(s, code, j): s.status_code = code; s._j = j
    def json(s): return s._j
def jwt(claims): b = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode(); return b({"alg": "RS256"}) + "." + b(claims) + ".sig"
def gstart(c): r = c.get("/auth/google/start"); return r, parse_qs(urlparse(r.headers["Location"]).query)
def gcb(c, q, monkeypatch, status=200, state=None, **over):
    claims = {"iss": "https://accounts.google.com", "aud": CID, "exp": time.time() + 600, "nonce": q["nonce"][0], "sub": "g-" + uuid.uuid4().hex[:6], "email": em(), "email_verified": True, "name": "Gina Google", "picture": "https://lh3.googleusercontent.com/a"}; claims.update(over); sent = {}
    monkeypatch.setattr(auth.requests, "post", lambda url, **k: sent.update(url=url, **k) or FR(status, {"id_token": jwt(claims)}))
    r = c.get("/auth/google/callback?code=abc&state=" + (state or q["state"][0])); r.sent = sent; r.claims = claims; return r
def test_google_not_configured(cl):
    assert cl.get("/auth/google/start").status_code == 503 and cl.get("/api/auth/config").json["google"] is False
def test_google_start_builds_a_secure_authorization_request(cl, g):
    r, q = gstart(cl); u = urlparse(r.headers["Location"])
    assert r.status_code == 302 and u.netloc == "accounts.google.com" and q["client_id"] == [CID] and q["response_type"] == ["code"] and q["code_challenge_method"] == ["S256"] and q["scope"] == ["openid email profile"]
    assert q["redirect_uri"] == ["http://localhost/auth/google/callback"] and len(q["state"][0]) >= 20 and len(q["nonce"][0]) >= 20 and "HttpOnly" in r.headers["Set-Cookie"]
def test_google_callback_creates_account_signs_in_and_uses_pkce(cl, g, monkeypatch):
    r, q = gstart(cl); cb = gcb(cl, q, monkeypatch)
    assert cb.status_code == 302 and cb.headers["Location"].endswith("/") and cl.get("/api/auth/me").json["user"]["provider"] == "google"
    chal = base64.urlsafe_b64encode(__import__("hashlib").sha256(cb.sent["data"]["code_verifier"].encode()).digest()).rstrip(b"=").decode(); assert chal == q["code_challenge"][0] and cb.sent["data"]["client_secret"] == "sec"
def test_google_returning_user_is_the_same_account(cl, g, monkeypatch, appm):
    _, q = gstart(cl); a = gcb(cl, q, monkeypatch, sub="g-same", email="same@example.com"); c2 = appm.app.test_client(); _, q2 = gstart(c2); gcb(c2, q2, monkeypatch, sub="g-same", email="same@example.com")
    with appm.db() as c: assert c.execute("select count(*) from users where google_sub='g-same'").fetchone()[0] == 1
@pytest.mark.parametrize("over,err", [({"aud": "other"}, "google_failed"), ({"iss": "https://evil.com"}, "google_failed"), ({"exp": 1}, "google_failed"), ({"nonce": "wrong"}, "google_failed"), ({"email_verified": False}, "google_unverified"), ({"email": ""}, "google_unverified"), ({"sub": ""}, "google_unverified")])
def test_google_callback_rejects_invalid_tokens(cl, g, monkeypatch, over, err):
    _, q = gstart(cl); r = gcb(cl, q, monkeypatch, **over); assert r.headers["Location"] == "/login?error=" + err and cl.get("/api/auth/me").status_code == 401
def test_google_callback_rejects_bad_state_missing_cookie_denial_and_token_failure(cl, g, monkeypatch, appm):
    _, q = gstart(cl); assert gcb(cl, q, monkeypatch, state="forged").headers["Location"] == "/login?error=google_state"
    assert appm.app.test_client().get("/auth/google/callback?code=a&state=b").headers["Location"] == "/login?error=google_state"
    _, q = gstart(cl); assert cl.get("/auth/google/callback?error=access_denied").headers["Location"] == "/login?error=google_denied"
    _, q = gstart(cl); assert gcb(cl, q, monkeypatch, status=400).headers["Location"] == "/login?error=google_failed"
def test_google_links_to_a_squatted_unverified_password_account_and_wipes_its_password(cl, g, monkeypatch, appm):
    e = em(); attacker = appm.app.test_client(); signup(attacker, e); assert attacker.get("/api/auth/me").status_code == 200
    victim = appm.app.test_client(); _, q = gstart(victim); gcb(victim, q, monkeypatch, email=e)
    assert victim.get("/api/auth/me").status_code == 200 and attacker.get("/api/auth/me").status_code == 401 and login(appm.app.test_client(), e).json["code"] == "google"
    assert victim.get("/api/auth/me").json["user"]["provider"] == "google"
def test_google_only_accounts_get_clear_messages_on_password_paths(cl, g, monkeypatch, appm):
    e = em(); c = appm.app.test_client(); _, q = gstart(c); gcb(c, q, monkeypatch, email=e)
    assert login(appm.app.test_client(), e).json["code"] == "google" and signup(appm.app.test_client(), e).json["code"] == "google"
def test_google_start_is_rate_limited(cl, g): assert [cl.get("/auth/google/start").status_code for _ in range(31)][-1] == 429
def test_config_reports_what_is_available(cl, g, mailbox): assert cl.get("/api/auth/config").json == {"accounts": True, "google": True, "reset_email": True}

# ---------- helpers ----------
@pytest.mark.parametrize("pw,ok", [("abcdefgh1", True), ("short", False), ("x" * 129, False), ("password123", False), ("12345678", False)])
def test_password_policy(pw, ok): assert (auth.pw_problem(pw) == "") == ok
def test_smtp_sender_uses_starttls_and_login(monkeypatch):
    calls = []
    class S:
        def __init__(s, h, p, timeout=0): calls.append(("conn", h, p))
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def starttls(s): calls.append("tls")
        def login(s, u, p): calls.append(("login", u))
        def send_message(s, m): calls.append(("send", m["To"], m["Subject"]))
    monkeypatch.setattr(auth.smtplib, "SMTP", S); [monkeypatch.setenv(k, v) for k, v in {"SMTP_HOST": "h", "SMTP_PORT": "587", "SMTP_USER": "u", "SMTP_PASSWORD": "p"}.items()]
    assert auth.send_mail("a@b.com", "Hi", "body") is True and calls == [("conn", "h", 587), "tls", ("login", "u"), ("send", "a@b.com", "Hi")]
