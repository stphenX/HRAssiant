from pathlib import Path

from docx import Document
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Resume
from app.services.ingestion import DuplicateResumeError, ingest_resume

SAMPLE_CANDIDATES = [
    {'姓名': '林悦', '目标岗位': '前端工程师', '邮箱': 'linyue@example.com', '电话': '13800000001', '教育经历': '2017-2021 XXX学校 软件工程 本科', '技能': 'Vue 3, TypeScript, Vite, ECharts, CSS', '工作经历': '2021至今 XXX公司 前端工程师，负责企业级后台和组件库建设。', '项目经历': '人才数据看板：使用 Vue 3 和 ECharts 实现招聘漏斗分析，首屏加载时间降低35%。'},
    {'姓名': '陈宇', '目标岗位': '后端工程师', '邮箱': 'chenyu@example.com', '电话': '13800000002', '教育经历': '2018-2022 XXX学校 计算机科学与技术 本科', '技能': 'Python, FastAPI, SQLAlchemy, PostgreSQL, Docker', '工作经历': '2022至今 XXX公司 后端工程师，负责接口设计、数据库优化和代码评审。', '项目经历': '智能招聘系统：使用 FastAPI 构建简历检索与候选人接口，通过索引优化将查询响应时间降低30%。'},
    {'姓名': '周琪', '目标岗位': '全栈工程师', '邮箱': 'zhouqi@example.com', '电话': '13800000003', '教育经历': '2016-2020 XXX学校 信息管理 本科', '技能': 'Vue, Node.js, Python, MySQL, Redis', '工作经历': '2020至今 XXX公司 全栈工程师，负责业务系统的前后端交付。', '项目经历': '员工自助平台：使用 Vue 和 Node.js 实现请假、审批及消息通知，支持每日两千次访问。'},
    {'姓名': '赵敏', '目标岗位': '测试工程师', '邮箱': 'zhaomin@example.com', '电话': '13800000004', '教育经历': '2018-2022 XXX学校 软件工程 本科', '技能': 'Pytest, Selenium, Playwright, API 测试, Linux', '工作经历': '2022至今 XXX公司 测试工程师，负责 Web 自动化与接口回归。', '项目经历': '招聘平台质量保障：使用 Playwright 建立核心流程自动化测试，将回归时间由两天缩短到三小时。'},
    {'姓名': '孙浩', '目标岗位': '数据分析师', '邮箱': 'sunhao@example.com', '电话': '13800000005', '教育经历': '2017-2021 XXX学校 统计学 本科', '技能': 'SQL, Python, Pandas, Tableau, Excel', '工作经历': '2021至今 XXX公司 数据分析师，负责经营分析和可视化报告。', '项目经历': '招聘渠道分析：使用 SQL 和 Pandas 整合渠道数据，识别高转化来源并辅助降低20%获客成本。'},
    {'姓名': '吴桐', '目标岗位': 'Android 工程师', '邮箱': 'wutong@example.com', '电话': '13800000006', '教育经历': '2018-2022 XXX学校 计算机科学 本科', '技能': 'Kotlin, Android, Jetpack Compose, Room, Git', '工作经历': '2022至今 XXX公司 Android 工程师，负责客户端架构和性能优化。', '项目经历': '移动求职应用：使用 Kotlin 和 Jetpack Compose 实现职位搜索与收藏，崩溃率低于0.1%。'},
    {'姓名': '郑凯', '目标岗位': '运维工程师', '邮箱': 'zhengkai@example.com', '电话': '13800000007', '教育经历': '2016-2020 XXX学校 网络工程 本科', '技能': 'Linux, Docker, Kubernetes, Nginx, Prometheus', '工作经历': '2020至今 XXX公司 运维工程师，负责容器平台、监控和故障响应。', '项目经历': '应用容器化改造：使用 Docker 和 Kubernetes 部署招聘服务，通过 Prometheus 建立可用性告警。'},
    {'姓名': '何静', '目标岗位': '算法工程师', '邮箱': 'hejing@example.com', '电话': '13800000008', '教育经历': '2019-2023 XXX学校 人工智能 硕士', '技能': 'Python, PyTorch, 神经网络, NLP, Scikit-learn', '工作经历': '2023至今 XXX公司 算法工程师，负责文本分类和信息抽取。', '项目经历': '简历信息抽取：使用神经网络与规则结合提取技能和工作经历，字段抽取准确率达到92%。'},
]


def _filename(index: int, record: dict, suffix: str) -> str:
    return f"{index:02d}_{record['姓名']}_{record['目标岗位'].replace(' ', '')}.{suffix}"


def _write_pdf(path: Path, record: dict) -> None:
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    pdf = canvas.Canvas(str(path))
    pdf.setTitle(f"{record['姓名']} - 虚构演示简历")
    pdf.setFont('STSong-Light', 16)
    pdf.drawString(48, 800, f"{record['姓名']} · {record['目标岗位']}")
    pdf.setFont('STSong-Light', 10.5)
    y = 770
    for key, value in record.items():
        text = f'{key}：{value}'
        lines = [text[i:i + 43] for i in range(0, len(text), 43)]
        for line in lines:
            if y < 55:
                pdf.showPage()
                pdf.setFont('STSong-Light', 10.5)
                y = 800
            pdf.drawString(48, y, line)
            y -= 18
        y -= 6
    pdf.setFont('STSong-Light', 9)
    pdf.drawString(48, 35, '虚构演示数据，仅供功能演示')
    pdf.save()


def _write_docx(path: Path, record: dict) -> None:
    document = Document()
    document.add_heading(f"{record['姓名']} · {record['目标岗位']}", level=1)
    for key, value in record.items():
        document.add_paragraph(f'{key}：{value}')
    document.add_paragraph('说明：虚构演示数据，仅供功能演示')
    document.save(path)


def generate_sample_resumes(output_dir: Path) -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for index, record in enumerate(SAMPLE_CANDIDATES, start=1):
        suffix = 'pdf' if index <= 4 else 'docx'
        path = output_dir / _filename(index, record, suffix)
        if not path.exists():
            if suffix == 'pdf':
                _write_pdf(path, record)
            else:
                _write_docx(path, record)
        paths.append(path)
    return paths


def initialize_sample_data(db: Session, sample_dir: Path, storage_dir: Path) -> int:
    inserted = 0
    for path in generate_sample_resumes(sample_dir):
        existing_name = db.scalar(select(Resume.id).where(Resume.original_filename == path.name))
        if existing_name:
            continue
        try:
            ingest_resume(db, path, path.name, storage_dir)
            inserted += 1
        except DuplicateResumeError:
            continue
    return inserted
