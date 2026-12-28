from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token_payload,
    get_password_hash,
    hash_token,
    verify_password,
)
from app.models import Address, RefreshToken, User, UserPreference
from app.schemas.schemas import (
    AddressOut,
    RefreshTokenRequest,
    TokenResponse,
    UserLogin,
    UserPreferencesOut,
    UserProfileOut,
    UserRegister,
)
from app.services.geo_service import get_city_coords

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
settings = get_settings()


def build_user_profile(user: User) -> UserProfileOut:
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
        role=user.role,
        is_active=user.is_active,
        preferences=prefs,
        addresses=addrs,
    )


def _issue_session_tokens(db: Session, user: User) -> tuple[str, str]:
    access_token = create_access_token(user.id, role=user.role)
    raw_refresh, jti, expires_at = create_refresh_token(user.id, role=user.role)
    db.add(
        RefreshToken(
            user_id=user.id,
            jti=jti,
            token_hash=hash_token(raw_refresh),
            expires_at=expires_at,
        )
    )
    db.commit()
    return access_token, raw_refresh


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
        role="customer",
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

    access_token, refresh_token = _issue_session_tokens(db, user)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=build_user_profile(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    now = datetime.now(timezone.utc)

    if user and user.locked_until:
        locked = user.locked_until
        if locked.tzinfo is None:
            locked = locked.replace(tzinfo=timezone.utc)
        if locked > now:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Account temporarily locked due to too many failed login attempts. Try again later.",
            )

    if not user or not verify_password(payload.password, user.password_hash):
        if user:
            user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
            if user.failed_login_attempts >= settings.MAX_FAILED_LOGINS:
                user.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
                user.failed_login_attempts = 0
            db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    user.failed_login_attempts = 0
    user.locked_until = None
    access_token, refresh_token = _issue_session_tokens(db, user)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=build_user_profile(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    claims = decode_token_payload(payload.refresh_token)
    if not claims or claims.get("type") != "refresh" or not claims.get("jti"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    token_row = db.query(RefreshToken).filter(RefreshToken.jti == claims["jti"]).first()
    if not token_row or token_row.token_hash != hash_token(payload.refresh_token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token not recognized")

    now = datetime.now(timezone.utc)
    if token_row.revoked_at is not None:
        # Token reuse detected: revoke all active refresh tokens for this user
        db.query(RefreshToken).filter(
            RefreshToken.user_id == token_row.user_id,
            RefreshToken.revoked_at.is_(None),
        ).update({"revoked_at": now})
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token already revoked")

    exp = token_row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")

    user = db.query(User).filter(User.id == token_row.user_id, User.is_active == True).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")

    new_access = create_access_token(user.id, role=user.role)
    new_refresh, new_jti, new_exp = create_refresh_token(user.id, role=user.role)

    token_row.revoked_at = now
    token_row.replaced_by_jti = new_jti
    db.add(
        RefreshToken(
            user_id=user.id,
            jti=new_jti,
            token_hash=hash_token(new_refresh),
            expires_at=new_exp,
        )
    )
    db.commit()

    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        user=build_user_profile(user),
    )


@router.post("/logout")
def logout(payload: RefreshTokenRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    claims = decode_token_payload(payload.refresh_token)
    if claims and claims.get("jti"):
        db.query(RefreshToken).filter(
            RefreshToken.jti == claims["jti"],
            RefreshToken.user_id == current_user.id,
        ).update({"revoked_at": datetime.now(timezone.utc)})
        db.commit()
    return {"status": "logged_out"}


@router.post("/logout-all")
def logout_all_sessions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(RefreshToken).filter(
        RefreshToken.user_id == current_user.id,
        RefreshToken.revoked_at.is_(None),
    ).update({"revoked_at": datetime.now(timezone.utc)})
    db.commit()
    return {"status": "all_sessions_revoked"}


@router.get("/me", response_model=UserProfileOut)
def get_me(current_user: User = Depends(get_current_user)):
    return build_user_profile(current_user)
