"""Tests for the authorization middleware."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.transport.middleware.auth import AuthMiddleware


@pytest.mark.asyncio
async def test_authorized_user_passes():
    """Authorized user IDs in ALLOWED_USER_IDS should reach the handler."""
    middleware = AuthMiddleware()
    handler = AsyncMock(return_value="ok")

    user = MagicMock()
    user.id = 123456789

    event = MagicMock()
    event.from_user = user

    with patch("app.transport.middleware.auth.settings") as mock_settings:
        mock_settings.allowed_user_ids = [123456789]
        result = await middleware(handler, event, {})

    handler.assert_awaited_once()
    assert result == "ok"


@pytest.mark.asyncio
async def test_unauthorized_user_is_rejected():
    """Users not in ALLOWED_USER_IDS should be silently rejected (handler not called)."""
    middleware = AuthMiddleware()
    handler = AsyncMock()

    user = MagicMock()
    user.id = 999999999

    event = MagicMock()
    event.from_user = user

    with patch("app.transport.middleware.auth.settings") as mock_settings:
        mock_settings.allowed_user_ids = [123456789]
        result = await middleware(handler, event, {})

    handler.assert_not_awaited()
    assert result is None


@pytest.mark.asyncio
async def test_no_user_is_rejected():
    """Messages without a from_user should be rejected."""
    middleware = AuthMiddleware()
    handler = AsyncMock()

    event = MagicMock()
    event.from_user = None

    with patch("app.transport.middleware.auth.settings") as mock_settings:
        mock_settings.allowed_user_ids = [123456789]
        result = await middleware(handler, event, {})

    handler.assert_not_awaited()
    assert result is None
