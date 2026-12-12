from app.config import get_settings
from app.db.session import SessionLocal
from app.ingestion import import_dataset
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.tasks.discover_and_run", autoretry_for=(ConnectionError,), retry_backoff=True, max_retries=3)
def discover_and_run() -> str:
    from app.workflow import get_or_create_run, run_close
    from scripts.seed_data import bootstrap_demo

    with SessionLocal() as db:
        settings = get_settings()
        snapshot = import_dataset(db, settings.data_dir, "original") if __import__("pathlib").Path(settings.data_dir).exists() else bootstrap_demo(db)
        run = get_or_create_run(db, snapshot)
        if run.status in {"DISCOVERED", "RUNNING"}:
            run_close(db, run)
        return run.id


@celery_app.task(name="app.tasks.tasks.send_weekly_summary")
def send_weekly_summary() -> str:
    from app.notifications import capture_notification
    with SessionLocal() as db:
        return capture_notification(db, None, "weekly_summary", "Apex Close weekly portfolio summary", "The latest portfolio status is available in the local dashboard.")
