from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict
from app.models import OrderStatus, Currency

class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; title: str; description: str; price: Decimal; currency: Currency
    image_url: str | None; creality_url: str | None; is_active: bool
    stock: int; weight_grams: int = 0

class ProductIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    price: Decimal = Field(gt=0)
    currency: Currency = Currency.UZS
    image_url: str | None = None
    creality_url: str | None = None
    is_active: bool = True
    stock: int = Field(default=0, ge=0)
    weight_grams: int = Field(default=0, ge=0)

class OrderItemIn(BaseModel):
    product_id: int | None = None
    quantity: int = Field(ge=1, le=50)

class OrderCreate(BaseModel):
    items: list[OrderItemIn] = []
    promo_code: str | None = None
    contact_name: str = Field(min_length=1, max_length=200)
    contact_phone: str = Field(min_length=3, max_length=40)
    address: str | None = None
    comment: str | None = None
    custom_url: str | None = None
    custom_weight: int | None = Field(default=None, ge=1)
    custom_color: str | None = None

class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    product_id: int | None; quantity: int; price: Decimal; currency: Currency

class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; status: OrderStatus; total: Decimal; currency: Currency
    contact_name: str; contact_phone: str
    address: str | None; comment: str | None
    custom_url: str | None = None; custom_weight: int | None = None; custom_color: str | None = None
    priority: int = 0; is_failed: bool = False; print_cost: Decimal = Decimal("0")
    promo_code: str | None = None
    created_at: datetime; items: list[OrderItemOut]

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; telegram_id: int; username: str | None; first_name: str | None
    created_at: datetime
    rating: int; notes: str = ""; tags: str = ""
    orders_count: int = 0; total_spent: float = 0; cancelled_count: int = 0; promos_count: int = 0
    avg_check: float = 0; last_order: str | None = None; segment: str = "new"

class UserRate(BaseModel):
    rating: int = Field(default=0, ge=0, le=5)
    notes: str | None = Field(default=None, max_length=5000)
    tags: str | None = Field(default=None, max_length=500)

class NewsIn(BaseModel):
    title: str; body: str; is_published: bool = True

class NewsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; title: str; body: str; is_published: bool; created_at: datetime

class StoreStatus(BaseModel):
    orders_open: bool
    available_colors: str | None = None
    cost_per_gram: int | None = None
    banner_text: str | None = None
    banner_image: str | None = None
    banner_active: bool | None = None

class FilamentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; color: str; material: str; grams_total: int; grams_left: int
    cost_per_gram: Decimal; is_active: bool

class FilamentIn(BaseModel):
    color: str; material: str = "PLA"
    grams_total: int = Field(default=1000, ge=0); grams_left: int = Field(default=1000, ge=0)
    cost_per_gram: Decimal = Field(default=Decimal("500"), ge=0)

class PromoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; code: str; discount_percent: int; max_uses: int; current_uses: int; is_active: bool

class PromoIn(BaseModel):
    code: str; discount_percent: int = Field(default=10, ge=1, le=100); max_uses: int = Field(default=100, ge=1); is_active: bool = True

class OrderAction(BaseModel):
    status: OrderStatus | None = None
    priority: int | None = None
    is_failed: bool | None = None
    print_cost: Decimal | None = None

class StartPrintIn(BaseModel):
    grams: int = Field(gt=0, le=10000)
    color: str = Field(min_length=1, max_length=50)

class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    text: str = Field(default="", max_length=1000)

class ReviewReplyIn(BaseModel):
    admin_reply: str = Field(min_length=1, max_length=1000)

class DeleteOrderIn(BaseModel):
    confirmation: str

class ResetConfirmation(BaseModel):
    confirmation: str
