from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.auth import get_current_user
from app.database import get_db
from app.models import Order, OrderItem, Product, User, StoreSetting, OrderStatus
from app.schemas import OrderCreate, OrderOut
from app.bot.notify import notify_admin_new_order

router = APIRouter()

@router.post("", response_model=OrderOut)
async def create_order(p: OrderCreate, db: AsyncSession = Depends(get_db), tg: dict = Depends(get_current_user)):
    st = await db.get(StoreSetting, 1)
    if st and not st.orders_open:
        raise HTTPException(409, "Магазин не принимает заказы")
    user = await db.scalar(select(User).where(User.telegram_id == tg["id"]))
    if not user:
        user = User(telegram_id=tg["id"], username=tg.get("username"), first_name=tg.get("first_name"), address=p.address)
        db.add(user); await db.flush()
    total = Decimal("0"); currency = None; items = []; lines = []
    for it in p.items:
        prod = await db.get(Product, it.product_id)
        if not prod or not prod.is_active: raise HTTPException(400, f"Товар #{it.product_id} недоступен")
        if prod.stock < it.quantity: raise HTTPException(400, f"Товара #{it.product_id} недостаточно на складе")
        if currency is None: currency = prod.currency
        if prod.currency != currency: raise HTTPException(400, "Все товары в заказе должны быть в одной валюте")
        line_total = prod.price * it.quantity
        total += line_total
        items.append(OrderItem(product_id=prod.id, quantity=it.quantity, price=prod.price, currency=prod.currency))
        lines.append(f"• {prod.title} × {it.quantity} — {line_total} {prod.currency.value}")
        prod.sales_count += it.quantity
        prod.stock -= it.quantity
    order = Order(user_id=user.id, total=total, currency=currency, contact_name=p.contact_name,
                  contact_phone=p.contact_phone, address=p.address, comment=p.comment,
                  status=OrderStatus.NEW, items=items)
    db.add(order); await db.commit()
    order = await db.scalar(select(Order).where(Order.id == order.id).options(selectinload(Order.items)))
    await notify_admin_new_order(
            user_telegram_id=user.telegram_id,
            user_username=user.username,
            user_first_name=user.first_name,order.id, order.contact_name, order.contact_phone,
                                 order.total, order.currency.value, "\n".join(lines), order.address, order.comment)
    return order

@router.get("/my", response_model=list[OrderOut])
async def my_orders(db: AsyncSession = Depends(get_db), tg: dict = Depends(get_current_user)):
    user = await db.scalar(select(User).where(User.telegram_id == tg["id"]))
    if not user: return []
    return list(await db.scalars(
        select(Order).where(Order.user_id == user.id).options(selectinload(Order.items)).order_by(Order.created_at.desc())
    ))
