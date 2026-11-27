import json

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_db
from app.main import create_app
from app.models import Candidate, Conversation, Message
from app.services.agent import AgentModelError, AgentResult, ConversationNotFoundError
from app.services.ingestion import ingest_resume
from app.schemas import Citation
from tests.resume_fixtures import write_docx, write_pdf


@pytest.fixture
def api(db_session, settings):
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    def override_db():
        yield db_session
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client, db_session, settings, app


def add_resume(db_session, tmp_path, writer=write_docx, name='resume.docx'):
    source = writer(tmp_path / name)
    return ingest_resume(db_session, source, name, tmp_path / 'initial-storage')


def test_candidate_list_filter_detail_and_404(api, db_session, tmp_path):
    client, _, _, _ = api
    candidate = add_resume(db_session, tmp_path)
    response = client.get('/api/candidates', params={'keyword': 'FastAPI'})
    assert response.status_code == 200
    assert response.json()[0]['name'] == '陈宇'
    assert response.json()[0]['resume_id'] == candidate.resume.id
    detail = client.get(f"/api/candidates/{candidate.id}")
    assert detail.status_code == 200
    assert detail.json()['email'] == 'chenyu@example.com'
    assert detail.json()['chunks'][0]['position'] == 0
    assert client.get('/api/candidates/999999').status_code == 404


def test_upload_pdf_and_docx_then_serve_original_files(api, tmp_path):
    client, db_session, settings, _ = api
    for writer, name in [(write_docx, 'new.docx'), (write_pdf, 'new.pdf')]:
        source = writer(tmp_path / name)
        with source.open('rb') as stream:
            response = client.post('/api/resumes', files={'file': (name, stream, 'application/octet-stream')})
        assert response.status_code == 201, response.text
        body = response.json()
        file_response = client.get(f"/api/resumes/{body['resume_id']}/file")
        assert file_response.status_code == 200
        expected = 'inline' if name.endswith('.pdf') else 'attachment'
        assert file_response.headers['content-disposition'].startswith(expected)
        assert file_response.content == source.read_bytes()
    assert len(list((settings.data_dir / 'resumes').glob('*'))) == 2


def test_upload_rejects_duplicate_corrupt_empty_unsupported_and_oversize(api, tmp_path):
    client, db_session, settings, _ = api
    source = write_docx(tmp_path / 'valid.docx')
    with source.open('rb') as stream:
        assert client.post('/api/resumes', files={'file': ('valid.docx', stream)}).status_code == 201
    with source.open('rb') as stream:
        duplicate = client.post('/api/resumes', files={'file': ('renamed.docx', stream)})
    assert duplicate.status_code == 409
    assert duplicate.json()['detail']['code'] == 'DUPLICATE_RESUME'
    corrupt = client.post('/api/resumes', files={'file': ('bad.pdf', b'not pdf')})
    assert corrupt.status_code == 400
    empty = client.post('/api/resumes', files={'file': ('empty.docx', b'')})
    assert empty.status_code == 400
    unsupported = client.post('/api/resumes', files={'file': ('old.doc', b'legacy')})
    assert unsupported.status_code == 400
    oversized = client.post('/api/resumes', files={'file': ('large.pdf', b'%PDF' + b'0' * (10 * 1024 * 1024))})
    assert oversized.status_code == 413
    assert oversized.json()['detail']['code'] == 'FILE_TOO_LARGE'
    assert db_session.query(Candidate).count() == 1
    assert len(list((settings.data_dir / 'resumes').glob('*'))) == 1
    assert not list((settings.data_dir / 'tmp').glob('*'))


class FakeAgent:
    def __init__(self, db, candidate, error=None):
        self.db = db
        self.candidate = candidate
        self.error = error

    def chat(self, conversation_id, message):
        if self.error:
            raise self.error
        if not self.db.get(Conversation, conversation_id):
            raise ConversationNotFoundError('missing')
        chunk = self.candidate.resume.chunks[0]
        citation = Citation(candidate_id=self.candidate.id, candidate_name='陈宇', resume_id=self.candidate.resume.id, filename='陈宇.docx', chunk_id=chunk.id, section=chunk.section, text=chunk.text, position=0)
        self.db.add_all([Message(conversation_id=conversation_id, role='user', content=message), Message(conversation_id=conversation_id, role='assistant', content='有依据的回答', citations_json=json.dumps([citation.model_dump()], ensure_ascii=False))])
        self.db.commit()
        return AgentResult('有依据的回答', [citation], conversation_id)


def configured_chat_client(api, candidate, error=None):
    client, db, settings, app = api
    configured = settings.model_copy(update={'model_base_url': 'https://example.test/v1', 'model_api_key': 'secret', 'model_name': 'demo'})
    app.dependency_overrides[get_settings] = lambda: configured
    from app.api.conversations import get_resume_agent
    app.dependency_overrides[get_resume_agent] = lambda: FakeAgent(db, candidate, error)
    return client


def test_conversation_chat_history_and_citations(api, db_session, tmp_path):
    candidate = add_resume(db_session, tmp_path)
    client = configured_chat_client(api, candidate)
    created = client.post('/api/conversations')
    assert created.status_code == 201
    conversation_id = created.json()['id']
    chat = client.post('/api/chat', json={'conversation_id': conversation_id, 'message': '介绍陈宇'})
    assert chat.status_code == 200
    assert chat.json()['answer'] == '有依据的回答'
    assert chat.json()['citations'][0]['candidate_id'] == candidate.id
    history = client.get(f'/api/conversations/{conversation_id}')
    assert history.status_code == 200
    assert [message['role'] for message in history.json()['messages']] == ['user', 'assistant']
    assert history.json()['messages'][1]['citations'][0]['filename'] == '陈宇.docx'


def test_chat_validation_unknown_conversation_and_model_errors(api, db_session, tmp_path):
    candidate = add_resume(db_session, tmp_path)
    client = configured_chat_client(api, candidate)
    conversation_id = client.post('/api/conversations').json()['id']
    assert client.post('/api/chat', json={'conversation_id': conversation_id, 'message': ' '}).status_code == 422
    assert client.post('/api/chat', json={'conversation_id': conversation_id, 'message': 'x' * 4001}).status_code == 422
    assert client.post('/api/chat', json={'conversation_id': 'missing', 'message': '查询'}).status_code == 404
    client = configured_chat_client(api, candidate, AgentModelError('safe'))
    failed = client.post('/api/chat', json={'conversation_id': conversation_id, 'message': '查询'})
    assert failed.status_code == 502
    assert failed.json()['detail']['code'] == 'MODEL_REQUEST_FAILED'
    assert 'secret' not in failed.text


def test_chat_without_model_configuration_returns_503_but_management_works(api, db_session, tmp_path):
    client, _, _, _ = api
    candidate = add_resume(db_session, tmp_path)
    conversation_id = client.post('/api/conversations').json()['id']
    response = client.post('/api/chat', json={'conversation_id': conversation_id, 'message': '查询'})
    assert response.status_code == 503
    assert response.json()['detail']['code'] == 'MODEL_NOT_CONFIGURED'
    assert client.get(f'/api/candidates/{candidate.id}').status_code == 200
