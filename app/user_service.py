from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import User


async def upsert_telegram_user(db: AsyncSession, telegram_user: dict) -> User:
    telegram_id = int(telegram_user["id"])
    user = await db.scalar(select(User).where(User.telegram_id == telegram_id))
    if user is None:
        user = User(telegram_id=telegram_id)
        db.add(user)
    user.username = telegram_user.get("username")
    user.first_name = telegram_user.get("first_name") or user.first_name
    await db.commit()
    await db.refresh(user)
    return user
