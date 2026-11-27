import json
import re
from dataclasses import dataclass

import jieba
from rank_bm25 import BM25Okapi
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Candidate, Resume, ResumeChunk

SYNONYMS = {
    '深度学习': ('神经网络',),
    '神经网络': ('深度学习',),
    '人工智能': ('ai', '机器学习'),
}


@dataclass(frozen=True)
class SearchResult:
    chunk_id: int
    candidate_id: int
    candidate_name: str
    resume_id: int
    filename: str
    section: str
    text: str
    position: int
    score: float


def _expanded(text: str) -> str:
    lowered = text.lower()
    additions = [synonym for term, synonyms in SYNONYMS.items() if term in lowered for synonym in synonyms]
    return ' '.join([lowered, *additions])


def _tokens(text: str) -> list[str]:
    return [token.strip() for token in jieba.cut(_expanded(text)) if re.fullmatch(r'[\w\u4e00-\u9fff]+', token.strip())]


def _result(chunk: ResumeChunk, score: float) -> SearchResult:
    resume = chunk.resume
    return SearchResult(
        chunk_id=chunk.id,
        candidate_id=resume.candidate_id,
        candidate_name=resume.candidate.name,
        resume_id=resume.id,
        filename=resume.original_filename,
        section=chunk.section,
        text=chunk.text,
        position=chunk.position,
        score=float(score),
    )


def search_resumes(db: Session, query: str, limit: int = 6) -> list[SearchResult]:
    query = query.strip()
    if not query:
        return []
    limit = max(1, min(int(limit), 10))
    chunks = list(db.scalars(select(ResumeChunk)).unique().all())
    if not chunks:
        return []
    corpus = [_tokens(chunk.text) for chunk in chunks]
    query_tokens = _tokens(query)
    scores = BM25Okapi(corpus).get_scores(query_tokens) if query_tokens else [0.0] * len(chunks)
    lowered_query = query.lower()
    ranked: list[SearchResult] = []
    for chunk, base_score in zip(chunks, scores):
        candidate = chunk.resume.candidate
        boost = 0.0
        if candidate.name.lower() in lowered_query:
            boost += 5.0
        try:
            skills = json.loads(candidate.skills_json or '[]')
        except json.JSONDecodeError:
            skills = []
        if any(str(skill).lower() in lowered_query for skill in skills):
            boost += 3.0
        if any(token in lowered_query for token in _tokens(candidate.target_role)):
            boost += 1.0
        score = float(base_score) + boost
        if score > 0:
            ranked.append(_result(chunk, score))
    ranked.sort(key=lambda item: (-item.score, item.candidate_id, item.chunk_id))
    return ranked[:limit]


def list_candidates(db: Session, keyword: str | None = None) -> list[Candidate]:
    statement = select(Candidate).order_by(Candidate.name, Candidate.id)
    if keyword and keyword.strip():
        pattern = f'%{keyword.strip()}%'
        statement = statement.where(or_(Candidate.name.like(pattern), Candidate.target_role.like(pattern), Candidate.skills_json.like(pattern)))
    return list(db.scalars(statement).all())


def get_candidate(db: Session, candidate_id: int) -> Candidate | None:
    return db.get(Candidate, candidate_id)


def read_resume_chunks(db: Session, chunk_ids: list[int]) -> list[SearchResult]:
    unique_ids = list(dict.fromkeys(int(chunk_id) for chunk_id in chunk_ids))[:10]
    if not unique_ids:
        return []
    chunks = {chunk.id: chunk for chunk in db.scalars(select(ResumeChunk).where(ResumeChunk.id.in_(unique_ids))).all()}
    return [_result(chunks[chunk_id], 0.0) for chunk_id in unique_ids if chunk_id in chunks]
