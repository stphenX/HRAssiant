import pytest

from app.services.parsing import ResumeParseError, parse_resume
from tests.resume_fixtures import PAYLOAD, write_docx, write_pdf


@pytest.mark.parametrize('writer,suffix', [(write_docx, '.docx'), (write_pdf, '.pdf')])
def test_parse_supported_resume_extracts_structured_fields(tmp_path, writer, suffix):
    path = writer(tmp_path / f'resume{suffix}')
    parsed = parse_resume(path)
    assert parsed.name == '陈宇'
    assert parsed.target_role == '后端工程师'
    assert parsed.email == 'chenyu@example.com'
    assert parsed.skills == ['Python', 'FastAPI', 'SQLAlchemy', 'Docker']
    assert 'FastAPI' in parsed.project_summary
    assert '某大学' in parsed.education_summary


def test_parse_rejects_empty_docx(tmp_path):
    path = write_docx(tmp_path / 'empty.docx', {})
    with pytest.raises(ResumeParseError, match='文本'):
        parse_resume(path)


def test_parse_rejects_corrupt_pdf(tmp_path):
    path = tmp_path / 'broken.pdf'
    path.write_bytes(b'not a pdf')
    with pytest.raises(ResumeParseError):
        parse_resume(path)


def test_parse_rejects_legacy_doc(tmp_path):
    path = tmp_path / 'old.doc'
    path.write_bytes(b'legacy')
    with pytest.raises(ResumeParseError, match='格式'):
        parse_resume(path)


def test_parse_requires_name_but_allows_other_blank_fields(tmp_path):
    path = write_docx(tmp_path / 'anonymous.docx', {'技能': 'Python'})
    with pytest.raises(ResumeParseError, match='姓名'):
        parse_resume(path)
