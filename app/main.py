"""
Entry point. Supports two modes:
- polling: long-polling, for local development
- webhook: aiohttp server, for production/Docker

Select via MODE env var.
"""
from __future__ import annotations

import asyncio
import logging

import structlog
from aiogram import Dispatcher
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

from app.config import get_settings
from app.infrastructure.db.base import engine
from app.infrastructure.db.models import ConversationModel, MessageModel, ReminderModel  # noqa: F401
from app.infrastructure.db.base import Base
from app.infrastructure.scheduler.apscheduler import start_scheduler, stop_scheduler
from app.transport.handlers.message import router as message_router
from app.transport.middleware.auth import AuthMiddleware
from app.transport.telegram.bot import get_bot

settings = get_settings()

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.dev.ConsoleRenderer(),
    ]
)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def on_startup(dispatcher: Dispatcher) -> None:
    logger.info("Creating database tables if they don't exist...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    start_scheduler()

    if settings.mode == "webhook":
        bot = get_bot()
        webhook_url = f"{settings.webhook_url}{settings.webhook_path}"
        await bot.set_webhook(
            url=webhook_url,
            secret_token=settings.webhook_secret,
            drop_pending_updates=True,
        )
        logger.info("Webhook set to %s", webhook_url)
    else:
        bot = get_bot()
        await bot.delete_webhook(drop_pending_updates=True)
        logger.info("Polling mode: webhook deleted.")


async def on_shutdown(dispatcher: Dispatcher) -> None:
    stop_scheduler()
    bot = get_bot()
    await bot.session.close()
    await engine.dispose()
    logger.info("Shutdown complete.")


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.message.middleware(AuthMiddleware())
    dp.include_router(message_router)
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    return dp


def main() -> None:
    dp = build_dispatcher()
    bot = get_bot()

    if settings.mode == "webhook":
        logger.info("Starting in webhook mode on port %d", settings.webhook_port)
        app = web.Application()
        handler = SimpleRequestHandler(
            dispatcher=dp,
            bot=bot,
            secret_token=settings.webhook_secret,
        )
        handler.register(app, path=settings.webhook_path)
        setup_application(app, dp, bot=bot)
        web.run_app(app, host="0.0.0.0", port=settings.webhook_port)
    else:
        logger.info("Starting in polling mode...")
        asyncio.run(dp.start_polling(bot))


if __name__ == "__main__":
    main()
