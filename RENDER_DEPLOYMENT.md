# Robot Browser AI - Render deployment

The included configuration uses the existing Starter web service, Python 3.12.7, Gunicorn, account authentication and HTTP reader mode. Starter is a paid instance choice; review the service and disk costs before creating it. This package has not been deployed to your Render account.

## 1. Prepare the repository
Back up your existing local `.env`, `.secret_key`, `robot.db` and `outputs/` privately before replacing project files. Never upload those files to GitHub. If a secret was ever committed publicly, rotate it; removing it from the current commit does not remove it from history. The release ZIP deliberately excludes private runtime data and generated caches. For an existing repository, copy the extracted project contents into its existing root without deleting `.git`. Do not commit private files.

Check `git status`, then use:

```bash
git add .
git status
git commit -m "Prepare Robot Browser AI for Render"
git push origin main
```

Use your actual branch name if different. If you previously tracked a private file, remove it from the Git index (`git rm --cached <file>`) without deleting the private local backup. Verify the repository contents before pushing.

## 2. Connect Render
For an existing service, select the GitHub repository and branch in the service settings and redeploy the latest commit. For a new service, create a Web Service connected to the repository (or import the included Blueprint). Keep `app.py`, `requirements.txt` and `render.yaml` at the repository/service root. No Electron installation is needed for the hosted site.

## 3. Build and start settings
- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 120`
- Health check path: `/healthz`
- Keep one worker: current missions and approval state are held in process memory.

## 4. Environment variables
Set the following in Render Environment, not in public source code:

| Key | Value |
|---|---|
| `PYTHON_VERSION` | `3.12.7` |
| `HOSTED` | `1` |
| `HEADLESS` | `true` |
| `AUTH_ACCOUNTS` | `1` |
| `BROWSER_MODE` | `requests` |
| `PUBLIC_DEMO` | `0` |
| `ALLOW_PRIVATE_FETCH` | `0` |
| `GROQ_API_KEY` | Your private Groq API key |
| `SECRET_KEY` | A long random stable private secret (Blueprint generates it) |
| `GOOGLE_CLIENT_ID` | Your Google OAuth web client ID (optional) |
| `GOOGLE_CLIENT_SECRET` | Matching Google OAuth secret (optional) |

For a custom domain, add its hostname to `ALLOWED_HOSTS` (comma-separated hostnames, no scheme). Render's external hostname is also accepted automatically. Add `https://YOUR-SERVICE.onrender.com/auth/google/callback` as an authorized redirect URI for your actual domain in Google Cloud Console. To enable password reset, configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_FROM` with a working email provider. Keep `AUTH_DEV_LINKS=0` in production.

## 5. Preserve accounts and generated files
Before real users register, attach a persistent disk if supported by your selected Render instance, mount it at `/var/data`, and set `DATA_DIR=/var/data`. Existing local accounts are not automatically transferred; the clean package creates a new database. Back up/migrate any existing database separately. Without a persistent disk, deployments and restarts can erase accounts, history and generated files. Some temporary results and current missions remain in memory even with a disk; interrupted missions need recovery or continuation. Retain the same `SECRET_KEY` across redeploys unless you intend to invalidate sessions.

## 6. Deploy and verify
Deploy the latest commit. Inspect build and service logs. Confirm `/healthz` returns 200; then verify sign-up, sign-in, sign-out, a second login, Google login (if configured), reset email (if configured), all dashboard sections, one AI chat, a small research mission and Excel download, CSV/document BUSTED analysis, Code Surgeon review, GTM generation and file download, voice and screenshot analysis, and user-specific history/memory. Test with two accounts for isolation. Check actual latency, memory and error logs with your deployed instance and real keys. Do not treat the health endpoint as a substitute for functional tests.

## Hosted limitations
The standard configuration uses HTTP requests, not headless Chromium. Real browser actions and screenshots require local Playwright (or a separately designed and tested isolated Chromium deployment). The HTTP reader cannot execute arbitrary JavaScript on target sites. Code Surgeon code review, diff and Python syntax checks remain available, but untrusted user code execution is disabled on the server. Run generated tests only in a trusted local environment. The hosted self-test is intentionally restricted. AI and search latency depend on the external providers, network and service resources; zero latency cannot be guaranteed. Review access controls and usage limits before inviting real users.
