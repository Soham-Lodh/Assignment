from app.config import get_settings

try:
    from celery import Celery
    from celery.schedules import crontab

    settings = get_settings()
    celery_app = Celery("apex_close", broker=settings.redis_broker_url, backend=settings.redis_result_url)
    celery_app.conf.update(task_acks_late=True, task_reject_on_worker_lost=True, timezone=settings.app_timezone, beat_schedule={
        "startup-discovery": {"task": "app.tasks.tasks.discover_and_run", "schedule": 30.0},
        "daily-close-health": {"task": "app.tasks.tasks.discover_and_run", "schedule": crontab(hour=9, minute=0)},
        "hourly-close-week": {"task": "app.tasks.tasks.discover_and_run", "schedule": crontab(minute=0)},
        "weekly-summary": {"task": "app.tasks.tasks.send_weekly_summary", "schedule": crontab(hour=9, minute=0, day_of_week=1)},
    })
except ImportError:  # local unit tests can run without Celery installed
    class _Unavailable:
        def task(self, *_args, **_kwargs):
            return lambda fn: fn

    celery_app = _Unavailable()
