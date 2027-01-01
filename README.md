# Executive

An AI-powered personal productivity and operations assistant: a personal AI chief of staff that will plan and carry out tasks, with user approval for sensitive actions.

> **Status:** M0 (foundation) and M1 (accounts and authentication) are complete. Next is M2 (core productivity APIs).

## Stack

- Python 3.13, FastAPI
- MySQL 8.4, SQLAlchemy, Alembic
- Redis
- Pytest, GitHub Actions
- Planned: Celery, OpenAI API, and a React and TypeScript frontend

## Prerequisites

- Python 3.13
- Git
- Docker Desktop, or Docker Engine with Compose

## Getting started

### 1. Clone and install

```bash
git clone <your-repository-url> executive
cd executive
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS or Linux
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
```

| Variable          | Purpose                                 | Local default                     |
| ----------------- | --------------------------------------- | --------------------------------- |
| `ENVIRONMENT`     | Environment name                        | `development`                     |
| `LOG_LEVEL`       | Logging level                           | `INFO`                            |
| `DATABASE_URL`    | MySQL connection                        | `executive` database on port 3307 |
| `REDIS_URL`       | Redis connection                        | `redis://127.0.0.1:6379/0`        |
| `FRONTEND_ORIGIN` | Allowed CORS origin                     | `http://localhost:5173`           |
| `JWT_SECRET`      | Signs access tokens (32+ characters)    | Generate your own                 |
| `COOKIE_SECURE`   | Send the refresh cookie over HTTPS only | `false` locally                   |
| `EMAIL_BACKEND`   | `console` or `resend`                   | `console`                         |
| `RESEND_API_KEY`  | Resend API key                          | Empty                             |
| `EMAIL_FROM`      | Sender address                          | Example address                   |

Never commit `.env`. The passwords in `.env.example` and `docker-compose.yml` are for local development only.

### 3. Start services and migrate

```bash
docker compose up -d
docker compose ps        # wait until MySQL shows "healthy"
alembic upgrade head
```

### 4. Run the API

```bash
uvicorn app.main:app --reload
```

- Health check: http://127.0.0.1:8000/api/v1/health
- Swagger UI: http://127.0.0.1:8000/docs

## Testing

With MySQL and Redis running:

```bash
pytest
```

Tests use the separate `executive_test` database. Set `TEST_DATABASE_URL` to point them elsewhere. CI applies migrations and runs the tests on every push and pull request.

## Migrations

```bash
alembic revision --autogenerate -m "describe the change"
alembic upgrade head
alembic current
```

Review each generated migration before applying it. New models must be imported in `app/models/__init__.py`, or Alembic will not detect them.

## Project structure

```text
app/
  main.py          Application entry point
  api/routes/      HTTP endpoints
  core/            Configuration, logging, errors, middleware
  database/        SQLAlchemy base and sessions
  models/          Database models
  schemas/         Pydantic schemas
  services/        Business logic
  agent/           Agent engine, tools, memory, integrations
  workers/         Background jobs
migrations/        Alembic migrations
tests/             Automated tests
docker/            Database initialisation
```

## Conventions

- API routes live under `/api/v1`.
- Responses use a common envelope: `success`, `data` and `message`, or `success` and `error`.
- Every response carries an `X-Request-ID` header for tracing.
- Timestamps are stored in UTC.
- Routes that access the database use `def`, not `async def`, because database access is synchronous.

## Troubleshooting

| Problem                            | Fix                                                                                |
| ---------------------------------- | ---------------------------------------------------------------------------------- |
| Port already in use                | Change the host port in `docker-compose.yml` and `.env`                            |
| Access denied on the test database | Run `docker compose down -v`, then `docker compose up -d`. This erases local data. |
| `No module named app`              | Run commands from the project root with the virtual environment active             |
| Health returns 503                 | Check both containers and read the logged exception                                |
