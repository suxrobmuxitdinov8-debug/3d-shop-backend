from aiogram import Bot, Dispatcher, Router
from aiogram.types import Message, CallbackQuery, ForceReply
from aiogram.filters import CommandStart
from app.config import settings
from app.database import AsyncSessionLocal
from app.models import Order
from sqlalchemy import select
from sqlalchemy.orm import selectinload
import re
import asyncio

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
        if m.text and m.text.startswith(("/send", "/message")):
            match = re.fullmatch(r"/(?:send|message)(?:@\w+)?\s+#?(\d+)\s+([\s\S]+)", m.text.strip())
            if not match:
                await m.answer("Формат: /send #4 Текст сообщения")
                return
            order_id, text = int(match.group(1)), match.group(2).strip()
            async with AsyncSessionLocal() as db:
                order = await db.scalar(select(Order).where(Order.id == order_id).options(selectinload(Order.user)))
                if not order:
                    await m.answer(f"Заказ #{order_id} не найден.")
                    return
                customer_id = order.user.telegram_id
            try:
                await bot.send_message(customer_id, f"✉️ Сообщение по заказу #{order_id}:\n\n{text}")
                await m.answer(f"✅ Сообщение по заказу #{order_id} отправлено покупателю.")
            except Exception:
                await m.answer("Не удалось отправить сообщение. Покупатель должен открыть чат с ботом и нажать /start.")
            return
        if m.text and m.text.startswith("/news"):
            match = re.fullmatch(r"/news(?:@\w+)?(?:\s+([\s\S]+))?", m.text.strip())
            announcement = ((match.group(1) if match else "") or "").strip()
            if not announcement:
                await m.answer("Формат: /news Текст объявления")
                return
            from app.models import User, News
            async with AsyncSessionLocal() as db:
                recipients = list(await db.scalars(select(User.telegram_id).order_by(User.id)))
                db.add(News(title=announcement[:200], body=announcement, is_published=True))
                await db.commit()
            sent = failed = 0
            for customer_id in recipients:
                try:
                    await bot.send_message(customer_id, f"📢 Объявление магазина:\n\n{announcement}")
                    sent += 1
                except Exception:
                    failed += 1
                await asyncio.sleep(0.05)
            await m.answer(f"✅ Объявление опубликовано в витрине. Отправлено: {sent}; не доставлено: {failed}.")
            return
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
