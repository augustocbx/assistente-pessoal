"""
Reminder tool: create, list, and cancel reminders.
Uses APScheduler for scheduling and PostgreSQL for persistence.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any

from app.infrastructure.repositories.reminder_repo import ReminderRepository
from app.infrastructure.scheduler.apscheduler import scheduler
from app.shared.exceptions import ReminderNotFoundError, ToolExecutionError

logger = logging.getLogger(__name__)


async def _send_reminder(chat_id: int, reminder_id: int, text: str) -> None:
    """Called by APScheduler when a reminder fires. Imports bot lazily to avoid circular deps."""
    from app.transport.telegram.bot import get_bot
    from app.infrastructure.db.session import get_session
    from app.infrastructure.repositories.reminder_repo import ReminderRepository

    bot = get_bot()
    await bot.send_message(chat_id=chat_id, text=f"🔔 Lembrete: {text}")

    # Deactivate one-shot reminders after firing
    async for session in get_session():
        repo = ReminderRepository(session)
        try:
            reminder = await repo.get_by_id(reminder_id, chat_id)
            if not reminder.recurrence:
                await repo.deactivate(reminder_id, chat_id)
                await session.commit()
        except ReminderNotFoundError:
            pass


async def create(tool_input: dict[str, Any], context: Any) -> dict[str, Any]:
    text: str = tool_input["text"]
    remind_at_str: str = tool_input["remind_at"]
    recurrence: str | None = tool_input.get("recurrence")

    try:
        remind_at = datetime.fromisoformat(remind_at_str)
    except ValueError as e:
        raise ToolExecutionError("create_reminder", f"Invalid datetime format: {e}") from e

    if remind_at < datetime.now(tz=remind_at.tzinfo):
        raise ToolExecutionError("create_reminder", "O horário do lembrete já passou.")

    job_id = f"reminder_{uuid.uuid4().hex}"

    repo = ReminderRepository(context.session)
    reminder = await repo.create(
        telegram_chat_id=context.chat_id,
        telegram_user_id=context.user_id,
        text=text,
        remind_at=remind_at,
        recurrence=recurrence,
        apscheduler_job_id=job_id,
    )
    await context.session.commit()

    # Schedule the job
    if recurrence:
        from apscheduler.triggers.cron import CronTrigger
        trigger = CronTrigger.from_crontab(recurrence, timezone=None)
    else:
        from apscheduler.triggers.date import DateTrigger
        trigger = DateTrigger(run_date=remind_at)

    scheduler.add_job(
        _send_reminder,
        trigger=trigger,
        id=job_id,
        kwargs={"chat_id": context.chat_id, "reminder_id": reminder.id, "text": text},
        replace_existing=True,
    )

    logger.info("Reminder %d created for %s", reminder.id, remind_at_str)
    return {
        "id": reminder.id,
        "text": text,
        "remind_at": remind_at_str,
        "recurrence": recurrence,
        "message": f"Lembrete criado com sucesso para {remind_at.strftime('%d/%m/%Y às %H:%M')}.",
    }


async def list_all(tool_input: dict[str, Any], context: Any) -> dict[str, Any]:
    repo = ReminderRepository(context.session)
    reminders = await repo.list_active(context.chat_id)

    if not reminders:
        return {"reminders": [], "message": "Nenhum lembrete ativo."}

    return {
        "reminders": [
            {
                "id": r.id,
                "text": r.text,
                "remind_at": r.remind_at.isoformat(),
                "recurrence": r.recurrence,
            }
            for r in reminders
        ]
    }


async def cancel(tool_input: dict[str, Any], context: Any) -> dict[str, Any]:
    reminder_id: int = tool_input["reminder_id"]

    repo = ReminderRepository(context.session)
    try:
        reminder = await repo.get_by_id(reminder_id, context.chat_id)
    except ReminderNotFoundError as e:
        raise ToolExecutionError("cancel_reminder", str(e)) from e

    # Remove from scheduler
    try:
        scheduler.remove_job(reminder.apscheduler_job_id)
    except Exception:
        pass  # Job may have already fired

    await repo.deactivate(reminder_id, context.chat_id)
    await context.session.commit()

    logger.info("Reminder %d cancelled.", reminder_id)
    return {"message": f"Lembrete #{reminder_id} cancelado com sucesso."}
