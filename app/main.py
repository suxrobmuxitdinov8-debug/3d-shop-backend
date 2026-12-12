import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from aiogram.types import Update
from app.config import settings
from app.database import init_db, get_db
from app.models import ImageAsset
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.handlers import bot, dispatcher
from app.routers import products, orders, admin, support, users

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await bot.set_webhook(url=f"{settings.WEBHOOK_BASE_URL}/webhook", drop_pending_updates=True)
    log.info("Webhook: %s/webhook", settings.WEBHOOK_BASE_URL)
    yield
    await bot.session.close()

app = FastAPI(title="3D Print Mini App", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"https://.*\.pages\.dev",
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/health")
async def health(): return {"status": "ok"}

@app.get("/api/images/{image_id}")
async def get_product_image(image_id: str, db: AsyncSession = Depends(get_db)):
    image = await db.get(ImageAsset, image_id)
    if not image:
        raise HTTPException(404, "Фото не найдено")
    return Response(content=image.data, media_type=image.content_type,
                    headers={"Cache-Control": "public, max-age=31536000, immutable"})

@app.post("/webhook")
async def wh(r: Request):
    data = await r.json()
    u = Update.model_validate(data, context={"bot": bot})
    await dispatcher.feed_update(bot, u)
    return {"ok": True}

app.include_router(products.router, prefix="/api/products", tags=["products"])
app.include_router(orders.router, prefix="/api/orders", tags=["orders"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
app.include_router(support.router, prefix="/api/support", tags=["support"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
