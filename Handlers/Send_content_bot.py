from aiogram import Bot, Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from Handlers.Redact_post_bot import build_input_media

from DataBase.data_base import SessionLocal
from DataBase.models import Post
from datetime import datetime, timezone

send_post_router = Router()

#модуль отвечает за кнопку "Выложить пост"
@send_post_router.callback_query(F.data == "send_post")
async def send_post_in_channel(callback: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    photo_id = data.get("draft_photo")
    text = data.get("draft_text")
    media_items = data.get("draft_media") or []

    if not isinstance(text, str):
        await callback.answer("Черновик не найден.", show_alert=True)
        return

    if media_items:
        if len(media_items) == 1:
            item = media_items[0]
            if item["type"] == "photo":
                await bot.send_photo(
                    chat_id="@YablokoSerials",
                    photo=item["file_id"],
                    caption=text,
                    parse_mode="HTML",
                )
            else:
                await bot.send_video(
                    chat_id="@YablokoSerials",
                    video=item["file_id"],
                    caption=text,
                    parse_mode="HTML",
                )
        else:
            await bot.send_media_group(
                chat_id="@YablokoSerials",
                media=build_input_media(media_items, text),
            )
    elif photo_id:
        await bot.send_photo(
            chat_id="@YablokoSerials",
            photo=photo_id,
            caption=text,
            parse_mode="HTML",
        )

    else:
        await bot.send_message(
            chat_id="@YablokoSerials",
            text=text,
            parse_mode="HTML",
            disable_web_page_preview=True
        )

    async with SessionLocal() as session:
        post = Post(
            author_id=callback.from_user.id,
            text=text,
            # Берём текущее время в UTC (не зависит от часового пояса сервера).
            # replace(tzinfo=None) убирает метку часового пояса: в базе сохраняется
            # «наивное» значение datetime, которое по смыслу всё ещё соответствует UTC.
            published_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        # Добавляем объект поста в сессию базы данных и сохраняем транзакцию.
        session.add(post)
        await session.commit()


    await callback.answer("Пост опубликован!")
    if isinstance(callback.message, Message):
        await callback.message.delete()
        await callback.message.answer("Пост успешно опубликован!")
    await state.clear()
