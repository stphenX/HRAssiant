import json

from app.models import Candidate, Resume, ResumeChunk
from app.services.retrieval import get_candidate, list_candidates, read_resume_chunks, search_resumes


def seed(db_session):
    records = [
        ('陈宇', '后端工程师', ['Python', 'FastAPI'], 'Python FastAPI 后端项目：构建招聘接口。'),
        ('林悦', '前端工程师', ['Vue'], 'Vue TypeScript 前端项目：构建人才看板。'),
        ('何静', '算法工程师', ['PyTorch', '神经网络'], '项目：使用神经网络完成简历文本分类。'),
        ('周琪', '全栈工程师', ['Node.js'], '负责海外项目经历与国际化交付。'),
    ]
    for name, role, skills, text in records:
        candidate = Candidate(name=name, target_role=role, skills_json=json.dumps(skills, ensure_ascii=False))
        candidate.resume = Resume(original_filename=f'{name}.pdf', stored_path=f'{name}.pdf', file_hash=name.encode().hex().ljust(64, '0'), file_type='pdf', raw_text=text)
        candidate.resume.chunks.append(ResumeChunk(position=0, section='项目经历', text=text))
        db_session.add(candidate)
    db_session.commit()


def test_mixed_chinese_english_and_case_insensitive_search(db_session):
    seed(db_session)
    for query in ('fastapi', 'FASTAPI', 'Python 后端'):
        results = search_resumes(db_session, query)
        assert results[0].candidate_name == '陈宇'
        assert results[0].chunk_id > 0
        assert results[0].filename == '陈宇.pdf'


def test_synonym_search_finds_neural_network_candidate(db_session):
    seed(db_session)
    results = search_resumes(db_session, '深度学习')
    assert [result.candidate_name for result in results] == ['何静']


def test_irrelevant_query_returns_empty_and_limit_is_bounded(db_session):
    seed(db_session)
    assert search_resumes(db_session, '完全不存在的烘焙证书') == []
    assert len(search_resumes(db_session, '项目', limit=100)) == 4
    assert len(search_resumes(db_session, '项目', limit=-5)) == 1


def test_candidate_filters_and_chunk_read_preserve_requested_order(db_session):
    seed(db_session)
    chen = list_candidates(db_session, '陈宇')
    assert len(chen) == 1 and chen[0].name == '陈宇'
    assert get_candidate(db_session, chen[0].id).target_role == '后端工程师'
    assert get_candidate(db_session, 99999) is None
    chunks = db_session.query(ResumeChunk).order_by(ResumeChunk.id).limit(2).all()
    requested = [chunks[1].id, chunks[0].id, chunks[1].id]
    results = read_resume_chunks(db_session, requested)
    assert [result.chunk_id for result in results] == requested[:2]
    assert results[0].text == chunks[1].text
    assert results[0].score == 0

