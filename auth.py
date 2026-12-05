"""Accounts for Robot Browser AI.

Email + password sign-up / sign-in, Google sign-in (OAuth 2.0 authorization-code flow with PKCE), password reset by email,
signed session cookies. Drop-in module: see INTEGRATION.md for the few lines to add to app.py.
"""
import os, re, json, time, hmac, base64, hashlib, secrets, smtplib, threading, sqlite3
from email.message import EmailMessage
from urllib.parse import urlencode
import requests
from flask import Blueprint, request, jsonify, redirect, g, current_app, send_from_directory
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.security import generate_password_hash, check_password_hash

bp = Blueprint("auth", __name__)
_state = {"db": None, "data_dir": ".", "secret": None, "hosted": False, "enabled": lambda: True}
COOKIE, OAUTH_COOKIE = "rb_user", "rb_oauth"
REMEMBER_AGE, SESSION_AGE = 30 * 86400, 12 * 3600
ITER = int(os.getenv("PBKDF2_ITERATIONS", "600000"))
COMMON = {"password", "password1", "password123", "12345678", "123456789", "1234567890", "11111111", "qwerty123", "qwertyuiop", "iloveyou", "letmein123", "admin123", "abc12345", "welcome123", "00000000"}
EMAIL_RE = re.compile(r"^[^@\s<>\"']{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,}$")
_dummy = {}

def init(app, db, data_dir=".", hosted=False, enabled=lambda: True):
    """db: callable returning a sqlite3 connection (row_factory=sqlite3.Row). enabled: callable, False => all auth routes return 404."""
    _state.update(db=db, data_dir=data_dir, hosted=hosted, enabled=enabled); _state["secret"] = _secret(data_dir)
    app.register_blueprint(bp)

def _secret(data_dir):
    s = os.getenv("SECRET_KEY", "").strip()
    if s and s != "change-me-to-a-long-random-string": return s
    p = os.path.join(data_dir, ".secret_key")                 # generated once, kept next to the database
    try:
        if os.path.exists(p): return open(p).read().strip()
        s = secrets.token_hex(32)
        with open(p, "w") as f: f.write(s)
        try: os.chmod(p, 0o600)
        except OSError: pass
        return s
    except OSError: return secrets.token_hex(32)

def _ser(salt): return URLSafeTimedSerializer(_state["secret"], salt=salt)
def _secure(): return request.is_secure or _state["hosted"]
def _db():
    c = _state["db"]()
    c.execute("create table if not exists users(id text primary key, email text unique, name text, pw_hash text, google_sub text unique, picture text default '', email_verified integer default 0, sess_ver integer default 0, created text, last_login text)")
    return c
def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")
def _err(msg, status=400, **extra): r = jsonify(error=msg, **extra); r.status_code = status; return r
def _off(): return _err("Accounts are not enabled on this server.", 404)

# ---------- rate limiting (in memory; the app runs one worker) ----------
_hits, _lock = {}, threading.Lock()
def _count(key, window=600):
    now = time.time()
    with _lock: _hits[key] = [t for t in _hits.get(key, []) if now - t < window]; return len(_hits[key])
def _hit(key, limit, window=600):
    """Record an attempt; False when the limit is already reached."""
    now = time.time()
    with _lock:
        _hits[key] = [t for t in _hits.get(key, []) if now - t < window]
        if len(_hits[key]) >= limit: return False
        _hits[key].append(now); return True
def _clear(key):
    with _lock: _hits.pop(key, None)

# ---------- validation ----------
def clean_email(v):
    v = str(v or "").strip().lower()
    return v if len(v) <= 254 and EMAIL_RE.match(v) and ".." not in v else ""
def clean_name(v):
    v = re.sub(r"\s+", " ", str(v or "")).strip()
    return v if 1 <= len(v) <= 60 and not re.search(r"[<>\x00-\x1f]", v) else ""
def pw_problem(pw, email="", name=""):
    if not isinstance(pw, str) or len(pw) < 8: return "Use at least 8 characters."
    if len(pw) > 128: return "Password is too long (128 characters max)."
    low = pw.lower()
    if low in COMMON: return "That password is too common. Choose something harder to guess."
    if email and (low == email or low == email.split("@")[0]): return "Your password must not be your email."
    if name and low == name.lower(): return "Your password must not be your name."
    return ""
def _hash(pw): return generate_password_hash(pw, method=f"pbkdf2:sha256:{ITER}")
def _dummy_hash():
    if _dummy.get("iter") != ITER: _dummy.update(iter=ITER, h=_hash("not-a-real-password"))
    return _dummy["h"]

# ---------- sessions ----------
def public(u): return {"id": u["id"], "name": u["name"], "email": u["email"], "picture": u.get("picture") or "", "provider": ("both" if u.get("pw_hash") and u.get("google_sub") else "google" if u.get("google_sub") else "password")}
def current_user():
    if "_rb_user" in g.__dict__: return g._rb_user
    u = None; tok = request.cookies.get(COOKIE)
    if tok:
        try:
            data, ts = _ser("session").loads(tok, max_age=REMEMBER_AGE, return_timestamp=True)
            if not data.get("r") and time.time() - ts.timestamp() > SESSION_AGE: raise SignatureExpired("session")
            row = _db().execute("select * from users where id=?", (data["u"],)).fetchone()
            if row and row["sess_ver"] == data["v"]: u = dict(row)
        except (BadSignature, KeyError, TypeError, ValueError): u = None
    g._rb_user = u; return u
def _session_response(resp, user, remember):
    tok = _ser("session").dumps({"u": user["id"], "v": user["sess_ver"], "r": bool(remember)})
    resp.set_cookie(COOKIE, tok, max_age=REMEMBER_AGE if remember else None, httponly=True, samesite="Lax", secure=_secure()); return resp
def _ok(user, remember, status=200):
    r = jsonify(ok=True, user=public(user)); r.status_code = status; return _session_response(r, user, remember)

# ---------- pages & config ----------
def smtp_ok(): return bool(os.getenv("SMTP_HOST"))
def dev_links_ok(): return not _state["hosted"] and os.getenv("AUTH_DEV_LINKS") == "1"
def google_ok(): return bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET"))
@bp.get("/api/auth/config")
def config():
    if not _state["enabled"](): return _off()
    return jsonify(accounts=True, google=google_ok(), reset_email=smtp_ok() or dev_links_ok())
@bp.get("/login")
def login_page():
    if not _state["enabled"](): return _off()
    if current_user() and not request.args.get("reset"): return redirect("/")
    r = send_from_directory(current_app.static_folder, "login.html")
    r.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    r.headers["X-Frame-Options"] = "DENY"; r.headers["Cache-Control"] = "no-store"; return r
@bp.get("/api/auth/me")
def me():
    if not _state["enabled"](): return _off()
    u = current_user()
    return jsonify(user=public(u)) if u else _err("Not signed in.", 401)

# ---------- sign up / in / out ----------
@bp.post("/api/auth/signup")
def signup():
    if not _state["enabled"](): return _off()
    ip = request.remote_addr or "?"
    if not _hit("signup:" + ip, 10): return _err("Too many attempts. Please wait a few minutes and try again.", 429)
    j = request.get_json(silent=True) or {}; name = clean_name(j.get("name")); email = clean_email(j.get("email")); pw = j.get("password") or ""; f = {}
    if not name: f["name"] = "Enter your name (1-60 characters)."
    if not email: f["email"] = "Enter a valid email address."
    p = pw_problem(pw, email, name)
    if p: f["password"] = p
    elif pw != j.get("confirm"): f["confirm"] = "Passwords do not match."
    if j.get("agree") is not True: f["agree"] = "Please accept the Terms & Privacy Policy."
    if f: return _err(next(iter(f.values())), 400, fields=f)
    uid = secrets.token_hex(12)
    try:
        with _db() as c:
            row = c.execute("select * from users where email=?", (email,)).fetchone()
            if row:
                if row["pw_hash"]: return _err("This email already has an account. Please sign in.", 409, code="exists")
                return _err("This email is registered with Google. Use \"Continue with Google\".", 409, code="google")
            c.execute("insert into users(id,email,name,pw_hash,email_verified,sess_ver,created,last_login) values(?,?,?,?,0,0,?,?)", (uid, email, name, _hash(pw), _now(), _now()))
            user = dict(c.execute("select * from users where id=?", (uid,)).fetchone())
    except sqlite3.IntegrityError: return _err("This email already has an account. Please sign in.", 409, code="exists")
    return _ok(user, j.get("remember", True), 201)

@bp.post("/api/auth/login")
def login():
    if not _state["enabled"](): return _off()
    ip = request.remote_addr or "?"
    if not _hit("login:" + ip, 20): return _err("Too many attempts. Please wait a few minutes and try again.", 429)
    j = request.get_json(silent=True) or {}; email = clean_email(j.get("email")); pw = j.get("password") if isinstance(j.get("password"), str) else ""
    if not email or not pw: return _err("Enter your email and password.", 400)
    if len(pw) > 128: return _err("Incorrect email or password.", 401, code="bad")
    if _count("fail:" + email) >= 8: return _err("Too many failed attempts for this account. Wait 10 minutes or reset your password.", 429)
    row = _db().execute("select * from users where email=?", (email,)).fetchone()
    if row and row["pw_hash"]: ok = check_password_hash(row["pw_hash"], pw)
    else: check_password_hash(_dummy_hash(), pw); ok = False          # same work for unknown emails (timing)
    if not ok:
        if row and not row["pw_hash"]: return _err("This account uses Google sign-in. Use \"Continue with Google\".", 401, code="google")
        _hit("fail:" + email, 10 ** 6); return _err("Incorrect email or password.", 401, code="bad")
    _clear("fail:" + email)
    with _db() as c: c.execute("update users set last_login=? where id=?", (_now(), row["id"]))
    return _ok(dict(row), j.get("remember", True))

@bp.post("/api/auth/logout")
def logout():
    if not _state["enabled"](): return _off()
    r = jsonify(ok=True); r.delete_cookie(COOKIE); return r

# ---------- password reset ----------
def send_mail(to, subject, body):
    """Sends through SMTP_HOST/PORT/USER/PASSWORD/FROM. Returns True on success. Replace this function to use another provider."""
    host = os.getenv("SMTP_HOST")
    if not host:
        if dev_links_ok(): print(f"\n[auth dev] mail to {to}: {subject}\n{body}\n"); return True
        return False
    m = EmailMessage(); m["To"] = to; m["Subject"] = subject; m["From"] = os.getenv("SMTP_FROM") or os.getenv("SMTP_USER") or "no-reply@localhost"; m.set_content(body)
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
        s = smtplib.SMTP_SSL(host, port, timeout=15) if port == 465 else smtplib.SMTP(host, port, timeout=15)
        with s:
            if port != 465: s.starttls()
            if os.getenv("SMTP_USER"): s.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD", ""))
            s.send_message(m)
        return True
    except Exception as e: print("[auth] mail failed:", str(e)[:120]); return False
def _fp(row): return hashlib.sha256((row["pw_hash"] or "").encode()).hexdigest()[:16]
@bp.post("/api/auth/forgot")
def forgot():
    if not _state["enabled"](): return _off()
    if not _hit("forgot:" + (request.remote_addr or "?"), 6): return _err("Too many requests. Please wait a few minutes.", 429)
    email = clean_email((request.get_json(silent=True) or {}).get("email"))
    configured = smtp_ok() or dev_links_ok()
    if email and configured:
        row = _db().execute("select * from users where email=?", (email,)).fetchone()
        if row:
            link = request.host_url + "login?reset=" + _ser("reset").dumps({"u": row["id"], "h": _fp(row)})
            body = f"Hi {row['name']},\n\nUse this link to set a new password (valid for 30 minutes, works once):\n{link}\n\nIf you did not ask for this, ignore this email.\n"
            job = lambda: send_mail(email, "Reset your Robot Browser AI password", body)
            job() if os.getenv("AUTH_SYNC_MAIL") else threading.Thread(target=job, daemon=True).start()   # background: same response time for known/unknown emails
    return jsonify(ok=True, configured=configured)     # identical answer whether or not the account exists
@bp.post("/api/auth/reset")
def reset():
    if not _state["enabled"](): return _off()
    if not _hit("reset:" + (request.remote_addr or "?"), 10): return _err("Too many attempts. Please wait a few minutes.", 429)
    j = request.get_json(silent=True) or {}; pw = j.get("password") or ""
    try: data = _ser("reset").loads(str(j.get("token") or ""), max_age=1800)
    except BadSignature: return _err("This reset link is invalid or has expired. Request a new one.", 400, code="token")
    with _db() as c:
        row = c.execute("select * from users where id=?", (data.get("u"),)).fetchone()
        if not row or _fp(row) != data.get("h"): return _err("This reset link was already used or is no longer valid.", 400, code="token")
        p = pw_problem(pw, row["email"], row["name"])
        if p: return _err(p, 400, fields={"password": p})
        if pw != j.get("confirm"): return _err("Passwords do not match.", 400, fields={"confirm": "Passwords do not match."})
        c.execute("update users set pw_hash=?, email_verified=1, sess_ver=sess_ver+1 where id=?", (_hash(pw), row["id"]))     # proves mailbox control; signs out all other sessions
        user = dict(c.execute("select * from users where id=?", (row["id"],)).fetchone())
    return _ok(user, True)

# ---------- Google sign-in (OAuth 2.0 code flow + PKCE + state + nonce) ----------
G_AUTH, G_TOKEN = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token"
def _redirect_uri(): return os.getenv("GOOGLE_REDIRECT_URI") or request.host_url.rstrip("/") + "/auth/google/callback"
def _fail(code):
    r = redirect("/login?error=" + code); r.delete_cookie(OAUTH_COOKIE); return r
@bp.get("/auth/google/start")
def google_start():
    if not _state["enabled"](): return _off()
    if not google_ok(): return _err("Google sign-in is not configured on this server.", 503, code="google_config")
    if not _hit("gstart:" + (request.remote_addr or "?"), 30): return _err("Too many attempts. Please wait a few minutes.", 429)
    st, nonce, ver = secrets.token_urlsafe(24), secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    chal = base64.urlsafe_b64encode(hashlib.sha256(ver.encode()).digest()).rstrip(b"=").decode()
    q = urlencode({"client_id": os.getenv("GOOGLE_CLIENT_ID"), "redirect_uri": _redirect_uri(), "response_type": "code", "scope": "openid email profile", "state": st, "nonce": nonce, "code_challenge": chal, "code_challenge_method": "S256", "prompt": "select_account"})
    r = redirect(G_AUTH + "?" + q); r.set_cookie(OAUTH_COOKIE, _ser("oauth").dumps({"s": st, "n": nonce, "v": ver}), max_age=600, httponly=True, samesite="Lax", secure=_secure()); return r
def _jwt_claims(t):
    p = t.split(".")[1]; return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
@bp.get("/auth/google/callback")
def google_callback():
    if not _state["enabled"](): return _off()
    if request.args.get("error"): return _fail("google_denied")
    try: o = _ser("oauth").loads(request.cookies.get(OAUTH_COOKIE, ""), max_age=600)
    except BadSignature: return _fail("google_state")
    if not hmac.compare_digest(str(request.args.get("state", "")), o["s"]) or not request.args.get("code"): return _fail("google_state")
    try:
        r = requests.post(G_TOKEN, data={"code": request.args["code"], "client_id": os.getenv("GOOGLE_CLIENT_ID"), "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"), "redirect_uri": _redirect_uri(), "grant_type": "authorization_code", "code_verifier": o["v"]}, timeout=12)
        if r.status_code != 200: return _fail("google_failed")
        c = _jwt_claims(r.json()["id_token"])    # received directly from Google over TLS in answer to our own code exchange (OIDC Core 3.1.3.7), so claims are validated rather than re-verifying the signature
    except Exception: return _fail("google_failed")
    if c.get("iss") not in ("https://accounts.google.com", "accounts.google.com") or c.get("aud") != os.getenv("GOOGLE_CLIENT_ID") or float(c.get("exp", 0)) < time.time() or not hmac.compare_digest(str(c.get("nonce", "")), o["n"]): return _fail("google_failed")
    email = clean_email(c.get("email")); sub = str(c.get("sub") or "")
    if not email or not sub or c.get("email_verified") not in (True, "true"): return _fail("google_unverified")
    user = _google_user(sub, email, str(c.get("name") or email.split("@")[0])[:60], str(c.get("picture") or "")[:300])
    resp = redirect("/"); resp.delete_cookie(OAUTH_COOKIE); return _session_response(resp, user, True)
def _google_user(sub, email, name, pic):
    with _db() as c:
        row = c.execute("select * from users where google_sub=?", (sub,)).fetchone()
        if not row:
            row = c.execute("select * from users where email=?", (email,)).fetchone()
            if row:   # same verified email: link. An unverified password sign-up could be a squatter, so its password is removed (and its sessions ended)
                wipe = 0 if row["email_verified"] else 1
                c.execute("update users set google_sub=?, picture=?, email_verified=1, pw_hash=CASE WHEN ?=1 THEN NULL ELSE pw_hash END, sess_ver=sess_ver+?, last_login=? where id=?", (sub, pic, wipe, wipe, _now(), row["id"]))
            else:
                uid = secrets.token_hex(12); c.execute("insert into users(id,email,name,pw_hash,google_sub,picture,email_verified,sess_ver,created,last_login) values(?,?,?,NULL,?,?,1,0,?,?)", (uid, email, name, sub, pic, _now(), _now())); row = {"id": uid}
        else: c.execute("update users set picture=?, last_login=? where id=?", (pic, _now(), row["id"]))
        return dict(c.execute("select * from users where id=?", (row["id"],)).fetchone())
