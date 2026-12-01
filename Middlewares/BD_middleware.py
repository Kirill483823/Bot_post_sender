from typing import Callable, Dict, Any, Awaitable
from aiogram.types import TelegramObject
from aiogram import BaseMiddleware

from DataBase.models import Admins

from DataBase.data_base import SessionLocal

from Handlers.start_bot import ADMINS_IDS

class BDMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:

        user = getattr(event, "from_user", None)
        if user is None or user.is_bot:
            return await handler(event, data)

        if user.id not in ADMINS_IDS:
            return await handler(event, data)

        async with SessionLocal() as session:
            admin = await session.get(Admins, user.id)
            if admin is None:
                session.add(Admins(telegram_id=user.id, username=user.username))
            else:
                admin.username = user.username

            await session.commit()

        return await handler(event, data)