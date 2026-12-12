# Architecture

```mermaid
flowchart TD
  Files[CSV/JSON source files] --> Ingest[Validated immutable ingestion]
  Ingest --> DB[(PostgreSQL / SQLite local fallback)]
  Beat[Celery Beat] --> Orchestrator[Orchestrator Agent]
  Orchestrator --> Workers[Celery workers / bounded DAG]
  Workers --> Gemini[Agno + Gemini]
  Workers --> DB
  Workers --> Redis[(Redis handoffs, broker, cache)]
  DB --> API[FastAPI typed API]
  API --> UI[Plain HTML/JS live dashboard]
  DB --> Email[Jinja2/Resend capture adapter]
```

PostgreSQL is authoritative for money, states, events and evidence. Redis is coordination/cache only. Every role first runs deterministic tool-backed checks and then, if configured, asks Gemini for one typed bounded decision. Missing credentials produce `DEGRADED`, never a fabricated model success.

```mermaid
flowchart LR
  O[Orchestrator] --> P1[TB + Variance + Cash per entity]
  P1 --> P2[Accrual -> Revenue -> Expense]
  P2 --> IC[Intercompany barrier]
  IC --> CON[Consolidation]
  CON --> REP[Reporting + notification capture]
```
