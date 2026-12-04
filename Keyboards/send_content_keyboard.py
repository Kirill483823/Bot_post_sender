from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

send_post_keyb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="📤 Отправить сейчас", callback_data="send_post")],
    [InlineKeyboardButton(text="🕒 Запланировать", callback_data="schedule_post")],
])

cancel_schedule_keyb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="Отмена", callback_data="cancel_schedule")]
])
