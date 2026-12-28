from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    phone: Optional[str] = Field(None, max_length=30)
    default_city: str = Field("Bengaluru", max_length=100)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: "UserProfileOut"


# --- User, Preferences, Addresses, Favorites ---
class UserPreferencesOut(BaseModel):
    diet_type: str = "veg"
    allergies: List[str] = []
    preferred_cuisines: List[str] = []
    default_city: Optional[str] = "Bengaluru"
    max_budget: Optional[float] = None
    spice_preference: Optional[int] = None


class UserPreferencesUpdate(BaseModel):
    diet_type: Optional[str] = Field(None, pattern="^(veg|vegan|jain|egg|nonveg)$")
    allergies: Optional[List[str]] = None
    preferred_cuisines: Optional[List[str]] = None
    default_city: Optional[str] = None
    max_budget: Optional[float] = Field(None, ge=0)
    spice_preference: Optional[int] = Field(None, ge=0, le=5)


class AddressCreate(BaseModel):
    label: str = Field("Home", max_length=50)
    address_line: str = Field(..., min_length=3)
    city: str = Field(..., min_length=2, max_length=100)
    pincode: Optional[str] = Field(None, max_length=20)
    lat: Optional[float] = None
    lng: Optional[float] = None
    is_default: bool = False


class AddressOut(BaseModel):
    id: int
    label: str
    address_line: str
    city: str
    pincode: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    is_default: bool


class UserProfileOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    phone: Optional[str] = None
    role: str = "customer"
    is_active: bool = True
    preferences: Optional[UserPreferencesOut] = None
    addresses: List[AddressOut] = []


class FavoriteCreate(BaseModel):
    target_type: str = Field(..., pattern="^(restaurant|dish)$")
    target_id: str = Field(..., min_length=1, max_length=32)


class FavoriteOut(BaseModel):
    id: int
    target_type: str
    target_id: str
    created_at: datetime


# --- Restaurants & Menu ---
class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    image_url: Optional[str] = None
    estimated_delivery_minutes: Optional[int] = None


class MenuItemOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: Optional[str] = None
    restaurant_city: Optional[str] = None
    restaurant_cuisine: Optional[str] = None
    restaurant_is_open: Optional[bool] = None
    name: str
    description: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    price: float
    prep_minutes: int
    estimated_delivery_minutes: Optional[int] = None
    rating: float
    is_available: bool
    ingredients_known: bool
    allergens: List[str] = []
    ingredients: List[str] = []
    image_url: Optional[str] = None


class RestaurantDetailOut(RestaurantOut):
    menu_items: List[MenuItemOut] = []


# --- Cart, Coupons & Pricing ---
class CartItemAdd(BaseModel):
    menu_item_id: str
    quantity: int = Field(1, ge=1, le=50)
    customizations: str = Field("", max_length=500)


class CartItemUpdate(BaseModel):
    quantity: Optional[int] = Field(None, ge=0, le=50)
    customizations: Optional[str] = Field(None, max_length=500)


class CartItemOut(BaseModel):
    id: int
    menu_item_id: str
    name: str
    restaurant_id: str
    restaurant_name: str
    veg_type: str
    spice_level: int
    quantity: int
    unit_price: float
    line_total: float
    customizations: str = ""
    image_url: Optional[str] = None
    allergens: List[str] = []


class PricingBreakdown(BaseModel):
    subtotal: float
    tax_amount: float
    delivery_fee: float
    discount_amount: float
    total_amount: float
    estimated_delivery_minutes: int
    requires_extra_confirmation: bool = False


class CartOut(BaseModel):
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    items: List[CartItemOut] = []
    pricing: PricingBreakdown


class CouponValidateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)


class CouponValidateOut(BaseModel):
    valid: bool
    code: str
    discount_amount: float
    message: str
    pricing: PricingBreakdown


class CouponOut(BaseModel):
    id: int
    code: str
    description: str
    discount_type: str
    discount_value: float
    min_order_amount: float
    max_discount: Optional[float] = None
    one_time_per_user: bool
    is_active: bool
    expires_at: Optional[datetime] = None


class CouponCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    description: str = ""
    discount_type: str = Field("flat", pattern="^(percent|flat)$")
    discount_value: float = Field(..., gt=0)
    min_order_amount: float = Field(0.0, ge=0)
    max_discount: Optional[float] = Field(None, ge=0)
    one_time_per_user: bool = True


# --- Checkout & Orders ---
class CheckoutRequest(BaseModel):
    address_id: Optional[int] = None
    delivery_address: Optional[str] = None
    coupon_code: Optional[str] = None


class CheckoutResponse(BaseModel):
    valid: bool
    restaurant_id: str
    restaurant_name: str
    delivery_address: str
    items: List[CartItemOut]
    pricing: PricingBreakdown
    requires_extra_confirmation: bool
    coupon_code: Optional[str] = None
    message: str


class PlaceOrderRequest(BaseModel):
    confirmed: bool = Field(..., description="Must be explicitly True to place an order")
    confirmed_over_2000: bool = Field(False, description="Required True when total_amount > 2000")
    address_id: Optional[int] = None
    delivery_address: Optional[str] = None
    coupon_code: Optional[str] = None
    idempotency_key: Optional[str] = Field(None, max_length=64)
    payment_method: str = Field("UPI_MOCK", max_length=50)
    notes: str = Field("", max_length=500)


class OrderItemOut(BaseModel):
    id: int
    menu_item_id: str
    item_name: str
    quantity: int
    unit_price: float
    total_price: float
    customizations: str = ""


class OrderStatusHistoryOut(BaseModel):
    status: str
    note: str
    is_simulated: bool
    created_at: datetime


class OrderOut(BaseModel):
    id: str
    user_id: int
    restaurant_id: str
    restaurant_name: str
    delivery_address: str
    status: str
    subtotal: float
    tax_amount: float
    delivery_fee: float
    discount_amount: float
    total_amount: float
    coupon_code: Optional[str] = None
    payment_method: str
    payment_status: str
    estimated_delivery_minutes: int
    is_simulated_delivery: bool = True
    notes: str = ""
    created_at: datetime
    updated_at: datetime
    items: List[OrderItemOut] = []
    status_history: List[OrderStatusHistoryOut] = []


class OrderTrackOut(BaseModel):
    order_id: str
    status: str
    estimated_delivery_minutes: int
    restaurant_id: str
    restaurant_name: str
    is_simulated_delivery: bool = True
    current_note: str = ""
    status_history: List[OrderStatusHistoryOut] = []


# --- Admin ---
class AdminAnalyticsOut(BaseModel):
    total_orders: int
    total_customers: int
    total_restaurants: int
    total_revenue: float
    active_orders: int


class AdminOrderStatusUpdate(BaseModel):
    status: str
    note: str = ""


class AdminRestaurantUpdate(BaseModel):
    is_open: Optional[bool] = None
    rating: Optional[float] = Field(None, ge=0, le=5)


class AdminMenuItemUpdate(BaseModel):
    is_available: Optional[bool] = None
    price: Optional[float] = Field(None, gt=0)


# --- Chat / Genie ---
class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str = Field(..., min_length=1, max_length=4000)


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    tool_calls: List[Dict[str, Any]] = []
    recommendations: List[Dict[str, Any]] = []
    created_at: datetime


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[MessageOut] = []
