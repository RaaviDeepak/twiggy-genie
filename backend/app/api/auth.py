from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models import Address, User, UserPreference
from app.schemas.schemas import (
    AddressOut,
    TokenResponse,
    UserLogin,
    UserPreferencesOut,
    UserProfileOut,
    UserRegister,
)
from app.services.geo_service import get_city_coords

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _build_user_profile(user: User) -> UserProfileOut:
    prefs = None
    if user.preferences:
        prefs = UserPreferencesOut(
            diet_type=user.preferences.diet_type,
            allergies=user.preferences.allergies or [],
            preferred_cuisines=user.preferences.preferred_cuisines or [],
            default_city=user.preferences.default_city,
            max_budget=float(user.preferences.max_budget) if user.preferences.max_budget is not None else None,
            spice_preference=user.preferences.spice_preference,
        )
    addrs = [
        AddressOut(
            id=a.id,
            label=a.label,
            address_line=a.address_line,
            city=a.city,
            pincode=a.pincode,
            lat=a.lat,
            lng=a.lng,
            is_default=a.is_default,
        )
        for a in user.addresses
    ]
    return UserProfileOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        preferences=prefs,
        addresses=addrs,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        password_hash=get_password_hash(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(
        UserPreference(
            user_id=user.id,
            diet_type="veg",
            allergies=[],
            preferred_cuisines=[],
            default_city=payload.default_city,
        )
    )
    lat, lng = get_city_coords(payload.default_city)
    db.add(
        Address(
            user_id=user.id,
            label="Home",
            address_line=f"Central {payload.default_city}",
            city=payload.default_city,
            lat=lat,
            lng=lng,
            is_default=True,
        )
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=_build_user_profile(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=_build_user_profile(user))


@router.get("/me", response_model=UserProfileOut)
def get_me(current_user: User = Depends(get_current_user)):
    return _build_user_profile(current_user)
