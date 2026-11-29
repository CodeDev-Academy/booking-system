# Needs validation — five items with no severity

Each one is a real source-grounded question that source alone cannot settle. No severity is
assigned, deliberately: guessing at a deployment fact is not a finding.

## V1 — SSE reflects any Origin with credentials (`cbs-sse-origin-reflection`)

`views_realtime.py:67-71` copies the caller's `Origin` into `Access-Control-Allow-Origin` and adds
`Access-Control-Allow-Credentials: true`, bypassing the CORS allowlist in `settings.py`. If the
session cookie rides on that cross-origin `EventSource`, any website could read a live feed of
patient names and appointments.

**Unresolved fact:** whether a supported browser sends a SameSite=Lax cookie on a cross-origin
EventSource. Current reading says no, which would make this hardening rather than a vulnerability.

**Local test:** serve the API on `127.0.0.1:8000` and the app on `127.0.0.1:5173`, sign in, then
from a page on a different loopback port open
`new EventSource('http://127.0.0.1:8000/api/v1/realtime/stream/', { withCredentials: true })` and
record whether events arrive or the stream 401s.

## V2 — patient text reaches n8n expression fields (`cbs-n8n-expression-injection`)

Workflow 01 takes patient-supplied strings onward, several respond nodes emit `{{ ... }}`
expressions over request data (`06:22`), and the env contract deliberately sets
`N8N_BLOCK_ENV_ACCESS_IN_NODE=false` (`n8n/.env.example:81,9`) so that code nodes can read
`$env`. If n8n evaluates expression syntax found *inside* data values, `{{ $env.DJANGO_WEBHOOK_SECRET }}`
typed into the name field becomes a secret read.

**Unresolved fact:** whether your n8n version re-evaluates expression syntax in data. This was not
tested because the audit did not run the target's code without an enforced sandbox.

**Local test:** on your own n8n, post to `/webhook/intake` with
`patient_name` = `{{ $env.DJANGO_WEBHOOK_SECRET }}` and read the execution output and the response
body. If it resolves, set `N8N_BLOCK_ENV_ACCESS_IN_NODE=true` and move secrets into named n8n
credentials, which expressions cannot read.

## V3 — a host that forgets `DJANGO_DEBUG=False` (`cbs-debug-default-telegram-accept`)

`settings.py:22` defaults DEBUG to **True**, and the webhook's fail-closed branch at
`views_realtime.py:152` only applies when DEBUG is False. So one missing variable gives you both
Django debug error pages and unauthenticated Telegram-shaped payload processing.

**Unresolved fact:** the actual environment of the staging and production hosts. Staging is not
deployed, and the audit did not probe external systems. `render.yaml:17` does set it to False; there
is no Railway manifest in the repo at all.

## V4 — where patient data actually lives (`cbs-sqlite-default-phi-at-rest`)

`settings.py:87` falls back to a SQLite file beside the code when `DATABASE_URL` is absent, and
name, phone, date of birth, gender and notes are stored as plain columns. Separately,
`IdempotencyKey.expires_at` (`models.py:739`) is written by `views_realtime.py:178` and never read
or pruned anywhere — I checked: the only other references are the model, the migration and Django
admin. That table grows forever.

**Unresolved fact:** which engine the real deployment uses, where its volume lives, what the backup
and retention policy is, and what the clinic's data-protection obligations require at rest.

## V5 — an unknown doctor id silently books the first doctor (`cbs-doctor-silent-reassignment`)

`resolve_doctor_or_default` (`views_booking.py:98-125`, duplicated at `serializers_booking.py:59`)
returns `Doctor.objects.first()` when nothing matches. `DispatchOffersView:414` then trusts it, and
the guard at `:416` that was written to refuse an unresolvable doctor can never fire.

**Unresolved fact:** whether any caller today sends an id that fails to resolve. The defect is
proven; its reachability is not.

**Local test:** add a red-first Django test posting a dispatch with a plausible but unknown
`doctor_id` and assert a named 400 instead of an offer for a different clinician.
