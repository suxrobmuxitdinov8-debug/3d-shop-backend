from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.user_service import upsert_telegram_user

router = APIRouter()


@router.post("/me")
async def register_current_user(db: AsyncSession = Depends(get_db), telegram_user: dict = Depends(get_current_user)):
    user = await upsert_telegram_user(db, telegram_user)
    return {"ok": True, "telegram_id": user.telegram_id}
