# SESSION_HANDOVER.md - pick up here (cold start)

> Read this first, then `AGENTS.md` (rules), then `PROGRESS.md` / `TEST.md` (detail).
> Last updated 2026-11-29 after the security-audit remediation batch (T-791).

## 1. Where the code is

- **Working branch:** `partner-readiness/phase-1-2` (pushed to GitHub).
- **`main` / `origin/main` = `7f8bcd9`. NEVER commit to `main`.** Assert this before and
  after every push. The branch is 100+ commits ahead of `main`; the merge decision belongs
  to the owner.
- **Cold start on a new machine:**

  ```bash
  git clone https://github.com/CodeDev-Academy/booking-system.git
  cd booking-system
  git checkout partner-readiness/phase-1-2
  git log --oneline -10        # confirm you are on the latest commit
  ```

- Nothing important lives only on the old laptop any more. The security-audit reports that
  used to sit outside the repo are now committed under `docs/security-audit/`.

### Before deleting the old laptop

Everything reproducible is in git. Only these are **not**:

1. `backend/.env` (local only; holds `WEBHOOK_SECRET` and the two n8n webhook URLs).
   Recreate it from `.env.example` - see section 4.
2. The n8n instance credentials/API key (stored in `opencode.json` on the old machine,
   and in the n8n UI). **Rotate the key** rather than copying it.
3. Any hosting-dashboard secrets (Render/Railway/Vercel env vars). They live in those
   dashboards, not in git.
4. `node_modules/`, `.venv/`, `dist/` - reinstall, do not copy.

## 2. State of the work

Everything below is committed, tested and pushed. Do not rebuild it.

### Product work (earlier sessions)

- **T-785** lunch is a real setting; **T-786** reserve slots are real rows.
- **T-787** dead calendar views deleted (`CalendarDayView`, `MasterCalendarGrid`,
  `CalendarWeekView`).
- **T-788** the two published secrets are gone: `_resolve_secret_key()` refuses to boot in
  production without `DJANGO_SECRET_KEY`; `DEV_FALLBACK_WEBHOOK_SECRET` deleted;
  `.env.example` files and `docker-compose.yml` corrected.
- **T-789** n8n workflow `01` authenticates every intake call (verify -> IF -> 401, fail
  closed); `PROVIDER_MOCK` must be exactly `true`/`false`; simulator answers are logged as
  the new `simulated` status (migration `0012`).
- **T-790** dashboard audit fixes: `attention_open` policy, strict E.164 phone validation,
  calendar overflow at 1280px, honest timeline labels.

### Security audit remediation (T-791, this batch)

Full record: `docs/security-audit/run-1/` and `docs/security-audit/run-2/`
(`REPORT.md` has the status table; `FINDINGS-DETAIL.md` has evidence + fix + how to verify).

| ID | Finding | Status |
| :--- | :--- | :--- |
| F0 | n8n intake webhook unauthenticated | fixed (T-789) |
| F1 | `PROVIDER_MOCK` unset meant "simulate" | fixed (T-789) |
| F2 | shared webhook secret published in git | fixed (T-788) |
| F3 | Render had no `DJANGO_SECRET_KEY` | fixed: boot refuses; `render.yaml` now declares it |
| F4 | JWT stored in `localStorage` | **fixed**: memory access token + HttpOnly refresh cookie |
| F5 | JWT accepted in query strings | **fixed**: `SSEAuthentication` only on the stream route |
| F6 | `CF-Connecting-IP` trusted from anyone | **fixed**: trusted only from Cloudflare ranges |
| F7 | non-Telegram webhooks skipped the secret | fixed (earlier) |
| F8 | logout did not revoke the refresh token | **fixed**: cache blacklist, 401 `REFRESH_TOKEN_REVOKED` |
| F9 | `bool("false") == True` on admin flags | **fixed**: strict `parse_bool()` |
| F10 | demo seeder ran on every production boot | **fixed**: demo records are opt-in; clinic edits survive |

Notes a future session needs:

- **F4 changed the auth model.** The browser keeps the access token in a module variable
  (`apiService.js`) and the refresh token only in the HttpOnly cookie. Every request sends
  `credentials: 'include'`. On boot `refreshSession()` re-arms the session from the cookie.
  The SSE stream no longer carries `?token=`.
  `AUTH_COOKIE_SAMESITE` (default `Lax`) must be set to `None` on a **cross-site** deploy
  (vercel.app dashboard -> railway.app API); `None` requires HTTPS.
- **F9** added `backend/appointments/coercion.py::parse_bool`. Use it anywhere a request
  body carries a boolean; never `bool(value)`.
- **F10** `seed_clinic` now only ensures reference data (clinic row, staff, doctors,
  services) and never overwrites dashboard edits. Demo patients require
  `SEED_DEMO_DATA=1` or `seed_clinic --demo`.
- A small related fix: login/refresh/logout now run with `authentication_classes = []`, so
  an expired access cookie can never block a sign-in or a refresh.

## 3. Gates (run these before every commit)

```bash
# Backend (about 6 minutes)
cd backend
python manage.py test appointments --no-input
python manage.py makemigrations --check --dry-run

# Frontend (17 harnesses, about 20 seconds)
cd frontend
node tests/test_session_flow.js      # and every other tests/test_*.js
npm run build

# n8n (11 harnesses, Node only)
node n8n/tests/test_lognodes.js      # and every other n8n/tests/test_*.js
```

Last green run: Django **539/539**, frontend **17/17 harnesses (233 checks)**,
n8n **11/11 harnesses**, `npm run build` clean, `makemigrations --check` clean.

## 4. Setup on a fresh machine

```bash
# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate            # Windows;  source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt
copy .env.example .env            # then fill DJANGO_SECRET_KEY and WEBHOOK_SECRET
python manage.py migrate
set SEED_DEMO_PASSWORDS=1 && python manage.py seed_clinic --demo
python manage.py runserver 8000

# Frontend (second terminal)
cd frontend
npm install
npm run dev
```

- **Seeded logins** exist only when `SEED_DEMO_PASSWORDS=1` is set at seed time
  (otherwise passwords are random and printed once). With it set:
  `amina@clinic.com` / `password123`, `sarah@clinic.com` / `password123`,
  `chioma@clinic.com` / `password123`, `admin@clinic.com` / `adminpassword123`.
- Routes: `/login`, `/queue`, `/calendar`, `/live-visits`, `/admin/staff`,
  `/admin/settings`, public booking `/book`.
- Health check is **`/api/v1/health/`** (not `/health/`).
- `backend/.env` is git-ignored, so it did **not** travel with the repo. Recreate it from
  `.env.example`. Generate a new `DJANGO_SECRET_KEY`:
  `python -c "import secrets; print(secrets.token_urlsafe(50))"`.

## 5. What is still open

### Needs a deployed instance (cannot be tested locally)

- **F11** SSE CORS with credentials - confirm `Access-Control-Allow-Origin` is the clinic's
  frontend, not `*`.
- **F12** patient text inside n8n expressions - inject `{{ ... }}` in a note and confirm it
  is not evaluated.
- **F13** DEBUG-mode Telegram webhook accepts payloads without a secret - confirm
  `DEBUG=False` everywhere deployed.
- **F14** SQLite file on disk - move to Postgres for production.

### Owner actions (code cannot do these)

1. Rotate any secret that used the published values (`clinic_dev_secret_2026`, the old
   template signing key) on every host that ever ran them.
2. Add `DJANGO_SECRET_KEY`, `WEBHOOK_SECRET`, `TELEGRAM_BOT_TOKEN` in the hosting dashboard
   (`render.yaml` now prompts for the first two).
3. The n8n API key is stored in plain text in `C:\Users\User\.config\opencode\opencode.json`
   on the old laptop - revoke/rotate it if that machine is being retired.
4. Deploy staging (Railway/Vercel) and run migrations **0009-0012** there.

### Optional cleanup (from `docs/security-audit/run-1/ENGINEERING-REVIEW.md`)

`DoctorScheduleSummaryStrip.jsx`, `neonAuth.js`, ~16 unused exports, duplicate
`resolve_doctor_or_default`, an N+1 in `DoctorWorkloadView`, no idempotency-key pruning,
and unused CSS left behind by the deleted calendar views.

### The big pending decision

`main` is 100+ commits behind the working branch. Merging is the owner's call.

## 6. House rules that keep this repo sane

- One small verifiable step at a time; tests first (red), then green, then docs.
- **Django owns all placement/wording/refusal text.** n8n only delivers. The frontend
  shows the server's own sentence.
- Logic lives in `stores/`, `hooks/`, `services/`; `components/` are presentational.
- Sync `PROGRESS.md`, `TEST.md`, `API_REFERENCE.md` and this file with every change.
- Never commit `main`. Never commit a real secret, token or `.env`.

## 7. Key files for the next session

- Auth: `backend/appointments/authentication.py` (`CookieJWTAuthentication`,
  `SSEAuthentication`), `views_auth.py` (login/refresh/logout/PIN/admin staff),
  `coercion.py` (`parse_bool`), `frontend/src/services/apiService.js`,
  `frontend/src/stores/useAuthStore.js`.
- Security helpers: `backend/appointments/webhook_security.py` (shared secret),
  `views_booking.py::get_client_ip` (Cloudflare ranges).
- Seeder: `backend/appointments/management/commands/seed_clinic.py`.
- Realtime: `backend/appointments/views_realtime.py` (SSE + inbound webhooks).
- Frontend harnesses: `frontend/tests/test_session_flow.js` (auth contract),
  `test_staff_truth.js`, `test_queue_tabs.js`, `test_calendar_truth.js`.
- n8n: `n8n/workflows/*.json`, harnesses in `n8n/tests/`, docs in `n8n/docs/`.
