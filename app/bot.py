import asyncio
import logging
import os

from aiohttp import web

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.telegram import TelegramAPIServer
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

from . import handlers
from .config import Settings
from .session import SessionStore

logger = logging.getLogger(__name__)


def build(settings: Settings) -> tuple[Bot, Dispatcher, SessionStore]:
    session = None
    if settings.telegram_api_url:
        session = AiohttpSession(
            api=TelegramAPIServer.from_base(settings.telegram_api_url)
        )
    bot = Bot(
        token=settings.bot_token,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    store = SessionStore(settings.data_dir, settings.session_ttl_seconds)

    dp = Dispatcher()
    dp["store"] = store
    dp["settings"] = settings
    dp.include_router(handlers.router)
    return bot, dp, store


async def _reaper(store: SessionStore, interval: int) -> None:
    while True:
        await asyncio.sleep(interval)
        removed = store.reap()
        if removed:
            logger.info("reaped %d stale session(s)", removed)


async def _start_health_server(port: int) -> web.AppRunner:
    """Minimal HTTP server so Cloud Run's port health check passes.

    Only used when ``PORT`` is set (Cloud Run). On a plain VM there is no
    PORT and this never starts.
    """
    app = web.Application()
    app.router.add_get("/", lambda _req: web.Response(text="ok"))
    app.router.add_get("/health", lambda _req: web.Response(text="ok"))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()
    logger.info("health server listening on :%d", port)
    return runner


async def run(settings: Settings) -> None:
    bot, dp, store = build(settings)
    reaper = asyncio.create_task(_reaper(store, max(300, settings.session_ttl_seconds // 4)))
    port = os.environ.get("PORT")
    health = await _start_health_server(int(port)) if port else None
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        reaper.cancel()
        if health is not None:
            await health.cleanup()
        await bot.session.close()
