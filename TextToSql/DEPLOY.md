# Text2SQL deployment

Run from TextToSql using Python 3.12 and Node 22.20. Use an isolated environment.
The application serves the built frontend and API from one origin.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s backend -v
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend run build
```

For a fresh installation, create a synthetic dataset once on persistent storage.
Do not distribute your working database, .env, or logs.

```powershell
.\.venv\Scripts\python.exe backend/create_demo.py store.db
$env:DATABASE_PATH = (Resolve-Path store.db).Path
$env:APP_ENV = 'production'
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 5187 --workers 1 --ws none
```

Inject GEMINI_API_KEY with the hosting platform's secret manager. GEMINI_MODEL
defaults to gemini-3.5-flash. Verify availability with your account before launch.
For local HTTP only, set APP_ENV to development before starting the server.
DATABASE_PATH defaults to text_to_sql.db beside this document. Startup creates
users and sessions if absent. Back up existing databases before upgrades.

## Optional Google login

In Google Auth Platform, configure the consent screen, audience and test users
as needed. Create a **Web application** client at https://console.cloud.google.com/auth/clients.
Add http://localhost and http://localhost:5187 as authorized JavaScript origins
for the built preview. Open http://localhost:5187 using that exact hostname.
Add the exact HTTPS production origin separately. No redirect URI or client
secret is used by this popup flow.

Set GOOGLE_CLIENT_ID in TextToSql/.env or the server environment to the public
client ID ending in .apps.googleusercontent.com and restart the API. The
frontend reads it from /api/session at runtime. If unset, production only
offers password login. A first Google login creates a new user. Existing email
accounts are never automatically linked. On HTTPS the sign-in dialog also requests
Google One Tap. Browser settings, Google session status and prompt cooldowns
can suppress it. Keep the Google button and password form available. Test on
the registered HTTPS origin with an active Google session, then dismiss the
prompt and check that password entry still works. Allow server access to Google's
public signing keys. Test sign-in and logout on each registered origin.

## Release checks

- Terminate HTTPS at a trusted reverse proxy on the same host. Forward the original client IP from that proxy only, set a 16 KiB request body limit and enforce edge rate limits. Keep the application port private. Serve the entire site at the origin root.
- Use one process and one persistent SQLite database. Rate limits are in memory per worker. Restrict database permissions to the service account. Test backup and restore. Move limits to shared storage before scaling.
- All registered users can query the same sample store. Never attach private customer data. Questions and the allowed schema go to Google Gemini. Set provider spending limits and review privacy disclosures. Only enable public registration if that access model is intended.
- Monitor /api/health for database and schema availability. This does not test Gemini. Check logs and 5xx rates. Test a real account, a sample question, sign-out, and session expiry over HTTPS. Review Python and npm dependency advisories and load-test before public exposure.
- For frontend development, run the API on 8017 with APP_ENV=development and npm --prefix frontend run dev on 5187. Stop the built preview first.
