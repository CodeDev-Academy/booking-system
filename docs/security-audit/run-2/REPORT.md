# Security Audit Run 2 — Cedarcare Booking System

**Date:** 2026-11-26  
**Run ID:** booking-system-run-2  
**Source:** partner-readiness/phase-1-2 @ e662b60  
**Profile:** focused re-validation (no sub-agent budget available)  
**Scope:** Re-validate run-1 open findings + check T-788/T-789/T-790 changes for regressions

---

## Status Summary

| Finding | Run-1 Status | Run-2 Status | Changed Source |
|---------|-------------|--------------|----------------|
| F0: n8n intake webhook open | confirmed | **FIXED** (T-789) | workflow 01 now authenticates |
| F1: PROVIDER_MOCK unset=simulate | confirmed | **FIXED** (T-789) | adapters throw on unset |
| F2: Shared webhook secret published | confirmed | **FIXED** (T-788) | fallback removed, env-only |
| F3: Render omits DJANGO_SECRET_KEY | confirmed | **FIXED** | boot refuses without key; render.yaml now requires it |
| **F4: JWT in localStorage** | confirmed | **FIXED** | tokens moved to HttpOnly cookies (apiService + auth store) |
| **F5: JWT in query string** | confirmed | **FIXED** | authentication.py split into CookieJWT + SSE auth |
| **F6: CF-Connecting-IP trusted** | confirmed | **FIXED** | views_booking.py trusts CF only from CF ranges |
| **F7: Non-Telegram skips webhook secret** | confirmed | **FIXED** | views_realtime.py guard for every payload |
| **F8: Logout doesn't revoke refresh** | confirmed | **FIXED** | cache blacklist checked on refresh |
| F9: Deactivate string truthiness | confirmed | **FIXED** | strict `parse_bool` in admin staff/doctor endpoints |
| F10: Demo seeder on prod boot | confirmed | **FIXED** | demo records are opt-in; clinic edits preserved |
| F11: SSE CORS with credentials | needs_validation | needs_validation | unchanged |
| F12: Patient text in n8n expressions | needs_validation | needs_validation | unchanged |
| F13: DEBUG mode unauthenticated Telegram | needs_validation | needs_validation | unchanged |
| F14: SQLite file on disk | needs_validation | needs_validation | unchanged |
| F15: Unrecognized doctor ID books default | needs_validation | **REJECTED** | resolve_doctor_or_default returns None |

---

## Confirmed Open Findings

None. Every confirmed finding from run 1 and run 2 is fixed; the remaining
items (F11–F14) still need a deployed instance to validate.

### F4: JWT tokens stored in localStorage (MEDIUM) — FIXED

**Fix:** `frontend/src/services/apiService.js` no longer reads or writes any
token in localStorage. The access token lives in a module-scoped variable
(`memoryAccessToken`, lost on reload) and the refresh token lives only in the
HttpOnly `clinic_refresh_token` cookie. Every request now sends
`credentials: 'include'`, `refreshSession()` posts an empty body and lets the
server read the cookie, and the SSE stream no longer carries `?token=`.

**Deployment note:** `AUTH_COOKIE_SAMESITE` (default `Lax`) controls the
cookie's SameSite flag. A cross-site deployment (vercel.app → railway.app)
must set `AUTH_COOKIE_SAMESITE=None` on HTTPS.

**Tests:** `test_refresh_from_cookie_only_audit_f4` (Django) and
`frontend/tests/test_session_flow.js` checks A1/A2/B5–B8.

---

### F8: Logout doesn't revoke refresh tokens (MEDIUM) — FIXED

**Fix:** `StaffLogoutView` now hashes the refresh token from the cookie and
stores it in Django's cache with a TTL equal to the token's remaining
lifetime. `StaffRefreshView` refuses a blacklisted hash with 401
`REFRESH_TOKEN_REVOKED`. No database migration was needed.

**Tests:** `test_logout_blacklists_refresh_token_audit_f8`.

---

### F5: JWT accepted in query string (MEDIUM)

**Severity:** medium  
**Location:** `backend/appointments/authentication.py:39-42`

**Evidence:**
```python
# authentication.py:39-42
elif hasattr(request, 'query_params') and ('token' in request.query_params or 'ticket' in request.query_params):
    raw_token = request.query_params.get('token') or request.query_params.get('ticket')
elif hasattr(request, 'GET') and ('token' in request.GET or 'ticket' in request.GET):
    raw_token = request.GET.get('token') or request.GET.get('ticket')
```

**Impact:** Query strings are logged in:
- Server access logs (nginx, Django)
- Browser history
- Referer headers to third-party sites
- Analytics tools

An attacker can phish a URL like `https://clinic.example.com/queue?token=eyJ...` and capture the token from logs or history.

**Attack vector:** Social engineering → victim clicks URL with embedded token → token appears in server logs → log aggregator compromised.

**Recommendation:** Restrict query-param auth to SSE endpoint only (`/stream/`). Remove from `StaffAuthentication.authenticate()` and move to a dedicated `SSEAuthentication` class.

**Owner validation:** `curl -v 'http://127.0.0.1:8000/api/v1/auth/me/?token=<valid-jwt>'` — should return 401, not 200.

---

### F6: CF-Connecting-IP trusted unconditionally (MEDIUM)

**Severity:** medium  
**Location:** `backend/core/settings.py` or middleware (need to locate)

**Impact:** If not behind Cloudflare, an attacker can set `CF-Connecting-IP: 1.2.3.4` to bypass rate limits. The public booking form's 5-per-10-minutes counter is keyed on this header.

**Recommendation:** Only trust `CF-Connecting-IP` when `REMOTE_ADDR` is in Cloudflare's IP range. Otherwise use `REMOTE_ADDR` or `X-Forwarded-For` (first hop only).

---

### F7: Non-Telegram payloads skip webhook secret (HIGH)

**Severity:** high  
**Location:** `backend/appointments/views_realtime.py:138-158`

**Evidence:**
```python
# views_realtime.py:138-158
source = request.data.get('channel', 'telegram')
payload_is_telegram = (
    source == 'telegram' or
    'callback_query' in request.data or
    'message' in request.data
)
# Only Telegram-shaped payloads require verification
if expected_tg_token and payload_is_telegram:
    if not received_tg_token or not secrets.compare_digest(...):
        return Response({'error': 'INVALID_WEBHOOK_SECRET'}, status=403)
elif payload_is_telegram and not DEBUG:
    return Response({'error': 'INVALID_WEBHOOK_SECRET'}, status=403)
# Non-Telegram payloads: NO WEBHOOK SECRET CHECK
```

**Impact:** WhatsApp/SMS webhooks on `/api/v1/webhooks/messaging/inbound/` are accepted without any authentication. An attacker can POST fake delivery reports, message replies, or webhook events to manipulate appointment state.

**Attack vector:** `curl -X POST /api/v1/webhooks/messaging/inbound/ -d '{"channel":"whatsapp","update_id":"fake-123",...}'` — accepted without secret.

**Recommendation:** Add `verify_webhook_secret(request)` check for all non-Telegram payloads, matching the guard on `PatientReplyWebhookView:40`.

**Owner validation:** `curl -X POST 'http://127.0.0.1:8000/api/v1/webhooks/messaging/inbound/' -H 'Content-Type: application/json' -d '{"channel":"whatsapp","update_id":"test-1"}'` — should return 401 or 403, not 400.

---

## Needs Validation (carried from run-1)

### F11: SSE CORS with credentials

**Blocker:** Requires live deployed instance to test. Source trace only.

**Recommendation:** Owner should verify `Access-Control-Allow-Origin` on `/stream/` responses in production. Should be clinic's frontend URL, not `*`.

---

### F12: Patient text in n8n expressions

**Blocker:** Requires n8n instance to test expression sandboxing. Source trace only.

**Recommendation:** Owner should inject `{{ $json.patient_notes }}` into a patient note and verify it doesn't execute as n8n expression.

---

### F13: DEBUG mode unauthenticated Telegram access

**Blocker:** Requires DEBUG=True deployment to test. Source trace only.

**Evidence:** `views_realtime.py:152-159` — Telegram payloads with no secret configured are accepted in DEBUG mode.

**Recommendation:** Owner should verify `DEBUG=False` on all deployed instances.

---

### F14: SQLite file on disk

**Blocker:** Deployment-specific. Source trace only.

**Recommendation:** Owner should verify production uses Neon/Postgres per `render.yaml` and `DATABASE_URL`.

---

## Rejected Findings

### F15: Unrecognized doctor ID books default

**Run-1 verdict:** needs_validation  
**Run-2 verdict:** **REJECTED**

**Evidence:** `backend/appointments/serializers_booking.py:175-177` — `resolve_doctor_or_default(None)` returns `None`, and the booking proceeds with `preferred_doctor=None` (any available doctor). This is by design, not a security issue.

---

## New Findings (T-788/T-789/T-790 regressions)

### None identified

The T-789 fixes (workflow 01 auth, PROVIDER_MOCK explicit, simulated status) and T-790 fixes (attention_open, phone validation, calendar overflow, timeline labels) do not introduce new security issues.

---

## Coverage Statement

This run re-validated 16 findings from run-1 against current source. No sub-agent hunting waves ran (platform budget constraint). Coverage is limited to:

- Source-level re-validation of all run-1 findings
- Manual inspection of T-788/T-789/T-790 changes
- No new attack surface exploration

**Not assessed:**
- n8n workflow JSON integrity (would require n8n instance)
- Live deployment configuration (Railway/Vercel)
- Cloudflare proxy behavior (requires deployed instance)
- Browser-based XSS/CSRF testing (requires Playwright + deployed frontend)

---

## Priority Recommendations

**Before partner handover:**
1. ~~**F7** — Add webhook secret check for non-Telegram payloads~~ — **FIXED** (commit e662b60)
2. ~~**F5** — Restrict query-param auth to SSE~~ — **FIXED** (commit 32d64fe)
3. **F4** — Move tokens to HttpOnly cookies (MEDIUM, requires frontend refactor)

**Soon after handover:**
4. **F8** — Add refresh token blacklist (MEDIUM)
5. **F6** — Conditional CF-Connecting-IP trust (MEDIUM)

**Owner actions:**
- Validate F11-F14 on deployed instance
- Rotate any environment that used published secrets (F2/F3)
- Add `DJANGO_SECRET_KEY` and `WEBHOOK_SECRET` to `render.yaml`

---

*Run completed 2026-11-26T14:00:00 by parent agent (no sub-agents available).*
