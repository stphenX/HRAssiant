import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.candidates import candidate_detail
from app.config import Settings, get_settings
from app.db import get_db
from app.models import Resume
from app.services.ingestion import DuplicateResumeError, ResumeParseError, ingest_resume

router = APIRouter(prefix='/api/resumes', tags=['resumes'])
MAX_FILE_SIZE = 10 * 1024 * 1024


def error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={'code': code, 'message': message})


@router.post('', status_code=201)
async def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    filename = Path(file.filename or '').name
    suffix = Path(filename).suffix.lower()
    if suffix not in {'.pdf', '.docx'}:
        raise error(400, 'UNSUPPORTED_FILE_TYPE', '仅支持 PDF 和 DOCX 文件。')
    temp_dir = settings.data_dir / 'tmp'
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = temp_dir / f'{uuid.uuid4().hex}{suffix}'
    try:
        size = 0
        with temp_path.open('wb') as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_FILE_SIZE:
                    raise error(413, 'FILE_TOO_LARGE', '单个简历文件不能超过 10 MB。')
                output.write(chunk)
        candidate = ingest_resume(db, temp_path, filename, settings.data_dir / 'resumes')
        return candidate_detail(candidate)
    except DuplicateResumeError as exc:
        raise error(409, 'DUPLICATE_RESUME', str(exc)) from exc
    except ResumeParseError as exc:
        raise error(400, 'RESUME_PARSE_FAILED', str(exc)) from exc
    finally:
        await file.close()
        temp_path.unlink(missing_ok=True)


@router.get('/{resume_id}/file')
def resume_file(resume_id: int, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    resume = db.get(Resume, resume_id)
    if not resume:
        raise error(404, 'RESUME_NOT_FOUND', '简历不存在。')
    storage = (settings.data_dir / 'resumes').resolve()
    path = (storage / resume.stored_path).resolve()
    try:
        path.relative_to(storage)
    except ValueError as exc:
        raise error(404, 'RESUME_NOT_FOUND', '简历文件不存在。') from exc
    if not path.is_file():
        raise error(404, 'RESUME_NOT_FOUND', '简历文件不存在。')
    is_pdf = resume.file_type.lower() == 'pdf'
    media_type = 'application/pdf' if is_pdf else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    return FileResponse(
        path, media_type=media_type, filename=resume.original_filename,
        content_disposition_type='inline' if is_pdf else 'attachment',
    )
