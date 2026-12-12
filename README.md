# Apex Close

Autonomous month-end close orchestration for Apex Capital Partners' eight-company portfolio. The implementation keeps accounting calculations deterministic and evidence-based, while Agno/Gemini supplies bounded typed decisions and commentary when `GOOGLE_API_KEY` is configured.

> Video demo: not recorded yet. Add the unlisted link here after recording; no placeholder link is claimed as complete.

## Quick start

Local Python (works without Docker, Redis, or a Gemini key for the deterministic/demo path):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
python -m scripts.seed_data
uvicorn app.main:app --reload
```

Open [http://localhost:8000](http://localhost:8000). Startup discovery runs automatically; there is no run button. The default local fallback is explicitly labeled `demo`. To use the supplied original generator output, run `python scripts/original/generate_assignment1_data.py --output ./data/assignment1_data`, set `DATA_DIR=./data/assignment1_data`, and restart with a fresh database.

Compose (requires Docker Desktop):

```powershell
Copy-Item .env.example .env
docker compose up --build
```

The Compose stack defines PostgreSQL, Redis, migration/seed, API, Celery worker, and Celery beat. Docker was not available in the implementation environment, so Compose execution remains a user-side verification step.

## What is implemented

- Ten named agents with Agno/Gemini adapter, Pydantic `AgentDecision` output, deterministic financial tools, degraded-provider status, and persisted rationale/model status.
- Immutable source hashes and raw row lineage, snapshot revisions, duplicate-safe run/agent keys, event cursor, company/finding/financial drilldown, evidence IDs, and capture-mode notification records.
- Decimal/NUMERIC accounting arithmetic, trial-balance/sign checks, strict material variance thresholds, cash roll-forward, bilateral intercompany matching, contract allocation checks, accrual support checks, and provisional consolidation behavior.
- CSV/XLSX/PDF export endpoints, live polling dashboard, Celery schedules, retries, and local health endpoints.

## API surface

FastAPI Swagger is available at `/docs`. Key routes: `/health/live`, `/health/ready`, `/api/v1/runs`, `/api/v1/runs/{id}/agents`, `/api/v1/runs/{id}/events?after_id=`, `/api/v1/runs/{id}/findings`, `/api/v1/runs/{id}/companies/{company_id}/financials`, `/api/v1/notifications`, `/api/v1/reports/{id}/export?format=csv|xlsx|pdf`.

## Tests and limitations

```powershell
pytest -q
python -m compileall -q app scripts
```

The local verification covers deterministic accounting boundaries, autonomous boot, eight entities, ten roles, event polling, UI assets, and all three export formats. A live Gemini call requires a user-provided key; a real Resend delivery requires a verified sender/domain and is intentionally not performed by default. Docker/Compose, live provider, video, and private GitHub submission were not claimed because they require external credentials/actions. See [docs/decisions.md](docs/decisions.md), [docs/traceability.md](docs/traceability.md), and [docs/architecture.md](docs/architecture.md).

## Safe reset

For the SQLite demo only, stop the API and delete the generated `apex_close.db`, then rerun `python -m scripts.seed_data`. This removes local demo data; never use this reset against a production database.
