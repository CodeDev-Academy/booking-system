# Findings Detail — Run 2

Detailed evidence for each confirmed finding. Source locations are repository-relative from `C:\Users\User\.gemini\antigravity\scratch\booking-system`.

---

## F4: JWT tokens stored in localStorage

**Severity:** medium  
**Status:** **FIXED** (2026-11-26)

### Source evidence (before fix)

**frontend/src/stores/useAuthStore.js:137-142**
```javascript
// Line 137-142: Login stores both tokens in localStorage
localStorage.setItem('cbs_auth_token', result.access);
if (result.refresh) {
  localStorage.setItem('cbs_refresh_token', result.refresh);
}
```

**frontend/src/services/apiService.js:60,148**
```javascript
// Line 60: API client reads token from localStorage
const token = typeof localStorage !== 'undefined' ? localStorage.getItem('cbs_auth_token') : null;

// Line 148: Token refresh reads from localStorage
const refreshToken = typeof localStorage !== 'undefined' ? localStorage.getItem('cbs_refresh_token') : null;
```

### Trust boundary violation

- **Lower-trust principal:** Any script executing in the browser context (third-party analytics, XSS payload, browser extension)
- **Control:** `localStorage` is same-origin but accessible to all same-origin scripts
- **Crossed boundary:** Token confidentiality (should be HttpOnly)
- **Affected resource:** Session persistence (30-day refresh token)

### Fix applied

1. `apiService.js` keeps the access token in a module variable only
   (`memoryAccessToken`); a page reload re-arms it through `/auth/refresh/`.
2. The refresh token is never touched by JavaScript — the server reads the
   HttpOnly `clinic_refresh_token` cookie.
3. Every `fetch` sends `credentials: 'include'`; `refreshSession()` posts an
   empty body; the SSE stream dropped its `?token=` query parameter.
4. `useAuthStore` no longer writes or removes tokens in localStorage.
5. `AUTH_COOKIE_SAMESITE` setting (default `Lax`) lets a cross-site deployment
   switch the cookies to `SameSite=None; Secure` without a code change.

### Test coverage

- Django: `test_refresh_from_cookie_only_audit_f4` — login sets an HttpOnly
  refresh cookie, an empty-body refresh succeeds, and the new access token
  works on `/auth/me/`.
- Frontend: `frontend/tests/test_session_flow.js` A1, A2, B5–B8.

### Owner validation

1. Log in, open DevTools → Application → Local Storage: no `cbs_auth_token`
   or `cbs_refresh_token` keys.
2. Reload the page: the session survives (cookie refresh) without any stored
   token.

---

## F5: JWT accepted in query string

**Severity:** medium  
**Status:** **FIXED** (2026-11-26, commit 32d64fe)

### Source evidence (before fix)

**backend/appointments/authentication.py:39-42**
```python
# authentication.py:39-42: authenticate() method
elif hasattr(request, 'query_params') and ('token' in request.query_params or 'ticket' in request.query_params):
    raw_token = request.query_params.get('token') or request.query_params.get('ticket')
elif hasattr(request, 'GET') and ('token' in request.GET or 'ticket' in request.GET):
    raw_token = request.GET.get('token') or request.GET.get('ticket')
```

This was the `CookieJWTAuthentication.authenticate()` method, called by `permission_classes = [IsStaffAuthenticated]` on every staff endpoint.

### Trust boundary violation

- **Lower-trust principal:** Any party with access to server logs, browser history, or Referer headers
- **Control:** Token confidentiality in transit and at rest
- **Crossed boundary:** Token exposure in logs/history
- **Affected resource:** Session confidentiality

### Fix applied

1. **Removed query-param fallback from `CookieJWTAuthentication`** (lines 39-42 deleted)
2. **Created `SSEAuthentication` class** that extends `CookieJWTAuthentication` and adds query-param support specifically for EventSource connections
3. **Updated `EventStreamView`** to use `authentication_classes = [SSEAuthentication]`

The query-param authentication is now only available on SSE endpoints where EventSource cannot set custom headers.

### Test coverage

Added `test_query_param_token_rejected_on_non_sse_endpoints` in `backend/appointments/tests.py:3337-3369`:
- Query param token on `/auth/me/` → 401 Unauthorized ✓
- Query param ticket on `/auth/me/` → 401 Unauthorized ✓
- Force authenticate (valid session) → 200 OK ✓
- Query param token on `/booking-requests/` → 401 Unauthorized ✓
- Query param token on `/realtime/events/` with invalid token → 401 Unauthorized ✓

### Owner validation

```bash
# Should return 401 after fix (previously returned 200 with valid token)
curl -v 'http://127.0.0.1:8000/api/v1/auth/me/?token=<valid-jwt>'

# SSE endpoint with query param should work (EventSource limitation)
curl -v 'http://127.0.0.1:8000/api/v1/realtime/events/?limit=1&token=<valid-jwt>'
```

---

## F7: Non-Telegram payloads skip webhook secret

**Severity:** high  
**Status:** **FIXED** (2026-11-26, commit e662b60)

### Source evidence (before fix)

**backend/appointments/views_realtime.py:132-158**
```python
def post(self, request):
    clinic = ClinicSetting.get_settings()

    # 1. Telegram Webhook Secret Token Verification
    source = request.data.get('channel', 'telegram')
    payload_is_telegram = (
        source == 'telegram' or
        'callback_query' in request.data or
        'message' in request.data
    )
    # ... Telegram verification ...
    # Non-Telegram payloads: NO WEBHOOK SECRET CHECK — proceeds to line 162+
```

**Contrast with PatientReplyWebhookView (line 40):**
```python
# backend/appointments/views_patient_reply.py:40
if not verify_webhook_secret(request):
    return Response({'error': 'INVALID_WEBHOOK_SECRET'}, status=status.HTTP_401_UNAUTHORIZED)
```

The patient-reply endpoint correctly verified the shared secret for all channels. The inbound webhook endpoint only verified for Telegram.

### Trust boundary violation

- **Lower-trust principal:** Any network caller (no authentication required)
- **Control:** Webhook secret authentication
- **Crossed boundary:** Authentication requirement for state-changing endpoint
- **Affected resource:** Booking request state, interaction logs, appointment state

### Fix applied

Added `verify_webhook_secret(request)` check for non-Telegram payloads at `views_realtime.py:162-166`:

```python
# 1.5. Shared webhook secret for all non-Telegram payloads (audit F7)
# Telegram uses its own cryptographic token (lines 135-159). Everything else —
# WhatsApp, SMS, Meta — must authenticate through the shared webhook secret,
# otherwise an unauthenticated caller can inject fake delivery reports and
# patient replies (confirmed open in run-2 of the security audit).
if not payload_is_telegram:
    if not verify_webhook_secret(request):
        return Response({'error': 'INVALID_WEBHOOK_SECRET'}, status=status.HTTP_401_UNAUTHORIZED)
```

### Test coverage

Added `test_non_telegram_payloads_require_webhook_secret` in `backend/appointments/tests.py:2125-2168`:
- WhatsApp without secret → 401 Unauthorized ✓
- WhatsApp with wrong secret → 401 Unauthorized ✓
- WhatsApp with correct secret → proceeds (not 401) ✓
- Telegram without X-Webhook-Secret → proceeds (uses its own token) ✓

### Owner validation

```bash
# Should return 401 after fix
curl -X POST 'http://127.0.0.1:8000/api/v1/webhooks/messaging/inbound/' \
  -H 'Content-Type: application/json' \
  -d '{"channel":"whatsapp","update_id":"test-1"}'

# Should return 401 with wrong secret
curl -X POST 'http://127.0.0.1:8000/api/v1/webhooks/messaging/inbound/' \
  -H 'Content-Type: application/json' \
  -H 'X-Webhook-Secret: wrong-secret' \
  -d '{"channel":"whatsapp","update_id":"test-1"}'

# Should proceed with correct secret
curl -X POST 'http://127.0.0.1:8000/api/v1/webhooks/messaging/inbound/' \
  -H 'Content-Type: application/json' \
  -H 'X-Webhook-Secret: <your-secret>' \
  -d '{"channel":"whatsapp","update_id":"test-1"}'
```

---

## F8: Logout doesn't revoke refresh tokens

**Severity:** medium  
**Status:** confirmed (carried from run-1, unchanged source)

### Source evidence

**backend/appointments/views_auth.py:259-263**
```python
class StaffLogoutView(views.APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        res = response.Response({'detail': 'Successfully logged out.'}, status=status.HTTP_200_OK)
        res.delete_cookie('clinic_access_token', samesite='Lax')
        res.delete_cookie('clinic_refresh_token', samesite='Lax')
        return res
```

**No server-side invalidation.** The refresh token remains valid until its 30-day expiry.

### Trust boundary violation

- **Lower-trust principal:** Attacker who stole refresh token (see F4)
- **Control:** Token revocation on logout
- **Crossed boundary:** Session termination guarantee
- **Affected resource:** Session persistence

### Concrete result

1. Attacker steals refresh token via XSS (F4)
2. User logs out (cookies deleted on client)
3. Attacker continues using stolen refresh token:
```bash
curl -X POST 'http://127.0.0.1:8000/api/v1/auth/refresh/' \
  -H 'Cookie: clinic_refresh_token=<stolen-token>'
# Returns 200 with new access token
```

### Smallest fix

1. **Add blacklist table:**
```python
# backend/appointments/models.py
class RefreshTokenBlacklist(models.Model):
    token = models.CharField(max_length=500, db_index=True)
    blacklisted_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()  # When token would have naturally expired
```

2. **Blacklist on logout:**
```python
# backend/appointments/views_auth.py:259
def post(self, request):
    # Extract refresh token from cookie
    refresh_token = request.COOKIES.get('clinic_refresh_token')
    if refresh_token:
        # Decode to get expiry
        try:
            payload = jwt.decode(refresh_token, settings.SECRET_KEY, algorithms=['HS256'])
            RefreshTokenBlacklist.objects.create(
                token=refresh_token,
                expires_at=datetime.fromtimestamp(payload['exp'])
            )
        except jwt.InvalidTokenError:
            pass
    
    res = response.Response({'detail': 'Successfully logged out.'}, status=status.HTTP_200_OK)
    res.delete_cookie('clinic_access_token', samesite='Lax')
    res.delete_cookie('clinic_refresh_token', samesite='Lax')
    return res
```

3. **Check blacklist on refresh:**
```python
# backend/appointments/views_auth.py:StaffRefreshView
def post(self, request):
    refresh_token = request.COOKIES.get('clinic_refresh_token')
    if RefreshTokenBlacklist.objects.filter(token=refresh_token).exists():
        return Response({'error': 'Token has been revoked.'}, status=status.HTTP_401_UNAUTHORIZED)
    # ... proceed with refresh
```

### Owner validation

1. Login → copy `clinic_refresh_token` cookie value
2. Logout
3. `POST /api/v1/auth/refresh/` with stolen cookie — should return 401 (currently returns 200)

---

## Summary Table

| ID | Title | Severity | Status | Fix Complexity |
|----|-------|----------|--------|----------------|
| F4 | JWT in localStorage | medium | open | medium (frontend refactor) |
| F5 | JWT in query string | medium | open | low (auth class split) |
| F6 | CF-Connecting-IP trusted | medium | open | low (IP range check) |
| F7 | Non-Telegram skips secret | **high** | open | **low** (one-line fix) |
| F8 | Logout doesn't revoke | medium | open | medium (blacklist table) |

**Priority:** F7 first (HIGH severity, one-line fix), then F4/F5/F8 (medium, requires refactor).
