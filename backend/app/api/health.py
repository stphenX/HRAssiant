from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.models import Resume
from app.schemas import HealthResponse

router = APIRouter(prefix='/api', tags=['health'])


@router.get('/health', response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings), db: Session = Depends(get_db)):
    count = db.scalar(select(func.count(Resume.id))) or 0
    return HealthResponse(status='ok', model_configured=settings.model_configured, resume_count=count)
