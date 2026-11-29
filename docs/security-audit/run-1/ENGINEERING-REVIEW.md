# Engineering review — dead code, design and repair work

This is the non-security half of what you asked for. Everything here was verified against source
in this session (a file-by-file import scan for the frontend list, `git grep` for the rest).

## A. Dead code you can delete today

**Files nothing imports** (verified with an import scan over all 81 files in `frontend/src`, and
views were checked against `App.jsx` so lazy routes are not miscounted):

| File | Lines | Note |
| :--- | :--- | :--- |
| `frontend/src/components/calendar/DoctorScheduleSummaryStrip.jsx` | 385 | `PROGRESS.md:72` says these cards sit at the top of the Schedule Grid. Nothing mounts it. Either wire it or delete it. |
| `frontend/src/services/neonAuth.js` | 35 | Both exports unused; Neon Auth is not the auth path in use. |

**Exports used nowhere** (16). Several are the demo era that Option B already retired:

- `services/mockData.js`: `buildBusyBlocks`, `buildMockAppointments`, `buildMockRequests`,
  `clinicClockNow` — the stores stopped calling them at T-757. Two harnesses
  (`test_no_demo_seeds.js:41-46`) assert on their *absence at init*, so move those checks when you
  delete the builders.
- `stores/useAuthStore.js`: `AUTHORIZED_STAFF_ACCOUNTS` — this is the block holding the demo
  entries at `:29-58` (`pin: '1234'`, `password: 'demo-password-1'`). It ships in the bundle and no
  code reads it.
- `stores/useSettingsStore.js`: `DEFAULT_SERVICES`. `services/slotEngine.js`: `slotBlockEnd`.
  `services/clinicTimeService.js`: `clinicTimezoneName`.
  `services/channelAvailability.js`: `CHANNEL_LABELS`, `channelLabel`.
  `hooks/useCalendar.js`: `INCREMENT_MIN`, `SCHEDULE_START_MIN`, `SCHEDULE_END_MIN`.
  `hooks/usePitchSimulator.js`: `PRESETS`, `formatDateIso`, `getTodayIso`, `getFutureIso`.

**Repository clutter:** the 8 untracked `.tmp_n8n*.py` files in the root. They are already listed in
`SESSION_HANDOVER.md:14` as pre-existing scratch — delete them and update that line.

**Already done in T-787:** `CalendarDayView.jsx`, `MasterCalendarGrid.jsx`, `CalendarWeekView.jsx`.
Whatever `calendar.css` classes only those three used are now orphaned too.

## B. Duplicates and small correctness gaps

1. **`resolve_doctor_or_default` exists twice** — `views_booking.py:98` and
   `serializers_booking.py:59`. They will drift. Keep one, and make it *refuse* instead of falling
   back to `Doctor.objects.first()` (see V5).
2. **`bool(request.data['is_active'])`** — `views_auth.py:504, 675`. Use a serializer
   `BooleanField`. (Also F10.)
3. **`if 'test' in sys.argv` switches the database** — `settings.py:96`. Any command whose argv
   contains a path with "test" in it gets the SQLite test database. Detect the actual test runner
   instead.
4. **Health endpoint returns engine, host and the raw exception text** — `urls.py:102-114`,
   unauthenticated. On Postgres, connection errors can name hosts and users. Return
   `{"database": "ok"}` and keep the detail behind staff auth.
5. **Two-role login answers differ** — a clinician email gets 403
   `DOCTOR_LOGIN_FORBIDDEN` (`views_auth.py:77`) while a wrong password gets 401, which tells an
   attacker which emails exist. Uniform 401 is enough.
6. **Per-email lockout lets anyone freeze a receptionist out** — `views_auth.py:148-170`. Key it on
   IP plus account, and alert rather than lock indefinitely.
7. **`StaffMeView` returns the user object twice** — `views_auth.py:273-277`, once nested and once
   spread. Harmless, but the client should pick one shape.
8. **Secret masking is by key name** — `serializers_clinic.py:10` masks keys containing
   `secret|token|password|api_key|apikey|private`. A key named `voicebip_key` or `twilio_sid` goes
   to a receptionist in full. Mask by an explicit list of sensitive keys, or mask everything in
   `custom_config` that is not on a public allowlist.

## C. Performance

- **`DoctorWorkloadView` is an N+1 loop** — `views_clinic.py:95-105`: for each doctor it runs three
  `count()` queries over the same 14-day window, then serialises that doctor's whole appointment
  list. Aggregate once with a single grouped query (`values('doctor').annotate(...)`) and drop the
  full appointment payload from a workload endpoint.
- **`BookingRequestListCreateView.get`** loads the entire queue with no pagination
  (`views_booking.py:260`). It will grow without bound as requests accumulate.
- **`StaffDirectoryView`** counts and re-queries per doctor through the directory serializer
  (`serializers_clinic.py:300-324`): four extra queries per doctor per call.
- **No `LOGGING` block and no `CACHES`** in `settings.py`, so the rate limiter and presence locks
  live in per-process memory. `render.yaml:8-10` admits this and works around it by pinning
  `--workers 1`. That is a real scaling ceiling: two workers halve your login lockout and let
  `review_presence` disagree with itself.

## D. Data model

- **No pruning job.** `IdempotencyKey.expires_at` (`models.py:739`) is written and never read: the
  only other references are the model, migration 0001 and `admin.py:90`. Add a sweep that deletes
  expired rows, and enforce expiry when a key is reused.
- **`AuditLog` is described as immutable** (`models.py:702-706`) but has no protection: Django admin
  can edit it and any code can `delete()` it. For an NDPR-shaped claim you want append-only at the
  database level, or stop calling it immutable in the docstring.
- **`AuditLog.changes` copies patient free text and names** (for example
  `views_booking.py:832` stores the whole inquiry message). Audit rows become a second, unsearchable
  PHI store with no retention rule.
- **`Appointment.booking_request` is `SET_NULL`** (`models.py:622`): when a request is deleted the
  appointment loses its lineage, and follow-up provenance depends on that link.
- **Unique on `InteractionLog.external_ref` with a nullable column** (`models.py:832`) works, but
  `views_interactions.py:120-121` had to hand-map `''` to `NULL` to avoid collisions — that is a
  constraint doing validation the serializer should do.

## E. n8n beyond the auth gap

- **Workflow 06 (the simulator) has three open webhooks and no guard**
  (`06_provider_simulator.json:22,69,116`). It is dev-only, so the fix is either "never import it
  into a live instance" in `FLIP_LIVE_RUNBOOK.md`, or a fail-closed check like the other flows.
- **A live PHI trail in execution logs.** The log nodes post `patient_name` and `patient_phone` to
  Django, and n8n stores every execution's full input. Your own env note already discovered this
  hazard for tokens (`n8n/.env.example:67-70`: a query token "writes the secret into the log of
  every callback, permanently"). CORRECTION (added after writing): `docker-compose.yml:61-62` already sets `EXECUTIONS_DATA_PRUNE=true` and `EXECUTIONS_DATA_MAX_AGE=168`, so the container path does bound retention. The narrower real gaps: an n8n hosted on Railway has no such setting anywhere in this repo, 7 days of full request bodies carrying patient names and phones is still long, and nothing masks those fields on the way in. The same rule applies to patient identity: set n8n's execution
  retention and data masking, which no file in this repo currently does.
- **`02` and `03` embed one canonical block byte-identically in three nodes each** and a harness
  asserts that. Clever, but it means a wording change is a three-place edit. Consider one shared
  sub-workflow called by ID.

## F. Delivery readiness

- **No CI at all**: no `.github/`, no `Dockerfile`. A `docker-compose.yml` exists but has never been executed: this machine has no Docker, so it is only YAML-parse-verified, and `SESSION_HANDOVER.md` already records Docker verification as not started. The green
  gates in `SESSION_HANDOVER.md:48-56` are run by hand and rot exactly as `TEST.md` already shows
  for stale rows. A two-job workflow (Django suite + harnesses/build) is the single highest-value
  infrastructure item on this list.
- **Requirements are floating and duplicated** — `requirements.txt` is all `>=`, with no lock file,
  and installs both `psycopg[binary]` and `psycopg2-binary`. Pin exact versions, keep one driver, and
  add a dependency-audit step.
- **Only SQLite has ever run.** `select_for_update()` is the heart of the no-double-booking promise
  and is a no-op on SQLite. Until the suite runs on Postgres, that guarantee is untested where it
  will actually be deployed.
- **`frontend/playwright.config.js:19` sets `ignoreHTTPSErrors: true`**, and there is one e2e spec.
  It is not wired to any gate; `npm run test:e2e` is not part of the documented pass criteria.
- **Staging still blocked** on Railway/Vercel access with migrations 0009-0011 unrun there
  (`SESSION_HANDOVER.md:86`). Nothing in the repo fixes that; it needs your credentials.

## G. Test quality

The harness style is a genuine strength — 229 checks that execute real code, and 521 Django tests
green. Two things to watch:

- **Source-text assertions are brittle.** Many checks read a file as a string and grep it
  (`test_impeccable_ui.js`, `test_clinic_time.js`). They pass while behaviour is broken and break
  while behaviour is fine. T-787 is the example: they were pinned to a component nothing rendered.
  Prefer executing the pure logic, the way `test_sweeper.js` and `test_adapter.js` already do.
- **One 10,849-line `tests.py`.** Split it by suite (`test_auth.py`, `test_disruption.py`,
  `test_reminders.py`, …). The runtime is the same; the diff review and the "which suite covers
  this" answer get much better.

## Suggested order

1. Delete section A (fast, low risk, one commit, harness checks moved).
2. Fix F10/F13-style one-liners from section B: `bool()` casts, health payload, duplicate resolver.
3. Add CI. Everything after this gets cheaper.
4. Postgres test run; it either confirms the locking story or replaces the plan.
5. The performance items in section C, and the pruning command in D.

Say which of these you want and I will take it one verified step at a time, red-first, as usual.
