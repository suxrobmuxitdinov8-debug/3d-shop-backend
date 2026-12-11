import cloudinary.uploader
import cloudinary
from fastapi import UploadFile, File, APIRouter, Depends, Header, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone, timedelta

from app.config import settings
from app.database import get_db
from app.models import Filament, PromoCode,  Product, Order, News, StoreSetting, OrderStatus, User
from app.schemas import OrderAction,  FilamentIn, FilamentOut, PromoIn, PromoOut,  ProductIn, ProductOut, NewsIn, NewsOut, StoreStatus, UserOut, UserRate

router = APIRouter()

async def require_admin(x_admin_secret: str = Header(..., alias="X-Admin-Secret")):
    if x_admin_secret != settings.ADMIN_SECRET: raise HTTPException(401)

@router.get("/products", response_model=list[ProductOut], dependencies=[Depends(require_admin)])
async def l(db: AsyncSession = Depends(get_db)):
    return list(await db.scalars(select(Product).order_by(Product.id.desc())))

@router.post("/products", response_model=ProductOut, dependencies=[Depends(require_admin)])
async def c(data: ProductIn, db: AsyncSession = Depends(get_db)):
    p = Product(**data.model_dump()); db.add(p); await db.commit(); await db.refresh(p); return p

@router.delete("/products/{pid}", dependencies=[Depends(require_admin)])
async def d(pid: int, db: AsyncSession = Depends(get_db)):
    p = await db.get(Product, pid)
    if not p: raise HTTPException(404)
    p.is_active = False; await db.commit(); return {"ok": True}

@router.get("/news", response_model=list[NewsOut], dependencies=[Depends(require_admin)])
async def nl(db: AsyncSession = Depends(get_db)):
    return list(await db.scalars(select(News).order_by(News.created_at.desc())))

@router.post("/news", response_model=NewsOut, dependencies=[Depends(require_admin)])
async def nc(data: NewsIn, db: AsyncSession = Depends(get_db)):
    n = News(**data.model_dump()); db.add(n); await db.commit(); await db.refresh(n); return n

@router.post("/store-status", response_model=StoreStatus, dependencies=[Depends(require_admin)])
async def ss(p: StoreStatus, db: AsyncSession = Depends(get_db)):
    s = await db.get(StoreSetting, 1)
    if not s: s = StoreSetting(id=1, orders_open=p.orders_open); db.add(s)
    else:
        s.orders_open = p.orders_open
        if p.available_colors is not None: s.available_colors = p.available_colors
    await db.commit(); return StoreStatus(orders_open=s.orders_open, available_colors=s.available_colors)

@router.get("/users", response_model=list[UserOut], dependencies=[Depends(require_admin)])
async def get_users(db: AsyncSession = Depends(get_db)):
    return list(await db.scalars(select(User).order_by(User.created_at.desc())))

@router.post("/users/{user_id}/rate", dependencies=[Depends(require_admin)])
async def rate_user(user_id: int, data: UserRate, db: AsyncSession = Depends(get_db)):
    u = await db.get(User, user_id)
    if not u: raise HTTPException(404)
    u.rating = data.rating
    await db.commit(); await db.refresh(u)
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
    o = await db.get(Order, order_id)
    if not o: raise HTTPException(404)
    if o.status != OrderStatus.NEW: raise HTTPException(400, "Только новые заказы можно отменить")
    if datetime.now(timezone.utc) - o.created_at.replace(tzinfo=timezone.utc) > timedelta(hours=3):
        raise HTTPException(400, "Нельзя отменить заказ спустя 3 часа")
    o.status = OrderStatus.CANCELLED
    await db.commit(); return {"ok": True}

@router.get("/analytics", dependencies=[Depends(require_admin)])
async def an(db: AsyncSession = Depends(get_db)):
    total = await db.scalar(select(func.count(Order.id)))
    revenue = await db.scalar(select(func.coalesce(func.sum(Order.total), 0)))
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
    orders_today = await db.scalar(select(func.count(Order.id)).where(func.date(Order.created_at) == today))
    revenue_today = await db.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(func.date(Order.created_at) == today))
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
        rev = await db.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(func.date(Order.created_at) == d))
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

@router.post("/filaments", response_model=FilamentOut)
async def create_filament(body: FilamentIn, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    f = Filament(**body.model_dump())
    db.add(f)
    await db.commit()
    await db.refresh(f)
    return f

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
    p = PromoCode(**body.model_dump())
    db.add(p)
    await db.commit()
    await db.refresh(p)
    return p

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
async def upload_image(file: UploadFile = File(...), _: bool = Depends(require_admin)):
    try:
        res = cloudinary.uploader.upload(file.file, folder="3d_shop")
        return {"url": res["secure_url"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))





@router.put("/orders/{order_id}")
async def update_order(order_id: int, body: OrderAction, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    res = await db.execute(select(Order).where(Order.id == order_id))
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Order not found")
    if body.status is not None: order.status = body.status
    if body.priority is not None: order.priority = body.priority
    if body.is_failed is not None: order.is_failed = body.is_failed
    if body.print_cost is not None: order.print_cost = body.print_cost
    await db.commit()
    return {"ok": True}

@router.put("/orders/{order_id}/cancel")
async def cancel_order(order_id: int, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    res = await db.execute(select(Order).where(Order.id == order_id))
    order = res.scalar_one_or_none()
    if not order: raise HTTPException(404, "Order not found")
    from datetime import datetime, timedelta, timezone
    if datetime.now(timezone.utc) - order.created_at > timedelta(hours=3):
        raise HTTPException(status_code=400, detail="Нельзя отменить заказ спустя 3 часа")
    order.status = OrderStatus.CANCELLED
    await db.commit()
    return {"ok": True, "id": order_id}



@router.post("/filaments")
async def create_filament(body: dict, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    from app.models import Filament
    clean_color = body.get("color_name", "").strip()
    clean_mat = body.get("material", "").strip().upper()
    if not clean_color: raise HTTPException(400, "Укажите цвет")
    res = await db.execute(select(Filament))
    for f in res.scalars().all():
        if f.color.lower() == clean_color.lower() and f.material.upper() == clean_mat:
            f.grams_left += int(body.get("grams_left", 0))
            await db.commit()
            return {"ok": True, "merged": True}
    f = Filament(color=clean_color, material=clean_mat, grams_total=int(body.get("grams_left", 1000)), grams_left=int(body.get("grams_left", 1000)), cost_per_gram=int(body.get("price_per_gram", 500)))
    db.add(f)
    await db.commit()
    return {"ok": True}

@router.post("/promos")
async def create_promo(body: dict, db: AsyncSession = Depends(get_db), _: bool = Depends(require_admin)):
    from app.models import PromoCode
    p = PromoCode(code=body["code"].upper(), discount_percent=int(body["discount_percent"]), max_uses=int(body.get("max_uses", 100)))
    db.add(p)
    await db.commit()
    return {"ok": True}
