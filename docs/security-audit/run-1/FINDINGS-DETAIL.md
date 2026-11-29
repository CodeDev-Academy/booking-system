# Confirmed findings in detail

Every record here also exists as machine-readable JSON in `findings.json`, with full source
traces. Each check listed is a step you can run against **your own local instance only**; none
was executed during this audit.

---

## F1 — n8n intake webhook accepts any caller (`cbs-n8n-intake-webhook-open`) — high

**What is broken.** Workflow 01 goes straight from the webhook trigger to a POST into Django.
There is no verification node. Workflows 04, 05, 07 and 08 each begin with one, and 04's node
even carries the comment "No `|| 'clinic_dev_...'` fallback is allowed". Workflow 01 sends the
secret *outbound* to Django but checks nothing *inbound*.

**Why it matters.** `POST /webhook/intake` becomes an unauthenticated write into the clinical
queue: invented names, invented phone numbers, unlimited volume. Each accepted request also
broadcasts `request.created` to every open receptionist screen, and one body with no fields at
all still succeeds, because the normaliser defaults the name to `Valued Patient`.

**Where to look.** `n8n/workflows/01_intake_webhook.json` (node list, six nodes, none of them a
guard) · `n8n/workflows/04_patient_response_handler.json:40` (the block to copy) ·
`backend/appointments/views_booking.py:139` (what receives it).

**Smallest fix.** Add the same verify + IF + Respond-401 trio from workflow 04 to the front of
workflow 01, reading `$env.DJANGO_WEBHOOK_SECRET`, failing closed when unset.

**Status (2026-11-26): FIXED** (`dfa3ee7`). Workflow 01 is now nine nodes: webhook → `Verify Intake Secret` → `IF Intake Authorized` → (true) normalise … | (false) `Respond Intake Unauthorized` (401). The verifier is 04's fail-closed comparison, reads `$env.DJANGO_WEBHOOK_SECRET`, and gives the same `bad_secret` / `secret_not_configured` reasons. Red first: 11 of 34 harness checks failing, then 38/38. Note: the finding mentions workflow 07; there is no 07 in this repo — the guarded set is 01, 04, 05 and 08.

**Your 1-minute check.** Post `{"phone":"08090012345"}` with no secret header to your local
`/webhook/intake`. A 201 with a `REQ-` code proves it. After the fix, expect 401.

---

## F2 — unset `PROVIDER_MOCK` means fake deliveries recorded as sent (`cbs-provider-mock-default-true`) — high

**What is broken.** Four adapters compute mock mode as
`env('PROVIDER_MOCK') === '' ? true : truthy(...)` (`05:153`, `02:68`, and the same in `03`, `04`,
`08`). In mock mode the send nodes target workflow 06, which replies HTTP 200 with
`{ ok: true, status: 'sent', mock: true }` (`06:84`). The log nodes decide failure with
`isError || providerStatus === 'failed' || resp.ok === false` (`05:366`) — a mock answer passes
every test, and the `mock` marker is dropped before it reaches Django.

**Why it matters.** A partner who copies `n8n/.env.example:27` (which sets `PROVIDER_MOCK=true`)
and fills in provider credentials, but forgets to flip the flag, sees every offer, reminder and
disruption notice as delivered while no patient receives anything. It defeats the exact guarantee
the product sells, silently.

**Smallest fix.** Two parts: refuse to guess (throw unless the value is literally `true` or
`false`), and treat a simulated answer as `failed` with the sentence "Simulated provider: no
patient message was sent."

**Your check.** `git grep -n "PROVIDER_MOCK' ) === ''" n8n/workflows` — four hits. Then read
06's response builder and the log node predicate side by side.

**Status (2026-11-26): FIXED** (`dfa3ee7` + the following commit). Part 1 exactly as proposed:
all five adapters (02/03/04/05/08) accept only the literal words `true` or `false` and throw
otherwise, naming the variable and both legal values; `docker-compose.yml` uses `${PROVIDER_MOCK:?…}`.
Part 2 differs deliberately from the suggestion: instead of `failed`, a simulator answer is logged
as the new `simulated` status (migration `0012`), because a mock send is neither a delivery nor a
failure and the Needs Attention tab must not fill with alarms in dev. `simulated` ranks below
`sent`, so a later real delivery callback still advances the row, and it is in neither the
serializer's failure nor success list, so it claims nothing. All 12 log nodes set it from
`resp.mock === true`.

---

## F3 — the shared webhook secret is published in the repository (`cbs-published-webhook-secret`) — high

**What is broken.** `DEV_FALLBACK_WEBHOOK_SECRET = 'clinic_dev_secret_2026'`
(`webhook_security.py:26`), the same literal as the default in `n8n/.env.example:20`, and stated
again in `SESSION_HANDOVER.md:48`, `SECURITY_AND_AUTH.md:292`, `MASTER_CONTEXT.md:79`, `TEST.md:400`.
`backend/.env` on this machine carries it as the live value.

**Why it matters.** That one header authenticates expiry sweeps, reminder sweeps, patient replies,
interaction writes, hold acquisition, re-requests and claim liveness. Anyone who reads the repo and
targets a deployment that kept the example value controls booking state and can write delivery
records that reception trusts.

**Smallest fix.** Rotate to a generated value per clinic, blank the env example, delete the DEBUG
fallback so an unconfigured receiver can never authenticate anyone, and take the value out of the
docs.

**Status (2026-11-25): FIXED in code** (`5c8c657` + `2395d40`). The fallback constant is gone, so an unset secret fails closed in DEBUG too, and the literal no longer appears in any example or handover doc. Remaining: treat the old value as burned and rotate it.

**Your check.** `git grep -c "clinic_dev_secret_2026"` — it is tracked source text.

---

## F4 — Render deploy signs JWTs with a committed key (`cbs-predictable-secret-key`) — high

**What is broken.** `SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY',
'clinic-booking-agency-template-secret-key-2026')` (`settings.py:20`). `render.yaml` declares five
env vars and that one is not among them.

**Why it matters.** SimpleJWT signatures are the only proof a request is staff. With a known key,
an attacker can sign a token for any staff UUID, and `authentication.py:50-68` then loads that
user and honours their role, including `clinic_admin`. The precondition is knowing one UUID, which
`/auth/me/` hands to any signed-in user and which appears in exports and support traffic.

**Smallest fix.** Delete the fallback and raise at boot when the variable is missing; add
`DJANGO_SECRET_KEY` and `WEBHOOK_SECRET` to `render.yaml` as `sync: false`.

**Status (2026-11-25): FIXED in code** (`5c8c657`). A `DEBUG=False` host with no `DJANGO_SECRET_KEY` now refuses to boot instead of signing with the committed key. You still owe the rotation on any host that ran the old path, and the two variables in `render.yaml`.

**Your check.** On staging, confirm the platform actually has the variable. If staging were
deployed from this file alone, it does not.

---

## F5 — tokens live in `localStorage` (`cbs-tokens-in-localstorage`) — medium

Login already sets `clinic_access_token` and `clinic_refresh_token` as HttpOnly, SameSite=Lax
cookies (`views_auth.py:129-144`). The same tokens are also returned in the body and written to
`localStorage` (`useAuthStore.js:137,142`), and every request prefers that readable copy
(`apiService.js:60-62`). So the safe channel is bypassed by the client's own design.

Combined with F9, one copied refresh string is 30 days of staff access that cannot be revoked.

**Smallest fix.** Stop persisting credentials; keep only the user object; send
`credentials: 'include'`; hold any needed access token in memory.

---

## F6 — JWT accepted in a query string on every endpoint (`cbs-query-param-authentication`) — medium

`authentication.py:39-42` falls back to `?token=` / `?ticket=` for **any** request the class
protects, and `apiService.js:746` builds exactly such a URL for the event stream. The stream is
the only place that genuinely cannot set a header. Result: 60-minute credentials in access logs,
proxy logs and browser history, replayable against the whole staff API.

**Smallest fix.** Scope the query fallback to the stream path, and issue a single-use, short-lived
stream ticket from an authenticated call instead of reusing the access token.

---

## F7 — `CF-Connecting-IP` is always trusted (`cbs-cf-connecting-ip-trusted`) — medium

`views_booking.py:76` puts that header first and outside the trust flag that governs the other
two, because the comment assumes Cloudflare overwrites it. The declared targets are Render,
Railway and Vercel (`render.yaml`, `AGENTS.md`). The intake limit at `:153-163` therefore keys on
a value the caller picks, so the 5-per-10-minutes ceiling never fills, and the `ip_address` written
to every audit row is whatever the caller claimed.

**Smallest fix.** Put all three edge headers behind the same `TRUSTED_PROXY_SETS_XFF` decision and
fall back to `REMOTE_ADDR`.

---

## F8 — messaging webhook writes before it authenticates (`cbs-unauth-webhook-row-writes`) — medium

`views_realtime.py:138` decides whether the Telegram secret is required by looking at the payload
shape. Send `{"channel":"sms","update_id":"x"}` and the check is skipped in **every** mode, yet the
view still creates an `IdempotencyKey` row and an `AuditLog` row and answers `processed`
(`:178-200`). Because `key` is unique (`models.py:737`), an outsider can also pre-occupy an
idempotency key so a real gateway delivery later reads as `duplicate_ignored`.

**Smallest fix.** Validate `source` against a known set, require the matching secret before any
write, and never default the source to `telegram`.

---

## F9 — logout cannot end a session (`cbs-no-refresh-revocation`) — medium

`StaffLogoutView.post` deletes two cookies and nothing else (`views_auth.py:259-263`).
`rest_framework_simplejwt.token_blacklist` is not installed and `BLACKLIST_AFTER_ROTATION` is
False (`settings.py:157`). The killswitch at `authentication.py:62` checks `is_active`, i.e. it
disables the person, not the credential. A password reset (`:582`) does not invalidate issued
tokens either.

**Smallest fix.** Install the blacklist app, blacklist on refresh, and blacklist all outstanding
tokens on logout, password reset, PIN reset and deactivation.

---

## F10 — `is_active=false` as a string deactivates nobody (`cbs-is-active-string-truthiness`) — medium

`bool(request.data['is_active'])` at `views_auth.py:504` and `:675`. Python makes any non-empty
string truthy, so a form-encoded `is_active=false` sets the account **active**, and the response
echoes what the caller asked for. Deactivation is currently the only working revocation control,
which makes this the control that silently fails.

**Smallest fix.** Parse the flag through a serializer `BooleanField` and refuse anything ambiguous.

---

## F11 — the demo seeder runs on every production boot (`cbs-seeder-on-deploy`) — medium

`render.yaml:12` and `Procfile:1` both chain `migrate && seed_clinic && gunicorn`. The seeder
`update_or_create`s the clinic settings row (`seed_clinic.py:61`), the staff roster (`:138`) and
demo triage requests, appointments and follow-ups. Credentials are guarded (`:151-158`, and
`SEED_DEMO_PASSWORDS` for the fixed values), so passwords are not overwritten — but a live clinic's
configuration is re-written and fictional patients re-appear at every restart.

**Smallest fix.** Remove `seed_clinic` from both start commands, and make the command itself
refuse to run unless `SEED_CLINIC_ALLOWED=1`.
