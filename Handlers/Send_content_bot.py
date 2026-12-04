from aiogram import Bot, Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from Handlers.post_publisher import get_draft_media, publish_post

send_post_router = Router()

#модуль отвечает за кнопку "Выложить пост"
@send_post_router.callback_query(F.data == "send_post")
async def send_post_in_channel(callback: CallbackQuery, state: FSMContext, bot: Bot):
    """Публикует текущий черновик сразу, если он ещё есть в FSM."""
    data = await state.get_data()
    text = data.get("draft_text")

    if not isinstance(text, str):
        await callback.answer("Черновик не найден.", show_alert=True)
        return

    # Общий издатель обслуживает и обычную, и запланированную публикацию.
    await publish_post(
        bot,
        callback.from_user.id,
        text,
        get_draft_media(data),
    )

    await callback.answer("Пост опубликован!")
    if isinstance(callback.message, Message):
        await callback.message.delete()
        await callback.message.answer("Пост успешно опубликован!")
    await state.clear()
