from decimal import Decimal
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.auth import get_current_user
from app.database import get_db
from app.models import Order, OrderItem, Product, PromoCode, PromoRedemption, User, StoreSetting, OrderStatus, Currency, Review
from app.schemas import OrderCreate, OrderOut, ReviewIn
from app.bot.notify import notify_admin_new_order
from app.user_service import upsert_telegram_user

router = APIRouter()

@router.post("", response_model=OrderOut)
async def create_order(p: OrderCreate, db: AsyncSession = Depends(get_db), tg: dict = Depends(get_current_user)):
    st = await db.get(StoreSetting, 1)
    if st and not st.orders_open:
        raise HTTPException(409, "Магазин не принимает заказы")
    user = await upsert_telegram_user(db, tg)
    if p.address:
        user.address = p.address
    total = Decimal("0"); currency = None; items = []; lines = []
    if not p.items and not p.custom_url:
        raise HTTPException(400, "Добавьте товар или ссылку на модель для печати")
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
    if p.custom_url:
        cost_per_gram = st.cost_per_gram if st else 250
        custom_total = Decimal(p.custom_weight or 0) * Decimal(cost_per_gram)
        total += custom_total
        currency = currency or Currency.UZS
        weight_label = f"{p.custom_weight} г" if p.custom_weight else "вес нужно уточнить"
        lines.append(f"• Индивидуальная печать — {weight_label} — {custom_total} UZS")
    promo = None
    if p.promo_code:
        promo = await db.scalar(select(PromoCode).where(
            func.upper(PromoCode.code) == p.promo_code.strip().upper(),
            PromoCode.is_active.is_(True)).with_for_update())
        if not promo:
            raise HTTPException(400, "Промокод не найден или отключён")
        if promo.current_uses >= promo.max_uses:
            raise HTTPException(400, "Лимит активаций промокода исчерпан")
        total = (total * Decimal(100 - promo.discount_percent) / Decimal(100)).quantize(Decimal("0.01"))
    order = Order(user_id=user.id, total=total, currency=currency, contact_name=p.contact_name,
                  contact_phone=p.contact_phone, address=p.address, comment=p.comment,
                  custom_url=p.custom_url, custom_weight=p.custom_weight, custom_color=p.custom_color,
                  promo_code=promo.code if promo else None, status=OrderStatus.NEW, items=items)
    db.add(order)
    await db.flush()
    if promo:
        promo.current_uses += 1
        db.add(PromoRedemption(user_id=user.id, promo_code_id=promo.id, order_id=order.id))
    await db.commit()
    order = await db.scalar(select(Order).where(Order.id == order.id).options(selectinload(Order.items)))
    await notify_admin_new_order(
            order.id, order.contact_name, order.contact_phone,
                                 order.total, order.currency.value, "\n".join(lines), order.address, order.comment, user_telegram_id=user.telegram_id, user_username=user.username, user_first_name=user.first_name)
    return order

@router.put("/{order_id}/cancel")
async def cancel_my_order(order_id: int, db: AsyncSession = Depends(get_db), tg: dict = Depends(get_current_user)):
    user = await db.scalar(select(User).where(User.telegram_id == tg["id"]))
    if not user:
        raise HTTPException(404, "Клиент не найден")
    order = await db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id)
                            .options(selectinload(Order.items)))
    if not order:
        raise HTTPException(404, "Заказ не найден")
    if order.status != OrderStatus.NEW:
        raise HTTPException(400, "Отменить можно только новый заказ")
    created_at = order.created_at if order.created_at.tzinfo else order.created_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - created_at > timedelta(hours=3):
        raise HTTPException(400, "Нельзя отменить заказ спустя 3 часа")
    for item in order.items:
        if item.product_id:
            product = await db.get(Product, item.product_id)
            if product:
                product.stock += item.quantity
    order.status = OrderStatus.CANCELLED
    await db.commit()
    return {"ok": True}

@router.get("/my", response_model=list[OrderOut])
async def my_orders(db: AsyncSession = Depends(get_db), tg: dict = Depends(get_current_user)):
    user = await db.scalar(select(User).where(User.telegram_id == tg["id"]))
    if not user: return []
    return list(await db.scalars(
        select(Order).where(Order.user_id == user.id).options(selectinload(Order.items)).order_by(Order.created_at.desc())
    ))

@router.get("/reviews/my")
async def my_reviews(db: AsyncSession = Depends(get_db), tg: dict = Depends(get_current_user)):
    user = await db.scalar(select(User).where(User.telegram_id == tg["id"]))
    if not user: return []
    rows = await db.execute(select(Review).where(Review.user_id == user.id))
    return [{"order_id": r.order_id, "rating": r.rating, "text": r.text, "admin_reply": r.admin_reply} for r in rows.scalars()]

@router.post("/{order_id}/review")
async def add_review(order_id: int, body: ReviewIn, db: AsyncSession = Depends(get_db), tg: dict = Depends(get_current_user)):
    user = await db.scalar(select(User).where(User.telegram_id == tg["id"]))
    if not user: raise HTTPException(404, "Клиент не найден")
    order = await db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
    if not order: raise HTTPException(404, "Заказ не найден")
    if order.status != OrderStatus.DONE: raise HTTPException(409, "Оставить отзыв можно после завершения заказа.")
    existing = await db.scalar(select(Review).where(Review.order_id == order.id))
    if existing: raise HTTPException(409, "Отзыв для этого заказа уже отправлен.")
    review = Review(order_id=order.id, user_id=user.id, rating=body.rating, text=body.text.strip())
    db.add(review); await db.commit()
    return {"ok": True}
