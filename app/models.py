import enum
from datetime import datetime
from decimal import Decimal
from sqlalchemy import String, Integer, BigInteger, Numeric, Boolean, ForeignKey, Text, DateTime, Enum, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class Currency(str, enum.Enum):
    UZS = "UZS"
    USD = "USD"

class OrderStatus(str, enum.Enum):
    NEW = "new"; CONFIRMED = "confirmed"; PRINTING = "printing"
    SHIPPED = "shipped"; DONE = "done"; CANCELLED = "cancelled"

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str|None] = mapped_column(String(64), nullable=True)
    first_name: Mapped[str|None] = mapped_column(String(128), nullable=True)
    address: Mapped[str|None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    orders: Mapped[list["Order"]] = relationship(back_populates="user")

class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[Currency] = mapped_column(Enum(Currency), default=Currency.UZS)
    image_url: Mapped[str|None] = mapped_column(String(500), nullable=True)
    creality_url: Mapped[str|None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sales_count: Mapped[int] = mapped_column(Integer, default=0)
    stock: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[OrderStatus] = mapped_column(Enum(OrderStatus), default=OrderStatus.NEW, index=True)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    currency: Mapped[Currency] = mapped_column(Enum(Currency), default=Currency.UZS)
    contact_name: Mapped[str] = mapped_column(String(200))
    contact_phone: Mapped[str] = mapped_column(String(40))
    address: Mapped[str|None] = mapped_column(String(512), nullable=True)
    comment: Mapped[str|None] = mapped_column(String(1000), nullable=True)
    custom_url: Mapped[str|None] = mapped_column(String(500), nullable=True)
    custom_weight: Mapped[int|None] = mapped_column(Integer, nullable=True)
    custom_color: Mapped[str|None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    user: Mapped["User"] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")

class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[Currency] = mapped_column(Enum(Currency), default=Currency.UZS)
    order: Mapped["Order"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()

class News(Base):
    __tablename__ = "news"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class StoreSetting(Base):
    __tablename__ = "store_settings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    orders_open: Mapped[bool] = mapped_column(Boolean, default=True)
    available_colors: Mapped[str] = mapped_column(String(500), default="Черный, Белый, Серый")
