# Quality Assurance & Test Execution Tracker (`TEST.md`)

This document is the **live companion to [PROGRESS.md](file:///c:/Users/User/OneDrive/Desktop/Project/Clinic%20Booking%20system/PROGRESS.md)**.
It tracks the exact validation status, test suites, edge-case scenarios, security validations, and E2E runs across the **MedPulse** clinic booking system.

---

## 1. Test Suite Status Overview

The table below is the **current** state (2026-11-21). The per-case boxes in
section 2 are historical records — several earlier boxes stay unticked because
that matrix was written per-session, not maintained; the counts here come from
the runners themselves.

| Test Suite / Category | Target Area | Tooling | Total Tests | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Django application suite** | Models, availability, holds, disruption/leave, booking queue, live visits, auth & sessions, staff, settings, webhooks, analytics, exports, public intake, leave lifecycle, Telegram notices, follow-up messages, recalls list | Django Test Runner (`python manage.py test appointments`) | **506** | ✅ **506/506 OK** (~5 min) |
| **Frontend contract harnesses** | Booking payloads, calendar truth, clinic clock (3-timezone matrix), follow-up rule, leave lifecycle, no demo seeds, no ghost rows, public booking, queue tabs, recalls, session flow, staff truth, truthful screens, visits sync, UI consolidation & warm-light theme | Node (`frontend/tests/*.js`) | **209** | ✅ **209/209** (15 files) |
| **n8n node harnesses** | Workflows 01–08: adapter, callback auth, disruption notifier, log nodes, format, reminders, reply handler, simulator ids, sweeper, voice guard | Node (`n8n/tests/*.js`) | **11 files** | ✅ all green |
| **Frontend production build** | `vite build` (module graph, asset emit) | Vite | — | ✅ clean |
| **Playwright E2E spec** | Full user journeys across queue / calendar / simulator / visits / staff / settings / auth | Playwright (`frontend/e2e/clinic-e2e.spec.js`) | 8 scenarios | ⚠️ spec exists and is runnable (`npm run test:e2e`), but it is **not** part of any automated run here — no CI, and it was last executed manually in live mode |
| **Postgres / MySQL** | Engine portability via Django ORM | — | — | ⚠️ not verified (SQLite only; no Docker) |

**Live n8n instance**: workflows 01–08 imported and active against the local
instance, with real simulator runs recorded for `08` and `01` (see the
execution log). Production staging (Railway/Vercel) is not deployed yet.

---

## 2. Granular Test Cases Matrix

### Suite A: Backend Core & Relational Models (Phase 1)
- [x] `T-101`: **Model Integrity & Constraints**: ClinicSetting, StaffUser, Doctor, Service, DoctorService create cleanly with valid defaults. Verified in `DomainModelTests`.
- [x] `T-102`: **BookingRequest & SlotOffer FK Relations**: Verify cascading rules and UUID primary keys. Verified in `DomainModelTests`.
- [x] `T-103`: **AuditLog Immutability**: Ensure every state mutation records actor, timestamp, and changes payload. Verified in `DomainModelTests`.
- [x] `T-104`: **Seeder Command Verification**: `manage.py seed_clinic` populates complete working clinic demo data cleanly. Verified live CLI execution.

### Suite B: Availability Engine & Algorithmic Scoring (Phase 2)
- [x] `T-201`: **Shift & Qualification Filter**: Slots are only generated within doctor shift hours and for qualified services. Verified in `Phase2ServicesTests`.
- [x] `T-202`: **Service Buffer Appending**: A 30m consultation with 10m buffer correctly occupies a 40m block. Verified in `Phase2ServicesTests`.
- [x] `T-203`: **4-Factor Scoring Precision**: Verify $W_1 (50) + W_2 (50) + W_3 (30) + W_4 (40)$ ranks the top 3 optimal slots accurately. Verified in `Phase2ServicesTests`.
- [x] `T-204`: **Emergency Floating Reserve Shield**: Verify 1 slot per shift is shielded from public candidate generation. Verified in `AvailabilityEngine`.
- [x] `T-205`: **Nearest-Alternative Fallback**: When requested 2-week window is fully booked, next 14 days are scanned and marked `is_alternative_date = True`. Verified in `AvailabilityEngine.find_candidate_slots_for_request`.

### Suite C: Atomic Holds & Concurrency Safety (Phase 2)
- [x] `T-206`: **Simultaneous Slot Selection Race Condition**: `select_for_update()` grants the lock to the first, and rejects overlapping attempts with `SlotConflictException`. Verified in `test_hold_service_atomic_lock_and_conflict_shield`.
- [x] `T-207`: **15-Minute Hold Expiry Release**: Unconfirmed held appointments automatically release back to the free pool after 15 minutes. Verified in `SweepService`.
- [x] `T-208`: **Doctor Sick Leave Colleague Reassignment**: Flagging doctor `is_on_leave = True` flags disrupted visits and finds alternative available doctors. Verified in `test_disruption_service_colleague_reassignment`.
- [x] `T-209`: **60-Second Offer Expiry Sweeper**: Offer expires at 60 minutes; transitions to `offer_expired` and generates audit event. Verified in `test_expiry_sweeper_transitions`.
- [x] `T-210`: **Phantom Slot Re-Validation**: If doctor is marked on leave during an active offer countdown, attempting to lock the slot fails safely. Verified in `HoldService`.
- [x] `T-211`: **Lazy Self-Healing Hold Expiry**: An expired 15-minute hold is automatically treated as free by the availability engine even if the sweeper is delayed. Verified in `AvailabilityEngine` and `HoldService`.

### Suite D: REST API & Security Endpoints (Phase 3)
- [ ] `T-301`: **JWT Master Login**: Valid credentials return access and refresh tokens.
- [ ] `T-302`: **Quick-PIN Verification**: 4-digit PIN validates correctly during screen lock.
- [ ] `T-303`: **Instant Kill-Switch Ejection**: Setting `is_active = False` immediately invalidates tokens; subsequent calls return `401 Unauthorized`.
- [ ] `T-304`: **FIFO Booking Queue Ordering**: `GET /api/v1/booking-requests/` returns requests ordered by `created_at ASC`.
- [ ] `T-305`: **Candidate Slot Generation API**: `POST /api/v1/booking-requests/{id}/check-slots/` returns 3 scored options.
- [ ] `T-306`: **Offer Dispatch API**: Receptionist approval transitions status to `slots_offered` and starts 1-hour window.
- [ ] `T-307`: **Live Visit Status Transitions**: `arrived` ➔ `in_consultation` ➔ `completed` / `no_show` with audit logging.
- [ ] `T-308`: **Doctor Consultation Follow-up**: Follow-up task creation with recall date.
- [ ] `T-309`: **CSV Export Security**: Staff-only download of appointments and attendance CSVs.
- [ ] `T-310`: **SSE Realtime Stream**: Connection streams `request.created`, `slot.held`, and `request.reviewing`.
- [ ] `T-311`: **Webhook Idempotency Deduplication**: Duplicate incoming `update_id` payloads are rejected without duplicate DB writes or side effects.
- [ ] `T-312`: **Bot Blocked Escalation**: Channel `403 Forbidden` failure flags `channel_blocked = True` and alerts front desk with a call prompt.

### Suite E: Frontend Receptionist Hub & UX (Phase 4)
- [x] `T-401`: **Dual-Tier Screen Lock**: 20 minutes inactivity triggers 4-digit numeric PIN modal. Verified PIN `1234`, 3-strike 60s cooldown lockout, Web Audio synthesis, and physical keyboard listeners.
- [x] `T-402`: **4-Tab Queue Navigation**: Filtering New Requests, Re-Requested, Expired, and Today's Schedule. Verified tab counts, sorting, and reactive view filtering in browser subagent.
- [x] `T-403`: **Presence Shield Badge**: Viewing a card displays `👀 Receptionist is reviewing` across connected clients. Verified reviewingBy state assignment and badge display in QueueCard.
- [x] `T-404`: **Slot Review & Custom Time Addition**: Receptionist can edit/swap doctor and add custom times. Verified CandidateSlotCard doctor swapping, time scrubbing (±15m), and custom time creation with Double-Booking Shield validation.
- [x] `T-405`: **Today's Live Queue Speed Controls**: 1-click status transitions with immediate UI feedback (`Waiting Room` ➔ `In Consultation` ➔ `Completed Today`), real-time duration timers, Follow-Up Recall modal with 1-click preset chips (`1-Wk Post-Op`), and No-Show Welfare recovery modal. Verified in browser subagent.
- [x] `T-406`: **Staff Directory Duty State & Analytics Bento**: Live duty status toggles (`On Duty`, `On Break`, `Sick Leave`) synchronise with header chips, Quick-PIN reset modal, Add Staff enrollment modal, and RFC 4180 CSV exports for appointments and staff attendance. Verified in browser subagent.
- [x] `T-407`: **Client Pitch Simulator**: Split-screen patient booking form and Telegram emulator with dual-channel switcher, instant audio chime trigger, and real-time <150ms FIFO queue injection.
- [x] `T-408`: **Visual Clinic Settings & White-Label Exporter**: Interactive Bento controls for clinic profile, operating hours, 60m offer expiry, 15m hold lock, 10m buffer, emergency reserve, and 1-click `client-config.json` exporter.

### Suite F: Messaging Workflows & n8n Integration (Phase 5)
- [ ] `T-501`: **Telegram Inline Keyboard Dispatch**: 3 interactive slot buttons render with 1-hour countdown.
- [ ] `T-502`: **Pre-Expiry Soft Reminder (Minute 45)**: Friendly notice dispatched 15m prior to expiration.
- [ ] `T-503`: **Graceful 60m Expiry Re-engagement**: `[🔄 See New Times]` button dispatched upon expiration.
- [ ] `T-504`: **24-Hour Reminder Flow**: Dispatch notice with `[Confirm]`, `[Reschedule]`, `[Cancel]` buttons.

### Suite G: Delivery Reliability — Channel Availability (Option B)
- [x] `T-601`: **Resolver Matrix**: no providers + no Telegram → `none: true`; Telegram `chat_id` + token makes the `whatsapp` leg reachable (`via: "telegram"`); explicit `WHATSAPP_ENABLED` / `SMS_ENABLED` / `VOICE_ENABLED` flags; `chat_id` without token is not reachable. Verified in `ChannelAvailabilityTests` (8 tests).
- [x] `T-602`: **Read-Only Endpoint**: `GET /api/v1/booking-requests/{id}/channel-availability/` returns the availability shape with staff auth, `401` unauthenticated, `404` unknown request. No DB writes, no network calls.
- [x] `T-603`: **Advisory Dispatch Plan**: `dispatch-offers` still returns `200` and creates offers, and adds `delivery` / `delivery_warning`; partial reachability, all-reachable (`null`), and `PATIENT_ALREADY_BOOKED` precedence are pinned in `DispatchDeliveryAdvisoryTests` (5 tests).
- [x] `T-604`: **Dashboard Hints**: ReviewModal marks unreachable channels with a ⚠ (reason on hover) and shows the advisory sentence; checkboxes stay enabled, dispatch is never blocked; a post-dispatch `delivery_warning` replaces the success toast with an amber warning. Demo mode and loading/error states show no hints. Verified via `npm run build` + `npm run lint` (no new warnings).
- [x] `T-605`: **Enforcement Flag (Layer 4)**: with `DISPATCH_REQUIRE_REACHABLE_CHANNEL=true`, a selection with no reachable channel returns `409 NO_REACHABLE_CHANNEL` (no offers touched, request status unchanged) and the dashboard rolls the optimistic update back; `PATIENT_ALREADY_BOOKED` still wins. Default remains **off**. Verified in `DispatchEnforcementTests` (6 tests).

### Suite H: Workflow D — Slot Offer Dispatch Reliability (Phase 5)
- [x] `T-701`: **Provider Adapter Routing**: one item per active channel; Telegram patient suppresses the WhatsApp leg; `duplicate_dispatch` and `outside_call_window` skip reasons. Verified live (executions 15–18).
- [x] `T-702`: **Voice Fast-Replier Guard**: 30s wait → `GET dispatch-status/` → skip when the patient already holds/booked; probe error fails closed (no call). Verified live (executions 20–22).
- [x] `T-703`: **Live Sends + InteractionLog**: all three provider nodes POST and log `sent` with the provider `external_ref`; `PROVIDER_MOCK_FAIL=true` produces `failed` rows with a plain-language `error_detail`, surfacing as `delivery_failures` / `last_failure` in the Needs Attention tab. Verified live (executions 27, 32, 36, 39).
- [x] `T-704`: **Callback Auth (fail closed, amended by T-712e)**: `07_Provider_Callback_Receiver` rejects a missing token, a wrong token and an unset `PROVIDER_CALLBACK_TOKEN` with `401`. Since 3.5 the accepted carrier is a request **header**, not the query string — see T-712e. Verified live.
- [x] `T-705`: **Callback Normalization & Idempotency**: provider vocabulary maps to clinic statuses; `call.completed` → `answered` with duration + recording; late `delivered` cannot downgrade `answered`; `sms.delivered` advances `sent` → `delivered`; unknown status / missing `external_ref` → `200 ignored`. Verified live + `InteractionLogAPITests`.
- [x] `T-706`: **Callback Failure Semantics**: Django `400` → `200 {rejected:true, retry:false}` (no retry storm); Django unreachable → `500 {retry:true}`. Phone may be omitted when `external_ref` matches an existing row; a new row without a phone is `400`. Verified live + `InteractionLogAPITests` (19/19).
- [x] `T-707`: **Export Parity & Flip-Live Readiness**: `05`/`06`/`07` re-exported from the live instance are byte-identical to the committed files (frozen 1:1); all three validate (`05` has only the intentional fail-closed warning). `n8n/.env.example` and `n8n/FLIP_LIVE_RUNBOOK.md` cover every env var, the restart-verification trick, the smoke checklist and a config-only rollback.
- [x] `T-708`: **Dispatch Webhook Authentication (Phase 0)**: `/webhook/dispatch-offers` — the only n8n entry point that can make the clinic send real messages and place real calls — now verifies `X-Webhook-Secret` against `$env.DJANGO_WEBHOOK_SECRET` **before** the graph runs and fails closed when unset. `responseMode: responseNode` returns a real `401` (no silent 200), while an authorised request is released `200` in ~200 ms, before the 30s voice wait. Django sends the header via `fire_and_forget_webhook(..., secret=resolve_webhook_secret())` without touching the DB inside the daemon thread. Verified live + `AsyncDispatchWebhookTests` (2/2).

- [x] `T-709`: **WhatsApp Credential-Readiness (Phase 1)**: the WhatsApp leg is fully built and dormant. (a) `wamid` capture — `Log WhatsApp Interaction` reads `messages[0].id` first, so `external_ref` is a real `wamid…` and callbacks can advance the row; the simulator now answers Meta's real shape instead of a flat `external_ref`. (b) Meta envelope — `07` unwraps `entry[].changes[].value.statuses[]` into **one item per status** (a `[sent, delivered]` batch applies fully), maps `recipient_id`/`errors[0].error_data.details`/`biz_opaque_callback_data`, acks inbound `messages[]` as ignored. (c) Template mode — `type: "template"` with 6 positional params + up to 3 quick replies, `to` in E.164 without `+`, `biz_opaque_callback_data: <request_code>` on every send; in live mode with no `WHATSAPP_TEMPLATE_NAME` the leg routes `skip / whatsapp_template_not_configured` and builds no URL/body. (d) GET handshake — `multipleMethods: true` (`GET`+`POST`), `hub.mode=subscribe` + correct `hub.verify_token` → `200 <challenge>`, wrong token → `403`, no `hub.mode` → `401`; both method outputs wired (a POST on output 1 otherwise returns an empty 200). Verified live + Node adapter harness (27/27).
- [x] `T-710`: **Skip Visibility (Phase 2)**: a channel that cannot fire is a record in Django, not a log line. (a) `Log Skipped Channel` on the switch's skip output writes a `status: queued` row (`external_ref: skip-<channel>-<request_code>`, plain summary, reason code in `error_detail`) for `outside_call_window`, `provider_not_configured`, `whatsapp_template_not_configured`, `missing_phone`; `duplicate_dispatch`/`no_active_channel` deliberately write no row. (b) `Log Voice Probe Failure` on the probe's error output writes a `failed` voice row (Needs Attention) with "voice call suppressed (fail closed)" — and closes `05`'s last validation warning (now 0/0, 20 nodes). (c) Adapter `missing_phone` guard with precedence duplicate → missing_phone → window → configured → template. (d) Django: phoneless row accepted only for `status=queued` + request link; `sent` without phone still 400; `resolve_channel_availability` marks phone-dependent channels unreachable pre-dispatch. Verified live (all four skip reasons, probe failure with dead-port probe + suppressed call, dedupe-window repeat with no rows, normal regression) + adapter harness 38/38 + `InteractionLogAPITests` 22/22 + `ChannelAvailabilityTests` 10/10.

### Suite I: Production Correctness & Security (Phase 2.5 — verified system review)
- [x] `T-711a`: **Reschedule & Reassignment Conflict Guard** (review #4): both paths now give the same zero-double-booking guarantee as `HoldService.acquire_slot` — target doctor row locked (`select_for_update`), active/leave re-validated, expired holds purged, two-way overlap + sterilization-buffer check before any save; clash → `409 SLOT_CONFLICT` naming the conflicting block, appointment untouched. Shared `HoldService.find_slot_conflict()`/`purge_expired_holds()` extracted (acquire_slot refactored behavior-identically, pinned by existing hold tests). Bonus fixes: moving only the start preserves the visit duration (was silently stretched/shrunk), naive ISO datetimes made timezone-aware, unknown doctor → 400 (was silently ignored). `RescheduleConflictTests` 9/9.
- [x] `T-711b`: **Live-Mode Login Fallback Removed** (review #2): in live mode a network error returns a server-unreachable failure instead of falling through to the local demo accounts; the local fallback runs in demo mode only; `quickDemoLogin` refuses outside demo mode; LoginView renders 1-click presets only in demo mode and no longer pre-fills credentials; the demo array was scrubbed to synthetic `.example`/`demo-` identities. (The app boots permanently live, so the old fallback was the default behaviour whenever Django was unreachable.)
- [x] `T-711c`: **Server-Authoritative PIN Unlock** (review #3): `PinUnlockView` (both `/auth/pin-unlock/` and `/auth/verify-pin/`) requires an active staff session — the email+PIN branch (email enumeration + unauthenticated brute-force surface) is gone; anonymous probes get a uniform 401. Frontend `unlockWorkstation` is async and server-gated in live mode (200 → unlock, 400 → attempts, 423 → cooldown mirrored, 401 → session cleared, full re-login), killing the client-side `'1234'` fallback; demo mode keeps the local persona check. Existing PIN tests (already authenticated) unchanged; `test_verify_pin_and_lockout` updated + anonymous-probe assertion.
- [x] `T-711d`: **SSE-Safe Deploy Config** (review #1): `render.yaml` and `backend/Procfile` now run gunicorn `--workers 1 --threads 8 --timeout 0` (single process = one in-memory SSE bus + one LocMemCache; thread pool serves concurrent dashboards; no request timeout kills EventSource). Render's missing `$PORT` bind also fixed. Scaling past ~7 dashboards is the Phase 5 trigger (Postgres LISTEN/NOTIFY / Redis).
- [x] `T-711e`: **SSE Event-Name Alignment** (review #5): frontend now registers the backend's canonical names — `request.reviewing`, `appointment.status_changed`, `request.re_requested` (all three were dead on arrival under their old names); dead `calendar.slot_updated` listener removed; `request.re_requested` refreshes the priority queue live. New `test_sse_event_name_contract_phase25` pins all three names per broadcaster so neither side can drift silently.
- [x] `T-711f`: **Frontend Cleanups** (reviews #7/#8): the duplicate five staff-management methods in `apiService` (dead first block, silently overwritten) deleted and `resetStaffPin` standardized on the serializer's `new_pin` key; the hardcoded `reviewingBy !== 'Sarah'` presence filter replaced by an identity comparison (email on the SSE path, current staff name on the local path) so every staff member's badge shows except one's own.
- [x] `T-711g`: **Telegram Test Drift Fixed** (review #9, the suite's one red test since Phase 0): `test_telegram_interactive_service_booking_and_dispatch` now walks the full conversational chain (`book_svc_` → `prompted_date_range` → `tg_rng_` → `prompted_time_window` → `tg_win_` → `prompted_gender` → `tg_gen_` → `booking_request_created`) with unique update ids. **Suite fully green: 197 tests / 197 pass.**

### Suite J: Phase 3 Hardening (T-712)
- [x] `T-712a`: **Callback Upsert Link Preservation** (the link-clobber quirk found in 2.1): a rank-advancing event that identifies the message by `external_ref` alone — the typical VoiceBip call outcome (id + status + duration, no codes) — no longer unlinks the row from its `BookingRequest`/`Appointment`. `null` means "said nothing about the link"; a non-`null` value still wins, including deliberate re-linking. Tests written first: the detector failed with the link clobbered to `None`. `InteractionLogAPITests` 24 → 27 (3 new: id-only preservation, new row without codes stays unlinked, event with a code re-links), all green; full suite 200/200.
- [x] `T-712b`: **Patient-Facing SMS Grammar + No-Slots Fail-Closed** (Phase 3 / 3.2): `Format Offers & Telegram Buttons` builds the reply sentence from the real option count — `Reply 1` / `Reply 1 or 2` / `Reply 1, 2, or 3` / `Reply 1, 2, 3, or 4` — replacing the hardcoded "Reply 1, 2, or N" (which read "Reply 1, 2, or 1" for one option). Singular/plural honoured for the slot count ("slot is ready") and expiry ("1 minute" / "60 minutes"). With zero options the text never claims options exist **and** the adapter's new `no_slots` guard (most fundamental skip reason, ahead of `duplicate_dispatch`) stops every channel from firing — Django falls back to the availability engine when reception approves no explicit slots, so this is a reachable path. `no_slots` is row-worthy in `Log Skipped Channel` (`queued` row in Needs Attention). Verified: Format harness 22/22 (failed 12 first), adapter harness 47/47 (13 new), live 1-/2-/0-option dispatches (12/12 assertions: exact `sms_body` read from the executions, `no_slots` skip + `queued` row in Django), workflow `valid: true` 20 nodes 0 errors / 0 warnings.
- [x] `T-712c`: **Readable Provider Failures** (Phase 3 / 3.3): a failed send must reach Needs Attention as one actionable sentence, not as n8n's wrapper. Grounded on two live failure probes first: n8n's error object is only `{ message, name, stack }` (plus `code` on transport failures) — there is **no** `error.status`/`httpCode`, the HTTP status exists *only* as the message prefix, and the response body is embedded as a **JSON string literal**. The old `.replace(/\\"/g, '"')` is not a valid decode of that literal: nested escaped quotes (e.g. a body quoting `"GET dispatch-offers"`) come out wrong, `JSON.parse` throws (`Expected ',' or '}' after property value in JSON at position 46`), and the `catch` handed reception the raw wrapper — `404 - "{\"code\":404,...\"hint\":\"The workflow must be active..."`, cut mid-word at 300 chars. All three `Log * Interaction` nodes now carry one canonical classifier, asserted byte-identical across them: prefix → class label (`Provider authentication failed` / `endpoint not found` / `rate limit reached` / `server error` for 5xx / `rejected the request` / `refused access`), transport `code` → plain words (`ECONNREFUSED`, `ENOTFOUND`, `ETIMEDOUT`, `ECONNABORTED`, `ECONNRESET`), then the provider's own sentence dug out of a real two-step `JSON.parse` (`detail` → `message` → `error_description`/`description`/`hint` → `error.message`/`error.title`/`error.error_data.details` → `errors[]`), flattened to one line and capped at 300 chars — never `[object Object]`, never a stack, never escape residue. An `ok:false` answer with no exception keeps the provider's `error_message` verbatim. Harness `n8n/tests/test_lognodes.js`: **121 assertions** (39 per log node + 4 drift guards), **57 red** against the shipped code; `06`/`07` need no equivalent (they never format a provider HTTP failure). Verified live end-to-end through the real dispatcher: stored `error_detail` = `Provider endpoint not found: The requested webhook "POST definitely-not-registered" is not registered.` (102 chars) and `Provider endpoint refused the connection` (40 chars) — 17/17 assertions on the Django rows, SMS URL restored byte-exact, workflow `valid: true`, 20 nodes, 0 errors / 0 warnings.
- [x] `T-712d`: **Dedupe Window Stamped by Sends, Not Attempts** (Phase 3 / 3.4): `Provider Config & Adapter` wrote the 10-minute dedupe stamp at *decision* time, for every requested channel — so all five skip reasons (`no_slots`, `missing_phone`, `outside_call_window`, `provider_not_configured`, `whatsapp_template_not_configured`) burned the window even though nothing was sent. Consequence: reception dispatches with 0 options → `no_slots`, finds a free slot two minutes later, re-dispatches → `duplicate_dispatch`, which is deliberately **unlogged**, so the patient silently gets nothing and the dashboard shows the request as dispatched. Fixed by splitting the read from the write: the window is read (and pruned) before routing, and stamped after, only for legs whose `skip_reason === null` — one condition covering every skip reason. `adapter_meta.duplicate` is now honest ("a previous dispatch actually fired", not "someone clicked recently"). Harness `test_adapter.js` gained a shared static-data object across `run()` calls (previously a fresh `{}` per call, so dedupe had never been testable there) and section M: **62 assertions** (15 new), **7 red** first (M2/M3/M4/M9/M10/M12/M13 — a skipped leg burned the window and the re-dispatch was refused). Verified live on `REQ-2026-9401`, three dispatches seconds apart: 0 options → `skip/no_slots` + one `queued` row; 1 option → `route=sms`, `duplicate=false`, row written; repeat → `duplicate_dispatch`, `duplicate=true`, no new row — **10/10**. Also proves `$getWorkflowStaticData` persists across executions (the harness stubs it). Full suite 200/200; workflow `valid: true`, 20 nodes, 22 connections, 0 errors. Out of scope by decision: retry-after-**failure** still stamps (the adapter cannot see the HTTP outcome, so un-stamping could duplicate a delivered message).

- [x] `T-712e`: **Callback Token Travels in a Header, Not a URL** (Phase 3 / 3.5): `07`'s verify node accepted the shared secret from five carriers (`query.token`, `query.access_token`, three header names, `body.token`). The secret's strength was never the problem — n8n records the webhook's `query` object in **every execution**, so a `?token=` callback URL writes the secret into the log of every callback, permanently, readable by anyone with n8n UI access. Now: header only (`X-Provider-Token` / `X-Callback-Token` / `X-Webhook-Token`, header wins when both are present), with exactly two forced exceptions — a **Meta envelope** (`body.entry[]`) may use `?token=` because Meta cannot set custom headers and its `X-Hub-Signature-256` cannot be verified in-graph (no raw body: `rawBody` yields an object, `binaryData` nothing), and any body may when `PROVIDER_CALLBACK_ALLOW_QUERY_TOKEN=true` (escape hatch for a URL-only partner; unset = closed, only the literal `true` opens it). `body.token` removed (a secret in the payload is logged twice) and `query.access_token` dropped (undocumented alias). The carve-out is not an auth downgrade: both paths require the same secret, so it only decides where the secret may travel. New harness `n8n/tests/test_callback_auth.js` (the node had never been harness-tested): **30 assertions, 11 red** first (query token accepted, payload token accepted, `access_token` accepted, flag-`false`/`yes` still accepted, and the whole refusal-contract block that never ran). Verified live: header+VoiceBip → `200` + row; `?token=`+VoiceBip → `401` + no row; `?token=`+Meta → `200` + row; wrong header → `401`; `body.token` → `401` — **11/11**. Then restarted with the flag `true` and the same query request returned `200` + row, and restarted again without it to confirm `401` and leave the launch default — the hatch is config, not code. Workflow `valid: true`, 13 nodes, 0 errors.

- [x] `T-712f`: **An Unknown Channel Is Ignored, Not Relabelled as SMS** (Phase 3 / 3.6): the channel chain ended in a blind `channel = 'sms'`, so a callback that explicitly said `channel: "email"` — or `"push"`, or an object stringifying to `[object Object]` — fell through every rung and was stored as an SMS delivery report. That is invented data in the patient timeline, with a `200` to the provider, so it never retried and never surfaced. Now an **explicit but unmappable** channel returns `200 {ok:true,ignored:true,reason:"unknown_channel"}` and writes no row, while an **absent** channel keeps the ref/event/status inference and the documented SMS last resort (VoiceBip's remaining product). `rawChannel` preserves what was said, which is what lets the code tell *"you named a channel I don't know"* from *"you didn't name one"*; `isMeta` still forces WhatsApp on a Meta envelope. Harness section J in `n8n/tests/test_callback_auth.js`: **40 assertions** total, **3 red** first (J1 `email`, J2 `channel_type:push`, J3 an object channel — J9 was already green because the Meta override sits above the fallback, and it stays as a guard). Verified live on `REQ-2026-9601`: `channel:"email"` → `200 ignored/unknown_channel` + no row; `channel_type:"push"` → same; no-channel `answered` → `voice/answered` row; no-channel `sms-ext-…` ref → `sms/delivered` row; `channel:"sms"` → `sms` row; exactly 3 rows at the end (11/11). Workflow `valid: true`, 13 nodes, 0 errors. Deliberately not logged to Django: `InteractionLog.channel` has no "unknown" value, so a row would require lying in the other direction - the reason is visible in the execution.

- [x] `T-712g`: **A Callback Fills Identity, Never Rewrites It** (Phase 3 / 3.7): the upsert path used every validated field as an `update_or_create` default, so a rank-advancing callback carrying a *different* phone silently rewrote `patient_phone` on an existing row — while the lower-rank branch 14 lines above already refused exactly that. Two opposite policies on the same field in one file, and the overwrite was reachable: `normalize_phone_e164` is deliberately lenient, so a sandbox call, a provider echoing its trunk DID, or a cross-wired `external_ref` could move a patient's whole history onto another number with nothing to show for it. Now a callback may **fill** a blank number (the 2.1 contract intact) but never rewrite a stored one; the delivery outcome still advances, only identity is refused, and the discrepancy is appended to `summary` once (idempotent under provider retries) so reception sees it — with the `external_ref` only in the log, never numbers. Same rule for `patient_name`: 3.7 also fixed the forwarder reading `n.patientName` when `normalize()` returns `patient_name` (`undefined` → dropped → **no callback had ever carried a name**), and a nameless callback now restores the stored name silently rather than blanking it. Django: 6 tests in `InteractionLogAPITests` (`test_callback_cannot_reattribute_patient_phone`, `test_phone_mismatch_flag_is_not_duplicated`, `test_same_phone_in_another_format_is_not_a_mismatch`, `test_lower_rank_event_with_different_phone_still_ignored`, `test_filling_a_blank_phone_is_not_flagged_as_mismatch`, `test_callback_without_name_does_not_blank_stored_name`) — 2 red first, then 31/31 green. Harness section K in `test_callback_auth.js`: **44 assertions**, 3 red first (K1, K1b, K2). Verified live on `REQ-2026-9701` reading Django rows: a different phone advanced the status and kept the stored number + duration; a retried mismatch left exactly one note; the name arrived and survived a nameless callback; `08030009702` (11-digit local) was **not** flagged; a blank number was still filled (13/13). Workflow `valid: true`, 13 nodes, 0 errors.

- [x] `T-712h`: **A Fail-Safe Records, It Does Not Vanish** (Phase 3 / 3.8): `Merge Voice Guard` synthesises `voice_payload_missing` when it cannot find the adapter's voice item — a defensive branch that only fires when the graph is inconsistent — and it was the least observable thing in the workflow, for three independent reasons. It was created *after* `Route Provider Request`, so it could never reach `Log Skipped Channel` (the only skip logger); it was absent from `REASON_TEXT`, so it would have been `not_row_worthy` anyway; it carried no `request_id`, which the logger also requires. And `IF Voice Still Needed`'s **false** output was wired to nothing — so when the patient had not replied, the item passed the gate on `voice_guard.should_skip` (a probe field) and reached `Send Voice Call` with `provider_request.url === undefined`: the comment said "do NOT place a call", but the outcome was a node error that aborted the run. Now the guard sets `should_skip` when the payload is missing, inherits `request_id` from the probe, and the IF's false output goes to `Log Skipped Channel`, which writes one `queued` row (`external_ref: skip-voice-<request>`, `error_detail: voice_payload_missing`, `summary: "Held back: …"`). `patient_already_engaged` rides the same wire and stays **unlogged**, because `REASON_TEXT` still has no entry for it — the Phase 2 decision is unchanged. New harness `n8n/tests/test_voice_guard.js`: **31 assertions**, **13 red** first (G3a fail-closed, G3e request-code inheritance, G9a/G9b the missing wire, G4a–G4h the row, G7b the captured error). Verified live: with the adapter's voice item deliberately hidden, dispatch produced **one** `queued` row and **no** call attempt (8/8); adapter restored, an already-booked patient produced **no** row (2/2); clean dispatch still called and logged `mock-voice-…` (4/4). Adapter restored and re-asserted in sync; `05` 20 nodes, 23 connections, `valid: true`, 0 errors. Adapter harness 62/62 unchanged.

### Suite K: Workflow C / C.1 — Patient Reply Endpoint (Django)

- [x] `T-713`: **A Phone Number Now Resolves an SMS/WhatsApp Reply** (C.1). Telegram works because its button carries `select_slot_<offer_id>`; an SMS says only `"2"` plus the sender's number, and nothing in Django answered "which open request is this, and which offer is 2?" — while n8n cannot answer it because it has no DB access. New `POST /api/v1/webhooks/patient-reply/` (`views_patient_reply.py` + `services/patient_reply.py`) takes `{phone, text, channel, provider_message_id}` behind `X-Webhook-Secret` (header only, fail closed `401`, same `verify_webhook_secret` as every webhook; staff JWT deliberately not accepted) and returns `{status, intent, request_id, appointment_code, channel, reply_text}`.
  **(a) Resolution** — `normalize_phone_e164` then the most recent open request (`awaiting_review`, `slots_offered`, `offer_expired`, `re_requested`); the plan's `awaiting_slots` does not exist in the model. No open request is a normal `200 unmatched` with no writes — never a 500.
  **(b) Select intent** — option numbers resolve against the request's offers in ORIGINAL dispatch order (`offered_at`, `id`), then go through `services/slot_selection.py::select_slot_offer`, extracted verbatim from `SlotHoldView` (ALREADY_CONFIRMED guard + `HoldService.acquire_slot` + `is_selected` + SSE). One code path for dashboard, n8n hold and patient reply; `SlotOptionNumberHoldTests` + `WebhookSecurityHardeningTests` stayed green through the extraction. Precedence: `already_confirmed` (a live booking exists — return the original code, never a second row) beats `out_of_range` and `expired`, because a patient who already holds a slot should not be told their option number is invalid; `out_of_range` beats `expired` for an invalid number.
  **(c) Idempotency** — `provider_message_id` is stored as `InteractionLog.external_ref` (already unique), so `get_or_create` is the claim and a retry/race answers `duplicate_ignored` with `reply_text: ""` (the signal "do not send"); no new model, no migration. Cross-channel: a different message id after a hold answers `already_confirmed`, the retried first id answers `duplicate_ignored`, and exactly one appointment exists.
  **(d) Lifecycle** — `cancel`/`cancelled`/`canceled`/`stop` cancels the live appointment (`cancelled_at`, reason `Cancelled by patient via <channel>`) and names the code; with nothing to cancel it answers `needs_reception` rather than guessing. `reschedule`/`change`/`move`/`new time` sets the request to `re_requested`, writes `PATIENT_RE_REQUESTED_TIMES`, and broadcasts `request.re_requested` — the same effects as the Telegram handlers. Free text is `needs_reception`; a `slot_conflict` from the locked hold is a normal answer, not a 500.
  **(e) Inbound logging** — one `direction="inbound"` row per accepted message: provider inferred from the channel, `status="answered"`, normalized phone, request/appointment links completed after the outcome, `summary` built from the outcome — never the raw text (which may contain a phone number) and never the number itself.
  **(f) Copy** — `reply_text` is composed in Django as plain text (`format_slot` uses clinic wall-clock), so n8n only delivers; Telegram is untouched.
  Tests written first: `PatientReplyWebhookTests` R1–R12, **12 red** (9 failures + 3 errors, all `404`), then 2 → 7 → 9 → 11 → 12 green at the planned step boundaries. Full suite **206 → 218, exit 0**. Live proof against the real server: 28/28 (held, replay, out_of_range, cancel, reschedule, free text, wrong secret `401` with no rows, local phone, clean summaries), all rows deleted and verified. Files: 3 new backend modules, `urls.py`, `views_appointment.py` (shared core, behaviour identical), `tests.py`.

- [x] `T-713b`: **The Workflow Around the Endpoint Is Now Real** (C.2). `n8n/04_patient_response_handler.json` was **rebuilt, not patched**: 19 nodes, two webhook triggers (`/webhook/whatsapp-inbound` for Meta, `/webhook/sms-inbound` for VoiceBip), and one job — ask Django (`POST /webhooks/patient-reply/`, the same shared secret) and deliver `reply_text` verbatim. The old skeleton's staff-JWT `PATCH /appointments/{id}/status/`, its duplicated `/api/v1` URL suffix, the `clinic_dev_…` secret fallbacks and the `re_request_slots_` prefix are **removed** (the harness asserts each absence). Fail-closed auth copied from `05` (`Verify Reply Secret` → `IF Reply Authorized` → true **401**, unset env refuses everything).
  **(a) n8n decides nothing** — `Normalize Patient Reply` only reshapes either payload into `{phone, text, channel, provider_message_id}`; "2" is forwarded as `"2"`. A Meta status callback is **not** a reply: `200 {ignored:"not_a_message"}`, nothing written (07 owns delivery reports). A message with no number is a `400 missing_phone`.
  **(b) One call, one delivery** — `duplicate_ignored` (empty `reply_text`) → `200 sent:false`, nothing sent, no row. Non-2xx/network → `500 django_unavailable` (a provider retry is safe there). Delivery wraps the copy for VoiceBip SMS or Meta free-form text (the 24h window is open — the patient just messaged); mock mode points at `06`'s simulator, live mode **refuses to guess** (`provider_not_configured` skip, no invented URL).
  **(c) The outbound row** — one `POST /interactions/` `direction="outbound"` (06.1 requirement 6): provider id as `external_ref`, request/appointment links, and a held-back reply recorded as `failed` with one actionable sentence (the patient is waiting; silence would be invisible). Best-effort by design: a Django outage while logging never breaks the reply to the provider.
  **(d) Companion fix (real bug found by the live proof)** — `06_Provider_Simulator` minted **one id per request** (`mock-sms-<REQ>`), and `/interactions/` upserts on `external_ref`, so two replies to one request merged into one log row — the dashboard would have shown one reply where the patient got two. The simulator now mints `mock-<channel>-<REQ>-<stamp>` / `wamid.mock-whatsapp-<REQ>-<stamp>`, exactly what real gateways do (the id is what a delivery report matches). Guarded by a new `n8n/tests/test_simulator_ids.js`.
  Harness written first: `n8n/tests/test_reply_handler.js` **15 red → 91 assertions green** (runs the shipped node sources; F12/F13 pin the canonical error block byte-identical to `05`). `test_simulator_ids.js`: **4 red → 19 green**. Live proof through the running workflow (`lBAjZ9ozCvFzKIBs`, active): **36/36** — wrong secret `401` with zero writes, out-of-range + hold (right dispatched offer) + provider replay + WhatsApp cancel + status-callback ignore (row untouched) + reschedule, **two replies → two outbound rows with distinct refs**, voice-tagged SMS → still SMS (the trigger owns the transport), unmatched number → guidance reply with a request-less row; all proof rows deleted and verified. Full Django suite still **218 / 218, exit 0**. All 7 n8n harnesses green.

- [x] `T-714`: **The Sweeper Now Carries the Whole Message Contract (B.0, Django)**. `sweep_service.py` rewritten so the sweep response needs no interpretation downstream: every emitted item carries **`channel` + `message` + `claim_ref`** (Telegram items add `telegram_chat_id` + `reply_markup`), and Django pre-writes a **claim row** (`nudge-<REQ>-<channel>` / `recovery-<REQ>-<channel>`, `status="queued"`) so each message exists exactly once no matter how many times the cron fires. Reminders **mirror the offer's channels** (same app the offer went out on, plain-SMS fallback, never voice); the recovery copy says **RESCHEDULE** — the word C.1's endpoint actually accepts (not the blueprint's "Reply NEW"). Each swept offer writes exactly **one** `status="expired"` system row (`sweep-expiry-<REQ>`) + `OFFER_EXPIRED_SWEEP` audit; **hold expiry stays silent** (backend frees the slot, no patient message). `ExpirySweepWebhookView` now answers a bad/missing secret with **`401`** (was 403), same `{"error": "INVALID_WEBHOOK_SECRET"}` body as every endpoint. Tests written first: `SweeperMessagingTests` 10 red → 10 green; the 401 test red first, then the one-line view fix. **Full suite 228 / 228, exit 0.**

- [x] `T-714b`: **The Sweeper Workflow Is Real and Proven Live (B.1—B.3)**. `n8n/02_hold_and_offer_expiry_cron.json` rebuilt around the B.0 contract: **12 nodes** — cron `*/1 * * * *` → `Trigger Django Expiry Sweeper` (POST `$env.DJANGO_API_BASE_URL + '/webhooks/expiry-sweep/'`, env secret, no fallbacks) → `Parse Sweep Response` (drops any item missing channel/message/claim_ref; empty sweep → clean no-op) → `Build Provider Requests` (mock → simulator; Telegram needs a real bot token even in mock; live gates: VoiceBip creds, Meta creds + approved template, skip reasons named) → `Route by Channel` (telegram/sms/whatsapp/skip) → 3 send nodes (`onError: continueErrorOutput`) + `Log Skipped Leg` → 3 `Log * Outcome` nodes posting one `/interactions/` upsert **per response, zipped to its claim_ref by position**, canonical error block byte-identical to `05`. Harness first: `n8n/tests/test_sweeper.js` **29/40 red** against the skeleton (which also failed A8: the literal dev secret was embedded, and G2: hardcoded "expire in" copy) → **78 green**. Instance `WgdycXudLDdqskEQ` **active**, `valid: true` 0 errors / 0 warnings; repo JSON in sync. Live proof `b3_live_proof.py`: **18/18, exit 0** — wrong secret `401` + zero writes; the active cron swept, emitted and delivered the SMS + WhatsApp nudges and the recovery message (`queued → sent`); **each message claimed exactly once** across every cron fire; Telegram with a fake chat id ends **failed with a readable reason**; B → `offer_expired` + one system expired row + audit; hold expiry silent; extra sweeps re-emit nothing; patient reply "reschedule" → `re_requested` + `PATIENT_RE_REQUESTED_TIMES`; all proof rows deleted and verified. **Two real defects the proof caught and the harness now pins:** (1) the trigger URL doubled `/api/v1` (the instance's `DJANGO_API_BASE_URL` already ends in `/api/v1`, as workflow 04's nodes assume) → 404 every minute until fixed; A1/A2 now *resolve the URL expression* against a mock env instead of string-grepping; (2) the log nodes ran **once per run** (n8n Code default mode) but paired contexts with `$itemIndex` (per-item semantics) — with two SMS items in one run only the first was processed and the second claim stayed `queued` forever. Fixed to true all-items zipping + a no-context guard; F12 pins one-run-two-responses pairing, F13b pins that an unpaired response posts nothing. Full Django suite **228 / 228, exit 0**; all 8 n8n harnesses green.

- [x] `T-715`: **Reminders Now Carry the Whole Message Contract (A.0, Django)**. New `reminder_service.py` + `POST /api/v1/webhooks/reminder-sweep/` (401 house auth, same `{"error": "INVALID_WEBHOOK_SECRET"}` body): **one call returns ALL due items** — 24h reminders (start in (now, now+24h]), 2h reminders ((now, now+2h]), follow-up recalls (`is_completed=False, reminder_sent=False, follow_up_date <= today`) — no per-kind parameter, Django decides what's due. Every item carries `kind` (`24h`/`2h`/`followup`) + `channel` + `message` + `claim_ref` (`rem24-<AP>-<ch>` / `rem2h-<AP>-<ch>` / `followup-<TASK>-<ch>`; `request_id` = appointment code); claim rows (`status="queued"`) make each message single-shot across the 24 hourly fires a 24h window spans. Channels **mirror the patient's own outbound log** (booking-request rows + appointment rows); walk-ins and no-record patients fall back to plain SMS; never voice. Copy states the **actual date and time — never "tomorrow"** (an appointment 3 hours out is inside the 24h window too). Clinic flags gate the batches: `enable_24h_reminder` (default on), `enable_2h_reminder` (default off). Follow-ups mark `reminder_sent=True` + `reminder_sent_at` only when ≥1 claim was written (no claim, no mark — retry later). No state transitions, **no AuditLog rows, no extra system rows** — the reminder IS the interaction. Dead code activated with fixes: `format_24h_reminder` said "tomorrow" and carried a **dead `reschedule_` callback** (nothing wires it) — now states the real date and uses only wired callbacks (`confirm_attend_`/`cancel_`); new `format_2h_reminder` + `format_followup_recall` (follow-up button uses the wired `book_svc_<service_id>` grammar). `/api/v1/interactions/` now resolves `request_code` as **BookingRequest first, then Appointment** (additive; the upsert never downgrades an existing link — the A.3 proof caught the hard 400). `ReminderMessagingTests` **19 red first** (17 errors + 2 failures on 404), then green. **Full suite 248 / 248, exit 0.**

- [x] `T-715b`: **The Reminder Workflow Is Real and Proven Live (A.1—A.3)**. `n8n/03_reminder_flows.json` rebuilt from a 6-node skeleton (which hardcoded reminder copy in n8n, used `||` fallback URLs, and carried the dead `reschedule_`/`book_new` callbacks) into **12 nodes** — the same graph as `02` with three renamed nodes: cron `5 * * * *` (hourly at :05, supersedes the two-cron spec) → `Trigger Django Reminder Sweep` (POST `$env.DJANGO_API_BASE_URL + '/webhooks/reminder-sweep/'`, env secret, body actor `n8n_cron_reminders`) → `Parse Reminder Sweep Response` (collects `reminder_items` + `followup_items`, drops malformed items, empty sweep = clean no-op) → `Build Provider Requests` (**byte-identical to 02's adapter** — C19 pins it; both workflows share the ONE `WHATSAPP_TEMPLATE_NAME`, Django's words as the body parameter) → `Route by Channel` → 3 send nodes + `Log Skipped Leg` → 3 `Log * Outcome` nodes (canonical block byte-identical to `05`; the shared `kindLabel` learned `24h`/`2h`/`followup` labels so the dossier no longer calls a reminder an "Expiry recovery message" — F9b/F12b pin it). Harness first: `n8n/tests/test_reminders.js` **27/30 red** against the skeleton → **81 green**. Instance `UHQzb7w5gOh2hxcW` **active**, `valid: true` 0 errors / 0 warnings; repo JSON in sync. Live proof `a3_live_proof.py` (temporarily tightens the instance cron to `*/1 * * * *`, then **restores `5 * * * *` and re-verifies activation**): **all checks passed** — wrong secret `401` + zero writes; the real cron delivered the 24h reminder on the sms+whatsapp mirrors, the walk-in got the SMS fallback in **both** windows (24h + 2h with the flag on), the follow-up recall delivered on whatsapp and marked the task once, the Telegram fake-chat-id leg ended **failed with a readable reason**, the +30h appointment produced no claims, no AuditLog rows, only fixture+claim rows per phone, extra sweeps re-emitted nothing; proof rows deleted and verified; seeded demo-data reminders fired once each (single-shot held), untouched. **One real defect the proof caught (now pinned by a red-first test):** the outcome POSTs carry the **appointment** code as `request_code`, and `/api/v1/interactions/` resolved it against BookingRequest only → every claim stayed `queued` (9× `400 {"request_code":"BookingRequest AP-0000 not found."}`); fixed in the serializer (BookingRequest first, then Appointment) + server restart (`--noreload` stale-server trap). Full Django suite **248 / 248, exit 0**; all 9 n8n harnesses green.

- [x] `T-716`: **Needs Attention Resolves on a Successful Send** (partner-readiness QA, user-reported with Chiamaka Obi): the tab filtered on the ALL-TIME failure count (`delivery_failures > 0`), so one failed delivery stuck a patient in the tab forever even after reception re-sent successfully. Backend now exposes `attention_open` on the queue serializer: True only while the NEWEST outbound outcome is a failure - a later `sent`/`delivered`/`answered` clears it, a newer failure restores it, a timestamp tie stays open. The historical count stays on the card chip (history, not the tab rule). Tests first: `NeedsAttentionFieldsTests` +3 (`test_attention_open_true_when_failure_is_latest_outcome`, `test_attention_open_clears_after_successful_resend`, `test_attention_open_false_when_no_failure_ever`) - 3 red (`KeyError: 'attention_open'`) then green; frontend tab filters `attentionOpen` (demo seed row carries the field).

- [x] `T-717`: **Simulator Intake Actually Persists - No More Ghost Requests**: the pitch simulator's web intake sent `date_of_birth: ''` when the field was blank; the backend 400'd (`{"date_of_birth": ["Date has wrong format. Use one of these formats instead: YYYY-MM-DD."]}`, the 90-byte body in the run log) and the hook silently fell back to a LOCAL-ONLY queue row (console.warn only, localStorage-persisted). Every later recalculate/dispatch on that card hit the backend by code and 404'd (`No BookingRequest matches the given query`) - which surfaced as the misleading "none of the channels could be reached" toast and as recalculate "picking the same date, only changing time" (local slot math on the ghost's preferred date). Fixed three ways: DOB sends `null`; failed live-mode creates toast an error instead of pretending success; live sync reconciles to the backend (rows with no `backendUuid` and no remote match are dropped; local overlays on known rows survive the merge). Live-proven: the exact 400 reproduced, then `date_of_birth: null` -> `201` (both probe rows deleted).

- [x] `T-718`: **Seeder No Longer Resets Credentials on Restart**: `seed_clinic` re-ran `set_password`/`set_pin` unconditionally and `wsgi.py` auto-seeds on boot, so every server restart silently reset staff credentials to seed values - it undid the admin password resets and re-locked users out mid-session. Credentials are now hashed only on creation or when a hash is blank; re-seeds log `credentials preserved`. Tests first: `SeedClinicPasswordPersistenceTests` 2 (first-seed baseline stays green; reseed-persistence red first: `AssertionError: False is not true`) then green.
- [x] `T-719`: **n8n Package Restructure (agency-template hygiene)**: the workflow JSONs, test
  harnesses and operational docs sat loose in `n8n/`. Now structured professionally -
  `n8n/workflows/` (01-07 importable JSONs), `n8n/tests/` (9 node harnesses, paths updated to
  `'..', 'workflows', '<file>.json'`), `n8n/docs/` (N8N_BUILD_SHEET, PARTNER_HANDOVER,
  FLIP_LIVE_RUNBOOK), `n8n/README.md` (manifest + setup, documents the tree). `git mv` preserved
  history (10 renames). All 9 harnesses green after the move; operational pointers updated in
  `n8n.md`, `AGENTS.md` layout, `MASTER_CONTEXT.md` file map, `ROADMAP_PARTNER_READINESS.md`,
  tests README + header comments. Historical run-log records intentionally keep their old paths.
- [x] `T-720`: **One-Click Auto-Resolve Service (Item B / B.1)**: `DisruptionService.auto_resolve_disruption`
  marks the leave and places EVERY impacted patient in one atomic call - priority (1) colleague free at the
  exact same time, (2) earliest free engine slot the same day, (3) the next day. Each move re-validates
  under the hold lock (conflicts, buffers, ceilings), writes `DISRUPTION_AUTO_RESOLVE_MOVE`, queues one
  WhatsApp + one SMS claim row per patient (`disrupt-<code>-<channel>`; single-shot - an existing claim ref
  is never re-queued) and writes one `DISRUPTION_AUTO_RESOLVED` summary. Unplaced patients get no message.
  Tests written first (red), then green; full suite 265/265. Commit `59c07d9`.
- [x] `T-721`: **Auto-Resolve Endpoint + Delivery Push (B.2)**: `POST /api/v1/disruptions/<doctor_uuid>/auto-resolve/`
  - staff auth (401 unauth), unknown doctor 404 `DOCTOR_NOT_FOUND`, bad datetime 400; leave window defaults
  to now -> 23:59:59 same day. The response carries the per-patient report plus `delivery_pushed`, true only
  when the fire-and-forget push to `N8N_DISRUPTION_WEBHOOK_URL` fired inside `transaction.on_commit`
  (unset URL = fail-safe, nothing claimed). Tests red-first, then green. Commit `59c07d9`.
- [x] `T-722`: **Workflow 08 + Live One-Click Proof (B.3-B.5)**: `08_disruption_notifier.json` mirrors `05`'s
  graph (verify -> IF -> respond -> parse -> adapter -> route -> sends -> logs) on `/webhook/disruption-alerts`;
  fail-closed 401 verified live. Harness `test_disruption_notifier.js` 77 checks. **Three real defects caught
  during the live proof**: (a) the adapter read only `$input.all()[0]`, so one push carrying 4 items delivered
  1 message and stranded 3 patients - fixed to adapt every item (red-first D+1-D+7); (b) `syncFromBackend` was
  append-only, so a moved appointment kept its persisted old time and the disruption cockpit showed stale
  patients - fixed to upsert backend truth (and recompute buffers); (c) the calendar route never rendered the
  store toast, so the receptionist got no outcome feedback - fixed with the standard banner (4s auto-dismiss).
  Live proof (executions 951, 960, 1066): Parse 4 -> Adapter 4 -> Route [2 whatsapp / 2 sms / 0 skip] -> 4
  `sent` rows in Django; captured toast "2 same day. 4 notices pushed". Probe rows deleted, doctors restored,
  DB left clean.

- [x] `T-723`: **Double-Booking Detector (Item C / C.1)**: `ConflictService.find_double_bookings`
  is a read-only safety net for clashes that reached the database another way (import, manual SQL,
  migration). It scans `now - 1 day` to `now + 14 days`, keeps only active statuses
  (`confirmed` / `held` / `arrived` / `in_consultation`), drops expired holds
  (`hold_expires_at <= now`), groups by doctor and reports EVERY overlapping pair once: doctor id +
  name, both appointment records (id, code, patient, status, start, end) and the exact overlap
  window, sorted soonest-first. Real appointment intervals only — sterilization buffers never raise
  this alert. 12 tests written first (red: `NotImplementedError`), then green.
- [x] `T-724`: **Conflicts Endpoint (C.2)**: `GET /api/v1/conflicts/double-bookings/` is staff-only
  (401 unauthenticated) and returns `{generated_at, count, conflicts}` by wrapping the service, so
  the detection rules live in exactly one place. 3 tests written first (red: 404), then green.
- [x] `T-725`: **Full-Screen Red Alert + 10s Re-Check (C.3)**: headless
  `useDoubleBookingAlert` polls every 10 seconds and tracks silences per clash key — a fixed clash
  loses its silence, so the same pair clashing again speaks up; a failed poll keeps the last known
  list (never a false all-clear). `DoubleBookingAlert` renders a full-screen red pulsing overlay
  naming the doctor, both codes, both patients and the overlap, with "View in calendar" (jumps to
  the clash day and doctor) and "Silence alert" (dismisses the overlay). A red count chip stays
  until the backend reports zero clashes and reopens the overlay when clicked. Live proof on two
  deliberately overlapping confirmed appointments: overlay named AP-0007 / AP-0008 with overlap
  12:15-12:30 PM; view / silence / chip-reopen verified; deleting one probe cleared the chip 3.6 s
  later through the poll. Probe rows deleted, doctors restored, DB clean.
- [x] `T-726`: **Dated Leave Periods (D.1)**: `DoctorLeave` stores a leave as a real range —
  `start_date`, `end_date` (inclusive) and `end_date = NULL` meaning "until further notice" — with
  `leave_type`, `reason` and `recorded_by`. `Doctor.leave_period_covering()` /
  `is_on_leave_on()` answer "is this doctor off on THIS day", and `Doctor.is_on_leave` is now only
  the today flag, re-synced from the periods. `DoctorLeave.record()` merges overlapping and touching
  windows instead of stacking duplicates. The availability engine, `HoldService`, the
  colleague-reassign path and `_apply_move` all check the requested DATE, so a 4-day leave blocks
  four days and the fifth books normally. Doctors with no leave rows keep the old boolean block, so
  manual switches and the older tests still work. 9 tests (`DoctorLeaveAvailabilityTests`,
  `DoctorLeavePlanTests`) written first, then green; full suite 300/300.
- [x] `T-727`: **Rollback Preview (D.2)**: `DisruptionService.preview_disruption` runs the REAL
  resolver — same priority order (same-time colleague → same-day free slot → next day) — inside a
  transaction that is always rolled back (`_PreviewRollback`), so what the receptionist sees is
  exactly what Approve will do, with nothing saved and nothing queued. `POST
  /api/v1/disruptions/<doctor_uuid>/preview/` returns the same report shape as auto-resolve plus
  `preview: true`. 7 tests pin it: no `DoctorLeave` row, no appointment moved, no interaction log,
  no duty flag change after a preview that reports placements.
- [x] `T-728`: **Leave Planner UI + Day-Aware Calendar (D.3)**: the cockpit now opens with a leave
  period card (first/last day inputs plus 1 / 3 / 7 / 30-day chips), a "Preview plan" button, and a
  per-day panel that lists every affected patient, where they would land, the colleague load and a
  "need you" count. "Approve & notify" stays disabled until a preview exists, then names exactly
  what will happen ("place 3 patients, leave 1 for you"). Any change to the window throws the old
  preview away. The calendar derives "on leave" from the raw periods for the day it is showing, so
  Dr. Bello greys out on 30 Nov and 1 Dec only, shows "On Leave · <reason>" in the timetable header,
  an "On leave" chip on his card, and reads "On Duty" again on 2 Dec. The day's affected list now
  uses the same statuses the resolver moves (`confirmed` / `held`, expired holds excluded), so the
  card and the preview agree. Live proof: preview of 30 Nov–1 Dec listed 3 patients → Dr. Babawo at
  the same times with the DB untouched; approve created one leave row and moved all three, queueing
  6 notices.
- [x] `T-729`: **Distribution Control (E.1)**: `auto_resolve_disruption` and `preview_disruption`
  accept `colleague_ids` and `colleague_caps`, read by one shared parser
  (`read_distribution_choice`). `colleague_ids` is a hard allow-list: absent/`None` means any
  colleague (old behaviour), `[]` means nobody, and a list means only those doctors; the leaving
  doctor is rejected. Caps count only the EXTRA patients this plan adds to a doctor on any ONE day
  (cap 0 = do not use), so a doctor with two patients already booked can still accept their cap in
  extras, and a cap of 1 on Monday does not block 1 on Tuesday. Both the same-time pass and the
  engine slot search respect the list and the caps. Anyone who cannot be placed comes back with a
  named reason and plain text: `NO_COLLEAGUE_CHOSEN`, `NONE_QUALIFIED` (names the chosen doctors),
  `ALL_AT_CAP` (names the doctor, the day and `used of cap`), `NO_FREE_SLOT` (names the day or the
  lookahead). The report echoes `distribution` (`colleague_ids`, `colleague_caps`,
  `placed_by_doctor`, `caps_hit`) and the audit row records it. Both endpoints answer
  `400 INVALID_DISTRIBUTION` with a plain detail on bad shape, unknown ids, self ids or negative
  caps. 18 tests (`DisruptionDistributionTests`, `DisruptionDistributionEndpointTests`) written
  red-first, then green; the 14 existing disruption tests still pass (32/32).
- [x] `T-730`: **Distribution UI (E.2)**: the disruption cockpit gained a "Who takes these patients"
  card with three chips — Auto split, Choose colleagues, All to one. "Choose colleagues" lists every
  on-duty colleague with a tick and a "Max extra / day" input (blank = no limit); "All to one" uses
  radios. Preview stays disabled until at least one colleague is chosen, with a plain hint, and any
  change to the mode, ticks or caps throws the old preview away so a stale plan cannot be approved.
  Roster ids are mapped to backend doctor ids by the existing name-token bridge; a doctor that
  cannot be matched refuses the plan with a message instead of being silently dropped. Preview and
  approve send the same `colleague_ids` / `colleague_caps` body. Unplaced rows render Django's
  `unplaced_text` verbatim. Live proof: 3 probe patients on Fri 20 Nov with Dr. Okafor cap 1 and
  Dr. Babawo cap 2 → "3 affected / 3 can be placed / 0 need you", colleague load "Dr. Babawo · 3",
  two patients on Fri and the third pushed to Mon 23 by the per-day cap; the approve request body
  carried the identical ids and caps. Choosing only unqualified Dr. Okafor with cap 0 rendered "No
  chosen colleague is qualified for Dental Consultation & Examination (Dr. Chinwe Okafor)." Choosing
  qualified Dr. Babawo with cap 0 rendered "Dr. Babawo hit the cap you set for Wed, 18 Nov (0 of 0).
  No other chosen colleague could take this patient." Probes deleted, no leave rows, appointments
  restored.
- [x] `T-731`: **Stranded queue (F.1)**: nobody disappears. `DisruptionService.list_stranded()` returns
  every `confirmed`/`held` appointment still booked under a doctor who is on leave, grouped by day
  then doctor, each patient carrying the reason the newest live plan gave when it could not place
  them (`unplaced_reason` + Django's `unplaced_text`) or `null` when no plan ever covered them. It
  reads dated `DoctorLeave` rows (legacy "off duty, no end date" doctors included with
  `leave_id: null`), skips finished leaves and past appointments, keeps a held patient's
  `hold_expires_at` so the countdown is honest, and lists patients who booked AFTER the leave was
  declared with no batch at all. Served staff-only as `GET /api/v1/disruptions/stranded/`
  (`{count, days, patients}`). 6 tests (`StrandedPatientsTests`) + 2 endpoint tests
  (`DisruptionStrandedEndpointTests`).
- [x] `T-732`: **Undo the last distribution (F.2)**: every approve now writes a `DisruptionBatch`
  (migration `0007`) holding the leave it created, the distribution it used, the exact moves it made
  (from/to doctor and time, notice refs) and everyone it could not place. `POST
  /api/v1/disruptions/batches/<id>/undo/` puts every patient back where they were, removes the leave
  **only if this plan created it**, marks its undelivered notices `expired`, and writes a
  `DISRUPTION_BATCH_UNDONE` audit row. Undo is all-or-nothing and refuses with `409` + a named code
  and plain sentence: `NOTICES_DELIVERED`, `LEAVE_NOT_FROM_PLAN`, `SUPERSEDED` (a later plan covers
  the same days, and it says which days), `MOVES_CHANGED` (a patient was moved again), `ALREADY_UNDONE`,
  `SLOT_TAKEN` (the old slot was taken — nothing moves, the leave stays). `can_undo` / `undo_reason`
  on the approve response come from the same `_undo_blocker` the endpoint uses, so the button and the
  guard can never disagree. An approve that affects nobody creates no batch, so a harmless repeat
  approve cannot supersede the real plan. 9 tests (`DisruptionUndoTests`) + 4 endpoint tests
  (`DisruptionUndoEndpointTests`).
- [x] `T-733`: **Notify once (F.3)**: notice claim refs are versioned by the placement itself —
  `disrupt-<code>-<sha1(doctor|start|end)[:10]>-<channel>` — so the same placement is never announced
  twice, whatever re-pushes it. A queued (undelivered) notice for an older placement is marked
  `expired` before the new one is written, so a stale time can never be delivered; a notice that
  already reached the patient (`sent`/`delivered`/`answered`) is left untouched and the new placement
  gets exactly one `Correction: …` message per channel, and a repeated identical move queues nothing.
  3 tests (`NotifyOnceTests`).
- [x] `T-733b`: **Stranded + undo UI (F.4)**: the calendar shows a calm amber strip ("N patients still
  booked under a doctor on leave" → **Review patients**) and a plan strip ("Last plan: Dr. … · N
  moved" → **Undo this plan**, or Django's refusal sentence in place of the button). The panel groups
  patients by day and doctor, with time, service, code, a tap-to-call number, the hold countdown and
  Django's `unplaced_text` verbatim. Demo mode derives the same list from the doctors marked on leave
  and never pretends a simulated plan can be undone. Presentational components only; all state lives
  in `useCalendarStore` (`loadStranded`, `undoLastDistribution`, `stranded`, `lastDistribution`).
- [x] `T-734`: **A transfer must be to a doctor who offers the service (hardening 4)**: the per-patient
  **Transfer** button in the disruption cockpit refused nothing — it checked active, on leave and
  clashes, but never `DoctorService`, so a dental patient could be handed to a GP. The manual path
  now raises `DisruptionRefusal('NOT_QUALIFIED', "<Doctor> does not offer <service>, so <patient>
  cannot be moved to them.")`, which the endpoint returns as `409 NOT_QUALIFIED` with nothing saved
  and no audit row. Undo is deliberately **not** gated this way: it restores a patient to the doctor
  who already had them, so a later roster edit cannot trap them on the leave day. The live UI now
  awaits the backend before moving the card (it used to move optimistically and only warn in the
  console). 4 tests (`ManualReassignQualificationTests`).
- [x] `T-735`: **The undo strip survives a refresh (hardening 1)**: the plan was always durable in
  `DisruptionBatch`, but the strip lived only in the tab that approved it. `GET
  /api/v1/disruptions/batches/last/` now returns the newest live plan with Django's words already
  resolved (`can_undo`, `undo_reason`), and the calendar reads it back on mount. Only a plan from the
  last 24 hours comes back (`LAST_PLAN_WINDOW`); older plans stay in `DisruptionBatch`/`AuditLog` as
  history rather than offering a stale rollback. A slow reply can never overwrite a plan this tab
  just approved (every local write bumps `_planSeq`; a stale answer is dropped), and a failed read
  keeps whatever is on screen. 6 tests (`DisruptionLastBatchTests`).
- [x] `T-736`: **Stranded is visible from every page (hardening 5)**: `Shell` owns the count — one load
  on sign-in, a refresh on `slot.held` / `appointment.status_changed`, and a 60-second poll — and
  hands it to the rail as a prop, so reception sees "⚠ N" on **Schedule Grid** while sitting on the
  queue. `loadStranded({ silent: true })` updates the number without flipping the panel into
  "Refreshing…". No new backend surface; the count is the same `list_stranded` Django already
  decides.
- [x] `T-737`: **A real per-patient move in the stranded panel (Gap 2)**: the panel said "move each one
  to a colleague" and offered no move. Every stranded patient now carries `colleagues`, built by
  `DisruptionService._colleague_options` through the same gate `_apply_move` uses: qualified for the
  service, active, working that weekday, inside their shift, under the daily limit, free at that
  time. Free colleagues come first; the rest carry Django's own sentence (`BUSY` "Busy at 11:00 AM.",
  `ON_LEAVE`, `OFF_DUTY`, `OUTSIDE_SHIFT`, `AT_CAP`, `NONE_QUALIFIED` → an empty list). The panel
  renders that list as a select + "Move patient", so it cannot offer a colleague the save would
  refuse; a refusal that still happens (stale list) shows Django's `details.detail`. A hand move is
  not a batch: an unplaced patient is absent from the plan's placements, so it never blocks undo; a
  patient the plan HAD placed makes the batch report `MOVES_CHANGED`. 9 tests
  (`StrandedMoveOptionsTests`), disruption + leave set 88/88 OK.
- [x] `T-738`: **Claims are checked before they are spoken (Gap 3, Django side)**: `POST
  /api/v1/webhooks/disruption-claims/check/` answers, per `claim_ref`, whether the notice is still
  `queued`. `X-Webhook-Secret` only, `{"claim_refs": [...]}` (500 max), `401
  INVALID_WEBHOOK_SECRET`, `400 CLAIM_REFS_REQUIRED` / `TOO_MANY_CLAIMS`. Only an outbound row with
  status `queued` is live; `expired`, `sent`, `delivered`, `answered`, `failed`, an inbound row and
  an unknown ref all answer `live: false` with their own status (`missing` when there is no row).
  12 tests (`DisruptionClaimCheckTests`), written red-first (route 404).
- [x] `T-739`: **Workflow 08 asks before it sends (Gap 3, n8n side)**: `Check Claim Liveness` sits
  between `Parse Disruption Items` and the adapter, calls the endpoint above with the shared secret,
  and annotates every item; `IF Claim Live` routes `true` to the adapter and `false` to `Log Halted
  Claims` (one row per held claim, no send, no write back to Django — the notice already shows its
  true status there). Fail closed: unreachable Django, a non-2xx answer, a body without `claims`, a
  missing `live: true`, an unknown claim, or unset `DJANGO_API_BASE_URL`/`DJANGO_WEBHOOK_SECRET`
  hold the item with a named reason (`claim_expired`, `claim_already_sent`, `claim_unknown`,
  `claim_check_unavailable`). The stale parse comment now names the real ref
  (`disrupt-<code>-<placement signature>-<channel>`). 30 new harness assertions
  (`test_disruption_notifier.js` 140/140), all 10 n8n harnesses green.

- [x] `T-740`: **The claim gate works inside the real n8n instance**: the live `08` was still the
  old 13-node graph, so the repo file was compared with it before any write (13 shared nodes, all
  connections identical, only mojibake comment characters differing), backed up to
  `n8n_live_08_backup.json`, then `PUT /api/v1/workflows/II2eWdnZIt364WPE` stored all 16 nodes with
  `active` still true and every node/connection equal to the file. Two real webhook runs, both on
  the provider simulator: (a) a fresh plan sent both claims - execution 2130 ran `Check Claim
  Liveness`, both `live: true`, both channels sent and logged; (b) a plan undone before the push -
  execution 2135 answered `live: false` / `claim_expired` for both items, `IF Claim Live` sent 0 to
  the adapter, `Log Halted Claims` wrote 2 rows, **no send node ran**, and Django's claims stayed
  `expired`. Probes and every row they created were deleted; DB back to the 6 baseline
  appointments, 0 leave rows, 0 batches, 0 disrupt logs.
- [x] `T-741`: **A delivered notice closes its claim (Gap 4, found by T-740)**: the log nodes used to
  post only the provider message id as `external_ref` (`mock-sms-AP-0007-...`) while the claim row is
  keyed by `disrupt-AP-0007-<signature>-<channel>`, so Django created a second row and left the claim
  at `queued`; after a real send the claim endpoint still answered `live: true`, a re-push could repeat
  the words, and `_undo_blocker` could not see the delivery. **Fixed**: both log nodes now send
  `claim_ref` next to the provider id, and `InteractionListCreateView._close_claim()` advances that
  row's `status` / `summary` / `error_detail` under the existing status-rank guard - outbound rows
  only, same channel only, unknown refs ignored, the claim keeps its own `external_ref`. Eight
  `ClaimCloseOnLogTests` cases written red first (`'queued' != 'sent'`, `'queued' != 'failed'`,
  `blocker unexpectedly None`), then green with `DisruptionClaimCheckTests` + `InteractionLogAPITests`
  (52/52). Six new harness assertions covering both log nodes (`test_disruption_notifier.js`
  146/146, all 10 n8n harnesses green); **full suite 381/381 OK in 404 s**. Live re-proof: execution
  2159 sent both channels, then Django
  showed both claims `sent` with the log node's summary and the gate answered `live: false`; execution
  2162 re-pushed the same items, got `claim_already_sent` twice, sent 0 to the adapter, wrote 2 rows in
  `Log Halted Claims` and ran no send node; `_undo_blocker` on that batch returned `NOTICES_DELIVERED`.
  Probes deleted; baseline restored (6 appointments, 0 leave rows, 0 batches, 0 disrupt logs).
- [x] `T-742`: **The dashboard books for real (field-name contract)**: every queue confirm and
  walk-in used to POST `name`/`phone`/`booking_request_id` straight to Django, which reads
  `patient_name`/`patient_phone`/`request_id` — so every confirm answered 400 while the UI
  toasted success and the appointment lived only in the browser. Fixed in
  `apiService.toWireBookingPayload` (the file's declared camelCase→snake_case boundary), used by
  `holdSlot` and `registerWalkIn`; `useQueueStore` passes `requestId`. Harness
  `frontend/tests/test_booking_payloads.js` written red first (9 failures), now 15/15;
  `npm run build` clean. Django guard `DashboardBookingContractTests`: the fixed payload books
  (200, request linked), the walk-in payload registers as `arrived`, the old raw keys still 400.
- [x] `T-743`: **Workflow 01 delivers an intake (Wave 1, reviewer finding 10)**: the live
  instance's intake path POSTed to `.../api/v1/api/v1/booking-requests/` (404, because the env
  base already includes `/api/v1`), sent `"phone"` and a literal `null` service_id (400), pasted
  values into a JSON template (a quote in a name broke the request), and fell back to the known
  secret `clinic_dev_secret_2026 (retired 2026-11-25 by audit F3)`. The normalizer now composes `django_url` / `secret` /
  `django_body` once in code and the HTTP node only transports what code built; unset env fails
  loudly. Harness `n8n/tests/test_intake_webhook.js` red first (12 failures) → 22/22; all 11 n8n
  harnesses green; `DashboardBookingContractTests.test_the_workflow_01_intake_body_is_accepted`
  posts the exact body and gets 201.
- [x] `T-744`: **A direct booking stores the E.164 phone**: the serializer computed
  `sanitize_phone_e164(phone)` and then overwrote it with the raw string, so `0803-000-1188` was
  stored while every lookup compares `+2348030001188` — the same patient stopped matching
  themselves. Red first (`'0803-000-1188' != '+2348030001188'`), then the overwrite line deleted.
- [x] `T-745`: **A named-but-unknown service is rejected, not swapped**: `resolve_service_or_default`
  used to fall back to the first active service, so a renamed or typo'd service id silently booked
  the wrong treatment, duration and price. It now returns None and both callers answer 400. An
  intake that names NO service still defaults (it is a lead for reception). Two tests red first,
  then green.
- [x] `T-746`: **The seed ships clean**: the live Telegram bot token is gone from
  `seed_clinic.py` (env `TELEGRAM_BOT_TOKEN` only, written when provided); the duplicate
  `sarah@cedarcare.ng` / `admin@cedarcare.ng` identities are removed from the roster and deleted
  when an older seed left them behind; staff passwords and PINs are random per account and
  printed exactly once at seed time, with the shared demo set only under `SEED_DEMO_PASSWORDS=1`.
  Red proven by stashing the fix (the token itself appeared in the failure message). The token in
  git history is still leaked — revoke it with BotFather; code cannot do that.
  **Closed 2026-11-20:** the leak was revoked in BotFather; the original and the intermediate token
  both answer 401, and the live token now exists only in the environment and clinic settings.
- [x] `T-747`: **The clinic's rules follow the booking, not just the slot generator**: a direct
  calendar pick or walk-in used to bypass every rule the availability engine enforces — it could
  land at 03:00, on a Sunday, inside lunch, in the past, on a blocked date or past the daily cap
  (`hold_service.acquire_slot` checked only active / leave / overlap). New
  `services/slot_rules.py` exposes ONE `validate_clinic_slot` that mirrors the generator exactly;
  `acquire_slot` calls it and the 409 carries a named code (`SLOT_IN_PAST`, `CLINIC_CLOSED`,
  `DOCTOR_OFF_DUTY`, `OUTSIDE_SHIFT`, `LUNCH_BREAK`, `DATE_BLOCKED`, `EMERGENCY_RESERVE_ONLY`,
  `TOO_SOON`, `DAILY_CAP_REACHED`) plus a sentence reception can read out. Deliberate exemptions:
  a walk-in skips the notice window (the patient is at the desk); an emergency may book inside an
  `emergency_reserve`; holds count against the cap. 14 tests written red first (11 violations
  accepted), then 14/14.
- [x] `T-748`: **A reschedule is held to the same standard as a fresh booking**: the view already
  re-checked leave and overlap but accepted any time of day, so a visit could be moved into lunch,
  before the shift, or into the past. It now calls the same `validate_clinic_slot`, with
  `exclude_appointment_id` so a move never counts against its own daily cap. 4 tests red first,
  then 6/6.
- [x] `T-749`: **An appointment is a state machine, not a free text field**: the status endpoint
  accepted any listed value, so `completed -> arrived`, `cancelled -> confirmed` and
  `no_show -> confirmed` all succeeded and were audited. `Appointment.STATUS_TRANSITIONS` on the
  model now defines the only legal edges; anything else answers 409 `INVALID_TRANSITION` with the
  current status, and completed / cancelled / no_show / hold_expired are terminal. The ghost
  `rescheduled` value (never a model status) is refused. Internal writers (sweeper, Telegram,
  patient replies, slot selection) set status directly and are unaffected by design. 5 tests red
  first, then 8/8.
- [x] `T-750`: **Dispatch re-checks the slots reception picked**: the explicit-slot branch created
  offer rows straight from the request payload, so a patient could be offered a slot taken seconds
  earlier. Every pick is now validated under the doctor's row lock (rules + overlap, with expired
  holds purged first — a dead hold must not block dispatch); invalid picks are skipped with a named
  reason in `skipped_slots`, and if nothing survives the answer is 409 `ALL_SLOTS_INVALID` with the
  request untouched. 3 tests red first, then 4/4.

  Wave 2 also hardened the fixtures the new rules exposed: bookings built from `now + N hours`
  floated with the wall clock and could land at 03:00 on a Saturday, five test doctors were created
  with **no working days** (off duty every day — silently unbookable before, loudly refused now),
  and one stranded-patient booking sat inside lunch. A shared `next_legal_slot()` helper now gives
  every fixture a deterministic legal weekday. Full suite **422/422 OK**.
- [x] `T-751`: **One clock — the clinic's** (owner requirement, step 3.1): every date and hour on the
  site came from the visitor's computer (`new Date()`, `getHours()`, local midnight), so a wrong
  laptop clock or a foreign timezone could shift the schedule or mark the wrong day "today". New
  `services/clinicTimeService.js` (logic layer, no JSX): `now()` is server-synced from
  `GET /api/v1/health/` (which now publishes `server_time` + `timezone`, red-first Django test), and
  every day key, hour label, midnight anchor and date/hour string conversion runs in Africa/Lagos
  through the world-clock formatter. The whole calendar day engine, the walk-in anchors, the visits
  timers and the queue aging read it. Harness `test_clinic_time.js` red first (13/13), then 25/25 —
  including the proof matrix: the service EXECUTED on fake computers set to **New York and Tokyo**
  still answers `10:30 AM` / `2026-11-24` in Lagos time, and a laptop running **2 hours slow is
  corrected** by the server clock. Owner acceptance: set the laptop clock wrong — the site doesn't move.
- [x] `T-752`: **An empty backend means an empty screen** (review finding 9, step 3.2): every sync
  bailed on an empty answer, leaving seeded rows on screen forever. A successful empty answer now
  replaces the queue, the calendar blocks/leave periods and the settings service list; a FAILED
  fetch still keeps the screen (network down ≠ empty clinic). Harness `test_truthful_screens.js`
  6 red → 8/8.
- [x] `T-753`: **The Live Visits board reads real data** (review finding 8, step 3.3): the store had
  no fetch at all — `fetchTodayAppointments` was defined and never called; the board always showed
  seeded rows. New `syncFromBackend` maps by status (`arrived → waiting`, `in_consultation`,
  `completed`; `confirmed/held → expected today`; cancelled/no-show absent), runs on mount and
  every 60s, and the hook prefers the row's own backend doctor/service names. Harness
  `test_visits_sync.js` red 4 → 12/12; live check against the dev DB showed Mariam waiting, Ibrahim
  in consultation, Ngozi completed — the real rows, real names.
- [x] `T-754`: **The calendar shows the appointment's own data** (review Batch 3 High, step 3.4):
  the details modal invented its times (`Date.now()`), guessed the service from label text, read a
  phone key the grid never filled and defaulted the doctor to `doc-bello`; the remote mapping gave
  every block `svc-dental` and matched doctors by NAME SUBSTRING, so a fourth doctor landed nowhere
  and every unknown doctor showed Bello's fake week (`DOCTOR_META['doc-bello']` fallback). Now: the
  modal gets the row's real start/end/phone/service/doctor; blocks and lane columns carry the
  backend UUIDs and real names; the roster is replaced from the schedule response. Harness
  `test_calendar_truth.js` red 11 → 11/11.
- [x] `T-755`: **No ghost rows** (review Batch 3 High, step 3.5): every write path committed a
  fake row, toasted success, published it to every store and only THEN called the API
  (`console.warn` on failure). Live mode now asks the backend FIRST and commits the row IT created
  (real appointment code, real times); a refusal answers with the server's own sentence — Wave 2's
  409s are finally visible — and leaves the screen untouched. Covers queue confirm, calendar
  walk-in, staff add. The optimistic path survives only for pitch-simulator rows. Harness
  `test_no_ghosts.js` red 10 → 10/10.
- [x] `T-756`: **The staff screen tells the truth, and secrets leave the browser** (review Batch 3
  High, step 3.6): role changes were UI-only (backend ignored `role`), the duty select called
  nothing, the modal held and could REVEAL the current password and PIN, the success toast PRINTED
  the PIN, the lock screen PRINTED the PIN, and `createStaff` sent shift fields the backend never
  read. Fixed on both sides: `AdminStaffDetailView` persists `role` (invalid → 400 `INVALID_ROLE`,
  red-first, 2/2), the store maps the display label to a real backend role and drives the doctor
  duty endpoint, resets await the backend, live rows never hold a PIN or password, and both PIN
  prints are gone. Harness `test_staff_truth.js` red 10 → 11/11.
- [x] `T-757`: **Option B — the API is the only source of clinic rows** (owner decision, step 3.7):
  the in-browser demo seeds are DELETED (queue, calendar, visits, staff roster, settings service
  menu, the fake default receptionist, the hardcoded rail badges, the fake workload floors, the
  hardcoded clinic brand). The pitch look comes from `seed_clinic` on the database; the pitch
  SIMULATOR keeps its own private dataset. Two traps handled: every persisted store got
  `version: 2` + a one-time migration so old localStorage cannot resurrect the seeds (the staff
  migration also wipes the demo passwords/PINs that were persisted), and `resetToDemoDefaults` is
  now an honest CLEAR everywhere. The staff directory hook replaces the roster on an empty answer
  too. Harness `test_no_demo_seeds.js` red 15 → 15/15.
- [x] `T-758`: **The API base never guesses in production** (review finding 3, step 3.8): the
  frontend silently fell back to the page's own origin (and kept a dead constant pointing at
  someone else's Render server). A production build without `VITE_API_URL`/`VITE_API_BASE_URL` now
  refuses to start with one clear instruction; localhost/LAN development keeps its convenient
  default. Checks in `test_truthful_screens.js` (X1/X2), red first.

  Wave 3 gates: 8 frontend harnesses **109/109** (`test_booking_payloads` 15, `test_calendar_truth`
  11, `test_clinic_time` 25, `test_no_demo_seeds` 15, `test_no_ghosts` 10, `test_staff_truth` 11,
  `test_truthful_screens` 10, `test_visits_sync` 12), `npm run build` clean, Django suite
  **425/425 OK** (422 + 1 health-clock + 2 role-patch). Live browser proof against the running dev
  backend: logged in, zero console errors on queue / live-visits / calendar; the rail showed the
  REAL clinic name + address and the real signed-in session; the queue showed the 4 real seeded
  requests; the board showed today's real lanes; the calendar showed the real roster (Bello,
  Okafor, Babawo) with real visit counts. One real crash found by the smoke test and fixed on the
  spot: LeftRail read the now-removed fake staff default without a guard.
- [x] `T-759`: **The 30-day session exists** (review finding 11, step 4.1): login always returned a
  30-day refresh token in its body (and set an HttpOnly cookie), but nothing could redeem it and
  the frontend threw it away — staff were ejected after 60 minutes and retyped their password every
  hour. Owner decision: the STORED refresh token. New `POST /api/v1/auth/refresh/` (body token
  primary, cookie fallback, 401 on malformed/unknown/deactivated — the T-303 kill-switch holds on
  this path), red-first 4/4; the store keeps `cbs_refresh_token`, a 401 silently renews ONCE and
  retries, boot renews for returning staff, logout/eject clears it. Frontend harness
  `test_session_flow.js` 5 red → 7/7. Live: login → refresh → the new access token authenticates
  `/auth/me/`; a garbage token answers 401.
- [x] `T-760`: **`telegram_chat_id` is a chat id, not a phone** (review finding 20, step 4.2): the
  reminders feed handed the workflow the patient's PHONE NUMBER in the `telegram_chat_id` field, so
  every Telegram reminder sent to "+234..." could only fail. It now reads the real chat id from the
  request's `telegram_chat_id:<id>` marker, or answers `None` — honestly unreachable, never a phone
  posing as a chat id. 3 tests red first, then 3/3.
- [x] `T-761`: **"Ask for info" either delivers or tells the truth** (review finding 19, step 4.3):
  the view answered `"status": "dispatched"` and audited `PATIENT_INQUIRY_DISPATCHED` while sending
  nothing. A Telegram booking now gets a REAL send through TelegramService, logged as an
  InteractionLog row; a booking with no reachable channel answers `recorded_only` with the truth and
  audits `PATIENT_INQUIRY_RECORDED`; a failed send answers `send_failed` and logs the failure. 3
  tests red first, then 3/3; the old T-307 test that pinned the lie was corrected.
- [x] `T-762`: **One reply engine on every channel** (review finding 21, step 4.4): a plain TEXT on
  Telegram ("Reply 1") got the welcome menu while the same words on SMS selected the slot — two
  parallel inbound paths with different idempotency keys. Telegram texts now route through the SAME
  `handle_patient_reply` engine (chat id → request via the marker, inbound InteractionLog row as the
  idempotency claim, `tgmsg-<message_id>`), and the engine's answer is delivered back on Telegram;
  unknown chats still get the welcome menu. The shared grammar also accepts "Reply 1, 2, or 3" —
  the exact words the dispatch copy teaches patients, on both channels. 3 tests red first, then 3/3
  (a provider retry answers `duplicate_ignored`, the same contract as SMS/WhatsApp). The dead
  `BookingRequest.custom_config` read (finding 26) was removed in the same step; the CLINIC-level
  `custom_config` remains the real source for the n8n dispatch URL.

  Wave 4 gates: frontend harnesses **116/116** across 9 files (the Wave 3 eight plus
  `test_session_flow` 7), `npm run build` clean, Django suite **438/438 OK**. The first full run
  caught two real mistakes in the wave itself: the dead-branch cleanup left a later `custom_cfg`
  reference dangling (fixed by restoring the CLINIC-level config — the actual source), and two
  slot-hold security tests still booked "+7 days", which landed on a Saturday and was correctly
  refused by the Wave 2 rules (anchored to the shared legal-slot helper). Both fixed before the
  green run.
- [x] `T-763`: **"Back on duty" cleans up its own row only** (review finding 15, step 5.1): the
  switch opened an open-ended leave row when a doctor went off duty and deleted EVERY row with
  `end_date IS NULL` on return — including a legitimate "leave until further notice", silently
  cutting a real absence short. It now removes only the row carrying its own reason marker; dated
  plans were never touched. 3 tests red first, then 3/3.
- [x] `T-764`: **A used service cannot be deleted, and says so** (review finding 16, step 5.2):
  `?permanent=true` raised `ProtectedError` from the Appointment FK and the client saw a raw 500.
  Now 409 `SERVICE_IN_USE` with the appointment count and the honest alternative (deactivate); an
  unused service still deletes. 2 tests red first (the error was the proof), then 2/2.
- [x] `T-765`: **Role labels come from the data, not the name** (review finding 17, step 5.3):
  `get_role_label` turned any "sarah" into "Lead Receptionist" and `get_shift` guessed hours from
  emails, so a NEW receptionist called Sarah inherited someone else's title and shift. The API now
  returns the real role display and the stored shift (empty when unset). 2 tests red first, then
  2/2; the old login-payload test that pinned the heuristic was corrected.
- [x] `T-766`: **Export → import keeps the secrets** (review finding 22, step 5.4): a receptionist's
  export masks every sensitive custom_config value; the importer wrote the payload back verbatim,
  so a round-trip replaced the real bot token with the mask. The importer now recognises the shared
  sentinel and keeps the CURRENT value (a genuinely new value is still written). 2 tests red first
  (one reproduced the real receptionist-export → admin-import path), then 2/2.
- [x] `T-767`: **The attendance CSV is one query, not four per doctor** (review finding 23, step
  5.5): a single aggregate replaces the per-doctor count loop. The test compares the query count
  for one doctor against four — 6 vs 6 now, it was 6 vs 18 — and pins the CSV numbers. 2 tests red
  first, then 2/2.
- [x] `T-768`: **One API mount** (review finding 24, step 5.6): every endpoint was served at
  `/api/v1/` AND `/api/`, hiding URL mistakes. The bare mount is gone (verified first that nothing
  in the app, the n8n workflows or the tests used it); `/api/health/` now answers 404 while
  `/api/v1/health/` works. 2 tests red first, then 2/2.
- [x] `T-769`: **The low findings, honestly** (review `Low` list, step 5.7): (a) the Telegram
  arrival confirmation said "See you tomorrow" for a visit next week — it now names the real day and
  time; (b) `find_slot_conflict` looked back a hardcoded 60 minutes, so a prior service with a
  120-minute buffer was never fetched and the overlap went undetected — the lookback now uses the
  real maximum buffer; (c) `Doctor.working_days` defaulted to `[]`, making a doctor created without
  days silently never bookable — the default is now Mon–Fri (migration
  `0008_doctor_working_days_default`); (d) the dispatch message hardcoded "Cedarcare Specialist
  Clinic" instead of the configured clinic name; (e) the Telegram intake FABRICATED a dialable
  `+23480<chat-id tail>` phone for a patient who never shared one — a real stranger's line in the
  worst case — it now stores no phone, and the channel availability already treats a phoneless
  booking as Telegram-only; (f) the dead `_handle_service_booking` handler (the other place that
  fabricated a phone) was deleted; (g) unused analytics imports removed; (h) `unlockPin` no longer
  sends an `email` the view ignores (the PIN unlocks the session's own account). 4 red-first tests
  for (a)–(d), then 4/4; the rest are verified by the affected suites.
- [x] `T-770`: **The documentation matches the system** (review Batch 5, step 5.8): TEST.md's
  summary table claimed 4+4+2+2+83+2+8+8+5+21+4 tests and "100% live E2E" — it now states the REAL
  current counts (Django 438, frontend harnesses 116, 11 n8n files), and marks the Playwright spec
  honestly as runnable but not part of an automated run, with Postgres/MySQL unverified. The n8n
  build sheet's base URL now matches `.env.example` (includes `/api/v1`, the canonical contract the
  workflows were built against). `frontend/.env.example` no longer claims a Vite proxy that does
  not exist. PROGRESS's historical phase entry gained honest notes: the "all interactions execute
  live" claim only became literally true with Wave 3 / Option B, and its 83/83 + 8/8 numbers are
  marked historical.

  Wave 5 gates: frontend harnesses **116/116**, `npm run build` clean, all **11** n8n harnesses
  green, Django suite **455/455 OK**. One self-inflicted breakage caught and fixed during the wave:
  a no-op edit joined two model field lines (the `lunch_break_start` definition was swallowed by a
  comment), which the suite exposed immediately as a NOT NULL failure.
- [x] `T-771`: **The public booking page has data without a login** (zero-partner route, step 1):
  every catalogue endpoint requires a staff token, so a patient could not even see the service
  list. New `GET /api/v1/public/booking-info/` (open) returns the clinic name, the REAL
  `offer_expiry_minutes` and its wording, opening hours, active services **without prices**, active
  doctors, and the bot username. Deliberately narrow — the test asserts no `price`, no secret and
  no inactive rows. 5 tests red first (404), then 5/5.
- [x] `T-772`: **Every request gets its own Telegram link token** (step 2): the request code
  (`REQ-2026-0042`) is sequential and guessable, so it can never bind a chat to a booking. New
  `BookingRequest.telegram_link_token` (random, unique — migration `0009`), and the public 201 now
  carries `telegram_link: https://t.me/<bot>?start=<token>`. The token is asserted absent from the
  staff queue payload. 3 tests red first (`KeyError: telegram_link`), then 3/3.
- [x] `T-773`: **`/start <token>` is the only way in** (step 3): Telegram now handles the handoff
  before the reply engine. Valid + unlinked → writes the `telegram_chat_id:<id>` marker that
  dispatch already reads, audits `TELEGRAM_LINKED`, and confirms with the request code. The same
  chat twice is idempotent; a **second chat is refused** (a forwarded link cannot hijack another
  patient's booking); an unknown token is refused; a closed request (`converted`/`rejected`/
  `offer_expired`) is refused with the truth; `/start` with no token keeps the existing welcome
  menu. 6 tests red first (every case returned `welcomed`), then 6/6.
- [x] `T-774`: **The page is the real front door, not a three-field stub** (steps 4-5): new
  `/book` route, **outside** the authenticated `Shell`, with the full intake the backend has always
  accepted — service, optional preferred doctor, full name, phone, optional DOB, gender, emergency
  flag with a "call 112" warning, preferred date range, preferred window and a reason-for-visit
  note. Owner decisions recorded: **no email** (nothing sends email yet) and **DOB optional**.
  Logic lives in `bookingIntakePayload.js` (pure) + `usePublicBooking.js`; the view is design only.
  The harness executes the payload builder: empty DOB becomes `null`, empty doctor/dates are
  omitted, the honeypot is always present, no price and no email ever leave the browser. 17 red →
  **23/23**.
- [x] `T-775`: **Reception sees what the form asked for** (step 5): `patient_notes` was stored and
  mapped to `symptoms` but rendered nowhere, so the "reason for your visit" we now collect would
  have vanished. `useTriageQueue` passes it into the review model and `ReviewModal` shows a
  "Patient's note (intake)" block — labelled patient-provided, never as a clinical note.

  Zero-partner gates: frontend harnesses **139/139** across **10** files (the Wave 5 nine plus
  `test_public_booking` 23), `npm run build` clean, Django suite **469/469 OK**. Live proof against
  the dev server: **21/21** HTTP+DB checks (open info → 201 with link → `/start` bound → request in
  the reception queue → audit row → every proof row deleted), plus the whole flow driven in the
  browser (`/book` → service → details → when → submit): `REQ-2026-0007` issued, the Telegram
  button and the phone fallback rendered, **zero console errors**, proof row deleted. The browser
  pass also found one real accessibility gap — the date and gender controls were not exposed under
  their labels — fixed with explicit `aria-label`s before the green run.
- [x] `T-776`: **"The doctor is back" actually works** (leave lifecycle, step 1): after an emergency
  plan, the dated leave row survived the duty switch (which deliberately removes only its own row),
  `sync_leave_flag` re-derived "on leave", and the doctor stayed unbookable while the screen said
  "on duty" — verified before the fix: `is_on_leave = True` after "back on duty". New
  `POST /clinic/doctors/{id}/end-leave/` removes **today only** from every leave that covers it: a
  leave that started earlier keeps its past days (end → yesterday), a leave that starts today keeps
  its remaining future days (start → tomorrow), a one-day leave goes. Moved patients **stay** with
  their colleague — the move was communicated; ending the leave only makes the doctor bookable
  again. The response carries the doctor's real duty flag. 7 tests red first (404), then 7/7.
  The frontend `restoreDoctorDuty` no longer flips the flag locally: it calls the endpoint, reads
  `doctor.is_on_leave` from the answer, uses the server's sentence in the toast, and on failure
  shows the error instead of an optimistic "on duty". `test_leave_lifecycle.js` 5 red → 14/14.
- [x] `T-777`: **Planned leave has its own record** (step 2): leave could only be created as a side
  effect of an emergency plan or the off-duty switch, and could never be listed, edited or deleted —
  the duty view's comment even pointed at a "leave planner" that did not exist. New
  `GET/POST /clinic/doctors/{id}/leaves/` and `PATCH/DELETE /clinic/doctors/{id}/leaves/{leave_id}/`,
  plus a compact planner modal opened from the doctor header ("Plan leave"). The honest rule: a
  plain leave is only for windows with **no bookings** — if patients are already booked inside it,
  Django answers 409 `LEAVE_OVERLAPS_BOOKINGS` with the count and points at the plan, because a
  silent leave would strand them with nobody told. An overlapping period is refused by name
  (`LEAVE_OVERLAPS_EXISTING`). The modal renders Django's sentence; it never guesses. 8 tests red
  first, then 8/8.
- [x] `T-778`: **The patient is told the right reason** (step 3): every disruption notice opened with
  "due to a sudden emergency", even for annual leave recorded weeks ahead. The cockpit now asks
  **Sudden absence** or **Planned leave**, the store sends `kind` with the plan, and Django writes
  "because of planned leave" — with the claim summary matching. The default stays an emergency. 2
  tests red first, then 2/2; 2 more harness checks.

  Leave-lifecycle gates: 11 frontend harnesses **153/153**, `npm run build` clean, Django suite
  **486/486 OK**. Live proof against the dev server: **21/21** checks — a quiet future window is
  recorded, the duplicate is refused by name, a window with a booking is refused with the count and
  the plan suggestion, a `planned` plan moves the patient and says "planned leave" (never "sudden
  emergency"), `end-leave` restores duty while the patient stays with the colleague, and the future
  leave lists and deletes. Every proof row was deleted.
- [x] `T-779`: **The moved patient is finally told — on Telegram** (step 4): disruption notices were queued
  for SMS and WhatsApp only, so with both providers switched off a moved patient was never told. The
  plan now queues a **third** notice when the appointment's booking request carries a
  `telegram_chat_id` marker, with the same claim-ref discipline (one per placement, a "Correction:"
  when a delivered placement changes, stale undelivered rows expired). Django sends this leg itself —
  the bot token lives here, like the slot card — and records the real outcome on the InteractionLog
  row: `sent` or `failed`. A `simulated` answer (no bot token) is a **failed row with the reason**,
  never a quiet success. n8n still receives only the provider legs. The banner reports the real
  counts (`telegram_sent_count` / `telegram_failed_count`). 5 tests red first, then 5/5; 2 harness
  checks.

  Telegram-leg gates: 11 frontend harnesses **155/155**, `npm run build` clean, Django suite
  **491/491 OK**. Live on this machine (no bot token): **17/17** checks — the plan moves the patient,
  queues exactly one Telegram notice, reports `queued 1 / sent 0 / failed 1`, writes a `failed`
  InteractionLog row whose reason reads "Telegram is not configured (no bot token)", keeps the two
  provider notices separate, and the response no longer carries raw chat ids. The success path
  (`sent` + idempotency) is pinned by the unit tests with a mocked Telegram call, because it needs
  the real token.
- [x] `T-780`: **One request, one tab** (queue correction): a request whose newest delivery outcome is a
  failure is `attention_open` on the backend, but the tab buckets did not exclude each other — so a
  failed dispatch appeared in **New Requests** *and* Needs Attention, and "New" stopped meaning
  "never dispatched". `new` and `rerequested` now exclude `attentionOpen`; a successful resend clears
  the flag on the backend, so the request walks back to "New Requests" by itself. New harness
  `test_queue_tabs.js`, 5 checks, red first.

  Queue gates: 12 frontend harnesses **160/160**, `npm run build` clean.
- [x] `T-781`: **The follow-up message is typed, or nothing is sent** (owner rule B, step 1–4): the
  recall engine was active but three things were wrong. It fired at the first hourly sweep after
  midnight (date only), the doctor's instruction could never reach the patient (the clinical note is
  deliberately private), and the pop-up promised a "feedback survey" that nothing implemented. Worse,
  the pop-up's chosen date was thrown away — the store always guessed "+14 days".

  Now: `FollowUpTask.patient_message` (empty by default) and `send_at` (default 09:00, migration
  `0010`). **An empty message sends nothing** — the recall stays a private clinic note — and the
  sweep only sends once the date AND time have passed, in clinic time. The pop-up has a
  "Message for the patient" box that starts empty, a "Send at" time, the note explicitly labelled
  private, the fake survey removed, and the chosen date is the one that is saved. The banner and the
  toast say plainly when nothing will be sent. 6 tests red first, then 6/6; `test_follow_up.js`
  11 checks.

  Follow-up gates: 13 frontend harnesses **171/171**, `npm run build` clean, Django suite
  **497/497 OK**. Live: **12/12** — a typed message due in the past is emitted verbatim on the
  mirrored channel and marked sent once; an empty message and a future time emit nothing and write
  no claim; the clinical note never appears in the outgoing text; proof rows deleted and the reminder
  flags restored.
- [x] `T-782`: **Every recall is visible, and can be stopped** (recalls list, steps 1–3): once a recall
  was saved it vanished — only the Django admin could see it. New `GET /api/v1/follow-ups/` returns
  every recall with counts for **upcoming / sent / done / cancelled**, searchable by patient, phone or
  appointment code, and deliberately **without the clinical note** (front-desk payload). New
  `PATCH /api/v1/follow-ups/{id}/` cancels (kept on record as `cancelled_at`/`cancelled_by`, never
  sent), marks done, or edits the date, time and message — **only before it is sent**: a sent recall
  answers `409 ALREADY_SENT`, a cancelled one `409 CANCELLED`. New `/recalls` page in the left rail
  with four groups, inline edit, and honest "Note only — no message will be sent" rows. 9 tests red
  first, then 9/9; `test_recalls.js` 13 checks.

  Recalls gates: 14 frontend harnesses **184/184**, `npm run build` clean, Django suite **506/506 OK**.
  Live: **19/19** — two recalls created and listed, search finds exactly them, cancel stays visible
  and never sends, an edit changes the words the sweep sends, mark-done silences it, and a sent
  recall refuses further edits. Every proof row deleted; reminder flags restored.
- [x] `T-783`: **One clear place for each job** (UI consolidation, warm light theme): the dashboard
  repeated page titles, staff identity and a second today-schedule list. Owner approved the merge.
  Pinned by `frontend/tests/test_impeccable_ui.js` (13 checks):
  - Recalls is a tab inside **Visits & Recalls**; the rail has one item, `/recalls` opens that tab.
  - **Clinic Settings** is three tabs (Clinic & Hours / Services & Rules / System & Backup) and the
    four top KPI boxes are gone.
  - **Staff & Reports** is two tabs (Team Roster / Reports & CSV) and the two static security boxes
    are gone.
  - **Requests Queue** keeps four request tabs; the duplicate "Today's Schedule" tab, list, detail
    modal and CSS are removed.
  - **Schedule Grid** has no fake "Abuja, NG" bar and no fake "Sarah Aliyu" menu; specialty filters
    come from the doctors on the selected day and compare exactly. The calendar store now reads the
    `specialty` key the schedule API actually sends (it read `doctor_specialty`, so every doctor fell
    back to "General Practice" and the filter was a no-op).
  - **LeftRail** owns the single staff identity card and Sign Out; **Header** keeps the page label,
    status, clock and Lock.
  - No `#0c1a30` navy or `#38bdf8` sky-blue remains in the redesigned views; headings use the fixed
    five-step scale in `views.css`.

  Gates: 15 frontend harnesses **197/197**, `npm run build` clean (index bundle 372.4 kB → 360.0 kB),
  Django **506/506 OK**. Browser proof: all five pages and every tab render with zero console errors
  and zero horizontal overflow at desktop width; the Schedule Grid showed the three real doctors with
  their real specialties, and choosing "Lead Dental Surgeon" left only Dr. Bello Ibrahim.
- [x] `T-784`: **Schedule Grid tells the truth** (real week, real visits, no demo doctor): the grid
  still read a hardcoded `DOCTOR_META` table of invented patients, rooms and shifts, so real doctors
  showed a blank suite/shift; the **7-Day Overview** always said **Oct 26–31**, showed **0 visits**,
  and clicked into **2026-10-26**; an empty roster produced three demo doctors; the month calendar
  highlighted a made-up list of busy days. Pinned by `test_impeccable_ui.js` (24 checks) and
  `test_calendar_truth.js` (12 checks):
  - `DOCTOR_META` is deleted; no invented patient, room or shift remains.
  - An empty roster shows "No doctors on the roster yet" instead of demo doctors.
  - The 7-Day Overview is Monday–Sunday of the **real clinic week**, dated from the clinic clock, with
    each card counting the store blocks for that day; empty days say "No visits booked"; "Switch to …"
    opens that real date.
  - Doctor cards count real visits in the visible week and show the doctor's real shift
    (`09:00 – 17:00 WAT` from the API).
  - One `toAgendaRow` helper feeds the day list and the week cards; rows sort by the real start
    timestamp (the old label compare put "01:30 PM" before "09:00 AM").
  - The month calendar marks only days with a real booking for the selected doctor and reads the
    selected day in clinic time.
  - "Clinic Closed on Sundays" appears only when nothing is booked; a real Sunday visit is shown.

  Gates: 15 frontend harnesses **209/209**, `npm run build` clean (CalendarView chunk 86.0 kB →
  77.5 kB), Django **506/506 OK**. Browser proof: week cards read Nov 16–22 with 3/1/2 visits per
  doctor; Dr. Bello's Sunday card listed his 3 real patients; "Switch to Sunday" opened
  Sunday, Nov 22 with the same 3 rows in time order; zero console errors, zero horizontal overflow.
- [x] `T-785`: **The lunch break is a real setting** (Settings saves it, the grid obeys it): the
  Settings lunch inputs edited values that never reached the database — the save nested them under
  `schedule_engine`, which `ClinicSettingSerializer` silently drops. Verified live before the fix:
  PATCH answered **200** and lunch stayed **13:00–14:00**. Meanwhile the booking engine protected
  13:00–14:00 while the Schedule Grid drew a hardcoded **12:00–13:00** — three places, three
  answers. Pinned by `test_settings_truth.js` (10 checks) and two tests in
  `Phase3ClinicSettingsTests`:
  - Save sends `lunch_break_start`, `lunch_break_end` and `working_days` as real fields; load
    restores them (Django's `HH:MM:SS` normalised to `HH:MM` for the time inputs).
  - **One** clinic-wide "Clinic hours" + "Daily lunch break" control. The day rows show the shared
    hours and net shift; only open/closed is per day, because the database stores one schedule.
    The per-day lunch inputs (values that were never saved) are deleted.
  - `GET /calendar/schedule/` publishes a `clinic` block (lunch, open/close, working days). The
    calendar store keeps it on **both** sync paths — empty roster and real roster.
  - The grid draws the saved window at its real clock position, interleaved with the day's
    appointments; the slot grid marks the same window.
  - No break (missing, or start = end) draws nothing. Sunday draws no lunch card.
  - Test-helper fix: `_last_weekday()` started at today, so "today at 10:00" was still in the
    future in morning runs and `test_a_past_slot_is_refused` failed by the clock, not by a defect.

  Two real defects were caught by the live browser pass and pinned (L9, L10): only the
  empty-roster branch stored the lunch (a real roster drew no break at all), and a zero-length
  break still drew "12:15 PM until 12:15 PM".

  Gates: 16 frontend harnesses **219/219**, `npm run build` clean, Django **508/508 OK**.
  Browser proof: saved 12:15–12:45 → the database read 12:15/12:45; the grid showed
  "12:15 PM until 12:45 PM" between the 09:30 AM and 02:00 PM visits; a zero-length break drew no
  card; Sunday drew none; Settings reloaded with 12:15–12:45, 9.5 hrs net shift and 57.0h/week;
  zero console errors, no horizontal overflow.
- [x] `T-786`: **Emergency reserve slots are real rows** (API + Settings list + grid cards): the
  grid drew "1 Emergency Reserve" at a hardcoded 01:30 PM whatever the clinic configured. The rows
  live in `AvailabilityRule` (`emergency_reserve`) and the booking engine already obeys them, but
  nothing let staff see, add or remove them. Pinned by `test_reserve_slots.js` (10 checks) and
  `ReserveSlotsTests` (13 Django tests, written red-first: 9 failures + 4 errors before the routes
  existed):
  - `GET/POST /clinic/reserve-slots/` and `DELETE /clinic/reserve-slots/{id}/`. GET is staff,
    POST/DELETE admin. POST accepts `date` + `start_time` + `end_time` (+ optional `doctor_id`,
    `reason`); the clinic-aware datetimes are built server-side.
  - Refusals: invalid date/time/window, outside clinic hours, unknown doctor → 400; a booked
    patient in the window → 409 `RESERVE_OVERLAPS_BOOKING`; an identical row → 409
    `DUPLICATE_RESERVE`. Create/delete write an `AuditLog` row.
  - `GET /calendar/schedule/` publishes `reserve_slots`; the calendar store keeps them and the
    grid draws each as a card at its real time, interleaved with appointments and lunch. The
    metric strip counts the real rows for the selected day/doctor (clinic-wide rows apply to all).
  - Settings → Clinic & Hours gains a **Reserve Slots** manager: list, add form (date, start, end,
    optional doctor, reason) and per-row remove. All writes go through the API; refusals surface
    the server's own sentence.
  - The hardcoded 01:30 PM card and the fixed "1" count are deleted; the Sunday-closed panel now
    keys off the whole day timeline so a real Sunday reserve is shown too.

  Gates: 17 frontend harnesses **229/229**, `npm run build` clean, Django **521/521 OK**.
  Browser proof: the panel listed the real rows; adding 16:00–16:30 via the form toasted
  "Emergency reserve slot protected" and appeared in the list and the grid; a 15:00 attempt was
  refused with the server's "That window already holds a booked patient."; the grid metric read
  the real count (2 with the proof row, 1 after); removing it via the UI toasted "Reserve slot
  removed" and the grid count fell back to 1. Proof row deleted; zero console errors, no overflow.

---

### Suite L: Security Audit Remediation (T-791)

- [x] `T-791a` **F4 - no token in `localStorage`.** The access token now lives in a module
  variable in `frontend/src/services/apiService.js`; the refresh token lives only in the
  HttpOnly `clinic_refresh_token` cookie. Every request sends `credentials: 'include'`,
  `refreshSession()` posts an empty body and lets the server read the cookie, and the SSE
  stream no longer appends `?token=`. `useAuthStore` no longer writes or removes tokens.
  `AUTH_COOKIE_SAMESITE` (default `Lax`) allows a cross-site deploy to use `None` over HTTPS.
  Django test `test_refresh_from_cookie_only_audit_f4`; frontend checks A1/A2/B5-B8 in
  `frontend/tests/test_session_flow.js`.
- [x] `T-791b` **F8 - logout revokes the refresh token.** `StaffLogoutView` stores
  `sha256(refresh)` in Django's cache with TTL = remaining token life; `StaffRefreshView`
  answers 401 `REFRESH_TOKEN_REVOKED`. Test `test_logout_blacklists_refresh_token_audit_f8`
  proves the same token is refused after logout and a fresh login still works.
- [x] `T-791c` **F6 - `CF-Connecting-IP` only from Cloudflare.** `get_client_ip()` checks
  `REMOTE_ADDR` against Cloudflare's published IPv4/IPv6 ranges before trusting the header.
  Tests: trusted from a Cloudflare address, ignored from `192.168.1.1`, ignored when the XFF
  toggle is off.
- [x] `T-791d` **F9 - strict boolean parsing.** `appointments/coercion.py::parse_bool()`
  accepts real booleans, 0/1 and true/false strings; everything else is a 400. Test
  `test_is_active_string_false_does_not_reactivate_audit_f9` covers detail update, toggle
  endpoint, and the "maybe" rejection.
- [x] `T-791e` **F10 - seeder cannot pollute production.** `seed_clinic` uses `get_or_create`
  for the clinic row (dashboard edits survive a restart) and only writes demo requests,
  appointments and follow-ups when `SEED_DEMO_DATA=1` or `--demo` is passed. Tests in
  `SeedClinicProductionSafetyTests` prove owner edits survive and no demo rows appear without
  the flag.
- [x] `T-791f` **Auth endpoints cannot be blocked by a stale cookie.** Login/refresh/logout set
  `authentication_classes = []`, and an empty `clinic_access_token` cookie is treated as
  absent in `CookieJWTAuthentication`.
- [x] `T-791g` **F5 - query-string auth narrowed.** `SSEAuthentication` (query `token`/`ticket`)
  is used only by `EventStreamView`; every other endpoint uses `CookieJWTAuthentication`.
  Test `test_query_param_token_rejected_on_non_sse_endpoints`.

Gates: Django **539/539 OK**, frontend **17 harnesses / 233 checks**, n8n **11/11**,
`npm run build` clean, `makemigrations --check` clean.

---

## 3. Test Execution Log

| Date | Run By | Suite / Test ID | Result | Notes / Logs |
| :--- | :--- | :--- | :--- | :--- |
| 2026-10-15 | Review Sub-Agent | `Suite E / T-401` | **PASSED** | Verified `usePinLock`, `PrivacyLockModal`, numpad click, 3-strike lockout cooldown (60s countdown), `soundService` audio synthesis (chime, error blip, key click), and physical keyboard listener in browser subagent. |
| 2026-10-15 | Review Sub-Agent | `Suite E / T-402, T-403, T-404` | **PASSED** | Verified `TriageQueuePane` 4-tab filtering, `reviewingBy` presence badges, `CandidateSlotCard` live doctor swap and ±15m nudge scrubber, custom slot creation, and Double-Booking Shield collision detection. |
| 2026-10-15 | Review Sub-Agent | `Suite A / T-101, T-102, T-103, T-104` | **PASSED** | Django test runner verified all 11 domain models, StaffUser PIN/password hashing, BookingRequest/Appointment auto-code generation, and live `seed_clinic` execution. |
| 2026-10-15 | Review Sub-Agent | `Suite B / T-201, T-202, T-203, T-204, T-205` | **PASSED** | AvailabilityEngine verified: Shift boundaries, 10m buffer appending, W1-W4 contiguous scoring, emergency reserve slot shielding, and nearest-alternative fallback. |
| 2026-10-15 | Review Sub-Agent | `Suite C / T-206, T-207, T-208, T-209, T-210, T-211` | **PASSED** | `HoldService` atomic lock with `select_for_update()`, `SlotConflictException`, `DisruptionService` doctor leave & colleague reassignment, and `SweepService` batch expiry sweep verified. |
| 2026-10-15 | Brain Agent & Reviewer | `Suite B & C / Reviewer Audit Fixes` | **PASSED** | All 5 reviewer audit findings resolved: Asymmetric buffer check (R-13), Doctor on-leave lock check (R-05), Collision-safe ID retry loop, select_related N+1 query elimination, and colleague shift & working day filtering. 12/12 tests passed in 5.00s. |
| 2026-10-15 | Review Sub-Agent | `Suite E / T-405, T-406` | **PASSED** | Verified `/live-visits` 3-swimlane patient progression (`Waiting Room` ➔ `In Consultation` ➔ `Completed Today`), tabular duration timers, Follow-Up Recall modal (`1-Wk Post-Op`), and `/admin/staff` roster filtering, duty toggles, PIN reset modal, Add Staff modal, and RFC 4180 CSV exports. |
| 2026-10-16 | Frontend Sub-Agent | `Suite E / T-407, T-408` | **PASSED** | Built and verified `useSettingsStore`, `useClinicSettings`, `SettingsView.jsx`, `usePitchSimulator`, `SimulatorView.jsx`, `MobilePhoneFrame`, `TelegramBotChat`, `WebIntakeForm`, `LiveSyncMonitor`. Verified 0 errors with `npm run build` (built in 884ms). |
| 2026-10-16 | Review Sub-Agent | `Suite E / Formal QA Audit & Fixes` | **PASSED** | Independent Browser Subagent QA of `/simulator`, `/queue`, and `/admin/settings`. Verified dynamic island phone bezel, Web/Telegram dual tabs, real-time sync (<466ms), and Web Audio synthesis. Resolved 2 audit issues: REV-01 (dynamic service & time window in `LiveSyncMonitor.jsx`) and REV-02 (doctor selector & clean imports in `WebIntakeForm.jsx`). Frontend production build verified clean (1999 modules, 0 errors, 1.23s). Backend 12/12 unit tests 100% pass. |
| 2026-10-31 | Review Sub-Agent | `Suite D / Phase 3 Backend Verification` | **PASSED** | Django test runner verified all 83 backend test specifications (`python manage.py test appointments`: 83/83 OK in 233.24s). Verified API authentication, slot booking, concurrency locks, Telegram notifications, and SSE streams. |
| 2026-10-31 | Review Sub-Agent | `Playwright E2E Suite / Tests 1-8` | **PASSED** | Full Playwright E2E suite executed via Chrome browser channel on `http://localhost:5173`. Verified 8 complete user journeys across Triage Queue, Candidate Slot Review Modal, Client Pitch Simulator, Master Calendar Grid, Live Clinic Visits 3-swimlane flow & Walk-In admission, Staff Directory & Credentials, Clinic Settings & Web Audio Chimes, and Staff Login Portal security rejection & NDPR notice. 8/8 tests passed in 26.1s. |
| 2026-11-13 | Brain Agent | `Suite G / T-601, T-602, T-603` | **PASSED** | Option B Layers 1-2. `ChannelAvailabilityTests` (8) + `DispatchDeliveryAdvisoryTests` (5) pass. Full suite 167 tests / 166 pass; sole failure is the known pre-existing `Phase5TelegramTests.test_telegram_interactive_service_booking_and_dispatch` (`prompted_date_range` vs `booking_request_created`). Dispatch behaviour unchanged: status 200, offers created, `PATIENT_ALREADY_BOOKED` still first. |
| 2026-11-13 | Brain Agent | `Suite G / T-604` | **PASSED** | Option B Layer 3 (dashboard hints). `npm run build` clean; `npm run lint` reports no new warnings. Availability fetch is demo-safe and fails silent (no hints) so no false alarms; post-dispatch `delivery_warning` swaps the success toast for an amber warning; `409 NO_REACHABLE_CHANNEL` rollback path is in place for the flag-gated Layer 4. |
| 2026-11-13 | Brain Agent | `Suite G / T-605` | **PASSED** | Option B Layer 4 (enforcement, default OFF). `DispatchEnforcementTests` (6): flag off still returns 200 + advisory; flag on refuses with `409 NO_REACHABLE_CHANNEL` before any offer is deleted/created (existing offer survives, request stays `awaiting_review`, `offer_expires_at` null); flag on still dispatches when Telegram reaches the patient; partial selection allowed; `PATIENT_ALREADY_BOOKED` precedence preserved. |
| 2026-11-14 | Brain Agent | `Suite H / T-701, T-702` | **PASSED** | Workflow D stages D-1/D-2. Adapter emits one item per active channel (three `IF Want *` nodes removed after a live run routed all items as `sms`); voice leg waits 30s then probes `dispatch-status/`, skipping when the patient already engaged and failing closed on probe error (executions 20–22). |
| 2026-11-14 | Brain Agent | `Suite H / T-703` | **PASSED** | Stage D-3. All three send nodes enabled; `PROVIDER_MOCK=true` now routes to `06_Provider_Simulator` instead of bypassing the sends, so the real HTTP bodies and error path are exercised. Executions 27 (3 sent + logged), 32/36 (`PROVIDER_MOCK_FAIL=true` → failed rows, `delivery_failures: 2`), 39 (normal mode restored). |
| 2026-11-14 | Brain Agent | `Suite H / T-704, T-705, T-706` | **PASSED** | Stage D-4. `InteractionLogAPITests` 19/19 (6 rank-guard + 2 phone-reuse tests). Live callback checks: 401 on no/bad token (query and header), 200 ignored on unknown status, `call.completed` → `answered` (+duration/recording), late `delivered` cannot downgrade, `sms.delivered` → `delivered`, Django 400 → 200 rejected, dead port → 500 retry. Full suite 179 tests / 178 pass; only the known pre-existing Telegram test fails. |
| 2026-11-14 | Brain Agent | `Suite H / T-707` | **PASSED** | Stage D-5. Re-exported `05` (14 nodes), `06` (9) and `07` (10) from the live instance; `git status` shows no diff on any export → frozen 1:1. Validation: `05` valid 0 errors / 1 intentional warning (voice-probe fail-closed), `06` and `07` 0/0. Added `.env.example` and `FLIP_LIVE_RUNBOOK.md`; no application code changed, so the 181-test suite result from D-4 stands (180 pass, 1 known Telegram failure). |
| 2026-11-14 | Brain Agent | `Suite H / T-708` | **PASSED** | Phase 0 (post-review). `05` now 18 nodes: `Verify Dispatch Secret` → `IF Dispatch Authorized` → 401/200 before the graph runs. Live: no header → `401 bad_secret`, wrong header → `401 bad_secret`, correct header → `200` in 225 ms (execution 63) with the SMS leg still logging `mock-sms-REQ-2026-0044`. Django sends `X-Webhook-Secret` via `fire_and_forget_webhook(secret=resolve_webhook_secret())`. `AsyncDispatchWebhookTests` 2/2; full suite 182 tests / 181 pass (only the known pre-existing Telegram failure). |
| 2026-11-14 | Brain Agent | `Suite H / T-709` | **PASSED** | Phase 1. (1.1) Dispatcher logged `wamid.mock-whatsapp-REQ-2026-0043`; Meta `delivered` advanced that row to `delivered`; a `[sent, delivered]` batch left one row at `delivered`; `failed` + 131047 stored `(131047) Message failed to send because more than 24 hours…`; inbound `messages[]` and unknown status both `200 ignored`; flat VoiceBip SMS/voice regressions unchanged. (1.2) Mock dispatch built the 6-param template with 2 quick replies and `to=2348012345678` (no `+`); Node harness 27/27; live + fake creds + no template → `skip / whatsapp_template_not_configured`, empty url/body, send node never ran. (1.3) `GET ?hub.mode=subscribe` + correct token → `200 1158201444`; wrong token → `403 bad_verify_token`; no `hub.mode` → `401`; POST meta/flat still `200`. Restored `PROVIDER_MOCK=true`; all three workflows `valid: true`; probes deleted. |
| 2026-11-14 | Brain Agent | `Suite H / T-710` | **PASSED** | Phase 2. Django first (test-first): `InteractionLogAPITests` 22/22 (phoneless queued row 201 + link required + later event advances the row and fills the phone; `sent` without phone still 400), `ChannelAvailabilityTests` 10/10 (phoneless → sms/voice/whatsapp-via-provider unreachable with "No phone number on file", `via: "telegram"` survives). n8n: adapter `missing_phone` guard (harness 38/38, incl. precedence over `provider_not_configured`); `Log Skipped Channel` + `Log Voice Probe Failure` added — `05` now 20 nodes, **0 errors / 0 warnings**. Live: phoneless dispatch → 3 queued rows; evening dispatch → queued `outside_call_window` row; live-mode no creds → `provider_not_configured` row; fake creds + no template → `whatsapp_template_not_configured` row; dead-port probe → **failed** row "voice call suppressed (fail closed)", `Send Voice Call` never ran; dedupe-window repeat → no rows; normal dispatch → 2 `sent` rows, no queued rows. Two temporary test patches (probe URL, voice window) asserted and restored byte-exact; `06`/`07` re-exported unchanged. Full suite 187 tests / 186 pass (only the known pre-existing Telegram failure). |
| 2026-11-15 | Brain Agent | `Suite I / T-711a–g` | **PASSED** | Phase 2.5 (verified system review, all findings code-checked before fixing; review's stale 05 claims excluded — fixed in Phases 0/1). (a) `RescheduleConflictTests` 9/9 — reschedule/reassign now lock the target doctor, purge expired holds, and conflict-check (overlap+buffer) before saving; 409 leaves the appointment untouched; duration preserved when only start sent; `acquire_slot` refactored onto the shared helper with existing hold tests green. (b) Live login can never fall back to local demo accounts (network error → explicit failure); demo presets demo-mode-only; credentials scrubbed to `.example`/`demo-`; `vite build` clean. (c) PIN unlock requires a staff session on both URL aliases — `Phase3AuthTests` 8/8, `ComprehensiveBackendSyncSpecificationTests` 12/12 incl. the new uniform-401 anonymous probe; frontend unlock is server-gated in live mode (423 cooldown mirrored, 401 → re-login), `'1234'` client fallback removed. (d) render.yaml + backend/Procfile → `--workers 1 --threads 8 --timeout 0` + `$PORT` bind. (e) SSE names aligned to backend canon (`request.reviewing`, `appointment.status_changed`, `request.re_requested`), dead listener removed, `test_sse_event_name_contract_phase25` pins the contract (`Phase3RealtimeWebhookTests` 6/6). (f) apiService duplicate staff-method block deleted, `new_pin` standardized; 'Sarah' presence filter → identity comparison. (g) Telegram conversational-chain test fix — the suite's one red test since Phase 0 now passes. **Full suite 197 tests / 197 pass — first fully green run since Phase 0.** Frontend `npm run build` clean. |
| 2026-11-16 | Brain Agent | `Suite J / T-712a–h` | **PASSED** | Phase 3 hardening complete (3.1–3.8): callback auth by header, dedupe keyed on sends, skip visibility rows, unknown-channel ignore, fill-only patient identity, and the `voice_payload_missing` held-back row. 5 n8n harnesses green (`test_format`, `test_adapter`, `test_lognodes`, `test_callback_auth`, `test_voice_guard`). Full suite **206 tests / 206 pass**, exit 0. |
| 2026-11-16 | Brain Agent | `Suite K / T-713` | **PASSED** | Workflow C / C.1. `PatientReplyWebhookTests` R1–R12 written first: **12 red** (9 failures + 3 errors, all 404). Then step-verified 2 → 7 → 9 → 11 → 12 green: resolver + fail-closed auth, select intent via the shared `select_slot_offer` core (extracted verbatim from `SlotHoldView`; hold tests stayed green), idempotency on `provider_message_id` through the unique `external_ref`, cancel/reschedule parity with Telegram, and one `direction="inbound"` row per accepted message (links + outcome-only summary, never the raw text). **Full suite 218 tests / 218 pass, exit 0.** Live proof on `127.0.0.1:8000` with real rows: 28/28 — held (right dispatched offer, reply names its time), replay → `duplicate_ignored` (one appointment, one row), `9` → `out_of_range`, `cancel` → `cancelled`, `reschedule` → `re_requested` + audit row, free text → `needs_reception`, wrong secret → `401` with no writes, local phone `08090012345` → same patient; all proof rows deleted and verified gone. |
| 2026-11-16 | Brain Agent | `Suite K / T-713b` | **PASSED** | Workflow C / C.2. `04` rebuilt around the C.1 endpoint: 19 nodes, 2 triggers (`whatsapp-inbound`, `sms-inbound`), fail-closed `X-Webhook-Secret`, ONE call to `POST /webhooks/patient-reply/`, `reply_text` verbatim; PATCH branch / duplicate `/api/v1` / secret fallbacks / `re_request_slots_` **removed**. Harness first: `test_reply_handler.js` **15 red → 91 green**; `test_simulator_ids.js` **4 red → 19 green** (06 mints one provider id per message — a request-scoped mock id was merging two replies into one outbound row via the `external_ref` upsert). Live proof through the running workflow `lBAjZ9ozCvFzKIBs`: **36/36** (401 no-writes, hold on the right offer, replay, WhatsApp cancel, status-callback ignore, reschedule, 2 replies → 2 rows, voice-tagged SMS → SMS, unmatched number); DB left clean. Full suite **218 / 218, exit 0**; all 7 n8n harnesses green. |
| 2026-11-16 | Brain Agent | `Suite K / T-714` | **PASSED** | Workflow B / B.0 (Django). `SweeperMessagingTests` 10 written first (red), then green: sweep items carry `channel`+`message`+`claim_ref` (+`telegram_chat_id`/`reply_markup`), reminders mirror the offer's channels with plain-SMS fallback (never voice), one claim row per message (`nudge/recovery-<REQ>-<channel>`, `queued`), recovery copy says RESCHEDULE, one `sweep-expiry-<REQ>` expired system row + `OFFER_EXPIRED_SWEEP` audit per swept offer, hold expiry silent. `ExpirySweepWebhookView` bad/missing secret → **401** (was 403; red first). **Full suite 228 tests / 228 pass, exit 0.** |
| 2026-11-16 | Brain Agent | `Suite K / T-714b` | **PASSED** | Workflow B / B.1–B.3. `test_sweeper.js` **29/40 red** (skeleton also embedded the literal dev secret (A8) and hardcoded "expire in" copy (G2)) → **78 green**. `02` rebuilt: 12 nodes, cron → sweep POST (env URL+secret) → parse (drops malformed items) → adapter (mock → simulator; telegram needs token; live gates name skip reasons) → switch → 3 sends (`onError`) + skip log → 3 outcome logs (claim-ref upserts, canonical block byte-identical to 05). Instance `WgdycXudLDdqskEQ` active, `valid: true` 0/0; repo in sync. Live proof **18/18, exit 0**: 401 no-writes; the real cron delivered sms+whatsapp nudges and the recovery message (`queued → sent`), each claimed exactly once; telegram fake chat id → failed with readable reason; B → `offer_expired` + system expired row + audit; hold expiry silent; extra sweeps re-emit nothing; "reschedule" → `re_requested` + audit; DB left clean. **Two real defects caught and pinned:** doubled `/api/v1` trigger URL (A1/A2 now resolve the expression against a mock env) and log nodes pairing with `$itemIndex` while running once-per-run — the second SMS claim stayed `queued` forever (fixed to all-items positional zip; F12/F13b pin it). Full suite **228 / 228, exit 0**; all 8 n8n harnesses green. |
| 2026-11-17 | Brain Agent | `Suite K / T-715` | **PASSED** | Workflow A / A.0 (Django). `ReminderMessagingTests` 19 written first (**17 errors + 2 failures**, all 404 on the missing endpoint), then green: one `POST /webhooks/reminder-sweep/` call returns ALL due items (24h window (now, now+24h]; 2h (now, now+2h]; follow-ups due today/overdue) with no per-kind parameter; items carry `kind`+`channel`+`message`+`claim_ref` (`rem24-/rem2h-/followup-`, `request_id` = appointment code; Telegram adds chat id + keyboard with only wired callbacks `confirm_attend_`/`cancel_`); channels mirror the patient's outbound log (walk-in -> SMS fallback, never voice); copy states the real date/time, never "tomorrow"; claim rows keep every message single-shot; flags gate the batches (`enable_24h_reminder` on, `enable_2h_reminder` off by default); follow-ups marked `reminder_sent` only when >= 1 claim written; no AuditLog rows, no extra system rows; bad/missing secret -> 401 house body. Also: dead `format_24h_reminder` activated with real-date copy + wired keyboard, new `format_2h_reminder`/`format_followup_recall`, and `/api/v1/interactions/` resolves `request_code` as BookingRequest first then Appointment (test `test_post_with_appointment_code_as_request_code_links_appointment` red first: 400 != 201). **Full suite 248 / 248, exit 0.** |
| 2026-11-17 | Brain Agent | `Suite K / T-715b` | **PASSED** | Workflow A / A.1-A.3. `test_reminders.js` **27/30 red** against the 6-node skeleton -> **81 green** (C19 pins the adapter byte-identical to 02; F9b/F12b pin the reminder-kind log labels; A10 pins the shipped `5 * * * *` cron). `03` rebuilt: 12 nodes - hourly cron -> sweep POST (`n8n_cron_reminders`) -> parse (reminder_items + followup_items, malformed dropped, empty = clean no-op) -> 02's adapter -> switch -> 3 sends + skip log -> 3 outcome logs (canonical block byte-identical to 05). Instance `UHQzb7w5gOh2hxcW` **active**, `valid: true` 0/0; repo in sync. Live proof `a3_live_proof.py` (cron temporarily `*/1 * * * *`, then restored + re-verified): **all checks passed** - 401 no-writes; the real cron delivered the 24h reminder on sms+whatsapp mirrors, the walk-in got the SMS fallback in BOTH windows, the follow-up recall delivered on whatsapp and marked the task once, the telegram fake-chat-id leg ended failed with a readable reason, the +30h appointment stayed silent, no AuditLog rows, only fixture+claim rows per phone, extra sweeps re-emitted nothing; proof rows deleted; seeded demo-data reminders fired once each (single-shot held), **One real defect caught and pinned:** the outcome POSTs carry the appointment code as `request_code` and `/api/v1/interactions/` resolved it against BookingRequest only - every claim stuck `queued` (9x 400 `BookingRequest AP-0000 not found.`); serializer fixed (BookingRequest first, then Appointment) + dev-server restart (the `--noreload` stale-server trap bit once). Full suite **248 / 248, exit 0**; all 9 n8n harnesses green. |
| 2026-11-17 | Brain Agent | `Suite K / T-716–T-718` | **PASSED** | Partner-readiness QA batch from the user's live dashboard session: (T-716) `attention_open` resolution rule - 3 red then green, recovered patients leave Needs Attention and return only on a newer failure; (T-717) simulator DOB 400 reproduced (90-byte body), then `null` DOB -> 201 live + loud live-failure toast + ghost-row reconciliation (queue store persists to localStorage, ghosts survived refreshes); (T-718) seeder credential wipe - reseed test red first, credentials-once rule green. Full suite **253 / 253** (248 + 5 new). Commits `fa981fe`, `c1e14c0`. |
| 2026-11-17 | Brain Agent | `Item A / T-719` | **PASSED** | n8n restructure: `workflows/` + `docs/` + README tree, `git mv` history preserved, 13 harness path refs updated, all 9 harnesses green after the move, live doc pointers synced. |
| 2026-11-17 → 18 | Brain Agent | `Item B / T-720-T-722` | **PASSED** | One-click doctor-leave resolver end to end: Django service (suite 265/265) + endpoint + n8n push, workflow `08` (77-check harness; fail-closed 401 verified live), frontend cockpit wired to the live grid. Live proof on fresh probe patients (executions 951, 960, 1066): adapter multi-item fix took Parse 4 → Adapter 4 → Route [2 whatsapp / 2 sms / 0 skip] → 4 `sent` rows; truthful toast captured ("2 same day. 4 notices pushed"). Three real defects found and pinned: single-item adapter, append-only calendar sync, missing toast render on the calendar route. Probes, claim rows and audit rows deleted; every doctor restored; DB left clean. |
| 2026-11-18 | Brain Agent | `Item C / T-723-T-725` | **PASSED** | Double-booking detector + staff endpoint + full-screen red alert with 10s re-check. Detector 12 tests and endpoint 3 tests written red-first (NotImplementedError / 404), then green; full Django suite green. Live proof: two deliberately overlapping confirmed appointments on Dr. Bello -> overlay named AP-0007 / AP-0008 and the exact 12:15-12:30 PM overlap -> "View in calendar" selected the clash day + doctor, "Silence alert" dismissed the overlay while the red chip stayed, chip click reopened it; deleting one probe cleared the chip after 3.6 s. Probe rows deleted, doctors restored, DB clean. |
| 2026-11-18 | Brain Agent | `Leave flow / T-726-T-728` | **PASSED** | Dated leave period, rolled-back preview and the planner UI. Preview 7 tests and dated-leave 9 tests written first (`NotImplementedError` / failing date behaviour), then green; full Django suite 300/300 OK in 297 s. Live proof with 3 probe appointments (AP-0007/0008 Mon 30 Nov, AP-0009 Tue 1 Dec): preview reported 2 days / 3 patients -> Dr. Babawo at the same times and labelled "Preview only — nothing sent"; DB check after preview showed no leave rows, flag false, appointments unmoved. Approve created one `DoctorLeave` 2026-11-30 -> 2026-12-01 and moved all three, queueing 6 notices. Calendar overlay verified in the browser: "Manage Leave" + "On Leave · Sudden Medical Emergency" on 30 Nov and 1 Dec, "Sick / Leave" + "On Duty" on 18 Nov and 2 Dec. Probe appointments, their `InteractionLog` rows and the temporary leave row deleted; all doctors `is_on_leave=False`, no leave rows left. |
| 2026-11-19 | Brain Agent | `Leave flow / T-729-T-730` | **PASSED** | Distribution control: hard allow-list (`colleague_ids`) and per-day EXTRA-patient caps (`colleague_caps`) enforced in the same resolver pass preview and approve use, named unplaced reasons (`NO_COLLEAGUE_CHOSEN`, `NONE_QUALIFIED`, `ALL_AT_CAP`, `NO_FREE_SLOT`), one shared payload parser and `400 INVALID_DISTRIBUTION` on bad input, plus the three-mode chooser UI. 18 new tests written red-first (4 failing on the first run: caps ignored because doctor objects were passed where ids were expected), then green; disruption classes 32/32, full suite 318/318 OK. Live proof in the browser: 3 probe patients on Fri 20 Nov with Dr. Okafor cap 1 / Dr. Babawo cap 2 -> "3 affected / 3 can be placed / 0 need you", colleague load "Dr. Babawo · 3", split 2 on Fri + 1 on Mon 23 by the per-day cap; the preview request carried `colleague_ids` + `colleague_caps` and the approve request carried the same two values (approve was stubbed in the page so the real DB stayed untouched). Unqualified-only (Okafor, cap 0) rendered "No chosen colleague is qualified for Dental Consultation & Examination (Dr. Chinwe Okafor)."; qualified-only at cap 0 rendered "Dr. Babawo hit the cap you set for Wed, 18 Nov (0 of 0). No other chosen colleague could take this patient." Probes and their rows deleted, no leave rows, appointments restored, DB clean. |
| 2026-11-19 | Brain Agent | `Leave flow / T-731-T-733` | **PASSED** | Stranded queue, undo of the last distribution and notify-once. 24 tests written red-first (`StrandedPatientsTests`, `DisruptionUndoTests`, `NotifyOnceTests`, `DisruptionStrandedEndpointTests`, `DisruptionUndoEndpointTests`): 21 held with the model/method still missing, then the last 2 failed on fixture wording (`03:00 PM` vs `3:00 PM`, and a stale in-memory appointment), then green; disruption + leave set **74/74 OK** in 32.9 s. Live proof on Fri 20 Nov with 3 probe patients (AP-0007 10:00, AP-0008 11:00, AP-0009 12:00, Dr. Bello): approved through the UI with only Dr. Babawo chosen, cap 1 → "3 affected / 2 can be placed / 1 need you", "Dr. Babawo · 2", approve label "place 2 patients, leave 1 for you". Strips appeared after approve ("1 patient still booked under a doctor on leave", "Last plan: Dr. Bello Ibrahim · 2 moved"); the panel showed AP-0009 at 12:00 PM with Django's exact text "Dr. Babawo hit the cap you set for Fri, 20 Nov (1 of 1). No other chosen colleague could take this patient." **Undo this plan** → 200 in one call: AP-0007/0008 back with Dr. Bello at their original times, `DoctorLeave` rows 0, `is_on_leave` False, batch `undone_at` set, all 4 queued notices `expired`, audit `restored_count: 2, leave_removed: True, notices_expired: 4`, stranded `count: 0` and both strips gone. Probes, their `InteractionLog` rows and the batch deleted; DB back to the 6 baseline appointments, no leave rows, no doctor on leave. |
| 2026-11-19 | Brain Agent | `Leave flow / T-734-T-736` | **PASSED** | Three hardening gaps closed, each red-first: (T-734) manual transfer refused an unqualified doctor — 4 tests, first run **red** (import error: `DisruptionRefusal` did not exist), then green; disruption + leave + reschedule **94/94 OK**; the live Transfer button now awaits the backend instead of moving the card optimistically. (T-735) undo strip read back from the database — 6 tests, first run **red** (2 failures + 4 errors, route 404), then green: `GET /api/v1/disruptions/batches/last/` returns the plan with `can_undo`/`undo_reason`, refuses nothing but hides plans older than 24 h, and a stale read cannot overwrite a newer local approve. (T-736) stranded count in the left rail — `Shell` loads it on sign-in, on `slot.held`/`appointment.status_changed`, and every 60 s, with `loadStranded({ silent: true })`. **Full suite 352 tests / 352 pass, exit 0** in 577 s (`fix15_full.log`); `npm run build` clean. Live proof: approved 3 probe patients (AP-0007/0008/0009, Fri 20 Nov, Dr. Bello) with every colleague allowed → batch `7d7ae764`, strip after a **hard browser reload** read "Last plan: Dr. Bello Ibrahim · 3 moved" (nothing was approved in that page load). Undid it, then approved again with `colleague_ids: []` → 0 placed / 3 unplaced; `/queue` showed **"Schedule Grid ⚠ 3"** with the tooltip "3 patients are still booked under a doctor on leave — open the Schedule Grid"; the calendar strips read "3 patients still booked under a doctor on leave" and "Last plan: Dr. Bello Ibrahim · 0 moved · 3 still without a slot". Clicking **Undo this plan** in the UI cleared both strips and the rail badge returned to "GRID". Probes, notices and batches deleted; DB back to the 6 baseline appointments, 0 leave rows, 0 batches, no doctor on leave. |
| 2026-11-20 | Brain Agent | `Leave flow / T-737-T-739` | **PASSED** | The two remaining leave-flow gaps closed, each written red-first. (T-737) The stranded panel can move one patient. Django answers "who can take this patient at this exact time" per patient through the same gate the move passes (`_colleague_options`: qualified, active, working that weekday, inside shift, under the daily cap, free), free colleagues first, everyone else with Django's own sentence. 9 tests, first run **red** (`KeyError: colleagues`), then **9/9 OK**; disruption + leave set **88/88 OK**. Live proof: approved 3 probes with no colleague allowed -> 0 placed / 3 stranded; each row showed "Move to..." and Dr. Babawo, the button disabled until a choice; moving AP-0008 gave "Moved Probe Patient Two to Dr. Babawo at 11:00 AM.", the row disappeared (3 -> 2), the rail badge went 3 -> 2 and the DB showed AP-0008 under Dr. Babawo. `batches/last` still said `can_undo: true` - correct, an unplaced patient is not in that batch's placements. (T-738) `POST /api/v1/webhooks/disruption-claims/check/` answers per claim ref whether a notice is still `queued`; secret-only, 500 refs max, unknown/inbound/foreign refs never count. 12 tests written first (**404**), then **12/12 OK**. (T-739) Workflow `08` runs `Check Claim Liveness` before the adapter and `IF Claim Live` routes held claims to `Log Halted Claims` (log only, no send, no Django write). 30 new harness assertions, `test_disruption_notifier.js` **140/140**, all 10 n8n harnesses green. **Full suite 373 tests / 373 pass, exit 0** in 225 s. Live proof of the gate against the real endpoint: probe AP-0007 placed with both claims `queued` -> node answered `live: true` twice; undid the plan (2 notices `expired`) and the SAME items came back `live: false`, `claim_expired`; pointed at a dead port and both came back `claim_check_unavailable` - fail closed. Probes, notices and batches deleted; DB back to the 6 baseline appointments, 0 leave rows, 0 batches, no doctor on leave. |
| 2026-11-20 | Brain Agent | `Live n8n / T-740` | **PASSED** | Gap 3 proven inside the running instance, not just against the shipped node source. Access first: the stored API key had expired at 05:00, so a fresh 60-day key was created and the live graph compared with the repo file before anything was written - 13 shared nodes, identical connections, differences only in mojibake comment characters and the intended claim-ref comment. Backed up to `n8n_live_08_backup.json`, then PUT all 16 nodes; `active` stayed true and the stored graph now equals the file. Run 1 (fresh plan, execution 2130): gate answered `live: true` twice, `IF Claim Live` passed 2 to the adapter, both simulator sends fired, both log nodes ran, `Log Halted Claims` never executed. Run 2 (plan undone first, execution 2135): the same two items came back `live: false` / `claim_expired`, 0 items reached the adapter, `Log Halted Claims` wrote 2 rows, no send node ran, and Django's claims stayed `expired`. The live run also exposed Gap 4 (T-741): a delivered notice never closes its claim, so the claim endpoint still reported `live: true` after the patient had been messaged. Probes and their rows deleted; baseline restored (6 appointments, 0 leave rows, 0 batches, 0 disrupt logs). |
| 2026-11-20 | Brain Agent | `Gap 4 / T-741` | **PASSED** | Fix shipped and proven in the live instance. `claim_ref` now travels on both log nodes' payloads; `InteractionListCreateView._close_claim()` advances the claim under the existing status-rank guard (outbound only, same channel only, unknown refs ignored, claim keeps its own `external_ref`). 8 `ClaimCloseOnLogTests` written red first (`'queued' != 'sent'`, `'queued' != 'failed'`, `blocker unexpectedly None`), green with the interaction + claim suites 52/52; harness 146/146 with 6 new checks. Live: execution 2159 sent both channels and both claims became `sent` with the log node's summary; execution 2162 re-pushed the same items and was held as `claim_already_sent` (0 to the adapter, 2 halted rows, no send node); `_undo_blocker` returned `NOTICES_DELIVERED`. Full suite 381/381 OK in 404 s. |
| 2026-11-20 | Brain Agent | `Review Wave 1 / T-742-T-746` | **PASSED** | The independent review's stop-the-bleeding wave, every item red-first. (T-742) `apiService.toWireBookingPayload` now translates camelCase to the wire names Django reads (`patient_name`/`patient_phone`/`request_id`) — both booking paths used to 400 while the UI toasted success; harness `test_booking_payloads.js` 9 red → 15/15, build clean, Django guard pins book/400 both ways. (T-743) Workflow 01 rebuilt outbound: no doubled `/api/v1`, no raw `phone`, no null service, values built in code and JSON-stringified, no fallback secret; harness `test_intake_webhook.js` 12 red → 22/22, all 11 n8n harnesses green, Django accepts the exact body (201). (T-744) The E.164 sanitisation is now actually stored (overwrite line deleted, red first). (T-745) A named-but-unknown service answers 400 instead of silently becoming the first active service. (T-746) Seed clean: token env-only, duplicate identities removed and cleaned from old seeds, random per-staff passwords/PINs printed once, demo set opt-in via `SEED_DEMO_PASSWORDS=1` (red proven by stashing the fix). Full suite **390/390 OK in 435 s**. The committed Telegram token remains leaked until revoked in BotFather — owner action. |
| 2026-11-20 | Brain Agent | `Live n8n / workflow 01 create + intake proof` | **PASSED** | The live instance had NO workflow 01 at all (never imported), so nothing was overwritten: created from the repo file (`XKuMYjt7vOtU5xVE`), byte-verified the stored graph against the file, then activated. Live proof (execution 2293) posted a real intake through `/webhook/intake` with a **quote in the name** (the thing that used to break the JSON): `django_url` = `http://127.0.0.1:8000/api/v1/booking-requests/` (no doubling), body carried `patient_name`/`patient_phone` E.164 with the quote intact, no raw `phone`, no null `service_id`, secret from env; Django created `REQ-2026-0007` at `awaiting_review` with the E.164 number stored. Probe row deleted; dev DB clean. |
| 2026-11-20 | Owner + Brain Agent | `Telegram token leak / T-746 closure` | **CLOSED** | The committed bot token was revoked in BotFather: the original and an intermediate token both answer **401 Unauthorized** from the Bot API, verified live. The live token exists only in the environment and `ClinicSetting.custom_config` (seeded via the env-only path); both dead values wiped from the dev DB. Git history now holds only a corpse. |
| 2026-11-20 | Brain Agent | `Review Wave 2 / T-747-T-750` | **PASSED** | The booking-engine honesty wave, every step red-first. (T-747) `services/slot_rules.py` — ONE `validate_clinic_slot` mirroring the availability generator exactly; `acquire_slot` enforces past / clinic day / doctor day / shift+buffer / lunch / blocked dates / emergency reserve / notice / daily cap, with walk-in and emergency exemptions, and the 409 names the code: 11 violations red, then 14/14. (T-748) reschedule calls the same validator with `exclude_appointment_id`: 4 red, then 6/6. (T-749) `Appointment.STATUS_TRANSITIONS` — the staff endpoint answers 409 `INVALID_TRANSITION` for impossible edges (`completed -> arrived`, `cancelled -> confirmed`, the ghost `rescheduled`); terminal states are terminal: 5 red, then 8/8. (T-750) dispatch re-checks reception's picks under the doctor row lock, expired holds purged first; bad picks skipped with named reasons, none surviving → 409 `ALL_SLOTS_INVALID`, request untouched: 3 red, then 4/4. The first full run failed 21 legacy tests whose fixtures booked `now + N hours` (could land at 03:00 on a Saturday) or used doctors created with NO working days — fixed with the shared `next_legal_slot()` helper and real calendars; one real product defect found in the fallout: the dispatch re-check originally counted expired holds as conflicts, now purged like the booking path. Full suite **422/422 OK** (second run, after the fixes). |
| 2026-11-20 | Brain Agent | `Review Wave 3 / T-751-T-758` | **PASSED** | The screen-tells-the-truth wave, every step red-first, plus the owner's two decisions: the site runs on the clinic's clock (not the visitor's computer), and Option B — the in-browser demo data is deleted, the pitch look comes from `seed_clinic` on the database. (T-751) `clinicTimeService` + health-published `server_time`/`timezone`; the proof matrix executed the service on fake computers set to New York and Tokyo — still `10:30 AM` in Lagos, a 2h-slow laptop corrected by the server; 13 red → 25/25. (T-752) empty answer replaces queue/calendar/settings; a failed fetch keeps the screen: 6 red → 8/8. (T-753) the Live Visits board fetches today's real appointments and maps them by status; live check showed the real lanes (Mariam waiting, Ibrahim in consultation, Ngozi completed): 4 red → 12/12. (T-754) the details modal and the remote mapping carry the backend UUIDs and real names; the default-to-Bello meta and the `svc-dental` hardcode are gone: 11 red → 11/11. (T-755) live writes ask the backend first and commit the row IT created; refusals surface the server's own sentence (Wave 2's 409s, finally visible): 10 red → 10/10. (T-756) `AdminStaffDetailView` persists `role` (invalid → 400, red-first 2/2); the store maps labels to real roles, drives the doctor duty endpoint, and live rows never hold a password or PIN; both PIN prints (toast + lock screen) removed: 10 red → 11/11. (T-757) Option B: all in-browser seeds deleted, every persisted store version-bumped with a one-time wipe migration (including the persisted demo passwords), resets are honest clears, the rail badges count real rows only, the brand shows the API-synced clinic name: 15 red → 15/15. (T-758) a production build without `VITE_API_URL` refuses to start with one clear message; the dead foreign-server constant is deleted: 2 red → green. Gates: 8 frontend harnesses **109/109**, build clean, Django **425/425 OK**. Live browser proof (logged in, zero console errors on queue / live-visits / calendar): the rail showed the real clinic name, address and signed-in session; the queue showed the 4 real seeded requests; the calendar showed the real roster with real visit counts. The smoke test caught one real crash (LeftRail read the removed fake staff default) — fixed and re-verified on the spot. |
| 2026-11-21 | Brain Agent | `Review Wave 4 / T-759-T-762` | **PASSED** | The session-and-truth wave. (T-759) the 30-day session finally exists: `POST /api/v1/auth/refresh/` (body token primary per the owner's decision, cookie fallback retained, malformed/unknown/deactivated → 401 so the T-303 kill-switch holds), red-first 4/4; the store keeps `cbs_refresh_token`, a 401 renews ONCE and retries, boot renews for returning staff, logout/eject clears it; `test_session_flow.js` 5 red → 7/7; live login → refresh → `auth/me/` 200, garbage → 401. (T-760) `telegram_chat_id` was the patient PHONE; now the real chat id from the request's marker, or None: 3/3 red-first. (T-761) "Ask for info" said `dispatched` while sending nothing: Telegram bookings get a real send logged as an InteractionLog row, no-channel bookings answer `recorded_only` with the truth, failures answer `send_failed`; audit actions match reality: 3/3 red-first, old T-307 corrected. (T-762) one reply engine: a Telegram TEXT ("Reply 1") used to get the welcome menu while the same words on SMS selected the slot — Telegram texts now route through `handle_patient_reply` with the same idempotency claim (`tgmsg-<id>`, duplicate → `duplicate_ignored`) and the answer is delivered back; the shared grammar now accepts "Reply N", the words the dispatch copy teaches; 3/3 red-first. Finding 26's dead `BookingRequest.custom_config` branch removed; the CLINIC-level config is the real source for the n8n dispatch URL. First full run exposed two mistakes IN the wave — the dead-branch cleanup left a dangling `custom_cfg` (restored as clinic config) and two security-test fixtures booked "+7 days" (a Saturday, correctly refused by Wave 2 rules; anchored to the legal-slot helper). Gates: 9 frontend harnesses **116/116**, build clean, Django **438/438 OK**. |
| 2026-11-21 | Brain Agent | `Review Wave 5 / T-763-T-770` | **PASSED** | The medium sweep and the docs truth pass. (T-763) "back on duty" now removes only the switch's own leave row — a legitimate open-ended leave survives: 3/3 red-first. (T-764) a used service answers 409 `SERVICE_IN_USE` instead of a raw 500 from `ProtectedError`; an unused one still deletes: 2/2. (T-765) role labels and shifts come from the data, not from names/emails ("any new Sarah" no longer becomes Lead Receptionist): 2/2, old pinned test corrected. (T-766) export → import keeps the real secret (the importer recognises the mask sentinel and keeps the current value): reproduced via a receptionist export → admin import, 2/2. (T-767) the attendance CSV is one aggregate (6 vs 6 queries for 1 vs 4 doctors; it was 6 vs 18) and the numbers are pinned: 2/2. (T-768) one API mount; the bare `/api/` prefix is gone after verifying nothing used it: 2/2. (T-769) the low findings: date-aware Telegram confirmation, the real max-buffer lookback (a 120-minute buffer can no longer be missed), `working_days` defaults to Mon–Fri (migration 0008), the configured clinic name in dispatch copy, no more FABRICATED `+23480<chat tail>` phone in the live Telegram intake (a stranger's line in the worst case), the dead `_handle_service_booking` deleted, unused imports removed, `unlockPin` payload cleaned: 4/4 red-first for the behavioural ones. (T-770) TEST.md's stale summary table replaced with the real counts and an honest E2E/Postgres status; the n8n build sheet base URL aligned with `.env.example` (`/api/v1` included); `frontend/.env.example` no longer mentions a Vite proxy that does not exist; PROGRESS's historical phase entry annotated. Gates: 9 frontend harnesses **116/116**, build clean, all **11** n8n harnesses green, Django **455/455 OK**. A self-inflicted breakage was caught by the suite and fixed: a no-op edit joined two model field lines, swallowing `lunch_break_start`. |
| 2026-11-21 | Brain Agent | `Zero-Partner Route / T-771-T-775` | **PASSED** | The patient's front door, built because VoiceBip and Meta are not connected. (T-771) `GET /api/v1/public/booking-info/` is open and narrow: clinic name, the real 60-minute offer window and wording, hours, active services with **no prices**, active doctors, bot username; no secret, no inactive rows: 5/5 red-first. (T-772) `BookingRequest.telegram_link_token` (migration `0009`) gives every request an unguessable `t.me/<bot>?start=<token>` link — the sequential request code can never be a link credential; the token is absent from the staff queue: 3/3 red-first. (T-773) `/start <token>` binds a chat exactly once: valid → marker + `TELEGRAM_LINKED` audit + confirmation; same chat twice → idempotent; **second chat → refused** (no hijack); unknown token, closed request → refused; token-less `/start` keeps the welcome menu: 6/6 red-first. (T-774) `/book` outside the auth Shell with the FULL intake (service, optional doctor, name, phone, optional DOB, gender, emergency + 112 warning, date range, window, note); owner decisions: no email, DOB optional; the harness executes the pure payload builder (empty DOB → `null`, blank doctor/dates omitted, honeypot present, no price, no email): 17 red → 23/23. (T-775) reception now sees the patient's intake note in the review modal. Gates: 10 frontend harnesses **139/139**, build clean, Django **469/469 OK**. Live: **21/21** HTTP+DB checks and the full browser flow (`/book` → details → when → submit → `REQ-2026-0007`), zero console errors, all proof rows deleted. The browser pass found one real a11y gap (date/gender controls unlabelled) — fixed before the green run. |
| 2026-11-21 | Brain Agent | `Leave Lifecycle / T-776-T-778` | **PASSED** | The doctor-is-back wave. **A real defect was verified first**: after a plan, "Restore to On Duty" left `is_on_leave = True` (the dated row survived the duty switch, which only removes its own row) while the screen claimed on duty — every booking still refused. (T-776) `POST /clinic/doctors/{id}/end-leave/` removes **today only**: past days kept (end → yesterday), future days kept when the leave starts today (start → tomorrow), a one-day leave deleted; moved patients stay with the colleague because the move was already communicated; the response carries the real duty flag; 7/7 red-first. The store now reads that flag instead of flipping locally (5 red → 14/14 in `test_leave_lifecycle.js`). (T-777) leave CRUD (`GET/POST/PATCH/DELETE /clinic/doctors/{id}/leaves/`), plus a "Plan leave" planner modal; a window with bookings is refused 409 `LEAVE_OVERLAPS_BOOKINGS` with the count and a pointer to the plan, an overlapping period by name; 8/8 red-first. (T-778) the cockpit asks Sudden absence vs Planned leave and Django writes the matching sentence ("because of planned leave"), default unchanged; 2/2 red-first. Gates: 11 harnesses **153/153**, build clean, Django **486/486 OK**. Live: **21/21** checks (quiet window recorded, duplicate refused, booking window refused, planned copy verified, end-leave restored duty with the patient still moved, list + delete), proof rows deleted. |
| 2026-11-21 | Brain Agent | `Telegram Notice Leg / T-779` | **PASSED** | The moved patient is told. Disruption notices were SMS + WhatsApp only, so with both providers off nobody learned their appointment moved; Telegram is the one channel that works, and the plan now queues a third notice when the patient's request carries `telegram_chat_id`, with the same claim-ref single-shot + correction discipline. Django sends it directly (token lives in Django) and records `sent`/`failed` on the InteractionLog row — a `simulated` answer with no token is a FAILED row with the reason, never a quiet success. n8n still receives only sms/whatsapp. 5/5 red-first; banner reports real sent/failed counts. Gates: 11 harnesses **155/155**, build clean, Django **491/491 OK**. Live **17/17** on this machine (no token): one Telegram notice queued, 0 claimed sent, 1 failed with "Telegram is not configured (no bot token)", provider notices still 2, raw chat ids dropped from the response, audit intact; proof rows deleted. Success path pinned by unit tests (mocked send), because it needs the real token. |
| 2026-11-21 | Brain Agent | `Follow-Up Rule B / T-781` | **PASSED** | The recall engine was active but fired at 00:05 (date only), the doctor's instruction could never reach the patient, the pop-up promised a feedback survey that did not exist, and the store threw away the chosen date (always +14 days). Owner rule B: the message box starts EMPTY and an empty box sends NOTHING — the recall is a private note. Added `patient_message` + `send_at` (migration `0010`), a date+time gate in the sweep, a message box and time field in the pop-up, the private-note label, and honest banner/toast copy. 6 tests red-first; `test_follow_up.js` 11 checks. Gates: 13 harnesses **171/171**, build clean, Django **497/497 OK**. Live **12/12**: typed message due in the past sent verbatim once; empty and future tasks sent nothing and wrote no claim; the clinical note never appears; proof rows deleted, flags restored. |
| 2026-11-21 | Brain Agent | `Recalls List / T-782` | **PASSED** | Recalls were invisible after saving (admin only). Added `GET /follow-ups/` (counts for upcoming/sent/done/cancelled, search, clinical note deliberately absent), `PATCH /follow-ups/{id}/` (cancel kept on record, mark done, edit date/time/message only BEFORE sending), and the `/recalls` page with four groups, inline edit and honest note-only rows. 9 tests red-first; `test_recalls.js` 13 checks. Gates: 14 harnesses **184/184**, build clean, Django **506/506 OK**. Live **19/19**: create + list, search, cancel stays visible and silent, edit changes the sent words, mark-done silences, sent recall refuses edits; rows deleted, flags restored. |
| 2026-11-21 | Brain Agent | `UI Consolidation / T-783` | **PASSED** | Owner approved the design review: one clear place for each job, warm light theme. Recalls merged into **Visits & Recalls** as a tab (`/recalls` opens it); **Clinic Settings** split into 3 tabs and the 4 top KPI boxes removed; **Staff & Reports** split into Team Roster / Reports & CSV with the 2 static security boxes removed; the duplicate **"Today's Schedule"** tab, list, detail modal and CSS deleted from Requests Queue; the fake "Abuja, NG" search bar and "Sarah Aliyu" profile menu removed from Schedule Grid, with specialty filters now derived from the real doctors on the selected day; **LeftRail** owns the single staff card and Sign Out while **Header** keeps label/status/clock/Lock; every `#0c1a30` navy and `#38bdf8` sky-blue replaced by the obsidian `#111114` and amber palette; headings use the fixed five-step scale. New `test_impeccable_ui.js` (13 checks) pins all of it, including the calendar store reading the API's `specialty` key and the exact-match specialty filter. Gates: 15 harnesses **197/197**, build clean (index 372.4 kB → 360.0 kB), Django **506/506 OK**. Browser proof: five pages and every tab render with zero console errors and zero horizontal overflow; the staff roster loaded 7 real rows after the API answer; the Schedule Grid showed the 3 real doctors and "Lead Dental Surgeon" filtered to one. |
| 2026-11-22 | Brain Agent | `Schedule Grid truth / T-784` | **PASSED** | The grid's `DOCTOR_META` table invented patients, rooms and shifts; real doctors showed a blank suite/shift, the 7-Day Overview always read Oct 26–31 with 0 visits and clicked into 2026-10-26, an empty roster produced three demo doctors, and the month calendar highlighted a made-up busy-day list. Deleted `DOCTOR_META`; removed the demo fallback and added an honest empty-roster state; rebuilt the week overview as Monday–Sunday of the real clinic week with real store blocks, real dates and per-day empty text; doctor cards count real weekly visits and show the API's real shift; one `toAgendaRow` helper feeds day and week rows and sorts by real start time; the month calendar marks only real booked days and reads clinic time; "Clinic Closed on Sundays" now only when nothing is booked. 11 red-first checks in `test_impeccable_ui.js` (24 total) plus 1 in `test_calendar_truth.js` (12). Gates: 15 harnesses **209/209**, build clean (CalendarView 86.0 kB → 77.5 kB), Django **506/506 OK**. Browser proof: week cards Nov 16–22 with 3/1/2 visits; Dr. Bello's Sunday card listed 3 real patients; "Switch to Sunday" opened Sunday, Nov 22 with the same 3 rows. |
| 2026-11-24 | Brain Agent | `Settings lunch wire / T-785` | **PASSED** | The Settings lunch control was a cut wire: the save nested the value under `schedule_engine`, which the serializer drops — verified live (PATCH 200, lunch stayed 13:00–14:00) while the engine protected 13:00–14:00 and the grid drew 12:00–13:00. Now the save sends flat `lunch_break_start`/`lunch_break_end`/`working_days`, the load restores them (`HH:MM:SS` → `HH:MM`), and the hours table has ONE clinic-wide hours + lunch control with per-day open/closed only. `GET /calendar/schedule/` publishes a `clinic` block; the store keeps it on both sync paths; the grid draws the saved window interleaved with the day's appointments and marks the same slots; no break (or start = end) and Sunday draw nothing. 2 Django tests red-first (`clinic` key missing → added; PATCH fields already supported), new `test_settings_truth.js` 8 red → 10 checks. The browser pass caught two real defects, both pinned: the normal sync path never stored the lunch (L9), and a zero-length break still drew a card (L10). Also fixed a clock-flaky helper (`_last_weekday` started at today, so a morning run saw "today 10:00" as future). Gates: 16 harnesses **219/219**, build clean, Django **508/508 OK**. Live: saved 12:15–12:45 → DB 12:15/12:45; grid card "12:15 PM until 12:45 PM" between the 09:30 AM and 02:00 PM visits; zero-length break → no card; Sunday → none; Settings reload 12:15–12:45, 9.5 hrs net, 57.0h/week; zero console errors, no overflow. |
| 2026-11-24 | Brain Agent | `Reserve slots / T-786` | **PASSED** | The grid's "1 Emergency Reserve" at a hardcoded 01:30 PM was a guess; the real rows live in `AvailabilityRule` and the engine already obeys them, but there was no API or UI. Added `GET/POST /clinic/reserve-slots/` + `DELETE /clinic/reserve-slots/{id}/` (GET staff, writes admin; server builds clinic-aware datetimes; 400 invalid/outside-hours/unknown-doctor, 409 `RESERVE_OVERLAPS_BOOKING` / `DUPLICATE_RESERVE`; audit rows). `GET /calendar/schedule/` now publishes `reserve_slots`; the store keeps them and the grid draws real cards interleaved with appointments + lunch, and the metric counts the real rows. Settings gains a Reserve Slots manager (list / add / remove) wired to the API. Hardcoded card + fixed "1" deleted; Sunday-closed panel keys off the whole timeline. 13 Django tests red-first (9 fail + 4 error → 13/13), new `test_reserve_slots.js` 10 red → 10. Gates: 17 harnesses **229/229**, build clean, Django **521/521 OK**. Live: panel listed real rows; form add 16:00–16:30 → "Emergency reserve slot protected" + grid card + count 2; a 15:00 attempt refused with the server's booked-patient sentence; UI remove → "Reserve slot removed" + count back to 1; proof row deleted; zero console errors, no overflow. |
| 2026-11-25 | Brain Agent | `Dead calendar views / T-787` | **PASSED** | Two calendar components were in the tree with no mount point: `MasterCalendarGrid.jsx` was imported by nothing and `CalendarDayView.jsx` only by it. The dead day view still hardcoded a 12:00-13:00 lunch, a stale copy of the rule T-785 made real, and two harnesses read that file as text, which made dead code load-bearing for the suite. Both files deleted (`git rm`); `test_clinic_time.js` B5 now pins the LIVE grid's day + month anchors to `clinicDayStartOffset(0)` / `clinicDayStartOfParts(` with no local-midnight `setHours(0,0,0,0)`, and `test_no_demo_seeds.js` R4 now pins the live grid's open-slot count to real rows (`DEFAULT_TIME_SLOTS.length - activeDayAppointments.length`, no `Math.max(seed...` floor). Red first: both harnesses died with `ENOENT` on the deleted file, then green. A third orphan, `CalendarWeekView.jsx`, was also imported by nothing and painted invented utilisation percentages (`70 + (idx * 15 + day.offset * 7) % 25`); the owner approved deleting it in the follow-up, so it is gone too. Nothing referenced it, so the gate was grep (zero importers), 17 harnesses **229/229** and a clean build. No backend change. |

| 2026-11-25 | Brain Agent | `Secrets batch / T-788` | **PASSED** | Audit F3 + F4 closed in code. `SECRET_KEY` fell back to a literal committed in `settings.py` while `render.yaml` never set `DJANGO_SECRET_KEY`, so the documented deploy signed every staff JWT with a published value; `webhook_security.py` fell back to `clinic_dev_secret_2026` under `DEBUG=True` and `n8n/.env.example` shipped the same string. Now: `_resolve_secret_key()` takes the env value, mints an ephemeral per-process key in development, and **raises** when `DEBUG=False` with no key; the webhook DEBUG fallback constant and branch are deleted, so an unconfigured receiver answers 401 on all five guarded endpoints in every mode. `SecretHygieneTests` 8 written first — **4 failures + 3 errors**, then green; one caught the retired literal reappearing in a code comment. The env contract was more broken than reported: `backend/.env.example` documented `DEBUG`/`SECRET_KEY`/`ALLOWED_HOSTS` against code reading `DJANGO_*` (three names that never landed) plus unread `JWT_SIGNING_KEY`/`N8N_WEBHOOK_URL` and a wrong 403 claim; `docker-compose.yml` passed the backend the n8n variable name, carried committed fallbacks for both secrets, and gave n8n none of the four variables its workflows read — that path resolved to literal `undefined/` URLs and the automation was silently dead. Both compose secret fallbacks became `:?` (refuse to start), and the literal is scrubbed from `n8n/.env.example`, `n8n/README.md`, `SECURITY_AND_AUTH.md`, `ROADMAP_PARTNER_READINESS.md`, `MASTER_CONTEXT.md`, `SESSION_HANDOVER.md` and the four `plans/voicebip-n8n/*.md`; history lines in `PROGRESS.md`/`TEST.md` are annotated as retired instead. Gates: **529/529 Django OK** (521 + 8), 17 harnesses **229/229**, 11 n8n harnesses green, build clean, both workflow JSONs and the compose YAML verified by parsing. Live proof: `DJANGO_DEBUG=False` with no key refuses to boot with the generation command in the message; `DEBUG=True` boots with a 67-char ephemeral key. **Owner actions left:** rotate any environment that used the published values, and set both variables in `render.yaml` during the staging step (until then a Render deploy fails at boot, which is the point). |
| 2026-11-26 | Brain Agent | `n8n ingestion + delivery honesty / T-789` | **PASSED** | Audit F1 + F2 closed. **F1:** workflow 01 had no caller check — `/webhook/intake` went webhook → normaliser → Django, with only the public endpoint's client-keyed rate counter (F7) in the way. It now runs `Verify Intake Secret → IF Intake Authorized → (401) Respond Intake Unauthorized`, copying 04's fail-closed compare; an unset `DJANGO_WEBHOOK_SECRET` rejects everything. **F2:** `PROVIDER_MOCK` unset used to mean simulate, and the simulator's `{ ok: true, mock: true }` was logged as `sent`. All five adapters now accept only `true`/`false` and throw otherwise; all 12 log nodes write the new `simulated` status (migration `0012`), which ranks below `sent` so a real callback still advances it and sits in neither the failure nor the success list. **Red first:** intake 11/34 failing → 38/38; adapter 5 failing → green; log nodes G1 failing in all three → green; Django simulated-status test failed on the missing choice → green (201 → `simulated` → no failure count → later `delivered` wins). Four harnesses that asserted the old default were rewritten to prove the refusal. **Gates:** 11 n8n harnesses green, Django **530/530**, frontend **229/229**, build clean, `makemigrations --check` clean. **Caller note:** anything outside this repo that posts to `/webhook/intake` must send `X-Webhook-Secret`; nothing in-repo calls it. |

---

## 4. Multi-Database & White-Label Portability Checklist
- [ ] SQLite local test pass rate = 100%
- [ ] PostgreSQL Docker/Railway test pass rate = 100%
- [ ] MySQL compatibility test pass rate = 100%
- [ ] White-label configuration switch (`client-config.json`) verified in < 15 minutes.
