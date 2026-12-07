from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings
from app.database import get_db
from app.models import Product, Order, News, StoreSetting, OrderStatus
from app.schemas import ProductIn, ProductOut, NewsIn, NewsOut, StoreStatus

router = APIRouter()

async def require_admin(x_admin_secret: str = Header(..., alias="X-Admin-Secret")):
    if x_admin_secret != settings.ADMIN_SECRET: raise HTTPException(401)

@router.get("/products", response_model=list[ProductOut], dependencies=[Depends(require_admin)])
async def l(db: AsyncSession = Depends(get_db)):
    return list(await db.scalars(select(Product).order_by(Product.id.desc())))

@router.post("/products", response_model=ProductOut, dependencies=[Depends(require_admin)])
async def c(data: ProductIn, db: AsyncSession = Depends(get_db)):
    p = Product(**data.model_dump()); db.add(p); await db.commit(); await db.refresh(p); return p

@router.put("/products/{pid}", response_model=ProductOut, dependencies=[Depends(require_admin)])
async def u(pid: int, data: ProductIn, db: AsyncSession = Depends(get_db)):
    p = await db.get(Product, pid)
    if not p: raise HTTPException(404)
    for k, v in data.model_dump().items(): setattr(p, k, v)
    await db.commit(); await db.refresh(p); return p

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
    else: s.orders_open = p.orders_open
    if p.available_colors is not None: s.available_colors = p.available_colors
    await db.commit(); return StoreStatus(orders_open=s.orders_open)

@router.get("/analytics", dependencies=[Depends(require_admin)])
async def an(db: AsyncSession = Depends(get_db)):
    total = await db.scalar(select(func.count(Order.id)))
    revenue = await db.scalar(select(func.coalesce(func.sum(Order.total), 0)))
    new = await db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.NEW))
    top = await db.scalars(select(Product).order_by(Product.sales_count.desc()).limit(5))
    return {"total_orders": total, "total_revenue": float(revenue or 0), "new_orders": new,
            "top_products": [{"id": p.id, "title": p.title, "sales": p.sales_count, "currency": p.currency.value} for p in top]}
