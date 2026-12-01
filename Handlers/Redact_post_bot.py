import asyncio

from aiogram import Router, F
from aiogram import Bot
from aiogram.types import CallbackQuery, InputMediaPhoto, InputMediaVideo, MediaUnion, Message
from aiogram.fsm.context import FSMContext
from States.user_states import CreatePosts
from Keyboards.send_content_keyboard import send_post_keyb


redact_post_router = Router()
AlbumKey = tuple[int, int, str]

auto_podpis=('<a href="https://t.me/YablokoPodderjkaBot">📨 Прислать новость</a>\n'
                '<a href="https://t.me/YablokoSerials">Яблоко🍎</a>'
            )

# Сообщения альбома приходят отдельными обновлениями, поэтому собираем их по ID.
albums: dict[AlbumKey, list[Message]] = {}
album_states: dict[AlbumKey, FSMContext] = {}
album_tasks: dict[AlbumKey, asyncio.Task[None]] = {}


def build_input_media(
    media_items: list[dict[str, str]],
    caption: str,
) -> list[MediaUnion]:
    """Создаёт медиа для Telegram; подпись и HTML применяются только к первому элементу."""
    media: list[MediaUnion] = []

    for index, item in enumerate(media_items):
        item_caption = caption if index == 0 else None
        parse_mode = "HTML" if index == 0 else None

        if item["type"] == "photo":
            media.append(InputMediaPhoto(
                media=item["file_id"],
                caption=item_caption,
                parse_mode=parse_mode,
            ))
        elif item["type"] == "video":
            media.append(InputMediaVideo(
                media=item["file_id"],
                caption=item_caption,
                parse_mode=parse_mode,
            ))

    return media


async def show_media_preview(
    message: Message,
    bot: Bot,
    media_items: list[dict[str, str]],
    caption: str,
) -> None:
    """Показывает одиночное медиа с кнопками или альбом с кнопками отдельным сообщением."""
    if len(media_items) == 1:
        item = media_items[0]
        if item["type"] == "photo":
            await message.answer_photo(
                photo=item["file_id"],
                caption=caption,
                parse_mode="HTML",
                reply_markup=send_post_keyb,
            )
        else:
            await message.answer_video(
                video=item["file_id"],
                caption=caption,
                parse_mode="HTML",
                reply_markup=send_post_keyb,
            )
        return

    await bot.send_media_group(
        chat_id=message.chat.id,
        media=build_input_media(media_items, caption),
    )
    # Telegram не принимает клавиатуру вместе с альбомом.
    await message.answer("Выбери действие с постом:", reply_markup=send_post_keyb)


def get_media_items(messages: list[Message]) -> tuple[list[dict[str, str]], str]:
    """Берёт файлы в порядке отправки и добавляет подпись к первому сообщению."""
    media_items = []
    for message in messages:
        if message.photo:
            media_items.append({"type": "photo", "file_id": message.photo[-1].file_id})
        elif message.video:
            media_items.append({"type": "video", "file_id": message.video.file_id})

    original_caption = next(
        (message.html_text for message in messages if message.html_text),
        "",
    )
    caption = f"{original_caption}\n\n{auto_podpis}" if original_caption else auto_podpis
    return media_items, caption


async def save_and_preview_media(
    message: Message,
    state: FSMContext,
    bot: Bot,
    messages: list[Message],
) -> None:
    media_items, caption = get_media_items(messages)
    if not media_items:
        return

    await state.set_state(CreatePosts.AwaitSendPost)
    draft_photo = (
        media_items[0]["file_id"]
        if len(media_items) == 1 and media_items[0]["type"] == "photo"
        else None
    )
    await state.update_data(
        draft_photo=draft_photo,
        draft_media=media_items,
        draft_text=caption,
    )
    await show_media_preview(message, bot, media_items, caption)


# Собирает пришедшие части альбома и откладывает обработку, чтобы дождаться остальных.
# Принимает каждое сообщение альбома отдельно и сохраняет его до общей обработки.
#если пользователь отправит тект и фото или толко фото
@redact_post_router.message(CreatePosts.AwaitPost, F.media_group_id)
async def catch_album(message: Message, state: FSMContext, bot: Bot):
    if message.from_user is None or message.media_group_id is None:
        return

    key = (message.chat.id, message.from_user.id, message.media_group_id)
    if key not in albums:
        albums[key] = []
        album_states[key] = state

    albums[key].append(message)

    # Перезапускаем таймер, чтобы дождаться остальных элементов альбома.
    previous_task = album_tasks.get(key)
    if previous_task is not None:
        previous_task.cancel()
    album_tasks[key] = asyncio.create_task(flush_album(key, bot))


# Обрабатывает накопленные сообщения альбома после короткой паузы.
async def flush_album(key: AlbumKey, bot: Bot) -> None:
    await asyncio.sleep(1.0)
    messages = albums.pop(key, [])
    state = album_states.pop(key, None)
    album_tasks.pop(key, None)

    if not messages or state is None:
        return

    messages.sort(key=lambda message: message.message_id)
    await save_and_preview_media(messages[0], state, bot, messages)


# Принимает одиночное фото в состоянии AwaitPost; сообщения альбома исключает фильтр.
# Сохраняет фото как черновик и отправляет его предпросмотр с кнопками.
@redact_post_router.message(CreatePosts.AwaitPost, F.photo, ~F.media_group_id)
async def catch_content(message: Message, state: FSMContext, bot: Bot):
    await save_and_preview_media(message, state, bot, [message])


# Отдельное видео также можно отправить как одиночный пост.
# Сохраняет одиночное видео как черновик и показывает его предпросмотр.
@redact_post_router.message(CreatePosts.AwaitPost, F.video, ~F.media_group_id)
async def catch_video(message: Message, state: FSMContext, bot: Bot):
    await save_and_preview_media(message, state, bot, [message])

#если пользователь отправит только текст
# Сохраняет текстовый черновик, сбрасывает ранее прикреплённое медиа и показывает кнопки.
@redact_post_router.message(CreatePosts.AwaitPost, F.text)
async def catch_content_only_text(message: Message, state: FSMContext):
    await state.set_state(CreatePosts.AwaitSendPost)
    text = f"{message.html_text}\n\n{auto_podpis}"
    # Текстовый пост должен заменить и медиа, если они были в предыдущем черновике.
    await state.update_data(draft_photo=None, draft_media=[], draft_text=text)

    # Отправляем просто текст
    await message.answer(
        text,
        parse_mode="HTML",
        disable_web_page_preview=True,
        reply_markup=send_post_keyb
    )

#кнопка черновик
# По нажатию на кнопку заново показывает сохранённый черновик и действия над ним.
@redact_post_router.callback_query(CreatePosts.AwaitPost, F.data == "draft_post")
async def edit_post_draft(callback: CallbackQuery, state: FSMContext, bot: Bot):

    await state.set_state(CreatePosts.AwaitSendPost) #ставим в ожидание публикации
                                                     #или редактирования
    data = await state.get_data()
    photo_id = data.get("draft_photo")
    text = data.get("draft_text")
    media_items = data.get("draft_media") or []

    if not isinstance(text, str):
        await callback.answer("В черновике не найден текст.", show_alert=True)
        return

    if not isinstance(callback.message, Message):
        await callback.answer("Не удалось открыть сообщение с черновиком.", show_alert=True)
        return

    if media_items:
        await show_media_preview(callback.message, bot, media_items, text)
    elif photo_id:        #если в черновике есть фото
        await callback.message.answer_photo(
            photo=photo_id,
            caption=text,
            parse_mode="HTML",
            reply_markup=send_post_keyb
        )
    else:
        await callback.message.answer(
            text = text,
            parse_mode="HTML",
            reply_markup=send_post_keyb
        )
    await callback.answer("Черновик открыт!")