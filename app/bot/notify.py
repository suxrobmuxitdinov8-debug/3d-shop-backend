import logging
from app.config import settings
from app.bot.handlers import bot

logger = logging.getLogger(__name__)

async def notify_admin_new_order(order_id, contact_name, contact_phone, total, currency, items_text, address, comment):
    text = (
        f"🛒 <b>Новый заказ #{order_id}</b>\n\n"
        f"👤 {contact_name}\n📞 {contact_phone}\n"
        f"💰 <b>{total} {currency}</b>\n\n{items_text}"
    )
    if address: text += f"\n\n📍 {address}"
    if comment: text += f"\n💬 {comment}"
    try:
        await bot.send_message(settings.ADMIN_TELEGRAM_ID, text, parse_mode="HTML")
    except Exception:
        logger.exception("notify failed")
