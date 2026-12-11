from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.auth import get_current_user
from app.bot.notify import notify_admin_support

router = APIRouter()

class SupportRequest(BaseModel):
    message: str = Field(min_length=5, max_length=3000)
    order_id: int | None = Field(default=None, ge=1)

@router.post("")
async def create_support_request(body: SupportRequest, user: dict = Depends(get_current_user)):
    sent = await notify_admin_support(
        user_telegram_id=user["id"],
        first_name=user.get("first_name"),
        username=user.get("username"),
        message=body.message.strip(),
        order_id=body.order_id,
    )
    if not sent:
        raise HTTPException(503, "Не удалось отправить обращение. Попробуйте ещё раз позже.")
    return {"ok": True}
