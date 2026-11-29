# Security audit — Clinic Booking System

Run 1, 2026-11-25. Source only: `partner-readiness/phase-1-2 @ 96b087e`.
Method: the Cloudflare `security-audit` skill, standard profile, 14 coverage units.

## Read this first: two limits on this run

- **No second pair of eyes.** The skill wants fresh, separate agents to try to disprove every
  finding. This agent's sub-agent quota was exhausted, so all three recon agents failed and the
  parent did everything. Each finding is source-verified, but none was independently checked.
- **Nothing was executed or probed.** No sandbox was available, and staging is not deployed.
  So no finding rests on a live exploit. Each `confirmed` record has a full source trace plus an
  owner-run check you can do locally in a minute.

Because of those two limits this run is recorded as **incomplete** in `run-metadata.json`.

## What is broken

11 confirmed problems, 5 that need one external fact to settle, plus a separate engineering
cleanup list (dead code, design gaps) in `ENGINEERING-REVIEW.md`.

| # | Problem | Severity | Where |
| :-- | :--- | :--- | :--- |
| 1 | The n8n intake webhook accepts anyone. Workflows 04, 05, 07, 08 all verify a secret first. Workflow 01 does not. | **high** | `n8n/workflows/01_intake_webhook.json` |
| 2 | If `PROVIDER_MOCK` is unset, every patient message is silently faked and logged as `sent`. The shipped `.env.example` sets it to `true`. | **high** | `n8n/workflows/05…:153`, `02…:68`, `06…:84`, `.env.example:27` |
| 3 | The webhook secret that guards booking state changes is published in the repo (fallback constant, env example, handover doc). | **high** | `webhook_security.py:26`, `n8n/.env.example:20`, `SESSION_HANDOVER.md:48` |
| 4 | The Render deploy file does not set `DJANGO_SECRET_KEY`, and settings fall back to a committed string. Sessions are signed with a key the world knows. | **high** | `settings.py:20`, `render.yaml:15` |
| 5 | Login tokens are copied into `localStorage`, which cancels the safe HttpOnly cookie the backend deliberately sets. | medium | `useAuthStore.js:137,142`, `apiService.js:60,140` |
| 6 | Any endpoint accepts the JWT in a `?token=` URL, not just the live stream that needs it. URLs end up in logs and history. | medium | `authentication.py:39-42`, `apiService.js:746` |
| 7 | `CF-Connecting-IP` is trusted always, so the public booking rate limit resets on every request. You are not behind Cloudflare. | medium | `views_booking.py:72-95` |
| 8 | Messaging webhook writes rows before it authenticates, when the payload does not look like Telegram. | medium | `views_realtime.py:138-200` |
| 9 | Logout deletes cookies only. No refresh token can be revoked, for 30 days, not even by a password reset. | medium | `views_auth.py:259`, `settings.py:157` |
| 10 | `is_active=false` sent as a string becomes `True`. Deactivation can report success and do nothing. | medium | `views_auth.py:504,675` |
| 11 | Every production boot runs the demo seeder: fake patients into the live queue, and clinic config overwritten. | medium | `render.yaml:12`, `Procfile:1` |

## What it means in plain words

- **A stranger can fill your queue.** Problem 1 and 7 together mean no patient data is stolen,
  but anyone can create unlimited bookings with invented names and numbers, and reception sees
  them as real.
- **Your patients may never get the messages you think they got.** Problem 2 is the one to fix
  first if you deploy this month. Nothing fails loudly. The dashboard shows "sent", and the
  patient got silence.
- **Someone can become reception.** Problem 3 and 4 are the same mistake twice: a value that
  should be generated per clinic is written in files anyone can read. With those, a stranger can
  end offer windows, write fake delivery records, and on the Render path sign their own admin
  session.
- **Signing out does not sign you out.** Problem 9 and 5 combine: a copied token on the front-desk
  browser keeps working for a month, and an admin resetting that password does not stop it.
- **Two of these are not attacks, they are traps for you.** Problem 10 and 11 need no attacker at
  all; they break on ordinary use.

## Good news, worth keeping

- No XSS sink anywhere in the frontend. React escaping plus zero `dangerouslySetInnerHTML`.
- No raw SQL, no `eval`, no `verify=False`, no `pickle`, no `subprocess` in the backend.
- The permission matrix is honest: every view declares a role, and the five public ones are
  public on purpose.
- Passwords and PINs are PBKDF2-hashed. Login has a honeypot, a timing-equaliser and lockout.
- `.gitignore` is correct. No `.env`, no database, no build output is tracked.
- Concurrency and slot rules are defended by real tests: 521 Django tests, 229 harness checks.

## Remediation status (updated 2026-11-25, after this report was written)

Two of the eleven were fixed in code the same day, in commit `T-788` (`5c8c657` + `2395d40`):

- **F4 predictable signing key - fixed.** `_resolve_secret_key()` now takes the env value, generates an ephemeral per-process key under `DEBUG=True`, and raises so a `DEBUG=False` host refuses to boot without one. Proven live on this machine.
- **F3 published webhook secret - fixed in code.** The `DEV_FALLBACK_WEBHOOK_SECRET` constant and its DEBUG branch are deleted, so nothing configured answers 401 on all five guarded endpoints in every mode; the literal is scrubbed from `n8n/.env.example`, `n8n/README.md`, `SECURITY_AND_AUTH.md`, `ROADMAP_PARTNER_READINESS.md`, `MASTER_CONTEXT.md`, `SESSION_HANDOVER.md` and the four `plans/voicebip-n8n/*.md`.
- **New, found while fixing:** `backend/.env.example` documented `DEBUG`, `SECRET_KEY` and `ALLOWED_HOSTS` while the code reads `DJANGO_DEBUG`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` - three variables that never reached settings, which is *why* the fallback was live. `docker-compose.yml` passed the backend the n8n variable name for the same secret, and gave the n8n service none of the four variables its workflows read. Both fixed. 8 new `SecretHygieneTests`, red first; gates 529/529 Django, 229/229 harnesses, 11 n8n harnesses, build clean.

**Still owed by you, not by the code:** the published values are burned - rotate them on any host that ever used them; `render.yaml` still does not declare the two variables (deliberately left for the staging step, so a Render deploy from this file now fails loudly at boot instead of signing with a public key); and this machine keeps `WEBHOOK_SECRET=clinic_dev_secret_2026` in `backend/.env` until you replace it.

The other nine confirmed records are untouched: no code was changed for F1, F2, F5-F11.

## Suggested order of repairs

1. **Rotate and require the two shared secrets** (problems 3, 4). Generate values, delete the
   committed fallbacks, add both variables to `render.yaml`. Small diff, closes the worst door.
2. **Add the missing verify node to workflow 01** (problem 1). Copy the block from workflow 04.
3. **Make mock mode explicit and unmissable** (problem 2). Refuse to guess, and downgrade any
   `mock: true` answer to a failed row.
4. **Stop the seeder on boot** (problem 11). Two lines in two files.
5. **Fix the `bool()` casts** (problem 10) with a serializer.
6. **Then the session model** (problems 5, 6, 9): cookie-only auth, token blacklist, and
   query-param auth narrowed to the stream route.
7. **Then problem 7 and 8**: one header trust rule, and authenticate before writing.

## What still cannot be answered from source

Five items sit in `NEEDS-VALIDATION.md`: cross-origin SSE reads, n8n expression injection with
`$env` unlocked, what happens if a host forgets `DJANGO_DEBUG=False`, where the live database
actually runs and whether patient data at rest is acceptable there, and whether any real caller
today sends a doctor id that fails to resolve. Each has a local test and a staging test written
out. None of them is given a severity, because none is settled.

## Files in this run

`run-metadata.json` (scope, limits) · `architecture.md` (trust map) · `coverage-ledger.json`
(14 units, what was looked at and what was not) · `findings.json` (16 machine-readable records,
schema-checked) · `FINDINGS-DETAIL.md` (each finding) · `NEEDS-VALIDATION.md` (the five open ones)
· `ENGINEERING-REVIEW.md` (dead code and design work you also asked for).
