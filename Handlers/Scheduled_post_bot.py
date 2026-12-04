import asyncio
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from DataBase.data_base import SessionLocal
from DataBase.models import Post, ScheduledPost
from Keyboards.send_content_keyboard import cancel_schedule_keyb
from Handlers.post_publisher import get_draft_media, send_post_to_channel
from States.user_states import CreatePosts


logger = logging.getLogger(__name__)
scheduled_post_router = Router()
MOSCOW_TZ = ZoneInfo("Europe/Moscow")


def parse_schedule_time(value: str) -> datetime:
    """Проверяет введённое московское время и возвращает его как naive UTC."""
    try:
        scheduled_local = datetime.strptime(value.strip(), "%d.%m.%Y %H:%M")
        scheduled_local = scheduled_local.replace(tzinfo=MOSCOW_TZ)
        scheduled_utc = scheduled_local.astimezone(timezone.utc)
    except (ValueError, OverflowError) as error:
        raise ValueError("Неверная дата или формат.") from error

    if scheduled_utc <= datetime.now(timezone.utc):
        raise ValueError("Укажи время в будущем.")
    return scheduled_utc.replace(tzinfo=None)


@scheduled_post_router.callback_query(F.data == "schedule_post")
async def request_schedule_time(callback: CallbackQuery, state: FSMContext) -> None:
    """Переводит черновик в режим ввода даты, если текст черновика существует."""
    data = await state.get_data()
    if not isinstance(data.get("draft_text"), str):
        await callback.answer("Черновик не найден.", show_alert=True)
        return
    if not isinstance(callback.message, Message):
        await callback.answer("Не удалось открыть сообщение с черновиком.", show_alert=True)
        return

    await state.set_state(CreatePosts.AwaitScheduleTime)
    await callback.message.answer(
        "Отправь дату и время публикации по Москве в формате "
        "<code>ДД.ММ.ГГГГ ЧЧ:ММ</code>.\nНапример: <code>25.12.2026 18:30</code>",
        parse_mode="HTML",
        reply_markup=cancel_schedule_keyb,
    )
    await callback.answer()


@scheduled_post_router.message(CreatePosts.AwaitScheduleTime, F.text)
async def save_scheduled_post(message: Message, state: FSMContext) -> None:
    """Проверяет дату и сохраняет черновик в постоянную очередь публикаций."""
    try:
        scheduled_at = parse_schedule_time(message.text or "")
    except ValueError as error:
        await message.answer(
            f"{error}\nФормат: <code>ДД.ММ.ГГГГ ЧЧ:ММ</code>.",
            parse_mode="HTML",
        )
        return

    data = await state.get_data()
    text = data.get("draft_text")
    if not isinstance(text, str):
        await message.answer("Черновик не найден. Создай пост заново.")
        await state.clear()
        return
    if message.from_user is None:
        await message.answer("Не удалось определить автора поста.")
        return

    async with SessionLocal() as session:
        session.add(
            ScheduledPost(
                author_id=message.from_user.id,
                text=text,
                media_items=get_draft_media(data),
                scheduled_at=scheduled_at,
            )
        )
        await session.commit()

    scheduled_local = scheduled_at.replace(tzinfo=timezone.utc).astimezone(MOSCOW_TZ)
    await message.answer(
        "✅ Пост запланирован на "
        f"<b>{scheduled_local:%d.%m.%Y %H:%M}</b> по Москве.",
        parse_mode="HTML",
    )
    await state.clear()


@scheduled_post_router.message(CreatePosts.AwaitScheduleTime)
async def reject_non_text_schedule_time(message: Message) -> None:
    """Просит прислать дату текстом, если пользователь отправил другой тип контента."""
    await message.answer(
        "Отправь дату и время текстом в формате <code>ДД.ММ.ГГГГ ЧЧ:ММ</code>.",
        parse_mode="HTML",
    )


async def scheduled_posts_worker(bot: Bot) -> None:
    """Каждые 15 секунд отправляет просроченные задания из БД.

    Успешные задания отмечаются как sent и добавляются в историю постов.
    Ошибка Telegram сохраняется как failed и отправляется автору; автоматической
    повторной отправки нет, чтобы не опубликовать пост повторно после сетевой ошибки.
    """
    while True:
        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        async with SessionLocal() as session:
            result = await session.execute(
                select(ScheduledPost)
                .where(
                    ScheduledPost.status == "pending",
                    ScheduledPost.scheduled_at <= now_utc,
                )
                .order_by(ScheduledPost.scheduled_at)
                .limit(20)
            )
            scheduled_posts = result.scalars().all()

            for scheduled_post in scheduled_posts:
                try:
                    # Отправляем по одному: так ошибка отдельного поста не мешает
                    # обработать остальные задания из выбранной пачки.
                    await send_post_to_channel(
                        bot,
                        scheduled_post.text,
                        scheduled_post.media_items,
                    )
                except TelegramAPIError as error:
                    scheduled_post.status = "failed"
                    scheduled_post.error = str(error)[:2000]
                    logger.exception("Scheduled post %s could not be sent", scheduled_post.id)
                    if scheduled_post.author_id:
                        try:
                            # Уведомляем автора, чтобы ошибка не осталась только в логах.
                            await bot.send_message(
                                chat_id=scheduled_post.author_id,
                                text=(
                                    f"Не удалось отправить запланированный пост "
                                    f"№{scheduled_post.id}: {error}"
                                ),
                            )
                        except TelegramAPIError:
                            logger.exception(
                                "Could not notify author of scheduled post %s",
                                scheduled_post.id,
                            )
                else:
                    scheduled_post.status = "sent"
                    # История учитывает фактический момент отправки, а не время плана.
                    session.add(
                        Post(
                            author_id=scheduled_post.author_id,
                            text=scheduled_post.text,
                            published_at=datetime.now(timezone.utc).replace(tzinfo=None),
                        )
                    )
                await session.commit()

        await asyncio.sleep(15)


@scheduled_post_router.callback_query(F.data == "cancel_schedule")
async def cancel_schedule(callback: CallbackQuery, state: FSMContext) -> None:
    """Завершает ввод времени и возвращает FSM в состояние работы с черновиком."""
    await state.set_state(CreatePosts.AwaitSendPost)
    if isinstance(callback.message, Message):
        await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Ввод времени отменён.")
