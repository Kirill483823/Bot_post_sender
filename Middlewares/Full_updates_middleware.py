from typing import Callable, Dict, Any, Awaitable
from aiogram.types import CallbackQuery, Message, TelegramObject
from aiogram import BaseMiddleware

from Handlers.start_bot import ADMINS_IDS


class Full_Middleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        user = getattr(event, "from_user", None)
        #getattr используется для получения атрибута объекта, если атрибут не существует, то возвращается None
        if user is None:
            return

        if user.id in ADMINS_IDS:
            return await handler(event, data)

        if isinstance(event, Message):
            await event.answer("Ты не админ")
        elif isinstance(event, CallbackQuery):
            await event.answer("Ты не админ", show_alert=True)
