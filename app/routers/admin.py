import cloudinary.uploader
import cloudinary
import logging
import uuid
from fastapi import UploadFile, File, APIRouter, Depends, Header, HTTPException
from sqlalchemy import select, func, delete, case, update
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone, timedelta

from app.config import settings
from app.database import get_db
from app.models import Filament, PromoCode, PromoRedemption, Product, Order, OrderItem, News, ImageAsset, StoreSetting, OrderStatus, User, PrintJob, Review
from app.schemas import OrderAction, StartPrintIn, ReviewReplyIn, DeleteOrderIn, FilamentIn, FilamentOut, PromoIn, PromoOut, ProductIn, ProductOut, NewsIn, NewsOut, StoreStatus, UserOut, UserRate, ResetConfirmation

router = APIRouter()
logger = logging.getLogger(__name__)

async def require_admin(x_admin_secret: str = Header(..., alias="X-Admin-Secret")):
    if x_admin_secret != settings.ADMIN_SECRET: raise HTTPException(401)

@router.get("/products", response_model=list[ProductOut], dependencies=[Depends(require_admin)])
async def l(db: AsyncSession = Depends(get_db)):
    return list(await db.scalars(select(Product).order_by(Product.id.desc())))

@router.post("/products", response_model=ProductOut, dependencies=[Depends(require_admin)])
async def c(data: ProductIn, db: AsyncSession = Depends(get_db)):
    p = Product(**data.model_dump()); db.add(p); await db.commit(); await db.refresh(p); return p

@router.put("/products/{pid}", response_model=ProductOut, dependencies=[Depends(require_admin)])
async def update_product(pid: int, data: ProductIn, db: AsyncSession = Depends(get_db)):
    product = await db.get(Product, pid)
    if not product:
        raise HTTPException(404, "Товар не найден")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(product, key, value)
    await db.commit()
    await db.refresh(product)
    return product

@router.delete("/products/{pid}", dependencies=[Depends(require_admin)])
async def d(pid: int, db: AsyncSession = Depends(get_db)):
    p = await db.get(Product, pid)
    if not p: raise HTTPException(404)
    await db.delete(p)
    await db.commit()
    return {"ok": True}

@router.get("/news", response_model=list[NewsOut], dependencies=[Depends(require_admin)])
async def nl(db: AsyncSession = Depends(get_db)):
    return list(await db.scalars(select(News).order_by(News.created_at.desc())))

@router.post("/news", response_model=NewsOut, dependencies=[Depends(require_admin)])
async def nc(data: NewsIn, db: AsyncSession = Depends(get_db)):
    n = News(**data.model_dump()); db.add(n); await db.commit(); await db.refresh(n); return n

@router.put("/news/{news_id}", response_model=NewsOut, dependencies=[Depends(require_admin)])
async def update_news(news_id: int, data: NewsIn, db: AsyncSession = Depends(get_db)):
    item = await db.get(News, news_id)
    if not item:
        raise HTTPException(404, "Новость не найдена")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    await db.commit()
    await db.refresh(item)
    return item

@router.post("/store-status", response_model=StoreStatus, dependencies=[Depends(require_admin)])
async def ss(p: StoreStatus, db: AsyncSession = Depends(get_db)):
    s = await db.get(StoreSetting, 1)
    if not s: s = StoreSetting(id=1, orders_open=p.orders_open); db.add(s)
    else:
        s.orders_open = p.orders_open
        if p.available_colors is not None: s.available_colors = p.available_colors
    await db.commit(); return StoreStatus(orders_open=s.orders_open, available_colors=s.available_colors)

@router.get("/settings", dependencies=[Depends(require_admin)])
async def get_settings(db: AsyncSession = Depends(get_db)):
    s = await db.get(StoreSetting, 1)
    if not s:
        s = StoreSetting(id=1)
        db.add(s)
        await db.commit()
        await db.refresh(s)
    return {"orders_open": s.orders_open, "cost_per_gram": s.cost_per_gram,
            "banner_text": s.banner_text, "banner_image": s.banner_image,
            "banner_active": s.banner_active}

@router.put("/settings", dependencies=[Depends(require_admin)])
async def update_settings(data: StoreStatus, db: AsyncSession = Depends(get_db)):
    s = await db.get(StoreSetting, 1)
    if not s:
        s = StoreSetting(id=1)
        db.add(s)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(s, key, value)
    await db.commit()
    await db.refresh(s)
    return {"orders_open": s.orders_open, "cost_per_gram": s.cost_per_gram,
            "banner_text": s.banner_text, "banner_image": s.banner_image,
            "banner_active": s.banner_active}

@router.get("/users", response_model=list[UserOut], dependencies=[Depends(require_admin)])
async def get_users(db: AsyncSession = Depends(get_db)):
    users = list(await db.scalars(select(User).order_by(User.created_at.desc())))
    if not users:
        return []
    ids = [u.id for u in users]
    order_rows = await db.execute(
        select(Order.user_id, func.count(Order.id),
               func.coalesce(func.sum(case((Order.status != OrderStatus.CANCELLED, Order.total), else_=0)), 0),
               func.sum(case((Order.status == OrderStatus.CANCELLED, 1), else_=0)),
               func.max(Order.created_at))
        .where(Order.user_id.in_(ids)).group_by(Order.user_id))
    promo_rows = await db.execute(
        select(PromoRedemption.user_id, func.count(PromoRedemption.id))
        .where(PromoRedemption.user_id.in_(ids)).group_by(PromoRedemption.user_id))
    orders_by_user = {r[0]: (int(r[1] or 0), float(r[2] or 0), int(r[3] or 0), r[4]) for r in order_rows}
    promos_by_user = {r[0]: int(r[1] or 0) for r in promo_rows}
    result = []
    for u in users:
        count, spent, cancelled, last = orders_by_user.get(u.id, (0, 0.0, 0, None))
        result.append({"id": u.id, "telegram_id": u.telegram_id, "username": u.username,
                       "first_name": u.first_name, "rating": u.rating, "notes": u.notes, "tags": u.tags,
                       "created_at": u.created_at,
                       "orders_count": count, "total_spent": spent, "cancelled_count": cancelled,
                       "promos_count": promos_by_user.get(u.id, 0),
                       "avg_check": spent / max(count - cancelled, 1),
                       "last_order": last.isoformat() if last else None,
                       "segment": "regular" if count >= 3 else "new"})
    return result

@router.post("/users/{user_id}/rate", dependencies=[Depends(require_admin)])
async def rate_user(user_id: int, data: UserRate, db: AsyncSession = Depends(get_db)):
    u = await db.get(User, user_id)
    if not u: raise HTTPException(404)
    u.rating = data.rating
    await db.commit(); await db.refresh(u)
    return {"ok": True}

@router.put("/users/{user_id}", dependencies=[Depends(require_admin)])
async def update_user(user_id: int, data: UserRate, db: AsyncSession = Depends(get_db)):
    u = await db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Клиент не найден")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(u, key, value)
    await db.commit()
    return {"ok": True}

@router.get("/orders", dependencies=[Depends(require_admin)])
async def get_all_orders(db: AsyncSession = Depends(get_db)):
    from sqlalchemy.orm import selectinload
    orders = await db.scalars(select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc()))
    res = []
    for o in orders:
        res.append({
            "id": o.id, "status": o.status.value, "total": float(o.total),
            "contact_name": o.contact_name, "contact_phone": o.contact_phone,
            "created_at": o.created_at.isoformat(),
            "custom_url": o.custom_url, "custom_weight": o.custom_weight, "custom_color": o.custom_color,
            "items": [{"product_id": i.product_id, "quantity": i.quantity, "price": float(i.price)} for i in o.items]
        })
    return res

@router.put("/orders/{order_id}/cancel", dependencies=[Depends(require_admin)])
async def cancel_order(order_id: int, db: AsyncSession = Depends(get_db)):
    from sqlalchemy.orm import selectinload
    o = await db.scalar(select(Order).where(Order.id == order_id).options(selectinload(Order.items)))
    if not o: raise HTTPException(404)
    if o.status != OrderStatus.NEW: raise HTTPException(400, "Только новые заказы можно отменить")
    created_at = o.created_at if o.created_at.tzinfo else o.created_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - created_at > timedelta(hours=3):
        raise HTTPException(400, "Нельзя отменить заказ спустя 3 часа")
    for item in o.items:
        if item.product_id:
            product = await db.get(Product, item.product_id)
            if product:
                product.stock += item.quantity
    o.status = OrderStatus.CANCELLED
    await db.commit(); return {"ok": True}

@router.get("/analytics", dependencies=[Depends(require_admin)])
async def an(db: AsyncSession = Depends(get_db)):
    total = await db.scalar(select(func.count(Order.id)).where(Order.status != OrderStatus.CANCELLED))
    revenue = await db.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(Order.status != OrderStatus.CANCELLED))
    new = await db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.NEW))
    top = await db.scalars(select(Product).order_by(Product.sales_count.desc()).limit(5))
    return {"total_orders": total, "total_revenue": float(revenue or 0), "new_orders": new,
            "top_products": [{"id": p.id, "title": p.title, "sales": p.sales_count, "currency": p.currency.value} for p in top]}

from fastapi.responses import StreamingResponse
import csv
import io
from datetime import date

@router.get("/dashboard", dependencies=[Depends(require_admin)])
async def get_dashboard(db: AsyncSession = Depends(get_db)):
    today = datetime.now(timezone.utc).date()
    orders_today = await db.scalar(select(func.count(Order.id)).where(func.date(Order.created_at) == today, Order.status != OrderStatus.CANCELLED))
    revenue_today = await db.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(func.date(Order.created_at) == today, Order.status != OrderStatus.CANCELLED))
    new_clients = await db.scalar(select(func.count(User.id)).where(func.date(User.created_at) == today))
    in_printing = await db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.PRINTING))
    aov = await db.scalar(select(func.avg(Order.total)))
    return {"orders_today": orders_today or 0, "revenue_today": float(revenue_today or 0), "new_clients": new_clients or 0, "in_printing": in_printing or 0, "aov": float(aov or 0)}

@router.get("/chart", dependencies=[Depends(require_admin)])
async def get_chart(db: AsyncSession = Depends(get_db)):
    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    res = []
    for d in days:
        rev = await db.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(func.date(Order.created_at) == d, Order.status != OrderStatus.CANCELLED))
        res.append({"date": d.strftime("%d.%m"), "revenue": float(rev or 0)})
    return res

@router.get("/export/orders", dependencies=[Depends(require_admin)])
async def export_orders(db: AsyncSession = Depends(get_db)):
    orders = await db.scalars(select(Order).order_by(Order.created_at.desc()))
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Дата", "Имя", "Телефон", "Сумма", "Статус"])
    for o in orders:
        writer.writerow([o.id, o.created_at.isoformat(), o.contact_name, o.contact_phone, float(o.total), o.status.value])
    output.seek(0)
    return StreamingResponse(output, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=orders.csv"})


# === FILAMENTS ===
@router.get("/filaments", response_model=list[FilamentOut])
async def get_filaments(db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    res = await db.execute(select(Filament).order_by(Filament.id.desc()))
    return res.scalars().all()

@router.post("/filaments")
async def create_filament(body: FilamentIn, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    result = await db.execute(select(Filament).where(
        func.lower(Filament.color) == body.color.strip().lower(),
        func.upper(Filament.material) == body.material.strip().upper(),
        Filament.is_active.is_(True)))
    existing = result.scalar_one_or_none()
    if existing:
        existing.grams_total += body.grams_total
        existing.grams_left += body.grams_left
        existing.cost_per_gram = body.cost_per_gram
        await db.commit()
        await db.refresh(existing)
        return {"merged": True, "filament": existing}
    f = Filament(**body.model_dump())
    db.add(f)
    await db.commit()
    await db.refresh(f)
    return {"merged": False, "filament": f}

@router.delete("/filaments/{fid}")
async def delete_filament(fid: int, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    await db.execute(delete(Filament).where(Filament.id == fid))
    await db.commit()
    return {"ok": True}

# === PROMO CODES ===
@router.get("/promos", response_model=list[PromoOut])
async def get_promos(db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    res = await db.execute(select(PromoCode).order_by(PromoCode.id.desc()))
    return res.scalars().all()

@router.post("/promos", response_model=PromoOut)
async def create_promo(body: PromoIn, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    code = body.code.strip().upper()
    duplicate = await db.scalar(select(PromoCode).where(func.upper(PromoCode.code) == code))
    if duplicate:
        raise HTTPException(409, "Такой промокод уже существует")
    p = PromoCode(code=code, discount_percent=body.discount_percent,
                  max_uses=body.max_uses, current_uses=0, is_active=body.is_active)
    db.add(p)
    await db.commit()
    await db.refresh(p)
    return p

@router.put("/promos/{pid}", response_model=PromoOut)
async def update_promo(pid: int, body: PromoIn, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    promo = await db.get(PromoCode, pid)
    if not promo:
        raise HTTPException(404, "Промокод не найден")
    code = body.code.strip().upper()
    duplicate = await db.scalar(select(PromoCode).where(func.upper(PromoCode.code) == code, PromoCode.id != pid))
    if duplicate:
        raise HTTPException(409, "Такой промокод уже существует")
    if body.max_uses < promo.current_uses:
        raise HTTPException(400, "Лимит не может быть меньше уже использованных активаций")
    promo.code = code
    promo.discount_percent = body.discount_percent
    promo.max_uses = body.max_uses
    promo.is_active = body.is_active
    await db.commit()
    await db.refresh(promo)
    return promo

@router.delete("/promos/{pid}")
async def delete_promo(pid: int, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    await db.execute(delete(PromoCode).where(PromoCode.id == pid))
    await db.commit()
    return {"ok": True}

@router.delete("/news/{news_id}")
async def delete_news(news_id: int, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    await db.execute(delete(News).where(News.id == news_id))
    await db.commit()
    return {"ok": True}


@router.post("/upload")
async def upload_image(file: UploadFile = File(...), db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    import io
    allowed_types = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=415, detail="Поддерживаются JPG, PNG, WebP и GIF.")
    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Выбранный файл пуст.")
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Размер фото не должен превышать 10 МБ.")

    if settings.CLOUDINARY_URL:
        try:
            cloudinary.config(cloudinary_url=settings.CLOUDINARY_URL, secure=True)
            config = cloudinary.config()
            if config.api_key and config.api_secret:
                res = cloudinary.uploader.upload(io.BytesIO(contents), folder="3d_shop", resource_type="image")
                return {"url": res["secure_url"]}
        except Exception:
            logger.warning("Cloudinary upload failed; storing product image in database", exc_info=True)

    image_id = str(uuid.uuid4())
    db.add(ImageAsset(id=image_id, content_type=file.content_type, data=contents))
    try:
        await db.commit()
    except Exception as e:
        await db.rollback()
        logger.exception("Database image storage failed")
        raise HTTPException(status_code=503, detail="Не удалось сохранить фото в базе магазина.") from e
    base_url = settings.WEBHOOK_BASE_URL.rstrip("/")
    return {"url": f"{base_url}/api/images/{image_id}"}


@router.post("/maintenance/order-history", dependencies=[Depends(require_admin)])
async def clear_order_history(data: ResetConfirmation, db: AsyncSession = Depends(get_db)):
    if data.confirmation != "CLEAR_ORDER_HISTORY":
        raise HTTPException(400, "Подтверждение не совпало.")
    order_count = int(await db.scalar(select(func.count(Order.id))) or 0)
    await db.execute(delete(PromoRedemption))
    await db.execute(delete(OrderItem))
    await db.execute(delete(Order))
    await db.execute(update(Product).values(sales_count=0))
    await db.execute(update(PromoCode).values(current_uses=0))
    await db.commit()
    return {"ok": True, "deleted_orders": order_count}


@router.post("/maintenance/customers", dependencies=[Depends(require_admin)])
async def clear_customer_database(data: ResetConfirmation, db: AsyncSession = Depends(get_db)):
    if data.confirmation != "DELETE_CUSTOMERS_AND_ORDERS":
        raise HTTPException(400, "Подтверждение не совпало.")
    customer_count = int(await db.scalar(select(func.count(User.id))) or 0)
    order_count = int(await db.scalar(select(func.count(Order.id))) or 0)
    await db.execute(delete(PromoRedemption))
    await db.execute(delete(OrderItem))
    await db.execute(delete(Order))
    await db.execute(delete(User))
    await db.execute(update(Product).values(sales_count=0))
    await db.execute(update(PromoCode).values(current_uses=0))
    await db.commit()
    return {"ok": True, "deleted_customers": customer_count, "deleted_orders": order_count}





@router.put("/orders/{order_id}")
async def update_order(order_id: int, body: OrderAction, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    from sqlalchemy.orm import selectinload
    res = await db.execute(select(Order).where(Order.id == order_id).options(selectinload(Order.user)))
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Order not found")
    if body.status == OrderStatus.PRINTING and order.status != OrderStatus.PRINTING:
        raise HTTPException(400, "Укажите граммы и цвет через действие «Начать печать».")
    previous_status = order.status
    if body.status is not None: order.status = body.status
    if body.priority is not None: order.priority = body.priority
    if body.is_failed is not None: order.is_failed = body.is_failed
    if body.print_cost is not None: order.print_cost = body.print_cost
    await db.commit()
    if body.status is not None and body.status != previous_status:
        from app.bot.notify import notify_customer_order_status
        await notify_customer_order_status(order.user.telegram_id, order.id, body.status.value)
    return {"ok": True}

@router.post("/orders/{order_id}/start-print", dependencies=[Depends(require_admin)])
async def start_print(order_id: int, body: StartPrintIn, db: AsyncSession = Depends(get_db)):
    from sqlalchemy.orm import selectinload
    order = await db.scalar(select(Order).where(Order.id == order_id).options(selectinload(Order.user)).with_for_update())
    if not order:
        raise HTTPException(404, "Заказ не найден")
    if order.status not in (OrderStatus.NEW, OrderStatus.CONFIRMED):
        raise HTTPException(409, "Печать можно начать только для нового заказа.")
    if await db.get(PrintJob, order_id):
        raise HTTPException(409, "Материал для этого заказа уже списан.")
    filament = await db.scalar(select(Filament).where(
        func.lower(Filament.color) == body.color.strip().lower(),
        Filament.is_active.is_(True), Filament.grams_left >= body.grams
    ).order_by(Filament.id).with_for_update())
    if not filament:
        alternatives = list(await db.scalars(select(Filament).where(
            Filament.is_active.is_(True), Filament.grams_left >= body.grams
        ).order_by(Filament.grams_left.desc())))
        if alternatives:
            colors = ", ".join(f"{f.color} ({f.grams_left} г)" for f in alternatives)
            raise HTTPException(409, f"Недостаточно филамента «{body.color}». Доступные цвета: {colors}.")
        same_color = await db.scalar(select(Filament.grams_left).where(
            func.lower(Filament.color) == body.color.strip().lower(), Filament.is_active.is_(True)))
        raise HTTPException(409, f"Для печати нужно {body.grams} г, остаток выбранного цвета: {same_color or 0} г. Добавьте филамент или выберите другую модель.")
    filament.grams_left -= body.grams
    db.add(PrintJob(order_id=order.id, filament_id=filament.id, grams=body.grams))
    order.status = OrderStatus.PRINTING
    await db.commit()
    await db.refresh(order)
    from app.bot.notify import notify_customer_order_status
    try:
        await notify_customer_order_status(order.user.telegram_id, order.id, order.status.value)
    except Exception:
        logger.exception("Could not notify customer after print start")
    return {"ok": True, "grams_left": filament.grams_left, "color": filament.color}

@router.delete("/orders/{order_id}", dependencies=[Depends(require_admin)])
async def delete_order(order_id: int, body: DeleteOrderIn, db: AsyncSession = Depends(get_db)):
    if body.confirmation != "DELETE_ORDER":
        raise HTTPException(400, "Подтвердите удаление заказа.")
    from sqlalchemy.orm import selectinload
    order = await db.scalar(select(Order).where(Order.id == order_id).options(selectinload(Order.items)))
    if not order:
        raise HTTPException(404, "Заказ не найден")
    # Deleting an order removes it from every order-based report. Consumed filament stays consumed.
    await db.execute(delete(PromoRedemption).where(PromoRedemption.order_id == order_id))
    for item in order.items:
        if item.product_id:
            product = await db.get(Product, item.product_id)
            if product:
                product.sales_count = max(0, product.sales_count - item.quantity)
    await db.delete(order)
    await db.commit()
    return {"ok": True}

@router.get("/reviews", dependencies=[Depends(require_admin)])
async def list_reviews(db: AsyncSession = Depends(get_db)):
    rows = await db.execute(select(Review, Order, User).join(Order, Review.order_id == Order.id).join(User, Review.user_id == User.id).order_by(Review.created_at.desc()))
    return [{"id": r.id, "order_id": o.id, "customer": u.first_name or u.username or str(u.telegram_id), "rating": r.rating, "text": r.text, "admin_reply": r.admin_reply, "created_at": r.created_at.isoformat()} for r, o, u in rows]

@router.put("/reviews/{review_id}", dependencies=[Depends(require_admin)])
async def reply_review(review_id: int, body: ReviewReplyIn, db: AsyncSession = Depends(get_db)):
    review = await db.get(Review, review_id)
    if not review:
        raise HTTPException(404, "Отзыв не найден")
    review.admin_reply = body.admin_reply.strip()
    await db.commit()
    user = await db.get(User, review.user_id)
    if user:
        try:
            from app.bot.handlers import bot
            await bot.send_message(user.telegram_id, f"Ответ магазина на ваш отзыв к заказу #{review.order_id}:\n\n{review.admin_reply.strip()}")
        except Exception:
            logger.exception("Could not send review reply to Telegram user")
    return {"ok": True}
