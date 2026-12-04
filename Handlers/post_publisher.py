from datetime import datetime, timezone

from aiogram import Bot

from DataBase.data_base import SessionLocal
from DataBase.models import Post
from Handlers.Redact_post_bot import build_input_media


CHANNEL_ID = "@YablokoSerials"


def get_draft_media(data: dict) -> list[dict[str, str]]:
    """Возвращает медиа черновика в общем формате для отправки и планирования.

    Основной формат draft_media поддерживает фото, видео и альбомы. Отдельная
    проверка draft_photo оставлена для старых/неполных данных FSM.
    """
    media_items = data.get("draft_media") or []
    if media_items:
        return media_items

    photo_id = data.get("draft_photo")
    if photo_id:
        return [{"type": "photo", "file_id": photo_id}]
    return []


async def send_post_to_channel(
    bot: Bot,
    text: str,
    media_items: list[dict[str, str]],
) -> None:
    """Отправляет текст, одиночное фото/видео или альбом в заданный канал."""
    if media_items:
        if len(media_items) == 1:
            item = media_items[0]
            if item["type"] == "photo":
                await bot.send_photo(
                    chat_id=CHANNEL_ID,
                    photo=item["file_id"],
                    caption=text,
                    parse_mode="HTML",
                )
            else:
                await bot.send_video(
                    chat_id=CHANNEL_ID,
                    video=item["file_id"],
                    caption=text,
                    parse_mode="HTML",
                )
        else:
            # Telegram принимает альбом отдельным запросом; build_input_media
            # добавляет подпись к первому элементу и сохраняет порядок файлов.
            await bot.send_media_group(
                chat_id=CHANNEL_ID,
                media=build_input_media(media_items, text),
            )
        return

    await bot.send_message(
        chat_id=CHANNEL_ID,
        text=text,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


async def publish_post(
    bot: Bot,
    author_id: int,
    text: str,
    media_items: list[dict[str, str]],
) -> None:
    """Публикует черновик сейчас и записывает успешную публикацию в историю."""
    await send_post_to_channel(bot, text, media_items)

    # История обновляется только после успешного ответа Telegram на отправку.
    async with SessionLocal() as session:
        session.add(
            Post(
                author_id=author_id,
                text=text,
                published_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )
        await session.commit()
