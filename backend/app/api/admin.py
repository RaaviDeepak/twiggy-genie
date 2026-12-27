import json
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from dataset.seed import ingest_dataset

router = APIRouter(prefix="/api/admin", tags=["Dataset & Admin"])


@router.post("/dataset/import")
async def import_dataset(
    restaurants_file: UploadFile = File(...),
    dishes_file: UploadFile = File(...),
    reset_existing: bool = False,
    db: Session = Depends(get_db),
):
    """Local dataset upload/import mechanism (JSON format)."""
    try:
        rest_data: List[Dict[str, Any]] = json.loads((await restaurants_file.read()).decode("utf-8"))
        dishes_data: List[Dict[str, Any]] = json.loads((await dishes_file.read()).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid JSON dataset file: {exc}")

    stats = ingest_dataset(db, rest_data, dishes_data, reset_existing=reset_existing)
    return {"status": "ok", **stats}
