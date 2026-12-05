# Login (sign in / create account / Google) - how to add it to your project

## 1. Copy these files into your project
| File in this folder | Put it here in `robot-browser-ai` |
|---|---|
| `auth.py` | project root (next to `app.py`) |
| `login.html`, `login.css`, `login.js`, `account.js` | `static/` |
| `test_auth.py`, `test_login_ui.py` | `tests/` (optional but recommended) |
| `auth_integration.diff` | project root (used in step 2) |

## 2. Apply the small change to `app.py`, `static/index.html` and `.env.example`
In Git Bash, inside the project folder:
```
git apply --check auth_integration.diff     # should print nothing
git apply auth_integration.diff
```
(The patch was built against your current files and tested to apply cleanly.)
If `git apply` complains, your files differ from mine; tell me and I will adapt it. What the patch does:
- `app.py`: `import auth`; new flag `ACCOUNTS`; `uid()`, `_authed()`, `index()` and the security gate use the signed-in user when `AUTH_ACCOUNTS=1`; `auth.init(...)` registers the login routes; memory and downloads become per-user; rate limits also apply to accounts.
- `static/index.html`: one extra line, `<script src="/static/account.js">` (shows your name/email and a Log out button in the sidebar).
- `.env.example`: the new settings.

## 3. Turn it on (`.env`)
```
AUTH_ACCOUNTS=1
SECRET_KEY=<a long random string>
```
Run `python app.py` and open http://127.0.0.1:5000/ . A new visitor sees **Create Account**; a returning one sees **Welcome Back**. With `AUTH_ACCOUNTS` unset, everything works exactly as before.

## 4. Google sign-in (needs your own Google credentials)
1. console.cloud.google.com -> create/select a project -> **APIs & Services -> OAuth consent screen** (External, add your email as a test user).
2. **Credentials -> Create credentials -> OAuth client ID -> Web application**.
3. **Authorized redirect URIs** (must match exactly):
   - `http://127.0.0.1:5000/auth/google/callback` (local)
   - `https://YOUR-SERVICE.onrender.com/auth/google/callback` (Render)
4. Put the values in `.env` / Render: `GOOGLE_CLIENT_ID=...` and `GOOGLE_CLIENT_SECRET=...`.
Until both are set the Google button shows "not configured" when clicked. I could not test against real Google from my environment; the flow is tested with a simulated Google server.

## 5. Forgot password (optional)
Needs an email server: `SMTP_HOST`, `SMTP_PORT` (587), `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`. Gmail: `smtp.gmail.com`, port 587, an **app password**. For local testing set `AUTH_DEV_LINKS=1` and the reset link is printed in the terminal. Without either, the page tells the user reset email is not set up.

## 6. On Render
Add these in the service **Environment**: `AUTH_ACCOUNTS=1`, `SECRET_KEY`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` (+ SMTP_* if you want reset emails). `PUBLIC_DEMO` and `APP_PASSWORD` are no longer needed.
**Important:** accounts are stored in the SQLite database. Render's disk is temporary, so **all accounts disappear on every deploy/restart** unless you add a Render Disk and set `DATA_DIR` to its mount path (for example `/var/data`). Without `SECRET_KEY` set, logins also reset on restart.

## 7. What is protected
Passwords are stored only as salted PBKDF2-SHA256 hashes; signed HttpOnly cookies; login/sign-up/reset rate limits and per-account lockout after 8 failures; same error for unknown email and wrong password; Google uses PKCE + state + nonce; reset links last 30 minutes and work once; every user only sees their own missions, files and memory.
**Not included:** email verification for password sign-ups (a password sign-up is not proven to own the email; if that email later signs in with Google, the unverified password is removed), two-factor login, Apple sign-in.

## 8. Tests
`python -m pytest tests/test_auth.py tests/test_login_ui.py -q` (the UI tests need `playwright install chromium`). 74 tests: sign-up rules, sessions, lockout, Google checks, reset, privacy between users, the morph animation, phone layout, and no CSP violations.