import re
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from pypdf import PdfReader

SECTION_NAMES = ('教育经历', '技能', '工作经历', '项目经历')
FIELD_NAMES = ('姓名', '目标岗位', '邮箱', '电话', *SECTION_NAMES)
HEADING_RE = re.compile(r'^\s*(' + '|'.join(FIELD_NAMES) + r')\s*[：:]\s*(.*)$')


class ResumeParseError(ValueError):
    pass


@dataclass
class ParsedResume:
    raw_text: str
    name: str
    target_role: str
    email: str
    phone: str
    education_summary: str
    skills: list[str]
    work_summary: str
    project_summary: str


def _extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    try:
        if suffix == '.pdf':
            text = '\n'.join(page.extract_text() or '' for page in PdfReader(str(path)).pages)
        elif suffix == '.docx':
            document = Document(str(path))
            parts = [paragraph.text for paragraph in document.paragraphs]
            for table in document.tables:
                parts.extend(cell.text for row in table.rows for cell in row.cells)
            text = '\n'.join(parts)
        else:
            raise ResumeParseError('仅支持 PDF 和 DOCX 格式，不支持旧版 DOC。')
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError('文件损坏或无法读取，请上传有效的 PDF/DOCX。') from exc
    text = text.replace('\r\n', '\n').replace('\r', '\n').replace('\x00', '')
    text = '\n'.join(line.strip() for line in text.splitlines())
    return text.strip()


def _field(lines: list[str], name: str) -> str:
    prefix = re.compile(r'^\s*' + re.escape(name) + r'\s*[：:]\s*(.*)$')
    for line in lines:
        match = prefix.match(line)
        if match:
            return match.group(1).strip()
    return ''


def _section(lines: list[str], name: str) -> str:
    collecting = False
    values: list[str] = []
    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            if collecting:
                break
            if match.group(1) == name:
                collecting = True
                if match.group(2).strip():
                    values.append(match.group(2).strip())
        elif collecting and line.strip():
            values.append(line.strip())
    return '\n'.join(values).strip()


def parse_resume(path: Path) -> ParsedResume:
    path = Path(path)
    raw_text = _extract_text(path)
    if not raw_text.strip():
        raise ResumeParseError('未提取到文本；扫描件 OCR 暂不支持。')
    lines = raw_text.splitlines()
    name = _field(lines, '姓名')
    if not name:
        raise ResumeParseError('无法确定姓名，请在简历中写明“姓名：...”。')
    skills_text = _section(lines, '技能') or _field(lines, '技能')
    skills = [item.strip() for item in re.split(r'[,，、;；\n]+', skills_text) if item.strip()]
    return ParsedResume(
        raw_text=raw_text,
        name=name,
        target_role=_field(lines, '目标岗位'),
        email=_field(lines, '邮箱'),
        phone=_field(lines, '电话'),
        education_summary=_section(lines, '教育经历'),
        skills=skills,
        work_summary=_section(lines, '工作经历'),
        project_summary=_section(lines, '项目经历'),
    )


def chunk_resume_text(raw_text: str) -> list[tuple[str, str]]:
    groups: list[tuple[str, list[str]]] = []
    section = '基本信息'
    current: list[str] = []
    for line in raw_text.splitlines():
        match = HEADING_RE.match(line)
        if match and match.group(1) in SECTION_NAMES:
            if current:
                groups.append((section, current))
            section = match.group(1)
            current = [line]
        else:
            current.append(line)
    if current:
        groups.append((section, current))
    chunks: list[tuple[str, str]] = []
    for section, lines in groups:
        text = '\n'.join(line for line in lines if line).strip()
        if not text:
            continue
        while len(text) > 1200:
            split_at = text.rfind('\n', 0, 1200)
            if split_at < 400:
                split_at = 1200
            chunks.append((section, text[:split_at].strip()))
            text = text[split_at:].strip()
        if text:
            chunks.append((section, text))
    return chunks
