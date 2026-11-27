import hashlib
import json
import shutil
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Candidate, Resume, ResumeChunk
from app.services.parsing import ResumeParseError, chunk_resume_text, parse_resume


class DuplicateResumeError(ValueError):
    pass


def ingest_resume(db: Session, source_path: Path, original_filename: str, storage_dir: Path) -> Candidate:
    source_path = Path(source_path)
    storage_dir = Path(storage_dir)
    file_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    existing = db.scalar(select(Resume).where(Resume.file_hash == file_hash))
    if existing:
        raise DuplicateResumeError('这份简历已经存在于知识库中。')
    storage_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(original_filename).name
    suffix = source_path.suffix.lower()
    stored_name = f'{uuid.uuid4().hex}{suffix}'
    destination = storage_dir / stored_name
    copied = False
    try:
        shutil.copyfile(source_path, destination)
        copied = True
        parsed = parse_resume(destination)
        candidate = Candidate(
            name=parsed.name,
            target_role=parsed.target_role,
            email=parsed.email,
            phone=parsed.phone,
            education_summary=parsed.education_summary,
            skills_json=json.dumps(parsed.skills, ensure_ascii=False),
            work_summary=parsed.work_summary,
            project_summary=parsed.project_summary,
        )
        candidate.resume = Resume(
            original_filename=safe_name,
            stored_path=stored_name,
            file_hash=file_hash,
            file_type=suffix.lstrip('.'),
            raw_text=parsed.raw_text,
        )
        for position, (section, text) in enumerate(chunk_resume_text(parsed.raw_text)):
            candidate.resume.chunks.append(ResumeChunk(position=position, section=section, text=text))
        db.add(candidate)
        db.commit()
        return candidate
    except DuplicateResumeError:
        db.rollback()
        if copied:
            destination.unlink(missing_ok=True)
        raise
    except ResumeParseError:
        db.rollback()
        if copied:
            destination.unlink(missing_ok=True)
        raise
    except Exception as exc:
        db.rollback()
        if copied:
            destination.unlink(missing_ok=True)
        raise ResumeParseError('简历入库失败，请稍后重试。') from exc
