import pytest

from app.models import Candidate, ResumeChunk
from app.services.ingestion import DuplicateResumeError, ResumeParseError, ingest_resume
from tests.resume_fixtures import PAYLOAD, write_docx


def test_ingestion_stores_file_candidate_and_ordered_chunks(db_session, tmp_path):
    source = write_docx(tmp_path / 'source.docx')
    storage = tmp_path / 'storage'
    candidate = ingest_resume(db_session, source, '陈宇.docx', storage)
    assert candidate.id and candidate.name == '陈宇'
    assert (storage / candidate.resume.stored_path).exists()
    assert candidate.resume.original_filename == '陈宇.docx'
    positions = [chunk.position for chunk in candidate.resume.chunks]
    assert positions == list(range(len(positions)))
    assert any(chunk.section == '项目经历' for chunk in candidate.resume.chunks)


def test_identical_content_is_duplicate_even_with_new_filename(db_session, tmp_path):
    source = write_docx(tmp_path / 'source.docx')
    ingest_resume(db_session, source, 'first.docx', tmp_path / 'storage')
    with pytest.raises(DuplicateResumeError):
        ingest_resume(db_session, source, 'renamed.docx', tmp_path / 'storage')
    assert db_session.query(Candidate).count() == 1


def test_same_name_with_different_content_creates_separate_candidates(db_session, tmp_path):
    first = write_docx(tmp_path / 'first.docx')
    other_payload = dict(PAYLOAD, **{'项目经历': '另一个不同项目：使用 Django。'})
    second = write_docx(tmp_path / 'second.docx', other_payload)
    ingest_resume(db_session, first, 'first.docx', tmp_path / 'storage')
    ingest_resume(db_session, second, 'second.docx', tmp_path / 'storage')
    assert db_session.query(Candidate).count() == 2


def test_ingestion_failure_cleans_up_file_and_row(db_session, tmp_path, monkeypatch):
    source = write_docx(tmp_path / 'source.docx')
    storage = tmp_path / 'storage'

    def fail_commit():
        raise RuntimeError('database unavailable')

    monkeypatch.setattr(db_session, 'commit', fail_commit)
    with pytest.raises(ResumeParseError, match='入库失败'):
        ingest_resume(db_session, source, 'source.docx', storage)
    db_session.rollback()
    assert db_session.query(Candidate).count() == 0
    assert db_session.query(ResumeChunk).count() == 0
    assert not list(storage.glob('*'))


def test_invalid_upload_does_not_leave_file_or_candidate(db_session, tmp_path):
    source = tmp_path / 'bad.docx'
    source.write_bytes(b'bad')
    storage = tmp_path / 'storage'
    with pytest.raises(ResumeParseError):
        ingest_resume(db_session, source, 'bad.docx', storage)
    assert db_session.query(Candidate).count() == 0
    assert not list(storage.glob('*'))
