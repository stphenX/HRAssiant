import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.conversations import get_resume_agent
from app.config import Settings, get_settings
from app.db import get_db, get_engine_for_path
from app.main import create_app
from app.services.agent import ResumeAgent
from app.services.samples import initialize_sample_data
from docx import Document
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas


def write_docx(path):
    document = Document()
    for line in ['姓名：冒烟候选人', '目标岗位：后端工程师', '技能：Python, FastAPI', '项目经历：独立上传验证项目']:
        document.add_paragraph(line)
    document.save(path)
    return path


def write_pdf(path):
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    pdf = canvas.Canvas(str(path))
    pdf.setFont('STSong-Light', 11)
    for index, line in enumerate(['姓名：冒烟候选人', '目标岗位：后端工程师', '技能：Python, FastAPI', '项目经历：独立上传验证项目']):
        pdf.drawString(50, 800 - index * 25, line)
    pdf.save()
    return path


def call(name, arguments):
    return SimpleNamespace(id=f'call_{name}', type='function', function=SimpleNamespace(name=name, arguments=json.dumps(arguments)))


def response(tool_call):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=None, tool_calls=[tool_call]))])


class SmokeModel:
    def __init__(self):
        self.calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls += 1
        if self.calls == 1:
            return response(call('search_resumes', {'query': 'FastAPI'}))
        tool_output = json.loads(kwargs['messages'][-1]['content'])
        chunk_id = tool_output[0]['chunk_id']
        if self.calls == 2:
            return response(call('read_resume_chunks', {'chunk_ids': [chunk_id]}))
        return response(call('submit_answer', {'answer': '陈宇具有 FastAPI 项目经验。', 'source_chunk_ids': [chunk_id], 'answer_kind': 'grounded'}))


def main():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        settings = Settings(data_dir=root, model_base_url='https://example.test/v1', model_api_key='not-a-real-key', model_name='smoke')
        engine = get_engine_for_path(str(root / 'resume.db'))
        Session = sessionmaker(bind=engine, expire_on_commit=False)
        with Session() as db:
            assert initialize_sample_data(db, root / 'samples', root / 'resumes') == 8
            assert initialize_sample_data(db, root / 'samples', root / 'resumes') == 0
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: settings
        def override_db():
            with Session() as db:
                yield db
        app.dependency_overrides[get_db] = override_db
        def override_agent():
            with Session() as db:
                yield ResumeAgent(db, SmokeModel(), 'smoke')
        app.dependency_overrides[get_resume_agent] = override_agent
        with TestClient(app) as client:
            assert client.get('/api/health').json()['resume_count'] == 8
            conversation_id = client.post('/api/conversations').json()['id']
            answer = client.post('/api/chat', json={'conversation_id': conversation_id, 'message': '谁有 FastAPI 经验？'})
            assert answer.status_code == 200, answer.text
            assert answer.json()['citations'][0]['candidate_name'] == '陈宇'
            for writer, filename in [(write_pdf, 'smoke.pdf'), (write_docx, 'smoke.docx')]:
                source = writer(root / filename)
                with source.open('rb') as stream:
                    uploaded = client.post('/api/resumes', files={'file': (filename, stream)})
                assert uploaded.status_code == 201, uploaded.text
                assert client.get(f"/api/resumes/{uploaded.json()['resume_id']}/file").status_code == 200
            assert client.get('/api/health').json()['resume_count'] == 10
        engine.dispose()
        print('Smoke check passed: 8 samples, cited Agent answer, PDF/DOCX upload and file serving.')


if __name__ == '__main__':
    main()


