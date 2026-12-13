from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
import logging

from app.core.database import get_db

router = APIRouter(tags=["Health"])

logger = logging.getLogger(__name__)

@router.get("/health", status_code=status.HTTP_200_OK)
def health_check(db: Session=Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))

        return {"status": "ok", "database": "connected"}
    except SQLAlchemyError:

        logger.exception("Database health check failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable"
        )