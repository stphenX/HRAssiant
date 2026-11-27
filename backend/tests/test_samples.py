from app.services.samples import SAMPLE_CANDIDATES, generate_sample_resumes, initialize_sample_data
from app.models import Candidate
from app.services.parsing import parse_resume


OLD_INSTITUTION_NAMES = (
    '星海互联网有限公司', '云帆软件有限公司', '远望数字科技有限公司', '卓越质量科技有限公司',
    '和合咨询有限公司', '青云移动科技有限公司', '恒信云服务有限公司', '明智智能科技有限公司',
    '江城大学', '东湖理工大学', '南川大学', '北辰大学',
    '中州财经大学', '西岭工业大学', '江城理工大学', '华清大学',
)


def test_generate_eight_distinct_readable_sample_resumes(tmp_path):
    paths = generate_sample_resumes(tmp_path / 'samples')
    assert len(paths) == 8
    assert len(SAMPLE_CANDIDATES) == 8
    assert sum(path.suffix == '.pdf' for path in paths) == 4
    assert sum(path.suffix == '.docx' for path in paths) == 4
    for path, record in zip(paths, SAMPLE_CANDIDATES):
        parsed = parse_resume(path)
        assert parsed.name == record['姓名']
        assert '虚构演示数据' in parsed.raw_text
        assert 'XXX公司' in parsed.work_summary
        assert 'XXX学校' in parsed.education_summary
        assert not any(name in parsed.raw_text for name in OLD_INSTITUTION_NAMES)
    chen = parse_resume(paths[1])
    assert chen.name == '陈宇'
    assert chen.raw_text.endswith('虚构演示数据，仅供功能演示') or '虚构演示数据' in chen.raw_text
    assert 'FastAPI' in chen.project_summary


def test_sample_initialization_is_idempotent(db_session, tmp_path):
    sample_dir = tmp_path / 'samples'
    storage = tmp_path / 'storage'
    assert initialize_sample_data(db_session, sample_dir, storage) == 8
    assert db_session.query(Candidate).count() == 8
    stored_count = len(list(storage.glob('*')))
    assert initialize_sample_data(db_session, sample_dir, storage) == 0
    assert db_session.query(Candidate).count() == 8
    assert len(list(storage.glob('*'))) == stored_count
