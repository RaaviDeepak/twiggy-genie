from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.api.auth import build_user_profile
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Address, User, UserFavorite, UserPreference
from app.schemas.schemas import (
    AddressCreate,
    AddressOut,
    FavoriteCreate,
    FavoriteOut,
    UserPreferencesOut,
    UserPreferencesUpdate,
    UserProfileOut,
)
from app.services.geo_service import get_city_coords

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.get("/profile", response_model=UserProfileOut)
def get_profile(current_user: User = Depends(get_current_user)):
    return build_user_profile(current_user)


@router.put("/preferences", response_model=UserPreferencesOut)
def update_preferences(
    payload: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = current_user.preferences
    if not prefs:
        prefs = UserPreference(user_id=current_user.id)
        db.add(prefs)

    if payload.diet_type is not None:
        prefs.diet_type = payload.diet_type
    if payload.allergies is not None:
        prefs.allergies = [a.strip().lower() for a in payload.allergies if a.strip()]
    if payload.preferred_cuisines is not None:
        prefs.preferred_cuisines = [c.strip() for c in payload.preferred_cuisines if c.strip()]
    if payload.default_city is not None:
        prefs.default_city = payload.default_city.strip()
    if payload.max_budget is not None:
        prefs.max_budget = payload.max_budget
    if payload.spice_preference is not None:
        prefs.spice_preference = payload.spice_preference

    db.commit()
    db.refresh(prefs)
    return UserPreferencesOut(
        diet_type=prefs.diet_type,
        allergies=prefs.allergies or [],
        preferred_cuisines=prefs.preferred_cuisines or [],
        default_city=prefs.default_city,
        max_budget=float(prefs.max_budget) if prefs.max_budget is not None else None,
        spice_preference=prefs.spice_preference,
    )


@router.get("/addresses", response_model=List[AddressOut])
def list_addresses(current_user: User = Depends(get_current_user)):
    return [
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
        for a in current_user.addresses
    ]


@router.post("/addresses", response_model=AddressOut, status_code=status.HTTP_201_CREATED)
def add_address(
    payload: AddressCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.is_default:
        db.query(Address).filter(Address.user_id == current_user.id).update({"is_default": False})

    lat, lng = payload.lat, payload.lng
    if lat is None or lng is None:
        lat, lng = get_city_coords(payload.city)

    addr = Address(
        user_id=current_user.id,
        label=payload.label,
        address_line=payload.address_line,
        city=payload.city,
        pincode=payload.pincode,
        lat=lat,
        lng=lng,
        is_default=payload.is_default or (len(current_user.addresses) == 0),
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return AddressOut(
        id=addr.id,
        label=addr.label,
        address_line=addr.address_line,
        city=addr.city,
        pincode=addr.pincode,
        lat=addr.lat,
        lng=addr.lng,
        is_default=addr.is_default,
    )


@router.delete("/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(
    address_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    addr = db.query(Address).filter(Address.id == address_id, Address.user_id == current_user.id).first()
    if not addr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")
    db.delete(addr)
    db.commit()


@router.get("/favorites", response_model=List[FavoriteOut])
def list_favorites(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    favs = db.query(UserFavorite).filter(UserFavorite.user_id == current_user.id).all()
    return [
        FavoriteOut(id=f.id, target_type=f.target_type, target_id=f.target_id, created_at=f.created_at)
        for f in favs
    ]


@router.post("/favorites", response_model=FavoriteOut, status_code=status.HTTP_201_CREATED)
def add_favorite(
    payload: FavoriteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(UserFavorite)
        .filter(
            UserFavorite.user_id == current_user.id,
            UserFavorite.target_type == payload.target_type,
            UserFavorite.target_id == payload.target_id,
        )
        .first()
    )
    if existing:
        return FavoriteOut(
            id=existing.id,
            target_type=existing.target_type,
            target_id=existing.target_id,
            created_at=existing.created_at,
        )
    fav = UserFavorite(user_id=current_user.id, target_type=payload.target_type, target_id=payload.target_id)
    db.add(fav)
    db.commit()
    db.refresh(fav)
    return FavoriteOut(id=fav.id, target_type=fav.target_type, target_id=fav.target_id, created_at=fav.created_at)


@router.delete("/favorites/{target_type}/{target_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_favorite(
    target_type: str,
    target_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fav = (
        db.query(UserFavorite)
        .filter(
            UserFavorite.user_id == current_user.id,
            UserFavorite.target_type == target_type,
            UserFavorite.target_id == target_id,
        )
        .first()
    )
    if not fav:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Favorite not found")
    db.delete(fav)
    db.commit()
