from app.config import get_settings
from app.db import create_schema, get_engine_for_path
from app.models import Resume
from app.services.samples import initialize_sample_data
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker


def main():
    settings = get_settings()
    create_schema(settings)
    engine = get_engine_for_path(str(settings.data_dir / 'resume.db'))
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as db:
        inserted = initialize_sample_data(db, settings.data_dir / 'samples', settings.data_dir / 'resumes')
        total = db.scalar(select(func.count(Resume.id))) or 0
        print(f'示例简历初始化完成：新增 {inserted} 份，知识库共 {total} 份。')


if __name__ == '__main__':
    main()
