import logging
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from app.config import settings
from app.bot.handlers import bot

logger = logging.getLogger(__name__)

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
        text += f"🖨 <b>Печать на заказ</b>\n🔗 <a href='{custom_url}'>Модель</a>\n⚖️ {custom_weight}г, 🎨 {custom_color}\n\n"
    else:
        text += f"{items_text}\n\n"
        
    text += f"💰 <b>{total} {currency}</b>"
    if address: text += f"\n\n📍 {address}"
    if comment: text += f"\n💬 {comment}"
    
    kb = None
    if user_telegram_id:
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="👤 Перейти в аккаунт клиента", url=f"tg://user?id={user_telegram_id}")]])
        
    try:
        await bot.send_message(settings.ADMIN_TELEGRAM_ID, text, parse_mode="HTML", reply_markup=kb, disable_web_page_preview=True)
    except Exception:
        logger.exception("notify failed")
