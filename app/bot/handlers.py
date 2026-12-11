from aiogram import Bot, Dispatcher, Router
from aiogram.types import Message, CallbackQuery, ForceReply
from aiogram.filters import CommandStart
from app.config import settings

router = Router()
pending_admin_replies: dict[int, int] = {}

@router.message(CommandStart())
async def start(m: Message):
    await m.answer("👋 Откройте магазин через кнопку меню в чате.")

@router.message()
async def forward_to_admin(m: Message):
    if not m.from_user:
        return
    if m.from_user.id == settings.ADMIN_TELEGRAM_ID:
        customer_id = pending_admin_replies.get(m.from_user.id)
        if customer_id:
            try:
                if m.text:
                    await bot.send_message(customer_id, m.text)
                elif m.caption or m.photo or m.document:
                    await m.copy_to(customer_id)
                else:
                    await m.answer("Пока можно отправить текст, фото или документ.")
                    return
                pending_admin_replies.pop(m.from_user.id, None)
                await m.answer("✅ Сообщение отправлено покупателю.")
            except Exception:
                pending_admin_replies.pop(m.from_user.id, None)
                await m.answer("Не удалось доставить сообщение. Возможно, покупатель заблокировал бота или ещё не открывал чат с ним.")
        return
    await m.forward(settings.ADMIN_TELEGRAM_ID)
    await m.answer("✅ Принято, мы свяжемся с вами.")

@router.callback_query(lambda callback: bool(callback.data and callback.data.startswith("reply:")))
async def begin_customer_reply(callback: CallbackQuery):
    if not callback.from_user or callback.from_user.id != settings.ADMIN_TELEGRAM_ID:
        await callback.answer("Эта кнопка доступна только владельцу магазина.", show_alert=True)
        return
    try:
        customer_id = int((callback.data or "").split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer("Не удалось определить покупателя.", show_alert=True)
        return
    pending_admin_replies[callback.from_user.id] = customer_id
    await callback.answer()
    if callback.message:
        await callback.message.answer("Напишите сообщение покупателю следующим сообщением:", reply_markup=ForceReply(selective=True))

dispatcher = Dispatcher()
dispatcher.include_router(router)
bot = Bot(token=settings.BOT_TOKEN)
