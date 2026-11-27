import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Candidate
from app.schemas import CandidateDetail, CandidateSummary, ChunkDetail
from app.services.retrieval import get_candidate, list_candidates

router = APIRouter(prefix='/api/candidates', tags=['candidates'])


def candidate_summary(candidate: Candidate) -> CandidateSummary:
    try:
        skills = json.loads(candidate.skills_json or '[]')
    except json.JSONDecodeError:
        skills = []
    return CandidateSummary(
        id=candidate.id, name=candidate.name, target_role=candidate.target_role,
        skills=skills, resume_id=candidate.resume.id, file_type=candidate.resume.file_type,
    )


def candidate_detail(candidate: Candidate) -> CandidateDetail:
    base = candidate_summary(candidate).model_dump()
    return CandidateDetail(
        **base, email=candidate.email, phone=candidate.phone,
        education_summary=candidate.education_summary, work_summary=candidate.work_summary,
        project_summary=candidate.project_summary, raw_text=candidate.resume.raw_text,
        original_filename=candidate.resume.original_filename,
        chunks=[ChunkDetail(id=chunk.id, position=chunk.position, section=chunk.section, text=chunk.text) for chunk in candidate.resume.chunks],
    )


@router.get('', response_model=list[CandidateSummary])
def candidates(keyword: str | None = None, db: Session = Depends(get_db)):
    return [candidate_summary(candidate) for candidate in list_candidates(db, keyword)]


@router.get('/{candidate_id}', response_model=CandidateDetail)
def candidate(candidate_id: int, db: Session = Depends(get_db)):
    record = get_candidate(db, candidate_id)
    if not record:
        raise HTTPException(status_code=404, detail={'code': 'CANDIDATE_NOT_FOUND', 'message': '候选人不存在。'})
    return candidate_detail(record)
