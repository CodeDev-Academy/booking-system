# Architecture and trust map (run 1, source only)

Reviewed at `partner-readiness/phase-1-2 @ 96b087e`. Everything below is read from tracked
files. Nothing was deployed, probed or executed.

## What the system is

An agency template for a clinic booking system with a human in the loop. Reception reviews a
request, approves slot options, and the patient picks one.

| Layer | Technology | Where it lives |
| :--- | :--- | :--- |
| Dashboard and public booking page | React 19 + Vite 8, vanilla CSS, zustand stores | `frontend/` |
| API and business rules | Django 5 + DRF + SimpleJWT, 13 models, 8 view modules, 17 services | `backend/` |
| Messaging automation | n8n workflows 01-08, 103 nodes total | `n8n/workflows/` |
| Datastore | SQLite locally, Postgres through `DATABASE_URL` | `backend/db.sqlite3` (644 KB) |
| Tests | 521 Django tests, 17 node harnesses (229 checks), 1 Playwright spec | `backend/appointments/tests.py`, `frontend/tests`, `frontend/e2e` |

## Trust boundaries

1. **Anonymous patient -> public intake.** `POST /api/v1/booking-requests/`
   (`views_booking.py:128`) and `GET /api/v1/public/booking-info/` (`views_public.py:11`).
   Controls: honeypot field, an IP rate limit, phone normalisation, dedupe by phone.
2. **Receptionist -> staff API.** Cookie, bearer header **or query-parameter** JWT
   (`authentication.py:31-42`). Two roles may sign in at all: `receptionist`, `clinic_admin`
   (`authentication.py:68`). Doctors have no dashboard login.
3. **n8n -> Django state changes.** Shared header `X-Webhook-Secret`
   (`webhook_security.py:46`), guarding five endpoints: expiry sweep, reminder sweep,
   patient reply, interaction writes, claim liveness, plus dual-audience hold and re-request.
4. **Providers and Telegram -> n8n.** Workflows 04 and 07 verify a secret or a token before
   running. Workflow 01 does not verify anything (finding). Workflow 06 is an open simulator.
5. **Browser -> API.** Vite dev origins and a set of deployment origin patterns are allowed
   with credentials (`settings.py:161-198`). The SSE view overrides this by reflecting any
   origin (needs validation).

## Where patient data goes

`BookingRequest` and `Appointment` hold name, phone, date of birth, gender and free-text
notes (`models.py:442`, `:575`). Nothing is encrypted at rest. The same fields are copied
into `AuditLog.changes`, into `InteractionLog` rows, into SSE payloads
(`views_booking.py:214-228`), into n8n execution logs by design, and into localStorage-backed
zustand slices in the browser. `patient_notes` also carries a `telegram_chat_id:` marker that
two views parse to find a send target (`views_booking.py:565-571`, `:793`).

## Secrets and who can read them

| Secret | Source of truth | Reach |
| :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | env, **committed fallback** `settings.py:20` | signs staff JWTs; the Render manifest does not set it |
| `WEBHOOK_SECRET` | `ClinicSetting.webhook_secret` -> `custom_config` -> env -> **DEBUG fallback literal** `webhook_security.py:26` | five state-changing endpoints; the literal is in tracked docs and in `n8n/.env.example:20` |
| `TELEGRAM_BOT_TOKEN` | env only, no source fallback (`settings.py:206-211`) | sends to patients |
| `TELEGRAM_WEBHOOK_SECRET` | `custom_config` or env | gates Telegram payloads only when the payload looks like Telegram |
| Provider keys (VoiceBip, Meta) | `$env` inside n8n | `N8N_BLOCK_ENV_ACCESS_IN_NODE=false` exposes them to expressions in nodes |
| Staff password and quick PIN | PBKDF2 hashes (`models.py:146-158`) | never returned by any serializer that was read |

Non-admin staff receive `•••••••• (admin only)` for config keys whose *name* contains
secret, token, password, api_key, apikey or private (`serializers_clinic.py:10`,
`115-142`). Masking by name is a fragile rule: a future key named, say, `voicebip_key` is
returned in full to a receptionist.

## Deterministic facts already established before this run

- Gates green at review time: 17 harnesses 229/229, `npm run build` clean, Django 521/521 OK.
- No XSS sink exists in `frontend/src`: zero `dangerouslySetInnerHTML`, `innerHTML`,
  `document.write`, `eval`, `new Function` or data-driven `window.open`.
- No raw SQL, `mark_safe`, `csrf_exempt`, `verify=False`, `pickle`, `subprocess` or
  `os.system` anywhere in `backend/`.
- Git hygiene is clean: only `backend/.env.example`, `frontend/.env.example` and
  `n8n/.env.example` are tracked; `db.sqlite3`, `.env`, `dist` and `node_modules` are ignored.
- `.gitignore` already carries `.agents/skills/security-audit/`, so audit output is excluded
  by design.

## Known gaps the project itself records

Staging is not deployed (migrations 0009-0011 unrun there), no Telegram bot token exists, no
partner provider credentials exist, and CI, Docker and any engine other than SQLite have never
been tested. Those facts cap what source-only review can conclude, and they are the reason
five records here are `needs_validation` instead of `confirmed`.
