"""
APScheduler setup with PostgreSQL job store for persistent reminders.
Jobs survive container restarts because they are stored in the database.
"""
from __future__ import annotations

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# APScheduler requires a sync SQLAlchemy URL (no +asyncpg dialect)
_sync_db_url = settings.database_url.replace("+asyncpg", "")

_jobstore = SQLAlchemyJobStore(url=_sync_db_url)

scheduler = AsyncIOScheduler(
    jobstores={"default": _jobstore},
    job_defaults={"coalesce": True, "max_instances": 1},
    timezone=settings.tz,
)


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.start()
        logger.info("Scheduler started.")


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")
