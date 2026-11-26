# Production-readiness review

This checklist distinguishes implemented demo behavior from work still required for a real school deployment.

## Implemented in this revision

- Bearer-token authentication is required for the application API routers; login remains public. `/api/auth/me` validates the current token.
- Public registration is limited to the Teacher role; an Admin account is bootstrapped from environment variables for a fresh production database.
- Passwords use salted PBKDF2-HMAC-SHA256. Legacy SHA-256 demo hashes are verified once and upgraded on successful login.
- Production startup refuses to use a built-in JWT secret. Configure `JWT_SECRET_KEY`.
- CORS origins are configurable and no longer wildcarded by default.
- Sync validates student/class membership and supported status/method values. A batch is committed transactionally; invalid records cause rollback and remain pending on the edge queue.
- Duplicate QR scans preserve the original attendance record rather than silently changing its status/time.
- Face matching no longer invents a central image region when a face detector finds no face.
- Notification logging is idempotent for the same message and is marked queued/pending rather than falsely claiming delivery without a provider.
- Docker Compose uses MySQL, health checks, environment-based secrets and persistent volumes.

## Required before a real deployment

1. **Real device-side offline support:** implement the Flutter client specified in the synopsis (or a tested PWA with IndexedDB/service worker). The current `/api/sync/offline-record` endpoint and SQLite file are server-side demonstration components; they do not provide attendance capture when the server itself is unreachable.
2. **Attendance sessions:** introduce a first-class session entity (teacher, class, subject, start/end, date, device) and enforce duplicate prevention per session. Current attendance uniqueness is per student/class/date.
3. **QR authenticity:** use signed, revocable QR credentials with key rotation. Do not treat a plain student ID or editable JSON payload as proof of identity.
4. **Authorization policy:** define school/tenant scoping and role/ownership checks (not just “any authenticated user”). Teachers must only access assigned classes; only admins should manage users and school configuration.
5. **Biometrics:** do not enable face recognition for real children until consent, lawful basis, retention/deletion, bias/accuracy testing, liveness/anti-spoofing, secure template storage and independent security review are in place. The current handcrafted image descriptor is experimental and is not equivalent to a production face-recognition model.
6. **Notifications:** integrate and test a real SMS/push/voice provider, delivery callbacks, retry/backoff, opt-out and audit trail. The current service only records an outbox-like notification entry.
7. **ML governance:** the risk model is trained on synthetic data for demonstration. Validate on representative, consented school data, publish precision/recall and subgroup evaluation, calibrate thresholds, and keep a human in the decision loop. Never use predictions as an automated disciplinary decision.
8. **Privacy and security:** add TLS termination, secret management, rate limiting, audit logs, CSRF strategy if cookie auth is introduced, secure headers, database least privilege, encrypted backups, retention policies and a vulnerability review. Student photos and QR images are currently served from the static directory and need authenticated/authorized delivery for production.
9. **Database operations:** add Alembic migrations, backup/restore drills, monitoring, structured logs, error reporting and disaster-recovery procedures. `create_all()` is suitable for this demo but is not a migration strategy.
10. **Frontend delivery:** pin or self-host third-party frontend dependencies, add accessibility and browser/device testing, handle expired tokens gracefully, and test the full QR/camera workflow on target hardware.
11. **Quality assurance:** add concurrency tests, API contract tests, offline/reconnect fault injection, load tests, dependency scanning and a deployment smoke-test pipeline.

## Important scope note

“Industry ready with no flaws” cannot be guaranteed by a code pass or a green unit-test suite. The project is now more secure and testable as an academic demo, but the checklist above is necessary before production use with real student information.
