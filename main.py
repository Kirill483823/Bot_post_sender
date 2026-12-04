import asyncio
from DataBase.data_base import engine, Base

from aiogram import Bot, Dispatcher
from config import BOT_TOKEN
from Handlers import Handlers_router
from Handlers.Scheduled_post_bot import scheduled_posts_worker
from Middlewares.BD_middleware import BDMiddleware
from Middlewares.Full_updates_middleware import Full_Middleware

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN не задан.")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
dp.include_router(Handlers_router)

dp.message.outer_middleware(Full_Middleware())
dp.message.outer_middleware(BDMiddleware())

dp.callback_query.outer_middleware(Full_Middleware())
dp.callback_query.outer_middleware(BDMiddleware())

#.\.venv\Scripts\Activate.ps1
#source .venv/Scripts/activate

async def main():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    # Планировщик работает параллельно с обработчиком Telegram-событий.
    scheduled_worker = asyncio.create_task(scheduled_posts_worker(bot))
    try:
        await dp.start_polling(bot, skip_updates=True)
    finally:
        # При остановке бота завершаем фоновую задачу, чтобы не оставить её висеть.
        scheduled_worker.cancel()
        try:
            await scheduled_worker
        except asyncio.CancelledError:
            pass

if __name__ == "__main__":
    asyncio.run(main())
