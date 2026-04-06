from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models.conversation import ConversationModel, MessageModel


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_or_create(self, telegram_chat_id: int) -> ConversationModel:
        result = await self._session.execute(
            select(ConversationModel).where(
                ConversationModel.telegram_chat_id == telegram_chat_id
            )
        )
        conv = result.scalar_one_or_none()
        if conv is None:
            conv = ConversationModel(telegram_chat_id=telegram_chat_id)
            self._session.add(conv)
            await self._session.flush()
        return conv

    async def append_message(
        self, conversation_id: int, role: str, content: list[dict[str, Any]]
    ) -> MessageModel:
        msg = MessageModel(conversation_id=conversation_id, role=role, content=content)
        self._session.add(msg)
        await self._session.flush()
        return msg

    async def get_recent_messages(
        self, conversation_id: int, limit: int = 40
    ) -> list[dict[str, Any]]:
        result = await self._session.execute(
            select(MessageModel)
            .where(MessageModel.conversation_id == conversation_id)
            .order_by(MessageModel.created_at.desc())
            .limit(limit)
        )
        rows = result.scalars().all()
        # Return in chronological order as Claude API expects
        return [{"role": r.role, "content": r.content} for r in reversed(rows)]
