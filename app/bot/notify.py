import logging
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from app.config import settings
from app.bot.handlers import bot

logger = logging.getLogger(__name__)

async def notify_customer_order_status(user_telegram_id, order_id, status):
    messages = {
        "confirmed": f"✅ Заказ #{order_id} одобрен. Если есть вопросы, ответьте на это сообщение — мы увидим ваш ответ здесь, в Telegram.",
        "printing": f"🖨 Заказ #{order_id} передан в печать.",
        "shipped": f"📦 Заказ #{order_id} готов к отправке.",
        "done": f"🎉 Заказ #{order_id} завершён. Спасибо за покупку!",
        "cancelled": f"Заказ #{order_id} отменён. Если это ошибка, ответьте на это сообщение.",
    }
    message = messages.get(status)
    if not message or not user_telegram_id:
        return
    try:
        await bot.send_message(user_telegram_id, message)
    except Exception:
        logger.exception("Could not notify customer about order %s", order_id)

async def notify_admin_new_order(order_id, contact_name, contact_phone, total, currency, items_text,
                                 address, comment, custom_url=None, custom_weight=None, custom_color=None,
                                 user_telegram_id=None, user_username=None, user_first_name=None):
    text = f"🛒 <b>Новый заказ #{order_id}</b>\n\n"
    
    if user_first_name or user_username:
        text += f"👤 Клиент: <b>{user_first_name or 'Без имени'}</b>"
        if user_username: text += f" (@{user_username})"
        text += "\n"
    if user_telegram_id:
        text += f"🆔 ID: <code>{user_telegram_id}</code>\n"
        
    text += f"📞 Тел: {contact_phone}\n\n"
    
    if custom_url:
        weight_text = f"{custom_weight}г" if custom_weight else "вес не указан"
        text += f"🖨 <b>Печать на заказ</b>\n🔗 <a href='{custom_url}'>Модель</a>\n⚖️ {weight_text}, 🎨 {custom_color or 'не выбран'}\n\n"
    else:
        text += f"{items_text}\n\n"
        
    text += f"💰 <b>{total} {currency}</b>"
    if address: text += f"\n\n📍 {address}"
    if comment: text += f"\n💬 {comment}"
    
    kb = None
    if user_telegram_id:
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✉️ Написать покупателю", callback_data=f"reply:{user_telegram_id}")]])
        
    try:
        await bot.send_message(settings.ADMIN_TELEGRAM_ID, text, parse_mode="HTML", reply_markup=kb, disable_web_page_preview=True)
    except Exception:
        logger.exception("notify failed")

async def notify_admin_support(user_telegram_id, first_name, username, message, order_id=None):
    from html import escape
    text = "🆘 <b>Новое обращение в поддержку</b>\n\n"
    text += f"👤 {escape(first_name or 'Покупатель')}"
    if username:
        text += f" (@{escape(username)})"
    text += f"\n🆔 <code>{user_telegram_id}</code>"
    if order_id is not None:
        text += f"\n🛒 Заказ: #{order_id}"
    text += f"\n\n{escape(message)}"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✉️ Ответить покупателю", callback_data=f"reply:{user_telegram_id}")
    ]])
    try:
        await bot.send_message(settings.ADMIN_TELEGRAM_ID, text, parse_mode="HTML", reply_markup=keyboard)
        return True
    except Exception:
        logger.exception("support notification failed")
        return False
