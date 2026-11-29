# Warehouse Management (React + TS / Django REST)

## Run
```
cd backend && pip install -r requirements.txt
python manage.py migrate && python manage.py seed && python manage.py runserver   # :8000
cd frontend && npm install && npm run dev                                          # :5173 (proxies /api)
python manage.py test                                                              # backend tests
```
Seed logins: `admin / Admin#12345`, `auditor / Auditor#12345`, `tech / Tech#12345` (synthetic; change before any real use).
Run `python manage.py makemigrations core` first if no migrations folder exists.

## Key decisions
- **Auth**: DRF token auth (stored in localStorage; simple, explicit logout/revocation). Role stored in `Profile`. Every endpoint enforces roles server-side (`core/views.py`); UI only mirrors it.
- **Roles**: Admin = everything (incl. load/unload, dashboard). Technician = map, shuttle, load/unload. Auditor = read-only + dashboard.
- **Model**: 25 `Location` rows (A1 flagged transfer). `Pallet` = stock currently held; `OneToOne(location)` + unique number/barcode make double-occupancy and duplicates impossible at DB level; load/unload run in `transaction.atomic` with `select_for_update`. Unload *deletes* the pallet (A1 is transient) and writes an immutable `Movement` log.
- **Validation**: location A–E/1–5, A1 rejected as a destination; quantity integer 1–100000; required fields trimmed; pallet number and barcode must be unique among in-stock pallets (re-use after unload is allowed). Conflicts return 409 with a clear message (e.g. two sessions loading the same slot; second gets "already occupied"). Unloading an empty slot returns 409.
- **User admin**: admins create auditor/technician users, change roles, reset passwords (revokes token), remove access (soft-deactivation keeps movement attribution, revokes token). Admins cannot modify themselves or other admins via API (prevents lock-out); password strength validated.
- **Live updates**: 4 s polling of `/api/warehouse` (+ refetch on tab focus and after each action); dashboard/shuttle 5 s.
- **Dashboard history**: daily value = **end-of-day occupied pallet count** (free = 24 − occupied). The 6 past days come from `Snapshot` rows (seeded with RNG seed 42, so reproducible); **today is the live current count**, so the last bar always matches the map. In production run `python manage.py snapshot` daily at 23:59 UTC. Missing days show "n/a" rather than invented values. Seeded history is synthetic and not derived from the movement log.
- **Shuttle**: single DB row (`SHUTTLE-01`), read-only.

## Limitations
- History is snapshot-based, not reconstructed from movements; timezone fixed to UTC.
- No rate limiting, no audit of failed logins, no websockets; token in localStorage (XSS-exposed; use HttpOnly cookies + CSRF in production).
- Plain CSS, no component library; frontend tests not included.
- The code was written without network access in the authoring environment, so it has **not been executed**: run the backend tests and `npm run build` first.
