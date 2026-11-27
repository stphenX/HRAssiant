import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, Text, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def utcnow():
    return datetime.now(timezone.utc)


class Candidate(Base):
    __tablename__ = 'candidates'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), index=True)
    target_role: Mapped[str] = mapped_column(String(200), default='')
    email: Mapped[str] = mapped_column(String(200), default='')
    phone: Mapped[str] = mapped_column(String(100), default='')
    education_summary: Mapped[str] = mapped_column(Text, default='')
    skills_json: Mapped[str] = mapped_column(Text, default='[]')
    work_summary: Mapped[str] = mapped_column(Text, default='')
    project_summary: Mapped[str] = mapped_column(Text, default='')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resume: Mapped['Resume'] = relationship(back_populates='candidate', uselist=False, cascade='all, delete-orphan')


class Resume(Base):
    __tablename__ = 'resumes'
    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey('candidates.id', ondelete='CASCADE'), unique=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(500))
    file_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    file_type: Mapped[str] = mapped_column(String(10))
    raw_text: Mapped[str] = mapped_column(Text)
    candidate: Mapped[Candidate] = relationship(back_populates='resume')
    chunks: Mapped[list['ResumeChunk']] = relationship(back_populates='resume', cascade='all, delete-orphan', order_by='ResumeChunk.position')


class ResumeChunk(Base):
    __tablename__ = 'resume_chunks'
    id: Mapped[int] = mapped_column(primary_key=True)
    resume_id: Mapped[int] = mapped_column(ForeignKey('resumes.id', ondelete='CASCADE'), index=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey('candidates.id', ondelete='CASCADE'), index=True)
    position: Mapped[int]
    section: Mapped[str] = mapped_column(String(100), default='')
    text: Mapped[str] = mapped_column(Text)
    resume: Mapped[Resume] = relationship(back_populates='chunks')


@event.listens_for(ResumeChunk, 'before_insert')
def set_chunk_candidate(_, __, chunk: ResumeChunk):
    if not chunk.candidate_id and chunk.resume:
        chunk.candidate_id = chunk.resume.candidate_id


class Conversation(Base):
    __tablename__ = 'conversations'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    messages: Mapped[list['Message']] = relationship(back_populates='conversation', cascade='all, delete-orphan', order_by='Message.id')


class Message(Base):
    __tablename__ = 'messages'
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey('conversations.id', ondelete='CASCADE'), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    citations_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    conversation: Mapped[Conversation] = relationship(back_populates='messages')
