# Requirements traceability

| Requirement | Evidence |
|---|---|
| P01 Original ingestion | `app/ingestion.py`, immutable `SourceFile` hashes, quarantine status, `tests/test_api.py` smoke path |
| P02 Autonomous operation | `app/main.py` lifespan discovery, `app/tasks/celery_app.py` beat schedule |
| P03 Ten Agno/Gemini roles | `app/agents/base.py`, `app/agents/roles.py`; degraded status is explicit when key is absent |
| P04 Trial balance | `app/domain/accounting.py::validate_trial_balance`, unit test |
| P05 Variance | `app/domain/accounting.py::analyze_variances`, strict threshold unit test |
| P06 Accruals | `AccrualAgent` due-schedule/missing-support semantics |
| P07 Revenue | `RevenueAgent` allocation mismatch and evidence-only decision |
| P08 Expense | `ExpenseAgent` refuses unsupported aggregate reclassification |
| P09 Cash | `reconcile_cash`, Cash Flow agent and unit test |
| P10 Intercompany | `match_intercompany`, Intercompany agent and unit test |
| P11 Consolidation | `ConsolidationAgent` provisional gate; no balance plug |
| P12 Reporting | Reporting agent, notification capture, dashboard and exports |
| P13 Live UI | `frontend/index.html`, polling event cursor, company drilldown |
| P14 Exports | `/api/v1/reports/{id}/export` CSV/XLSX/PDF and API test |
| P15 Recovery | Celery autoretry/backoff, idempotent agent keys, durable event cursor |
| P16 Audit | Source hashes, source rows, evidence IDs, agent output/model status and events |

## Verification commands

```powershell
python -m scripts.seed_data
pytest -q
python -m compileall -q app scripts
```

Live Gemini and Docker/Compose verification require the corresponding local installation and credentials; neither was available in the build environment.
