from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text
from app.config import settings

engine = create_async_engine(settings.DATABASE_URL, echo=False, pool_pre_ping=True, pool_recycle=300, connect_args={"ssl": True})
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

async def get_db():
    async with async_session() as s:
        yield s

async def init_db():
    from app import models  # noqa
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Migrations
        for sql in [
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS notes TEXT DEFAULT ''",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS tags VARCHAR(500) DEFAULT ''",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS rating INTEGER DEFAULT 0",
            "ALTER TABLE products ADD COLUMN IF NOT EXISTS stock INTEGER DEFAULT 0",
            "ALTER TABLE products ADD COLUMN IF NOT EXISTS weight_grams INTEGER DEFAULT 0",
            "ALTER TABLE promos ADD COLUMN IF NOT EXISTS max_uses INTEGER DEFAULT 100",
            "ALTER TABLE promos ADD COLUMN IF NOT EXISTS current_uses INTEGER DEFAULT 0",
            "ALTER TABLE order_items ALTER COLUMN product_id DROP NOT NULL",
            "ALTER TABLE order_items DROP CONSTRAINT IF EXISTS order_items_product_id_fkey",
            "ALTER TABLE order_items ADD CONSTRAINT order_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS custom_url VARCHAR(500)",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS custom_weight INTEGER",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS custom_color VARCHAR(50)",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS priority INTEGER DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS is_failed BOOLEAN DEFAULT FALSE",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS print_cost NUMERIC(10,2) DEFAULT 0",
            "ALTER TABLE store_settings ADD COLUMN IF NOT EXISTS cost_per_gram INTEGER DEFAULT 500",
            "ALTER TABLE store_settings ADD COLUMN IF NOT EXISTS banner_text VARCHAR(500) DEFAULT ''",
            "ALTER TABLE store_settings ADD COLUMN IF NOT EXISTS banner_image VARCHAR(500)",
            "ALTER TABLE store_settings ADD COLUMN IF NOT EXISTS banner_active BOOLEAN DEFAULT FALSE",
        ]:
            try:
                await conn.execute(text(sql))
            except Exception:
                pass
