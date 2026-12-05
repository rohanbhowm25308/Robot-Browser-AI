# Robot Browser AI
AI-native browser workspace (HTML/CSS/JS + Flask + Groq). Built with AdaL by Sylph (development tool, not a runtime dependency).

## Local setup (Windows PowerShell)
1. Extract the ZIP and open the `robot-browser-ai` folder in VS Code.
2. Create a virtual environment: `python -m venv .venv`.
3. Activate it: `.\.venv\Scripts\Activate.ps1`. On macOS/Linux use `source .venv/bin/activate`.
4. Install dependencies: `python -m pip install -r requirements.txt` and `python -m playwright install chromium`.
5. Copy the environment template: `Copy-Item .env.example .env` (macOS/Linux: `cp .env.example .env`). Enter your own Groq API key; leave the secret blank for automatic local generation or use a strong private random value. Add Google and SMTP credentials only if needed.
6. Start: `python app.py` and open http://127.0.0.1:5000.

For hosted setup and storage instructions, see [RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md). See [AUDIT.md](AUDIT.md) for exactly what was checked and what still requires live verification.

## Features (all wired to real backend code)
- Research-to-Excel mission: plan -> Ghost Twin preview -> approve -> web search -> open real pages -> extract -> Excel -> read-back verification
- Proof-of-Work timeline (sources, timestamps, results), pause / manual takeover / cancel, Phoenix recovery (retry, then switch source), mission fork
- AI Council: Researcher (extraction), Critic (flags Unknown/partial rows), Verifier (re-reads the Excel file)
- Voice (Whisper via Groq), Screenshot to Action (Groq vision; suggestions only), AI chat
- Code Surgeon (LLM review + diff + real Python syntax check), GTM Architect, Website X-Ray
- BUSTED AI: CSV/Excel arithmetic, duplicate, missing, outlier checks; PDF/DOCX/TXT/image claim checking with web evidence; correct + recheck; report download

## Test the failure path
Unset the key -> chat returns a clear error; missions still run but mark fields Unknown. Use a bad topic or offline network -> mission ends "failed" with the reason logged.

## AdaL evidence
Record your AdaL sessions (screen recording) while you modify/debug this code, and keep the screenshots in /docs.

## Real browser automation (Playwright)
BROWSER_MODE=playwright (default) launches a visible Chromium window during research missions and saves a screenshot of every page (shown in the mission timeline). Set HEADLESS=true to hide it, or BROWSER_MODE=requests for plain HTTP. If Chromium is missing, the mission logs a warning and falls back automatically.

## Desktop app (Electron)
```
cd electron && npm install && npm start
```
It starts the Flask backend itself and opens Robot Browser AI in a desktop window.

## Also included
Trust Radar (prompt-injection / HTTPS / look-alike / hype scan on every page the agent opens, plus a Browser-view button), Agent Memory (Settings; local, opt-in, deletable), AI Council modes (full / critic / off) with a grounding check, mission fork with assumptions, microphone on every chat input.

## Security model
- Local Flask binds to 127.0.0.1. Accounts are enabled by default; API requests require authentication. Hosted mode uses Gunicorn, secure cookies and host validation. Cross-origin POSTs are rejected.
- Every untrusted fetch (reader proxy, research pages, agent navigation) goes through `netguard.py`: URL validation, manual redirect checking, connection pinned to the validated IP (blocks DNS rebinding), private/loopback/link-local addresses blocked, 5-8 MB response cap. Chromium requests are checked one by one (including redirects and sub-resources).
- Reader proxy: scripts/iframes removed, strict CSP, only HTML, images, PDF and plain text pass through.
- Chromium is configured to use the guard proxy. Browser automation and code execution still require trusted local operation; this is not a hardened sandbox.

## Agents
- Research missions run as a LangGraph graph: collect -> critic -> (revise loop) -> grounding -> verify (with rewrite retry).
- Browser Agent (Research view): general Playwright agent (observe -> decide -> act -> check). Sensitive clicks need your approval; it refuses password/payment fields; it finishes only with a quote that is found on the real page.
- Code Surgeon: tick "Run tests" to execute tests on the original and fixed code. "VERIFIED" appears only if tests fail before and pass after. This runs code on your computer (not a hardened sandbox). Hosted test execution is intentionally disabled; review and syntax analysis remain available.
- BUSTED AI: statuses stay separate (verified / confirmed error / suspicious / cannot verify). It never claims authenticity.

## Secure local access (no automatic sessions)
With the default `AUTH_ACCOUNTS=1`, sign in or create an account. The older one-time launch-token / optional APP_PASSWORD flow applies only when accounts are disabled. State-changing API calls also require the custom request header.

## Chromium network isolation
Chromium is launched through a local guard proxy (`netguard.py`) that resolves DNS itself, validates every address, connects to the validated IP only and does not bypass loopback. Tests cover loopback, localhost and DNS rebinding.

## Agent approval policy, criteria and limits
- Needs your approval: sensitive clicks, any button inside a form, Enter inside a form, and any page-initiated POST/PUT/DELETE (blocked at the network layer until you allow it).
- Success criteria (page contains / URL contains / quote) are checked by the system after the agent finishes. Review them in the plan before approving. A quote criterion proves the quote exists on a visited page, not that the answer is semantically correct.
- Step limit is configurable (3-40). If it is reached (or the agent gets stuck) the mission is INCOMPLETE with a report and can be continued from a checkpoint. Logins and form values are not restored on continue.

## Desktop app link policy
`electron/urlpolicy.js` allows only http(s), no embedded credentials, no localhost/private/internal hosts (DNS-checked), and asks you to confirm before `shell.openExternal`.

## Automated tests
```
pip install -r requirements.txt -r requirements-dev.txt
playwright install chromium      # browser tests are skipped automatically if Chromium is missing
python -m pytest -q              # about 1 minute
```
The included tests cover: launch-token auth, request guards, SSRF/redirect/size/DNS-rebinding protection (Python and real Chromium), reader proxy rules, Trust Radar, LangGraph council loop, Phoenix recovery, Excel verification, agent approvals (form submit, Enter, page JS writes, downloads, passwords), exactly-once writes, success-criteria verification (HTTP status, element, URL, text, download), step limit and checkpoint continue, BUSTED checks and corrections, Code Surgeon verdicts, Electron URL policy, and frontend id consistency. The suite uses local test servers and a scripted AI, so it needs no internet or API key. The self-test in Settings covers the live parts (Groq, search, real sites).

## What "verified" means for browser actions
The system checks real evidence: the HTTP status of requests the agent sent, page text/DOM elements after the action, the URL, and saved files (size + SHA-256). It cannot see outside the browser (confirmation emails, payment settlement, server-side records). The report says so, and a submission with no outcome criterion is never reported as complete.

## Deploying on Render (hosted mode)
Use the included `render.yaml` or follow [RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md). The default hosted configuration keeps email/password accounts enabled and runs the HTTP reader in `requests` mode. Browser Agent and Chromium screenshots need a local Playwright installation; server-side execution of user code is disabled intentionally. The existing starter instance choice is retained (paid). Persistent storage is not provisioned automatically: configure a disk and `DATA_DIR` before relying on saved accounts and files. Groq, Google and SMTP integrations require your own credentials.

The legacy no-account public demo is not recommended for public deployment because all visitors share your AI quota.

## Pop-ups
- **Welcome pop-up** on opening the site (once per browser tab; tick "Don't show this again" to stop it; reopen with the `?` button in the top bar). Dark lightbox with an animated preview of the app (sample data, labelled as illustrative) and a code window with a real excerpt of the agent graph (copy button).
- **One pop-up system for the whole site** (`static/popup.js`): confirmations (cancel a mission, apply BUSTED corrections, delete memory), the fork form, error messages and toasts replace the browser's plain alert/prompt/confirm. Keyboard accessible: Esc closes, Tab stays inside, focus returns to where you were, reduced-motion respected, works on phones.
- **Approval pop-up:** when an agent waits for your decision, a pop-up (Allow / Deny / Decide later) appears on any page. Missions left waiting by a server restart are marked interrupted, so a pop-up never waits on a dead agent.


## Login (on by default)
Opening the site shows the glass login page: **Create Account** for new visitors, **Welcome Back** for returning ones, plus Google sign-in and password reset. Accounts are on unless you set `AUTH_ACCOUNTS=0` (development only). Each account only sees its own missions, files and memory.
- Google: set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`; add `http://127.0.0.1:5000/auth/google/callback` and `https://YOUR-SERVICE.onrender.com/auth/google/callback` as authorized redirect URIs in Google Cloud Console.
- Password-reset email: set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` (or `AUTH_DEV_LINKS=1` to print links in the terminal while testing).
- Render: set `SECRET_KEY` and add a Render Disk with `DATA_DIR` pointing to it, otherwise accounts are lost on every deploy/restart.

## Pop-in boxes and liquid glass
`static/pop.js`: every box pops in as a staggered wave when the site opens, when you switch sections and when new results appear (lists that refresh themselves do not re-animate). The main cards use a refraction lens (SVG displacement map) on Chromium-based browsers; other browsers keep the frosted-glass blur. Respects `prefers-reduced-motion`.

## Footer
"Developed by Rohan Bhowmik" with social icons is rendered by `static/site.js` on every page. Open that file and fill `instagram` and `linkedin` (https links); empty links are not shown. GitHub is already set.
