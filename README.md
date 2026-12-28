# Veelcode Backend

> A platform where developers get real, broken or incomplete codebases and must fix bugs or add features — simulating actual company work instead of algorithmic puzzles.

## Overview

Veelcode tests practical engineering skills: reading code you didn't write, debugging, and extending an existing system. Challenges are grouped by domain (backend, frontend, DevOps), not by programming language.

This repository is the **Django REST API backend**. It handles cookie-based JWT auth, coding tickets and code-review tickets, comments, ticket authoring, daily multiple-choice questions, and grading coding submissions in isolated Docker containers through Celery.

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Framework | Django 6.1 + Django REST Framework 3.18 |
| Database | PostgreSQL via `DATABASE_URL`; falls back to SQLite when unset |
| Auth | `djangorestframework-simplejwt`, tokens in HttpOnly cookies, CSRF-protected |
| Task queue | Celery + Redis (worker for grading, beat for cleanup) |
| Code execution | Docker containers with memory, process-count and time limits |
| Serving | gunicorn + WhiteNoise (static files) |
| Tests / CI | Django test runner (`manage.py test`), GitHub Actions |

---

## Project Structure

```
veelcode-back/
├── config/                  # Settings, root URLs, Celery app, WSGI/ASGI, request size middleware
├── authentication/          # Signup, login, OAuth, refresh, logout, CSRF; cookie JWT auth class
├── users/                   # Custom User, Submission, UserLocation, SocialAccount; profile + activity
├── problems/                # Tickets, pull requests, comments, likes, submitting, grading
│   ├── services/evaluators/ # One evaluator per field (backend / frontend / devops)
│   └── management/commands/seed.py
├── uploader/                # Ticket authoring endpoints (no models of its own)
├── daily_tasks/             # Daily multiple-choice questions and answers
├── evaluators/              # Dockerfiles + pytest plugin for the grading images
├── Dockerfile               # Image for the API, Celery worker and beat
├── docker-compose.yml       # Postgres, Redis, web, worker, beat
├── Dockerfile.evaluator     # Image that runs submitted Django apps
├── build.sh                 # Deploy build: install, collectstatic, migrate
├── ruff.toml                # Lint config
├── .github/workflows/django.yml
└── requirements.txt
```

---

## API Endpoints

Every endpoint needs a logged-in user unless marked **public**. Rate limits come from `throttle_scope` on each view (see [Throttling](#throttling)).

List endpoints are paginated with `?page=N`, 20 items per page. Request bodies over 8 MB are rejected with `413`.

The OpenAPI schema is at `GET /api/schema` and Swagger UI at `GET /api/docs`. Both are for admin (staff) users only.

### Auth — `/api/auth/`

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/auth/csrf/` | **Public.** Sets the `csrftoken` cookie. Call this first. |
| `POST` | `/api/auth/signup/` | **Public.** `username`, `email`, `password`, `password_confirmation`, optional `timezone` (default `UTC`). Sets auth cookies. |
| `POST` | `/api/auth/login/` | **Public.** `identifier` (username or email) + `password`. Sets auth cookies. |
| `GET` | `/api/auth/oauth-state/` | **Public.** Returns `{"state": "..."}` and sets an `oauth_state` cookie (10 minutes). Pass `state` to the provider's authorize URL. |
| `POST` | `/api/auth/google/` | **Public.** `code` and `state` from Google's redirect. `state` must match the `oauth_state` cookie. Creates or links an account and sets auth cookies. |
| `POST` | `/api/auth/github/` | **Public.** `code` and `state` from GitHub's redirect. `state` must match the `oauth_state` cookie. Creates or links an account and sets auth cookies. |
| `POST` | `/api/auth/<provider>/connect/` | `provider` is `google` or `github`. Connects that provider to the logged-in user, so it can be used to log in from then on. `code` and `state` as for social login. Refused if the provider's verified email isn't the account's email (case doesn't matter), if that provider account is connected to another user, or if this user already has a different account from that provider. Returns the user. |
| `DELETE` | `/api/auth/<provider>/connect/` | Disconnects that provider from the logged-in user. `404` if it isn't connected. Refused if the account has no password and this is its only connected provider, since the user couldn't log in anymore. Returns the user. |
| `POST` | `/api/auth/refresh/` | **Public.** Uses the refresh cookie to issue new tokens; the old refresh token is blacklisted. Reusing an already-blacklisted refresh token revokes all of that user's refresh tokens. |
| `POST` | `/api/auth/logout/` | **Public.** Blacklists the refresh token, revokes the current access token, and clears both cookies. |
| `GET` | `/api/auth/me/` | Current user (`id`, `username`, `email`, `connected_providers`, e.g. `["google"]`). Login, signup, refresh and the connect endpoints return the same shape. |

### Tickets and submissions — `/api/tickets/`

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/tickets/` | Accepted tickets, most-submitted first. Paginated (20 per page). Includes `is_code_review`. |
| `GET` | `/api/tickets/<ticket_id>/` | Ticket with `is_code_review`, its visible `files`, `pull_requests`, and `comment_count`. Each file has `id`, `pull_request_id` (or `null` if unlinked), `directory`, `content`, `is_new`, and `is_modified`. Each pull request has `id`, `title`, `description`, and its visible `pr_files`; `is_mergeable` is not returned. Hidden test files are never returned in either list. |
| `POST` | `/api/tickets/<ticket_id>/submit/` | Coding tickets: body `{"files": {"<path>": "<content>"}}`; returns `202` with `submission_id` and `status: "pending"`. Code-review tickets (`is_code_review` is true): body `{"code_review": [{"id": "<pull_request_id>", "is_mergeable": true}]}` with exactly one answer per pull request; graded immediately and returns `201` with the completed submission (`status: "done"`, `ticket_score: null`, and `code_review_score` set to the number of correct answers). Returns `400` if the ticket isn't accepted or the input is invalid; coding submissions also return `429` if too many are pending and `503` if the queue is down. |
| `GET` | `/api/tickets/<submission_id>/score/` | Status, `ticket_score` (`null` for code reviews), `code_review_score`, `ticket_version`, and nested `ticket` of one of your submissions. Note: takes a **submission** id, not a ticket id. |
| `GET` | `/api/tickets/history/` | Your submissions, newest first, with `ticket_score` and `code_review_score`. Paginated. |

File submission limits (`config/settings.py`): at most 200 files, paths up to 255 characters, 1 MB total. Paths must be relative, use `/`, and can't contain `..` or `:`. A file and a folder can't share a path. For coding submissions, at most 2 pending submissions per user and 20 overall are allowed, counting submissions from the last 10 minutes. Code-review submissions complete immediately and don't count toward the pending limit.

### Comments and likes

Comments and likes only work on accepted tickets. Reading, posting, editing, liking and unliking on any other ticket return `404`. You can still delete your own comment.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/tickets/<ticket_id>/comments/` | Paginated comments, each with `like_count` and `liked_by_me`. |
| `POST` | `/api/tickets/<ticket_id>/comments/` | Add a comment (`text`, up to 1000 characters). |
| `PATCH` | `/api/comments/<comment_id>/edit/` | Edit your own comment. |
| `DELETE` | `/api/comments/<comment_id>/delete/` | Delete your own comment. |
| `POST` | `/api/comments/<comment_id>/like/` | Like a comment. Liking twice has no extra effect. |
| `DELETE` | `/api/comments/<comment_id>/unlike/` | Remove your like. |

### Users — `/api/users/`

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/users/profile/` | `user`: your `id`, `username`, `number_of_done_daily_tasks`, `number_of_correct_daily_tasks` and `average_score` over `done` submissions with a `ticket_score` (`null` if there are none). `history`: your paginated submissions with language, framework, difficulty, `ticket_score` (`null` for code reviews), `code_review_score`, and `created_at`, newest first. |
| `GET` | `/api/users/profile/activity/?year=YYYY` | Submissions per day for a year, counted in your timezone. `year` runs from 2026 to the current year. |

### Daily tasks — `/api/daily-tasks/`

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/daily-tasks/<YYYY-MM-DD>/` | That day's questions (at most one per domain), each with `id`, `domain`, `text` and `choices` (`id`, `text`). Returns `400` for a bad date and `404` if there are no questions or the date is after today in your timezone. |
| `POST` | `/api/daily-tasks/<question_id>/answer/` | Body `{"choice_id": "<uuid>"}`. Returns `message` (`correct` / `incorrect`), the chosen choice's `description`, `correct_choice_id` and `correct_description`. Returns `400` if the choice belongs to another question, `404` if the question is dated after your today or has no correct choice, `409` if you already answered it. |

Each question can be answered once per user. Answering increases the user's `number_of_done_daily_tasks`, and a correct answer also increases `number_of_correct_daily_tasks`.

Questions are written in the Django admin: one question per domain per date, and exactly one correct choice per question. Answers are read-only in the admin.

### Ticket authoring — `/api/uploader/`

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/uploader/ticket/` | Create a ticket (`title`, `description`, `difficulty`, `field`, `language`, `framework`, `source`, optional `is_code_review`, default `false`). It starts as `pending`. |
| `POST` | `/api/uploader/ticket/<ticket_id>/content/` | Add files to your own pending ticket in one request: `{"<path>": {"content": "...", "is_hidden": false}}`. All or nothing. Returns `[{id, directory, is_hidden}]`. |
| `POST` | `/api/uploader/content/<ticket_file_id>/update/` | Propose new content for a file in your ticket (`title`, `new_content`). Saved as a pending `UpdateTicket`; the file itself isn't changed until an admin accepts it. |
| `GET` | `/api/uploader/history/` | Update proposals on your tickets, newest first, with their `status`. Paginated. |

`source` is optional and says where the codebase came from: either the URL of the public GitHub repo it was taken from, or, if the repo is private, a short description of that repo.

A path can be stored once per ticket, and a file can't share its path with a folder (`a.py` and `a.py/b.py`). Uploading a path that's already stored is rejected; change it through the update endpoint.

Upload limits: 200 files per ticket, 256K characters per file, 1M characters per ticket.

Tickets are accepted or rejected by changing `status` in the Django admin (path set by `ADMIN_URL_PATH`, default `/admin/`). Set `time_required` there too: the upload API doesn't accept it and the default is `0`. Admin login allows 5 attempts per minute per IP.

When a ticket is rejected, its `rejected_at` is set; it is cleared if the status changes again. A daily Celery beat task deletes the comments of tickets that have been rejected for `REJECTED_TICKET_COMMENTS_KEEP_DAYS` days (30, in `config/settings.py`).

Update proposals are reviewed in the admin with the **Accept selected updates** / **Reject selected updates** actions. Accepting one writes `new_content` to the file, increases the ticket's `version` by 1, and rejects every other pending update for the same file. It fails if the ticket would go over the 1M-character limit. Each submission records the `ticket_version` it was graded against.

---

## Authentication

- Tokens live in **HttpOnly cookies**, never in the response body:
  - `access_token` — path `/`, valid 10 minutes.
  - `refresh_token` — path `/api/auth/` only, valid 14 days. It is replaced on every refresh and the old one is blacklisted.
- Cookies use `SameSite=Lax`, and are HTTPS-only (`Secure`) unless `DEBUG=True`.
- **CSRF:** every non-GET request, including login and signup, must send the `csrftoken` cookie value in an `X-CSRFToken` header. Get the cookie from `GET /api/auth/csrf/`.
- JWTs are signed with `JWT_SIGNING_KEY`, kept separate from `SECRET_KEY` so either can be rotated without breaking the other.
- Social login never attaches Google or GitHub to an existing password account by itself, because signup doesn't verify email addresses. A logged-in user connects them with `/api/auth/<provider>/connect/`.
- The user model is `users.User` (`AUTH_USER_MODEL`). Usernames and emails are unique regardless of case, and usernames can't contain `@`.

---

## Request Flow

### How a request reaches Django

In production the browser only ever talks to the frontend's address. The frontend's Vercel project passes API calls on to this app, so to the browser everything is one site. That is what lets the `SameSite=Lax` cookies and the CSRF cookie work.

```
Browser ──► https://veelcode.vercel.app ──► Vercel ──► https://veelcode.onrender.com ──► Render's proxy ──► gunicorn ──► Django
```

Vercel decides what to do by path (`vercel.json` in the frontend repo):

| Path | What happens |
|------|--------------|
| `/api/...`, `/admin/...`, `/static/...` | Forwarded to this app, with an `x-origin-secret` header added. |
| A file in the frontend build (JS, CSS, images) | Served by Vercel. |
| Anything else | Vercel returns the frontend's `index.html`, and React handles the page. |

A request that goes straight to `veelcode.onrender.com` doesn't carry the secret, so it gets `403`. This also means nobody can fake their IP address (see `NUM_PROXIES` below) by skipping Vercel.

Locally, the Vite dev server does Vercel's job: it forwards `/api` to the backend and rewrites `Origin`, `Referer` and the cookie domain so Django sees a same-origin request. `ORIGIN_SECRET` stays unset locally, so the secret check is off.

### How the frontend makes calls

All calls go through one axios client (`src/api/client.ts` in the frontend repo), which sends cookies with every request.

1. **Before the first write** (any method other than GET, HEAD, OPTIONS or TRACE), it calls `GET /api/auth/csrf/` if there's no `csrftoken` cookie yet. Django sets the cookie.
2. **Every write** sends the `csrftoken` cookie's value back in an `X-CSRFToken` header.
3. **Login or signup** (`POST /api/auth/login/` or `/signup/`) sets the `access_token` and `refresh_token` cookies. JavaScript can't read them; the browser just sends them back.
4. **Normal calls** send `access_token` automatically. `refresh_token` is only sent to `/api/auth/...`, because of its cookie path.
5. **After 10 minutes** the access token expires and calls return `401`. The client then calls `POST /api/auth/refresh/` once, gets new cookies, and repeats the failed call. If the refresh fails too, the user is signed out.
6. **Logout** (`POST /api/auth/logout/`) blacklists the refresh token, revokes the access token and clears both cookies.

### How Django handles a request

**Middleware** runs first, in this order (`MIDDLEWARE` in `config/settings.py`):

1. `OriginSecretMiddleware`: `403` if `ORIGIN_SECRET` is set and the `x-origin-secret` header doesn't match.
2. `RequestSizeLimitMiddleware`: `413` if the body is over 8 MB.
3. `SecurityMiddleware`: redirects plain HTTP to HTTPS (when `DEBUG=False`) and adds HSTS.
4. `CorsMiddleware`: only matters for origins listed in `CORS_ALLOWED_ORIGINS`. With the Vercel proxy, nothing is cross-origin, so it does nothing.
5. `WhiteNoiseMiddleware`: serves `/static/` files (admin CSS and JS) and stops there.
6. Sessions, common, CSRF, auth, messages and clickjacking middleware. Django's own CSRF middleware skips DRF views, which do their own CSRF check (below); it does protect the admin.

**Then the DRF view** runs these steps in order:

1. **Who is calling?** `CookieJWTAuthentication` reads the `access_token` cookie.
   - No cookie: the caller is anonymous.
   - Bad, expired or revoked token: `401`.
   - Valid token: the caller is that user, and for writes the CSRF header is checked too (`403` if missing or wrong).
2. **Allowed?** Most views need a logged-in user (`401` if not). Public views (`PublicAPIView`: signup, login, OAuth, refresh, logout, csrf) skip the cookie check but always check CSRF on writes.
3. **Too many requests?** `ScopedRateThrottle` counts calls per view scope (see [Throttling](#throttling)), keyed by user id when logged in and by IP address otherwise. The IP is read from `X-Forwarded-For` with `NUM_PROXIES`: with Vercel and Render in front, it's `2`. Over the limit: `429`.
4. **Input check:** a serializer validates the body (`400` on bad input).
5. **Work:** the view or a service function reads and writes the database.
6. **Response:** JSON, plus any `Set-Cookie` headers. The browser gets it back through Render and Vercel.

**Coding submissions** don't wait for grading. `POST /api/tickets/<id>/submit/` validates `files`, saves the submission, puts a grading job on the Celery queue in Redis, and returns `202` with a `submission_id`. A Celery worker runs the tests in Docker (see [Code Evaluation Pipeline](#code-evaluation-pipeline)), and the frontend polls `GET /api/tickets/<submission_id>/score/` for the result.

**Code-review submissions** (`is_code_review=true`) are graded synchronously in the submit view. The request supplies a mergeability answer for every pull request and immediately returns `201` with the completed submission, without using Celery or Docker.

---

## Code Evaluation Pipeline

This pipeline applies to coding tickets (`is_code_review=false`). Code-review tickets are scored immediately by the submit endpoint (see [Tickets and submissions](#tickets-and-submissions--apitickets)).

1. `POST /api/tickets/<id>/submit/` validates `files`, creates a `Submission` with `status=pending`, queues the Celery task `evaluate_tasks`, and increases the ticket's `submission_count`.
2. The task picks an evaluator by the ticket's `field` + `framework` (`problems/services/evaluators/__init__.py`):
   - **Backend (Django / DRF):** the user's app runs in a `django-evaluator` container (`migrate`, then `runserver`). The hidden tests run in a separate `veelcode-backend-grader` container and call the app over HTTP.
   - **Frontend (React / Next.js):** the app is built and served in `veelcode-frontend-runner` (Vite build, or `next build` + `next start`). Hidden Playwright tests run from `veelcode-frontend-grader`.
   - **DevOps:** there is no runner. The hidden tests in `veelcode-devops-grader` only read the submission, mounted read-only at `/submission`.
   - Any other field/framework pair fails with "Unsupported ticket type".
3. Only hidden files (`TicketFile.is_hidden=True`) ending in `.py` are run as tests. `conftest.py` is copied but not passed to pytest. The user's own tests never count.
4. The grader writes a JUnit XML report. Score = passed / total × 100, rounded. Failures, errors and skips all count as not passed.
5. The `Submission` becomes `done` with a score, or `failed` with an `error_message` (timeout, out of memory, app did not start, no hidden tests, internal error). It also stores the ticket's current `version` as `ticket_version`.

### Isolation and limits

- Hidden tests never run in the same container or process as user code.
- Backend and frontend: runner and grader share a private Docker network created for that run with `internal=True` (no internet access). DevOps graders run with no network.
- Default limits per container: 512 MB memory (no swap), 128 processes, 1 CPU. Frontend runner gets 2 GB / 256 / 2 CPUs, frontend grader 1 GB / 256 / 2 CPUs; the DevOps grader gets 256 MB.
- Every container runs as a non-root user with all Linux capabilities dropped and `no-new-privileges`. Root filesystems are read-only (except the frontend runner, which needs to build), with an in-memory `/tmp` (64 MB). The Django runner copies the submission into an in-memory `/app` (128 MB); the submission itself is mounted read-only.
- Time: the containers get `time_required + 5` seconds. The Celery task has a soft limit of `time_required + 10` and a hard limit of `+ 20`.
- Docker errors (daemon down, etc.) retry up to 5 times, then the submission fails with "Infra error after retries".
- Every container and network is removed after the run. Each one is also labeled with an expiry time, and Celery beat runs `cleanup_evaluator_leftovers` every 5 minutes to remove any left behind.

---

## Getting Started

### Prerequisites

- Python 3.14 (what CI uses)
- Redis (Celery broker)
- Docker (only needed to actually grade submissions)

### Setup

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # then fill in SECRET_KEY and JWT_SIGNING_KEY
python manage.py migrate
python manage.py runserver
```

### Celery

```bash
redis-server                          # if Redis isn't already running
celery -A config worker -l info       # runs grading tasks
celery -A config beat -l info         # removes leftover evaluator containers every 5 min; daily: flushes expired JWTs, deletes old comments on rejected tickets
```

To skip Redis and the worker during local work, set `CELERY_TASK_ALWAYS_EAGER=True`. Tasks then run inside the request.

### Docker Compose

```bash
cp .env.example .env          # fill in SECRET_KEY, JWT_SIGNING_KEY, POSTGRES_PASSWORD and DOCKER_GID
mkdir -m 1777 -p /tmp/veelcode-evaluator
docker compose up --build
```

Starts Postgres 17, Redis 7, `web` (API on port 8000), `worker` and `beat`. All three app services use the `veelcode-back` image built from `Dockerfile` and read `.env`; Compose overrides `DATABASE_URL` and `REDIS_URL` to point at its own Postgres and Redis. `web` applies migrations on start, then runs gunicorn on `$PORT` (default `8000`). Postgres data is kept in the `postgres-data` volume.

`POSTGRES_PASSWORD` is required and should only use URL-safe characters, since it goes into `DATABASE_URL`.

The worker grades submissions through the host's Docker: it mounts `/var/run/docker.sock` and joins the group `DOCKER_GID` (`getent group docker | cut -d: -f3`). This gives the worker container root-level control of the host's Docker. Build the [evaluator images](#evaluator-images) on the host first. Submissions are written to `/tmp/veelcode-evaluator`, mounted at the same path in the worker so the host's Docker can mount them into the grading containers. Create it as shown above; if Docker creates it, it is owned by root and the worker can't write to it.

### Evaluator images

Build these once on the machine running the Celery worker:

```bash
docker build -t django-evaluator -f Dockerfile.evaluator .
for image in backend-grader frontend-runner frontend-grader devops-grader; do
  docker build -t veelcode-$image -f evaluators/$image.Dockerfile evaluators
done
```

### Seed data

```bash
SEED_PASSWORD=<password> python manage.py seed
```

Creates 10 users (`alice`, `bob`, … with emails `<name>@example.com`, all using `SEED_PASSWORD`), sample tickets for every field with hidden tests, plus GitHub/Google social accounts for every other user, README update requests, comments, likes, a year of submissions, and daily questions (one per domain per day, from 7 days ago to 30 days ahead, picked from a small pool). Only runs when `DEBUG=True`. Safe to run more than once: existing users aren't duplicated, ticket files are rebuilt from the seed file, and days that already have a question keep it. Run it again to extend the daily questions past the 30 days.

---

## Writing hidden tests

Hidden tests are pytest files. The grader plugin (`evaluators/veelcode_grader.py`) provides these fixtures:

| Field | Fixture | What it is |
|-------|---------|------------|
| Backend | `client` | A `requests` session. Paths like `client.get("/api/x/")` go to the app, sent with `Host: localhost`. |
| Backend / Frontend | `app_url` | The app's base URL |
| Frontend | `page` | A Playwright page. `page.goto("/")` opens the app. |
| DevOps | `submission_dir` | A read-only `Path` to the submitted files |

- Django projects must have `manage.py` at the root and must accept `localhost` as a host.
- Before running tests, the plugin waits up to `time_required` seconds for the app to respond. If it never does, the submission fails with "App did not start".
- Frontend apps can only use the packages pre-installed in `evaluators/frontend-runner.Dockerfile` (React 19, Vite 8, Next.js 16, TypeScript 5).
- DevOps tests have `pyyaml` available.
- `time_required` has to cover the app starting up or building, as well as the tests.

---

## Environment Variables

See `.env.example`. Origins must include the scheme (`https://...`), or Django refuses to start.

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | insecure dev key, only when `DEBUG=True` | **Required when `DEBUG=False`**, or Django refuses to start. |
| `JWT_SIGNING_KEY` | insecure dev key, only when `DEBUG=True` | **Required when `DEBUG=False`**, or Django refuses to start. Signs JWTs. |
| `DEBUG` | `False` | Set `True` for local dev. Also turns off the HTTP-to-HTTPS redirect and `Secure` cookies; with `False`, all HTTP requests are redirected. |
| `ALLOWED_HOSTS` | empty | Comma-separated. Required when `DEBUG=False`. |
| `DATABASE_URL` | `sqlite:///db.sqlite3` | e.g. a Postgres URL in production. |
| `POSTGRES_PASSWORD` | — | Only for `docker-compose.yml`, where it is required. URL-safe characters only. |
| `DOCKER_GID` | — | Only for `docker-compose.yml`, where it is required. Group id of the host's `docker` group, so the worker can use the Docker socket. |
| `REDIS_URL` | `redis://localhost:6379/0`, only when `DEBUG=True` or testing | **Required when `DEBUG=False`**. Celery broker and cache (throttling, revoked access tokens). |
| `CELERY_BROKER_URL` | `REDIS_URL` | Overrides the broker. |
| `CELERY_RESULT_BACKEND` | none | Optional. |
| `CELERY_TASK_ALWAYS_EAGER` | `False` | Run tasks inside the request instead of a worker. |
| `CORS_ALLOWED_ORIGINS` | empty | Comma-separated frontend origins. Credentials are allowed, so they must be exact. |
| `CSRF_TRUSTED_ORIGINS` | empty | Usually the same as `CORS_ALLOWED_ORIGINS`. |
| `SECURE_HSTS_SECONDS` | `3600` if `DEBUG` is off, else `0` | Tells browsers to use HTTPS only, for this many seconds. Raise to `31536000` once HTTPS is confirmed working. |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | on if `DEBUG` is off | Applies HSTS to subdomains too. |
| `SECURE_HSTS_PRELOAD` | `False` | Only for an owned domain you will submit to the browser preload list. Hard to undo. |
| `AUTH_COOKIE_DOMAIN` | none | Only for sharing cookies across subdomains. |
| `NUM_PROXIES` | `1` | Number of reverse proxies in front of the app. Used to find the real client IP for rate limits. Set `2` when the frontend's Vercel project proxies requests here, since Render adds its own proxy. |
| `ORIGIN_SECRET` | none | When set, any request without a matching `x-origin-secret` header gets `403`. Use the same value as the frontend Vercel project's `ORIGIN_SECRET`, so the app is only reachable through Vercel and clients can't fake their IP for rate limits. |
| `ADMIN_URL_PATH` | `admin/` | Path of the Django admin. Change it in production. |
| `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `GOOGLE_OAUTH_REDIRECT_URI` | empty | Google sign-in. Scopes `openid email`. Unset means `/api/auth/google/` answers `400`. |
| `GITHUB_OAUTH_CLIENT_ID`, `GITHUB_OAUTH_CLIENT_SECRET`, `GITHUB_OAUTH_REDIRECT_URI` | empty | GitHub sign-in. Scopes `read:user user:email`. Unset means `/api/auth/github/` answers `400`. |
| `EMAIL_BACKEND` | console if `DEBUG`, else SMTP | |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` | `587`, TLS on | SMTP settings. |
| `SEED_PASSWORD` | — | Only for `manage.py seed`. |

---

## Throttling

Defined in `config/settings.py` under `REST_FRAMEWORK.DEFAULT_THROTTLE_RATES`, applied per view with `throttle_scope`.

| Scope | Rate | Used by |
|-------|------|---------|
| `send-tickets` | 20/min | Ticket list |
| `send-content` | 20/min | Ticket detail |
| `submit` | 3/min | Submit |
| `submit-details` | 40/min | Submission score |
| `history` | 20/min | Submission history |
| `comments-read` | 60/min | Reading comments |
| `comment` | 20/min | Creating, editing, deleting comments |
| `like` / `unlike` | 40/min | Likes |
| `profile` | 20/min | Profile |
| `activity-track` | 20/min | Activity |
| `upload-ticket` | 3/min | Creating tickets |
| `upload-files` | 10/min | Adding files to a ticket |
| `update-ticket` | 10/min | Proposing file updates |
| `updates-history` | 20/min | Update proposal history |
| `daily-task` | 5/min | Daily tasks and answering them |
| `auth-signup` | 10/hour | Signup |
| `auth-login` | 10/min | Login |
| `auth-refresh` | 20/min | Refresh |
| `auth-social` | 10/min | Google and GitHub sign-in |
| `auth-state` | 20/min | OAuth state |

`send-score` is defined but no view uses it.

---

## Data Models

**`users.User`** — extends `AbstractUser`. `username` and `email` are unique, case-insensitive. `number_of_done_daily_tasks` and `number_of_correct_daily_tasks` count daily task answers.

**`users.UserLocation`** — one per user. `timezone` (default `UTC`), set at signup, used by the activity endpoint.

**`users.SocialAccount`** — `user`, `provider` (`google` / `github`), `provider_user_id`, `created_at`. One row per provider account.

**`users.Submission`** — `id` (UUID), `user`, `ticket`, `ticket_score` (0–100 for coding submissions; `null` for code reviews), `code_review_score` (number of correct mergeability answers for code reviews; defaults to `0`), `ticket_version` (the ticket version it was graded against), `status` (`pending` / `done` / `failed`), `error_message`, `created_at`.

**`problems.Ticket`** — `id` (UUID), `title`, `description`, `difficulty` (easy/medium/hard), `field` (backend/frontend/devops), `language`, `framework`, `source` (public GitHub repo URL, or a description of the private repo; max 255 characters), `time_required` (seconds, default 0), `status` (pending/accepted/rejected), `submission_count`, `version` (starts at 1, +1 per accepted update), `is_code_review` (default `false`), `rejected_at` (set when the status becomes rejected, cleared otherwise), `created_by` (`PROTECT`: a user who created tickets can't be deleted), `created_at`.

**`problems.PullRequest`** — `id` (UUID), `ticket`, `title`, `description`, `is_mergeable` (default `false`). Deleting a ticket deletes its pull requests.

**`problems.TicketFile`** — `id` (UUID), `ticket`, `pull_request` (optional; cleared if the pull request is deleted), `directory` (file path), `content`, `is_new` and `is_modified` (change flags, default `false`), `is_hidden` (hidden test files, never sent to users).

**`problems.UpdateTicket`** — a proposed change: `id` (UUID), `title`, `ticket`, `ticket_file`, `new_content`, `status` (pending/accepted/rejected), `created_at`.

**`problems.Comment`** — `user` (kept as `null` if the user is deleted), `ticket`, `text`, `like_count`, `created_at`.

**`problems.Like`** — `user`, `comment`, `created_at`. One like per user per comment.

**`daily_tasks.Question`** — `id` (UUID), `domain` (backend/frontend/devops), `text`, `date` (default today). One question per domain per date.

**`daily_tasks.Choice`** — `id` (UUID), `question`, `text`, `is_correct`, `description` (explanation shown after answering). At most one correct choice per question.

**`daily_tasks.DailyTaskAnswer`** — `id` (UUID), `user`, `question`, `choice`, `is_correct`, `created_at`. One answer per user per question.

---

## Development

### Tests

```bash
python manage.py test                                    # everything
python manage.py test problems                           # one app
python manage.py test problems.tests.test_views          # one module
RUN_DOCKER_TESTS=1 python manage.py test problems.tests.test_live_docker   # real containers
```

The live Docker tests are skipped unless `RUN_DOCKER_TESTS=1`. They need a running Docker daemon and the evaluator images.

Tests create a throwaway test database on whatever server `DATABASE_URL` points to. If your `.env` points at a remote Postgres, run with `DATABASE_URL=sqlite:///db.sqlite3` for a fast local run.

### Lint

```bash
ruff check .
```

Configured in `ruff.toml` (migrations are excluded). CI runs it on every push and pull request.

### CI

`.github/workflows/django.yml` runs on every push and pull request: `ruff check .`, `check`, `check --deploy`, a check that no migrations are missing, `migrate`, then the full test suite.

### Database changes

```bash
python manage.py makemigrations
python manage.py migrate
```

Never edit an applied migration — create a new one.

### Adding an endpoint

1. Validate input in a serializer.
2. Keep the view thin; put logic in a service function (see `authentication/services.py`, `problems/services/`).
3. Set a `throttle_scope` and add its rate to settings.
4. Register the URL in the app's `urls.py`.
5. Write tests for the success case and at least one failure case.

### Deploy

`build.sh` installs dependencies, runs `collectstatic` and applies migrations. Serve with `gunicorn config.wsgi`. Static files are served by WhiteNoise. The Celery worker needs Docker access and the evaluator images.

The frontend on Vercel proxies `/api/`, the admin path and `/static/` to this app, so the browser sees one site and the `SameSite=Lax` cookies and CSRF work unchanged. Set `ORIGIN_SECRET` to match Vercel's, `NUM_PROXIES=2`, `CSRF_TRUSTED_ORIGINS` to the frontend origin, and `ALLOWED_HOSTS` to this app's own host. `CORS_ALLOWED_ORIGINS` isn't needed for that setup. See [Request Flow](#request-flow).

---

## License

Proprietary — internal use only.
