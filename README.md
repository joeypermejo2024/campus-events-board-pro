# Campus Events Pro Plus

The seminar's **Campus Events Board**, rebuilt as a small production-style product and then
hardened: real accounts, rotating refresh tokens, organizers who own their events, RSVPs with
capacity, an audit log, structured errors, request IDs, rate limiting, CI, and a redesigned React
UI.

It is still a teaching codebase. The goal is that a junior developer can open any file, follow it
from top to bottom, and understand why it exists — without a repository layer, service layer, or
state library getting in the way.

> `reference/campus-events-pro/` is the original version used in the seminar. This folder is an
> independent copy; nothing here modifies the reference.

---

## Read this first

If you have 30 minutes, read these in order. Each one builds on the previous file.

### Backend

| # | File | What to notice |
| --- | --- | --- |
| 1 | `backend/app/main.py` | How middleware, error handlers, routers, and the SPA mount fit together. |
| 2 | `backend/app/config.py` | Every setting in one place, including production fail-fast checks. |
| 3 | `backend/app/models.py` | The whole database schema in ~200 readable lines. |
| 4 | `backend/app/security.py` | Password hashing, access JWTs, and opaque refresh/reset tokens. |
| 5 | `backend/app/routers/auth.py` | Register → login → refresh → logout, plus password reset. |
| 6 | `backend/app/routers/events.py` | Ownership rules and the RSVP capacity check. |
| 7 | `backend/tests/test_events.py` | The business rules written as executable examples. |

### Frontend

| # | File | What to notice |
| --- | --- | --- |
| 1 | `frontend/src/api/client.ts` | One typed fetch client, error-envelope parsing, single-flight refresh. |
| 2 | `frontend/src/auth/AuthContext.tsx` | The only place that decides who is signed in. |
| 3 | `frontend/src/App.tsx` | Page-level state: filters, drawer, dialogs, and mutations. It reads like a map of the app. |
| 4 | `frontend/src/hooks/useEvents.ts` | A small data hook: abort stale requests, expose status/error/reload. |
| 5 | `frontend/src/components/EventDrawer.tsx` | Native `<dialog>` side sheet with RSVP and organizer controls. |
| 6 | `frontend/src/styles/tokens.css` | Colors, spacing, type scale, and dark mode in one file. |

There are only a few comments in the codebase, and they are deliberate: the refresh-token
rotation, the RSVP row lock, the theme bootstrap, and the "first render" auth refresh. Everything
else is expected to explain itself through names.

---

## What changed from the reference app

| Area | Reference | Pro Plus |
| --- | --- | --- |
| Accounts | Seeded admin + login | Registration, admin/organizer/member, self-service password reset |
| Sessions | One 8-hour JWT | 15-minute access JWT + 14-day rotating refresh token, revocation on logout/password change |
| Permissions | Admin or nothing | Organizers own their events; admins manage all; members RSVP |
| Domain | Events only | Categories, capacity, RSVPs, activity audit log |
| API | `/api`, ad-hoc errors | `/api/v1`, consistent error envelope, request IDs, rate limits, `/ready` probe |
| UI | Flat card grid | Hero + next-event spotlight, category chips, detail drawer, toasts, dark mode |
| Ops | Docker + `npm install` | `npm ci`, non-root container, CI (ruff + pytest + frontend build), production secret checks |
| Docs | Setup only | Reading guide, auth tradeoffs, API reference, production checklist |

---

## URLs

| What | URL |
| --- | --- |
| Web app (runner, Docker, or built preview) | <http://localhost:8000> |
| Swagger UI | <http://localhost:8000/docs> |
| Liveness / readiness | <http://localhost:8000/api/health> · <http://localhost:8000/api/ready> |
| Vite dev server | <http://localhost:5173> |

---

## Quick start (one command)

From the project root:

```bash
./run.sh
```

The first run:

1. creates `backend/.venv` if it does not exist and installs the Python dependencies,
2. runs `npm ci` if `frontend/node_modules` is missing, then builds the React app,
3. creates and seeds `backend/dev.db` (SQLite — no PostgreSQL or Docker needed),
4. serves the API and the built UI together at <http://127.0.0.1:8000>.

Later runs reuse the virtualenv, `node_modules`, and database, so they are much faster. Stop with
`Ctrl+C`.

You only need **Python 3.12+** and **Node.js 20+** on your PATH. The script also looks in
`~/.local/node/bin` for Node.

Useful overrides:

```bash
PORT=8001 ./run.sh                    # different port
HOST=0.0.0.0 ./run.sh                 # reachable from other devices
rm backend/dev.db && ./run.sh         # start over with fresh demo data
DATABASE_URL=postgresql+psycopg://... ./run.sh   # use PostgreSQL + Alembic instead
```

The runner defaults to SQLite even if `.env` contains a `DATABASE_URL`. Export `DATABASE_URL` to
use Postgres; in that case the script runs `alembic upgrade head` first.

If `./run.sh` is not executable after copying the folder, run `chmod +x run.sh` or invoke it with
`bash run.sh`.

### Demo accounts

With `SEED_DEMO_USERS=true` (the default in `.env.example`):

| Role | Email | Password |
| --- | --- | --- |
| Admin | `ADMIN_EMAIL` from `.env` (dev default `admin@example.com`) | `ADMIN_PASSWORD` (dev default `change-me-now`) |
| Organizer | `organizer@example.com` | `demo-password-123` |
| Member | `member@example.com` | `demo-password-123` |

Sign in as the member to try RSVP and cancellation. Sign in as the organizer to publish an event
and see the organizer-only delete control on your own events.

**For a real deployment**, set `SEED_DEMO_USERS=false` and `SEED_EVENTS=false`, then change the
admin password. Known demo credentials do not belong in production.

---

## Alternative: Docker Compose

```bash
cp .env.example .env
```

Now edit `.env`. Three values matter for a production-style run:

```bash
openssl rand -hex 32     # paste into JWT_SECRET
```

- `JWT_SECRET` — 32+ random characters
- `ADMIN_PASSWORD` — 12+ characters
- `POSTGRES_PASSWORD` — anything for local use

Then:

```bash
docker compose up --build
```

Open <http://localhost:8000>. On startup the container:

1. waits for PostgreSQL's health check,
2. runs `alembic upgrade head`,
3. seeds the admin, demo users, categories, and ten upcoming events (idempotent),
4. serves the API and the compiled React app as one origin, as a non-root user.

The API refuses to start in production with the development `JWT_SECRET` or `ADMIN_PASSWORD`
values from `.env.example`, so replace them before starting.

---

## Local development

Prefer to wire each piece yourself, or work on the frontend with hot reload? Use this path. For
the fastest first run, `./run.sh` is still the recommended option.

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

# from the repository root: cp .env.example .env
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

For a quick look without PostgreSQL, use a SQLite database and let the seed create the tables:

```bash
DATABASE_URL=sqlite:///./dev.db python -m app.seed --create-tables
DATABASE_URL=sqlite:///./dev.db uvicorn app.main:app --reload --port 8000
```

`--create-tables` is deliberately SQLite-only. Alembic's migrations are the source of truth for
PostgreSQL, so use `alembic upgrade head` there.

### Frontend

```bash
cd frontend
npm ci
npm run dev
```

Vite proxies `/api` to `http://localhost:8000`. The backend allows `http://localhost:5173` in
development through `CORS_ORIGINS`.

### Checks

```bash
cd backend
ruff check .
pytest                 # 63 tests, SQLite, no PostgreSQL required

cd ../frontend
npm run build          # tsc --noEmit + vite build
```

CI runs the same commands (`.github/workflows/ci.yml`). If you copy this folder into an existing
repository, move the workflow to that repository's root and keep the `working-directory` paths.

---

## Architecture

```
campus-events-pro-plus/
├── backend/
│   ├── app/
│   │   ├── main.py            app wiring, health/ready, SPA fallback
│   │   ├── config.py          settings + production guards
│   │   ├── database.py        engine, session, Base
│   │   ├── models.py          User, Event, Category, Registration, tokens, audit
│   │   ├── schemas.py         Pydantic request/response models
│   │   ├── security.py        Argon2, JWTs, opaque tokens, dependencies
│   │   ├── errors.py          AppError + the error envelope handlers
│   │   ├── observability.py   request IDs, JSON request log, security headers
│   │   ├── rate_limit.py      in-memory sliding window for auth routes
│   │   ├── mailer.py          console or SMTP password-reset mail
│   │   ├── audit.py           one helper that writes audit entries
│   │   ├── seed.py            idempotent demo data
│   │   └── routers/           auth, events, categories, audit
│   ├── migrations/            Alembic 0001 + 0002
│   └── tests/                 auth, events, audit
├── frontend/
│   └── src/
│       ├── api/               types + fetch client
│       ├── auth/              AuthContext
│       ├── hooks/             useEvents, useNextEvent, useCategories, useTheme, useDebouncedValue
│       ├── components/        one component per file, plus a CSS module
│       ├── styles/            tokens.css + global.css
│       └── App.tsx            page composition
├── run.sh                     one-command local runner (SQLite, no Docker)
├── .env.example               settings for Docker / Postgres runs
├── Dockerfile                 Node build stage → non-root Python runtime
├── docker-compose.yml         required secrets, health checks, restart policy
└── docker/entrypoint.sh       migrate → seed → uvicorn
```

Deliberate choices:

- **No repository/service layer.** Routes are short and explicit. If a query gets complex, the
  helper sits next to the route that uses it (`_event_out`, `_registered_count`).
- **One origin in production.** FastAPI serves `frontend/dist`; `/api/*` is registered first so
  the SPA fallback cannot swallow API requests.
- **Schema as code.** Alembic is the source of truth for PostgreSQL; tests build the same schema
  from the models for speed.

---

## API reference

Everything lives under `/api/v1` except the two probes. Interactive docs:
<http://localhost:8000/docs>.

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/api/health` | — | Liveness (no database) |
| GET | `/api/ready` | — | Readiness; runs `SELECT 1`, returns 503 if the DB is down |
| POST | `/api/v1/auth/register` | — | JSON `{email, password}` → 201, role `member` |
| POST | `/api/v1/auth/login` | — | OAuth2 form (`username` = email) → access + refresh pair |
| POST | `/api/v1/auth/refresh` | — | JSON `{refresh_token}` → new pair; rotates the token |
| POST | `/api/v1/auth/logout` | — | JSON `{refresh_token}` → 204; revokes it |
| GET | `/api/v1/auth/me` | Bearer | Current user |
| POST | `/api/v1/auth/change-password` | Bearer | Current + new password; revokes all sessions |
| POST | `/api/v1/auth/forgot-password` | — | Always 202 (no account enumeration) |
| POST | `/api/v1/auth/reset-password` | — | Reset token + new password |
| GET | `/api/v1/categories` | — | Six seeded categories |
| GET | `/api/v1/events` | optional | Search, category, upcoming, sort, order, page |
| GET | `/api/v1/events/next` | optional | Soonest upcoming event, or `null` |
| GET | `/api/v1/events/{id}` | optional | One event |
| POST | `/api/v1/events` | Organizer/admin | Create; you become the owner |
| PATCH | `/api/v1/events/{id}` | Owner/admin | Partial update |
| DELETE | `/api/v1/events/{id}` | Owner/admin | Delete event and its RSVPs |
| PUT | `/api/v1/events/{id}/rsvp` | Bearer | RSVP; idempotent |
| DELETE | `/api/v1/events/{id}/rsvp` | Bearer | Cancel; idempotent |
| GET | `/api/v1/events/{id}/registrations` | Owner/admin | Guest list |
| GET | `/api/v1/audit-logs` | Admin | Paginated audit trail |

`GET /events` query parameters:

| Name | Values | Default |
| --- | --- | --- |
| `search` | up to 80 chars, title/venue/description | `""` |
| `category` | category slug | none |
| `upcoming` | `true` / `false` | `false` |
| `sort` | `date`, `title`, `created_at` | `date` |
| `order` | `asc`, `desc` | `asc` |
| `page` | ≥ 1 | `1` |
| `page_size` | 1–50 | `10` |

Event responses include `category`, `capacity`, `registered_count`, `is_full`, `my_rsvp`, and
`owner_id`. `my_rsvp` is filled in when you send a Bearer token, and is `null` for guests.

### Errors

Every failure uses one envelope:

```json
{
  "error": {
    "code": "event_full",
    "message": "This event is full.",
    "request_id": "a1b2c3d4e5f6",
    "details": []
  }
}
```

The same request ID is returned in the `X-Request-ID` response header and written to the JSON
request log, which makes "what happened to this request?" answerable from a bug report.

Frequent codes: `email_taken` (409), `event_full` (409), `event_passed` (409), `invalid_reset_token`
(400), `rate_limited` (429), `unknown_category` (422). Validation errors return `422` with a
`details` array of `{field, message}`.

---

## Auth design, in one page

**Login** returns:

```json
{
  "access_token": "eyJ...",
  "refresh_token": "c1f...",
  "token_type": "bearer",
  "expires_in": 900
}
```

- The **access token** is a JWT (`sub`, `type`, `jti`, `iat`, `exp`) valid for 15 minutes.
- The **refresh token** is a random opaque string valid for 14 days. Only its SHA-256 hash is
  stored, so a database leak does not hand out live sessions.
- Refreshing **rotates** the token: the old one is revoked and a new one is issued in the same
  `family_id`.
- If an already-rotated token is presented again, the API assumes theft and revokes the whole
  family. Every session from that login has to start over.
- Logout, change-password, and reset-password revoke refresh tokens server-side. Access tokens
  simply expire within 15 minutes; that tradeoff is normal for stateless JWTs.
- The frontend stores both tokens in `localStorage` and refreshes on the first 401. Parallel
  requests share a **single** refresh promise so the rotating token is never spent twice.

**Tradeoff:** `localStorage` is readable by JavaScript, so an XSS bug can steal tokens. That is
acceptable for a classroom app and common in small products. For a high-security deployment, keep
the refresh token in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie and leave only the short-lived
access token in memory. The rest of the design (rotation, families, revocation) stays the same.

Default role rules:

| Action | Guest | Member | Organizer | Admin |
| --- | --- | --- | --- | --- |
| Browse events | ✓ | ✓ | ✓ | ✓ |
| RSVP / cancel | — | ✓ | ✓ | ✓ |
| Create event | — | — | ✓ | ✓ |
| Edit/delete own event | — | — | ✓ | ✓ |
| Edit/delete any event | — | — | — | ✓ |
| Guest list | — | — | owner | ✓ |
| Audit log | — | — | — | ✓ |

RSVP is race-safe: the event row is locked with `SELECT … FOR UPDATE`, the capacity is checked
inside the transaction, and a full event returns `409 event_full`. RSVP and cancel are idempotent,
so a double-click will not create duplicates or errors.

### Password reset in development

1. Click **Forgot your password?** in the sign-in dialog.
2. The API returns 202 whether or not the account exists.
3. With no SMTP configured, the reset link is printed to the **API log** (never in production).
4. Open the link: `http://localhost:8000/?reset_token=...`. The UI detects the token and opens the
   "choose a new password" view.
5. Resetting revokes every existing session for that account.

Set `SMTP_*` and `MAIL_FROM` to send real mail. `PUBLIC_APP_URL` controls the link host.

---

## Configuration

All settings live in `backend/app/config.py` and can be set through environment variables or
`.env`.

| Variable | Default | Notes |
| --- | --- | --- |
| `DATABASE_URL` | local PostgreSQL | SQLAlchemy URL |
| `ENVIRONMENT` | `development` | `production` enables strict checks and HSTS |
| `JWT_SECRET` | dev value | Must be 32+ chars in production |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | demo values | Admin is created by the seed |
| `ACCESS_TOKEN_MINUTES` | `15` | |
| `REFRESH_TOKEN_DAYS` | `14` | |
| `PASSWORD_RESET_MINUTES` | `30` | |
| `SEED_DEMO_USERS` / `SEED_EVENTS` | `true` | Turn off in production |
| `RATE_LIMIT_ENABLED` | `true` | In-memory, per process |
| `AUTH_RATE_LIMIT_PER_MINUTE` | `10` | Register/login/refresh/forgot/reset |
| `PUBLIC_APP_URL` | `http://localhost:8000` | Reset links |
| `SMTP_HOST` … | empty | Empty means console mailer |
| `CORS_ORIGINS` | `http://localhost:5173` | Development only |

In production the app refuses to start with a short/default `JWT_SECRET` or `ADMIN_PASSWORD`.

Rate limiting is intentionally a tiny in-memory sliding window: easy to read, fine for one API
process. Behind more than one worker or instance, move it to Redis so all processes share counts.

---

## Smoke test

```bash
curl http://localhost:8000/api/ready

TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -d "username=organizer@example.com&password=demo-password-123" \
  | python -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

curl "http://localhost:8000/api/v1/events?upcoming=true&page_size=3" | python -m json.tool

curl -X POST http://localhost:8000/api/v1/events \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"Robotics Demo","date":"2026-12-10","venue":"Hall B","capacity":20}'
```

Then sign in as `member@example.com` in the UI and RSVP to the new event. The organizer sees the
count rise; the drawer and card stay in sync.

### UI checklist

- [ ] Hero shows the soonest event; "View & RSVP" opens the detail sheet.
- [ ] Search filters title, venue, and description; category chips and "Upcoming only" compose.
- [ ] Opening a card shows capacity, your RSVP state, and organizer delete when you own it.
- [ ] RSVP shows a toast, increments the count, and survives a refresh.
- [ ] Sign-up creates a member account and signs in immediately.
- [ ] Forgot-password prints a link in the API log; the link opens the reset view.
- [ ] Dark-mode toggle persists across reloads.
- [ ] At mobile width the detail sheet becomes a bottom sheet and the header wraps cleanly.

---

## Production checklist

- [ ] `ENVIRONMENT=production`, real `JWT_SECRET` (32+), strong `ADMIN_PASSWORD`.
- [ ] `SEED_DEMO_USERS=false`, `SEED_EVENTS=false`.
- [ ] TLS in front of the API; same-origin frontend, so no wildcard CORS.
- [ ] Managed PostgreSQL with backups; run `alembic upgrade head` before serving.
- [ ] SMTP configured for password reset.
- [ ] Redis-backed rate limiting if you run more than one API process.
- [ ] Move refresh tokens to `HttpOnly` cookies if your threat model needs it.
- [ ] Ship logs and the `X-Request-ID` header to your observability tool.
- [ ] Add waitlists, image uploads, and email verification as the next vertical slices.

---

## Out of scope (and good next exercises)

Social OAuth, email verification, a real mail provider integration beyond SMTP, Redis rate limits,
waitlists, image uploads, an event edit UI, frontend unit tests, and Prometheus metrics. These are
honest next steps, not hidden TODOs.

---

## Troubleshooting

**`./run.sh: Permission denied`**
Run `chmod +x run.sh`, or start it with `bash run.sh`.

**`./run.sh` says Python 3.12+ or Node 20+ is missing**
Install the missing runtime and make sure it is on your PATH. Node installed under
`~/.local/node/bin` is picked up automatically. On Debian/Ubuntu, Python venvs need the
`python3.12-venv` package.

**Port 8000 is already in use**
Start on another port with `PORT=8001 ./run.sh`.

**I want a clean local database**
Stop the runner, then `rm backend/dev.db && ./run.sh`. The seed recreates the same demo data.

**`Value error … JWT_SECRET` in production**
The guard is doing its job. Generate a 32+ character secret and rebuild.

**`docker compose up` complains that `JWT_SECRET` / `ADMIN_PASSWORD` / `POSTGRES_PASSWORD` is
required**
Fill those values in `.env`; compose refuses to start with empty secrets.

**I changed the admin password but the old one still works**
The seed only creates a user when missing. Reset the database (`rm backend/dev.db` locally, or
`docker compose down -v`, which deletes all data) or change the password through the UI/API.

**I forgot the password reset link**
In development it is in the API log. Set `SMTP_*` for real delivery. Production never logs tokens.

**401 after a while**
Access tokens last 15 minutes. The client refreshes automatically; if the refresh token is
expired or revoked you will be signed out and need to sign in again.

**429 on login**
The auth rate limit is working. Wait a minute, or raise `AUTH_RATE_LIMIT_PER_MINUTE` in
development only.

**The UI is stale after pulling code**
`./run.sh` rebuilds the frontend on every run. The Docker image needs
`docker compose up --build`.
