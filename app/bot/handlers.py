from aiogram import Bot, Dispatcher, Router
from aiogram.types import Message
from aiogram.filters import CommandStart
from app.config import settings

router = Router()

@router.message(CommandStart())
async def start(m: Message):
    await m.answer("👋 Откройте магазин через кнопку меню в чате.")

@router.message()
async def forward_to_admin(m: Message):
    if m.from_user and m.from_user.id != settings.ADMIN_TELEGRAM_ID:
        await m.forward(settings.ADMIN_TELEGRAM_ID)
        await m.answer("✅ Принято, мы свяжемся с вами.")

dispatcher = Dispatcher()
dispatcher.include_router(router)
bot = Bot(token=settings.BOT_TOKEN)
