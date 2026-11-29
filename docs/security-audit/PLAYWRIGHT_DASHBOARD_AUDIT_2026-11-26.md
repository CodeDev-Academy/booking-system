# Dashboard Audit Report — Cedarcare Booking System

**Date:** 2026-11-26
**Auditor:** Brain Agent (via Playwright + backend API + code inspection)
**Branch:** `partner-readiness/phase-1-2` @ `a2a4716`

---

## Summary

| # | Severity | Area | Title |
|---|----------|------|-------|
| 1 | **HIGH** | Backend | `attention_open` stays false when there are delivery failures |
| 2 | **HIGH** | Database | Seeded "kaka" has malformed phone `+0938446407` not rejected by validation |
| 3 | **MEDIUM** | Frontend | Calendar view overflows at 1280px viewport |
| 4 | **MEDIUM** | Frontend | Sidebar clinic name truncated at all widths |
| 5 | **MEDIUM** | Backend | `/clinic/staff-directory/` returns doctors but `doctors_on_duty: 0` is misleading |
| 6 | **MEDIUM** | Frontend | "kaka" card shows no request code, just "REQ-2026-8085" (truncated/odd) |
| 7 | **LOW** | UX | "Voice call sent" timeline item shows status `queued` with badge text "queued" but row header says "Voice call sent" |
| 8 | **LOW** | Frontend | "Needs Attention" tab count badge stays 0 even when failures exist |
| 9 | **INFO** | Design | All three doctors show "ON BREAK" simultaneously at 13:00-14:00 — correct but looks broken |
| 10 | **INFO** | Backend | Schedule endpoint `/calendar/schedule/` serializes doctor objects as `{}` (empty) |

---

## Finding 1 — `attention_open` logic is inverted when a failure is older than a success

**Severity:** HIGH
**Area:** Backend (`serializers_booking.py`)

**What is broken.** `get_attention_open()` compares the timestamp of the latest failure against the latest success and only opens attention if the failure is newer. This means:
- REQ-2026-0042 has `delivery_failures: 1`, latest failure timestamp `Nov 14 09:55`, latest success `Nov 14 23:10`. The success is newer → `attention_open: false`.
- REQ-2026-0043 has `delivery_failures: 3`, latest failure `Nov 14 09:55:34`, latest success `Nov 14 23:10:12`. Same → `attention_open: false`.

The receptionist sees "Needs Attention 0" on the dashboard even though both patients have failed deliveries that need follow-up. The badge `⚠ 3 FAILED` is visible on the card but the tab count shows 0, so the receptionist has to know to scroll through the New Requests tab to find them.

**Where to look.** `backend/appointments/serializers_booking.py:279-291` — `get_attention_open()`

**Impact.** Failed deliveries are silently buried. The Needs Attention tab is the whole point of the delivery-tracking system, and it shows nothing when there are real failures that just happen to be older than a previous success.

**Suggested fix.** `attention_open` should be true whenever `delivery_failures > 0`, OR when the latest interaction (any status) is a failure. The timestamp comparison is wrong for a clinical context — any unresolved failure should be actionable.

**Proof.** Backend response (live):
```json
{
  "request_code": "REQ-2026-0043",
  "delivery_failures": 3,
  "attention_open": false,  // ← should be true
  "last_failure": { "status": "failed" }
}
```

---

## Finding 2 — Malformed phone in seeded data, validation accepts it on POST

**Severity:** HIGH
**Area:** Database + Frontend

**What is broken.** The seeded `kaka` patient has phone `+0938446407`. This is not valid E.164 (no country with `+09` prefix). The backend normalizer did not reject it. The queue card shows the raw value, making it impossible to deliver to.

The public booking form at `/book` shows validation ("Please enter a phone number we can reach you on.") for `not-a-phone`, but the backend `BookingRequestCreateSerializer` accepted `+0938446407` in the past — meaning a patient who entered that value would still get into the queue and no one could call them.

**Where to look.**
- Seed data: `backend/appointments/management/commands/seed_clinic.py` line ~130
- Validator: `backend/appointments/serializers_booking.py` phone field

**Impact.** Unreachable patient, wasted front-desk time.

**Suggested fix.** Add a strict E.164 regex at the serializer level (not just the normalizer) and reject at create time. Seed data must be replaced with `+234` numbers.

---

## Finding 3 — Calendar view overflows at 1280px

**Severity:** MEDIUM
**Area:** Frontend (`calendar.css` / calendar grid)

**What is broken.** At 1280px viewport width, elements extend past the right edge (confirmed by `getBoundingClientRect().right > innerWidth`). At 1440px it fits. The `min-width: 0` rule required for flex children is missing on the calendar container.

**Proof.**
```
w:1280 docScroll:1280 overflow elements:
  column-calendar-slots → 1423px
  calendar-quick-book-btn → 1423px
  calendar-mini-card → 1423px
  calendar-card-header → 1402px
```

**Suggested fix.** `min-width: 0` on the calendar flex container, or `overflow-x: auto` as a last resort. The AGENTS.md design system explicitly requires "Anti-Overflow Guard: `min-width: 0` on flex items".

---

## Finding 4 — Sidebar clinic name truncated at all widths

**Severity:** MEDIUM
**Area:** Frontend layout

**What is broken.** The sidebar shows "Cedarcare Specialist..." with an ellipsis. The full name "Cedarcare Specialist Clinic" is 27 characters and the sidebar column is too narrow. No tooltip or hover state reveals the full name.

**Proof.** Visible in every screenshot (login, queue, calendar, visits, staff, settings).

**Suggested fix.** Either widen the sidebar, reduce the brand name, or add a `title` attribute / hover tooltip so the full name is discoverable.

---

## Finding 5 — `doctors_on_duty: 0` is misleading at lunch hour

**Severity:** MEDIUM
**Area:** Backend (`StaffDirectoryView`)

**What is broken.** The staff directory endpoint returns `"doctors_on_duty": 0` because all three doctors are `on_break` during 13:00–14:00. The Staff & Reports page shows all three with "ON BREAK" badges, which is technically correct but looks like no one is working.

This is not a bug but a UX problem. The receptionist has no idea whether "ON BREAK" means "back in 30 minutes" or "off for the day".

**Where to look.** `backend/appointments/views_clinic.py:StaffDirectoryView` — `duty_status` logic

**Suggested fix.** Show the break end time on the badge: "ON BREAK · back 14:00". Or change the logic to count doctors on break as "on duty" for roster purposes.

---

## Finding 6 — "kaka" card missing request code, shows odd "REQ-2026-8085"

**Severity:** MEDIUM
**Area:** Frontend (queue card)

**What is broken.** The card for patient `kaka` shows "REQ-2026-8085" in the UI, but the backend returns `request_code: "REQ-2026-0005"`. The `8085` suffix is not the request code — it appears to be the truncated phone `+0938446407` being displayed in the code position.

**Where to look.** `frontend/src/components/queue/QueueCard.jsx` — the field mapping between `request_code` and what's rendered.

**Suggested fix.** The card is reading the wrong field for the code. Verify it binds to `request_code` and not to `request_id` (which is a UUID) or to the phone suffix.

---

## Finding 7 — "Voice call sent" shows status `queued` but header says "sent"

**Severity:** LOW
**Area:** Frontend (communication timeline)

**What is broken.** The timeline in the Review modal shows:
```
📞 Voice call sent   queued   Nov 14 11:07 PM
    Held back: Outside calling hours (08:00–19:00)
    ⊘ outside_call_window
```

The header says "Voice call sent" but the status is `queued` (held back). This is misleading — the call was NOT sent. The interaction log status is `queued` meaning "held back, not attempted" which is correct, but the timeline row header hardcodes "sent" based on the channel type.

**Where to look.** `frontend/src/components/review/PatientDossier.jsx` — the interaction row rendering

**Suggested fix.** The row header should reflect the actual status: "Voice call held" or "Voice call queued" when status is `queued` or `simulated`.

---

## Finding 8 — "Needs Attention" badge count stays at 0

**Severity:** LOW (follow-on to Finding 1)
**Area:** Frontend

**What is broken.** The tab shows "Needs Attention 0" because the backend returns `attention_open: false` for all requests (see Finding 1). The badge count is a direct reflection of the broken backend value.

**Suggested fix.** Fix Finding 1 and the badge will be correct automatically.

---

## Finding 9 — All doctors "ON BREAK" at the same time looks broken

**Severity:** INFO
**Area:** Frontend UX

**What is broken.** All three doctors have a lunch break of 13:00–14:00. Between those times, every doctor shows "ON BREAK" and the dashboard says "0 of 3 doctors on duty". A receptionist who has not seen this before will think the system is broken or no one is available.

**Suggested fix.** Stagger lunch breaks in seed data, or show "on lunch break — back at 14:00" on the badge.

---

## Finding 10 — `/calendar/schedule/` serializes doctors as empty objects

**Severity:** INFO
**Area:** Backend

**What is broken.** The endpoint returns `doctors: [{}, {}, {}]` — three empty objects. The frontend CalendarView must be getting doctor data from another endpoint (`/clinic/staff-directory/`), which is why the calendar still renders. But the schedule endpoint is returning empty objects for its own `doctors` list.

**Where to look.** `backend/appointments/views_clinic.py:CalendarScheduleView` — the doctor serialization

**Suggested fix.** Either populate the doctor objects in the schedule response, or remove the `doctors` key so the frontend doesn't silently use empty objects.

---

## Additional n8n findings (from earlier audit T-789, now closed)

- ✅ **F1:** Workflow 01 now authenticates inbound calls (commit `dfa3ee7`)
- ✅ **F2:** `PROVIDER_MOCK` is explicit; `simulated` status added (commit `3705ba3`)
- 🔒 **Remaining open:** F5 (tokens in localStorage), F6 (JWT in query strings), F7 (CF-Connecting-IP trust)

---

## Recommendations

### Must fix before partner handover
1. **Finding 1** — the attention_open bug. This is the core value of the Needs Attention tab.
2. **Finding 2** — fix the seed data and add strict phone validation.

### Should fix
3. **Finding 3** — calendar overflow at 1280px (violates AGENTS.md anti-overflow rule).
4. **Finding 6** — request code display on the kaka card.
5. **Finding 7** — timeline row header should match status.

### Nice to have
6. **Finding 4** — sidebar tooltip.
7. **Finding 5/9** — lunch-break UX clarity.
8. **Finding 10** — schedule endpoint serialization.

---

## Test coverage

- Frontend harnesses: **229/229** across 17 files
- n8n harnesses: **11/11** (intake 38, reply 90, sweeper 79, reminders 82, callback 44, simulator 19, voice 31 + 4 unnumbered)
- Django tests: **530/530 OK** in 355s
- Build: clean
- Migrations: 0012 added for `simulated` status

---

*Report generated 2026-11-26T12:40:00 by Brain Agent via Playwright audit.*
