from pathlib import Path

from docx import Document
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

PAYLOAD = {
    '姓名': '陈宇',
    '目标岗位': '后端工程师',
    '邮箱': 'chenyu@example.com',
    '电话': '13800000002',
    '教育经历': '2018-2022 某大学 计算机科学与技术 本科',
    '技能': 'Python, FastAPI, SQLAlchemy, Docker',
    '工作经历': '2022至今 某科技公司 后端工程师，负责业务接口。',
    '项目经历': '招聘系统：使用 FastAPI 构建简历检索接口，响应时间降低30%。',
}


def write_docx(path: Path, payload=None):
    payload = PAYLOAD if payload is None else payload
    document = Document()
    for key, value in payload.items():
        document.add_paragraph(f'{key}：{value}')
    document.save(path)
    return path


def write_pdf(path: Path, payload=None):
    payload = PAYLOAD if payload is None else payload
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    pdf = canvas.Canvas(str(path))
    pdf.setFont('STSong-Light', 11)
    y = 800
    for key, value in payload.items():
        pdf.drawString(50, y, f'{key}：{value}')
        y -= 24
    pdf.save()
    return path

