"""Tests for reminder creation and listing."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from app.infrastructure.repositories.reminder_repo import ReminderRepository
from app.infrastructure.llm.tool_registry import ToolContext


@pytest_asyncio.fixture
async def reminder_repo(db_session):
    return ReminderRepository(db_session)


@pytest.mark.asyncio
async def test_create_reminder(db_session, reminder_repo):
    """Creating a reminder persists it to the database."""
    remind_at = datetime.now(timezone.utc) + timedelta(days=1)

    reminder = await reminder_repo.create(
        telegram_chat_id=111,
        telegram_user_id=222,
        text="Pagar o boleto",
        remind_at=remind_at,
        recurrence=None,
        apscheduler_job_id="job_test_123",
    )
    await db_session.commit()

    assert reminder.id is not None
    assert reminder.text == "Pagar o boleto"
    assert reminder.is_active is True
    assert reminder.telegram_chat_id == 111


@pytest.mark.asyncio
async def test_list_active_reminders(db_session, reminder_repo):
    """Only active reminders for the correct chat_id should be listed."""
    remind_at = datetime.now(timezone.utc) + timedelta(days=1)

    await reminder_repo.create(111, 222, "Lembrete 1", remind_at, None, "job_1")
    await reminder_repo.create(111, 222, "Lembrete 2", remind_at, None, "job_2")
    await reminder_repo.create(999, 888, "Outro chat", remind_at, None, "job_3")
    await db_session.commit()

    reminders = await reminder_repo.list_active(111)
    assert len(reminders) == 2
    assert all(r.telegram_chat_id == 111 for r in reminders)


@pytest.mark.asyncio
async def test_deactivate_reminder(db_session, reminder_repo):
    """Cancelling a reminder marks it as inactive."""
    remind_at = datetime.now(timezone.utc) + timedelta(days=1)
    reminder = await reminder_repo.create(111, 222, "Deletar", remind_at, None, "job_del")
    await db_session.commit()

    await reminder_repo.deactivate(reminder.id, 111)
    await db_session.commit()

    active = await reminder_repo.list_active(111)
    assert len(active) == 0


@pytest.mark.asyncio
async def test_create_reminder_tool(db_session):
    """The create reminder tool should schedule a job and persist the reminder."""
    from app.infrastructure.tools.reminder_tool import create

    context = ToolContext(chat_id=111, user_id=222, session=db_session)
    remind_at = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

    with patch("app.infrastructure.tools.reminder_tool.scheduler") as mock_scheduler:
        mock_scheduler.add_job = MagicMock()
        result = await create(
            {"text": "Reunião importante", "remind_at": remind_at},
            context,
        )

    assert "id" in result
    assert result["text"] == "Reunião importante"
    mock_scheduler.add_job.assert_called_once()
