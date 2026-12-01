from aiogram import Router
from aiogram.types import Message
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from States.user_states import CreatePosts
from Keyboards.main_keyboards import create_post_keyb

ADMINS_IDS = [5157719233, 5511519564, 5676292004]
router_start = Router()


from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from DataBase.data_base import SessionLocal
from DataBase.models import Admins, Post


async def count_posts_this_week() -> dict[int, int]:
    # Получаем текущее московское время с информацией о часовом поясе.
    now_moscow = datetime.now(ZoneInfo("Europe/Moscow"))

    # weekday() возвращает номер дня недели: понедельник — 0, воскресенье — 6.
    # Вычитаем это число дней, чтобы попасть на понедельник текущей недели,
    # затем replace() обнуляет время и оставляет начало дня — 00:00:00.
    week_start_moscow = (now_moscow - timedelta(days=now_moscow.weekday())).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    # Конец недели — следующий понедельник в 00:00; верхняя граница не включается.
    week_end_moscow = week_start_moscow + timedelta(days=7)

    # astimezone() переводит обе московские границы в UTC.
    # В БД published_at хранится как UTC без tzinfo, поэтому replace(tzinfo=None)
    # убирает метку зоны, не меняя само UTC-время.
    week_start_utc = week_start_moscow.astimezone(timezone.utc).replace(tzinfo=None)
    week_end_utc = week_end_moscow.astimezone(timezone.utc).replace(tzinfo=None)

    # Заранее добавляем всех известных администраторов, чтобы для тех,
    # у кого за неделю нет постов, в результате было 0.
    counts_by_admin = {admin_id: 0 for admin_id in ADMINS_IDS}

    async with SessionLocal() as session:
        # Считаем посты в недельном диапазоне отдельно для каждого автора.
        result = await session.execute(
            select(Post.author_id, func.count(Post.id))
            .where(
                Post.published_at >= week_start_utc,
                Post.published_at < week_end_utc,
            )
            .group_by(Post.author_id)
        )

    # Записываем результат запроса в словарь: ID автора -> число его постов.
    # Если в БД есть автор, которого нет в ADMINS_IDS, он тоже попадёт в результат.
    for author_id, post_count in result.all():
        counts_by_admin[author_id] = post_count

    return counts_by_admin



@router_start.message(CommandStart())
async def startBot(message: Message, state: FSMContext):
    user = message.from_user
    if user is None:
        await message.answer("Не удалось определить пользователя.")
        return

    if user.id in ADMINS_IDS:
        await state.set_state(CreatePosts.CreateP)

        counts_by_admin = await count_posts_this_week()
        async with SessionLocal() as session:
            result = await session.execute(
                select(Admins.telegram_id, Admins.username).where(
                    Admins.telegram_id.in_(ADMINS_IDS)
                )
            )
            usernames_by_admin = {
                admin_id: username
                for admin_id, username in result.all()
            }

        admin_stats = "\n".join(
            f"@{usernames_by_admin[admin_id]} — {counts_by_admin.get(admin_id, 0)}"
            if usernames_by_admin.get(admin_id)
            else f"{admin_id} — {counts_by_admin.get(admin_id, 0)}"
            for admin_id in ADMINS_IDS
        )

        await message.answer(
            "👋 Привет, ты находишься в боте для создания и редактирования постов "
            "для Telegram-канала"
            "\n\n🔩 Бот находится в разработке, так что при обнаружении багов "
            "или ошибок сообщи мне @kirill_r24"
            "\n\n⚙️ Исходный код бота: "
            "https://github.com/Kirill483823/Bot_post_sender.git"
            f"\n\n📊 Посты за эту неделю:\n{admin_stats}",
            reply_markup=create_post_keyb,
            disable_web_page_preview=True,
        )
    else:
        await message.answer("Ты не админ")

@router_start.message(Command("reset"))
async def ressetBot(message: Message, state: FSMContext):
        await state.clear()
        await message.answer("Состояние сброшено.")
