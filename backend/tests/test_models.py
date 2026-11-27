import json
import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_db
from app.main import create_app
from app.models import Candidate, Conversation, Message, Resume, ResumeChunk


def add_candidate(name='陈宇', file_hash='a' * 64):
    candidate = Candidate(name=name, target_role='后端工程师', skills_json='["Python"]')
    candidate.resume = Resume(
        original_filename='resume.pdf', stored_path='stored.pdf', file_hash=file_hash,
        file_type='pdf', raw_text='姓名：陈宇',
    )
    candidate.resume.chunks.append(ResumeChunk(position=0, section='基本信息', text='姓名：陈宇'))
    return candidate


def test_candidate_resume_chunk_round_trip_and_cascade(db_session):
    candidate = add_candidate()
    db_session.add(candidate)
    db_session.commit()
    candidate_id = candidate.id
    assert candidate.resume.chunks[0].candidate_id == candidate.id
    db_session.delete(candidate)
    db_session.commit()
    assert db_session.query(Resume).count() == 0
    assert db_session.query(ResumeChunk).count() == 0


def test_duplicate_file_hash_is_rejected(db_session):
    db_session.add_all([add_candidate('甲'), add_candidate('乙')])
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_candidate_can_have_only_one_resume(db_session):
    first = add_candidate('甲', 'a' * 64)
    db_session.add(first)
    db_session.commit()
    db_session.add(Resume(
        candidate_id=first.id, original_filename='other.pdf', stored_path='other.pdf',
        file_hash='b' * 64, file_type='pdf', raw_text='另一份',
    ))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_messages_keep_citation_json(db_session):
    conversation = Conversation()
    conversation.messages.append(Message(role='assistant', content='回答', citations_json=json.dumps([{'chunk_id': 1}])))
    db_session.add(conversation)
    db_session.commit()
    assert uuid.UUID(conversation.id)
    assert json.loads(conversation.messages[0].citations_json)[0]['chunk_id'] == 1


def test_health_counts_real_candidates(db_session, settings):
    db_session.add_all([add_candidate('甲', 'a' * 64), add_candidate('乙', 'b' * 64)])
    db_session.commit()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    def override_db():
        yield db_session
    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).get('/api/health')
    assert response.status_code == 200
    assert response.json()['resume_count'] == 2


