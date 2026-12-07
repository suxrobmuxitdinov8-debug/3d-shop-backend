from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict
from app.models import OrderStatus, Currency

class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; title: str; description: str; price: Decimal; currency: Currency
    image_url: str | None; creality_url: str | None; is_active: bool
    stock: int = 0

class ProductIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    price: Decimal = Field(gt=0)
    currency: Currency = Currency.UZS
    image_url: str | None = None
    creality_url: str | None = None
    is_active: bool = True
    stock: int = 0

class OrderItemIn(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=50)

class OrderCreate(BaseModel):
    items: list[OrderItemIn] = Field(min_length=1)
    contact_name: str = Field(min_length=1, max_length=200)
    contact_phone: str = Field(min_length=3, max_length=40)
    address: str | None = None
    comment: str | None = None
    custom_url: str | None = None
    custom_weight: int | None = None
    custom_color: str | None = None

class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    product_id: int; quantity: int; price: Decimal; currency: Currency

class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; status: OrderStatus; total: Decimal; currency: Currency
    contact_name: str; contact_phone: str
    address: str | None; comment: str | None
    created_at: datetime; items: list[OrderItemOut]

class NewsIn(BaseModel):
    title: str; body: str; is_published: bool = True

class NewsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; title: str; body: str; is_published: bool; created_at: datetime

class StoreStatus(BaseModel):
    orders_open: bool
    available_colors: str | None = None

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    telegram_id: int
    username: str | None
    first_name: str | None
    rating: int

class UserRate(BaseModel):
    rating: int
