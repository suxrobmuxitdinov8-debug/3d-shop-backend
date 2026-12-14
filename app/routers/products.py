from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.models import Product, News, StoreSetting, Filament, Review, OrderItem, Order
from app.schemas import ProductOut, NewsOut, StoreStatus

router = APIRouter()

@router.get("/meta/reviews", tags=["meta"])
async def public_reviews(db: AsyncSession = Depends(get_db)):
    reviews = list(await db.scalars(select(Review).order_by(Review.created_at.desc()).limit(30)))
    if not reviews:
        return []
    order_ids = [r.order_id for r in reviews]
    rows = await db.execute(select(OrderItem.order_id, Product.title).join(Product, Product.id == OrderItem.product_id).where(OrderItem.order_id.in_(order_ids)))
    titles: dict[int, list[str]] = {}
    for order_id, title in rows:
        titles.setdefault(order_id, []).append(title)
    return [{"id": r.id, "product": ", ".join(titles.get(r.order_id, [])) or "Индивидуальная печать",
             "customer": "Покупатель", "rating": r.rating, "text": r.text,
             "admin_reply": r.admin_reply, "created_at": r.created_at.isoformat() if r.created_at else None}
            for r in reviews]

@router.get("/meta/news", response_model=list[NewsOut], tags=["meta"])
async def list_news(db: AsyncSession = Depends(get_db)):
    return list(await db.scalars(select(News).where(News.is_published == True).order_by(News.created_at.desc()).limit(10)))

@router.get("/meta/status", response_model=StoreStatus, tags=["meta"])
async def store_status(db: AsyncSession = Depends(get_db)):
    s = await db.get(StoreSetting, 1)
    colors = list(await db.scalars(
        select(Filament.color).where(Filament.is_active.is_(True)).distinct().order_by(Filament.color)
    ))
    return StoreStatus(orders_open=s.orders_open if s else True,
                       available_colors=", ".join(colors),
                       cost_per_gram=s.cost_per_gram if s else 250,
                       banner_text=s.banner_text if s else "",
                       banner_image=s.banner_image if s else None,
                       banner_active=s.banner_active if s else False)

@router.get("", response_model=list[ProductOut])
async def list_products(db: AsyncSession = Depends(get_db), _u: dict = Depends(get_current_user)):
    return list(await db.scalars(select(Product).where(Product.is_active == True).order_by(Product.id.desc())))

@router.get("/{pid}", response_model=ProductOut)
async def get_product(pid: int, db: AsyncSession = Depends(get_db), _u: dict = Depends(get_current_user)):
    p = await db.get(Product, pid)
    if not p or not p.is_active: raise HTTPException(404)
    return p
