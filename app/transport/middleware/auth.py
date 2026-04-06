"""
Authorization middleware: rejects messages from users not in ALLOWED_USER_IDS.
Applied globally — no handler receives unauthorized messages.
"""
from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class AuthMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Message, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        user = event.from_user
        if user is None or user.id not in settings.allowed_user_ids:
            logger.warning(
                "Unauthorized access attempt from user_id=%s username=%s",
                user.id if user else "unknown",
                user.username if user else "unknown",
            )
            # Silent rejection — do not respond to unauthorized users
            return None

        return await handler(event, data)
