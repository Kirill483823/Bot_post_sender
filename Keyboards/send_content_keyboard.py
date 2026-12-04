from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

send_post_keyb = InlineKeyboardMarkup(inline_keyboard=[
    # Значения callback_data обрабатываются в обработчиках публикации и расписания.
    [InlineKeyboardButton(text="📤 Отправить сейчас", callback_data="send_post")],
    [InlineKeyboardButton(text="🕒 Запланировать", callback_data="schedule_post")],
])

# Показывается при вводе даты; кнопка отмены возвращает к черновику.
cancel_schedule_keyb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="Отмена", callback_data="cancel_schedule")]
])
