import os
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./shop_3d.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

connect_args = {}
if "postgresql" in DATABASE_URL and ("neon.tech" in DATABASE_URL or "sslmode" in DATABASE_URL):
    connect_args["ssl"] = "require"

engine = create_async_engine(DATABASE_URL, echo=False, pool_pre_ping=True, connect_args=connect_args)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()

PG_MIGRATIONS = [
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS rating INTEGER NOT NULL DEFAULT 5",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS notes TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS tags VARCHAR(255) NOT NULL DEFAULT ''",
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS creality_url VARCHAR(512) NOT NULL DEFAULT ''",
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS stock INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS weight_grams INTEGER NOT NULL DEFAULT 50",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS custom_url VARCHAR(512) NOT NULL DEFAULT ''",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS custom_weight INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE orders ALTER COLUMN custom_weight DROP NOT NULL",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS custom_color VARCHAR(120) NOT NULL DEFAULT ''",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS print_cost DOUBLE PRECISION NOT NULL DEFAULT 0",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS priority VARCHAR(32) NOT NULL DEFAULT 'normal'",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS promo_code VARCHAR(50)",
    "ALTER TABLE order_items DROP CONSTRAINT IF EXISTS order_items_product_id_fkey",
    "ALTER TABLE order_items ADD CONSTRAINT order_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL",
    "ALTER TABLE promo_codes ADD COLUMN IF NOT EXISTS max_uses INTEGER NOT NULL DEFAULT 100",
    "ALTER TABLE promo_codes ADD COLUMN IF NOT EXISTS current_uses INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE filaments ADD COLUMN IF NOT EXISTS grams_total DOUBLE PRECISION NOT NULL DEFAULT 1000",
    "ALTER TABLE filaments ADD COLUMN IF NOT EXISTS grams_left DOUBLE PRECISION NOT NULL DEFAULT 1000",
    "ALTER TABLE filaments ADD COLUMN IF NOT EXISTS cost_per_gram DOUBLE PRECISION NOT NULL DEFAULT 250",
    "ALTER TABLE news ADD COLUMN IF NOT EXISTS is_published BOOLEAN NOT NULL DEFAULT TRUE",
    "ALTER TABLE store_settings ADD COLUMN IF NOT EXISTS orders_open BOOLEAN NOT NULL DEFAULT TRUE",
    "ALTER TABLE store_settings ADD COLUMN IF NOT EXISTS cost_per_gram INTEGER NOT NULL DEFAULT 250",
    "ALTER TABLE store_settings ADD COLUMN IF NOT EXISTS banner_text VARCHAR(512) NOT NULL DEFAULT ''",
    "ALTER TABLE store_settings ADD COLUMN IF NOT EXISTS banner_image VARCHAR(512) NOT NULL DEFAULT ''",
    "ALTER TABLE store_settings ADD COLUMN IF NOT EXISTS banner_active BOOLEAN NOT NULL DEFAULT FALSE",
]

async def run_migrations() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if engine.dialect.name == "postgresql":
            for stmt in PG_MIGRATIONS:
                try:
                    await conn.execute(text(stmt))
                except Exception:
                    pass

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

init_db = run_migrations
