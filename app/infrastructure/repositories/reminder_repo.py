from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models.reminder import ReminderModel
from app.shared.exceptions import ReminderNotFoundError


class ReminderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        telegram_chat_id: int,
        telegram_user_id: int,
        text: str,
        remind_at: object,
        recurrence: str | None,
        apscheduler_job_id: str,
    ) -> ReminderModel:
        reminder = ReminderModel(
            telegram_chat_id=telegram_chat_id,
            telegram_user_id=telegram_user_id,
            text=text,
            remind_at=remind_at,
            recurrence=recurrence,
            apscheduler_job_id=apscheduler_job_id,
            is_active=True,
        )
        self._session.add(reminder)
        await self._session.flush()
        return reminder

    async def list_active(self, telegram_chat_id: int) -> list[ReminderModel]:
        result = await self._session.execute(
            select(ReminderModel)
            .where(
                ReminderModel.telegram_chat_id == telegram_chat_id,
                ReminderModel.is_active == True,  # noqa: E712
            )
            .order_by(ReminderModel.remind_at)
        )
        return list(result.scalars().all())

    async def get_by_id(self, reminder_id: int, telegram_chat_id: int) -> ReminderModel:
        result = await self._session.execute(
            select(ReminderModel).where(
                ReminderModel.id == reminder_id,
                ReminderModel.telegram_chat_id == telegram_chat_id,
            )
        )
        reminder = result.scalar_one_or_none()
        if reminder is None:
            raise ReminderNotFoundError(f"Reminder {reminder_id} not found.")
        return reminder

    async def deactivate(self, reminder_id: int, telegram_chat_id: int) -> None:
        await self.get_by_id(reminder_id, telegram_chat_id)
        await self._session.execute(
            update(ReminderModel)
            .where(ReminderModel.id == reminder_id)
            .values(is_active=False)
        )
