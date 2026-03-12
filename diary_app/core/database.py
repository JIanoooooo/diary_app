"""
core/database.py  —  数据库模型与 CRUD 操作
使用 SQLAlchemy + SQLite
"""

import os
from datetime import datetime
from pathlib import Path

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Boolean,
    ForeignKey, create_engine, event, text
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, Session

# ── 数据目录 ─────────────────────────────────────────────────────────────────
DATA_DIR = Path.home() / ".diary_app"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "diary.db"

Base = declarative_base()


# ── ORM 模型 ──────────────────────────────────────────────────────────────────

class DiaryEntry(Base):
    __tablename__ = "entries"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    title        = Column(String(200), default="")
    content      = Column(Text, default="")
    mood         = Column(String(20), default="neutral")   # happy/sad/neutral/excited/anxious
    weather      = Column(String(20), default="")          # sunny/cloudy/rainy/snowy
    is_encrypted = Column(Boolean, default=False)
    created_at   = Column(DateTime, default=datetime.now)
    updated_at   = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    tags = relationship("EntryTag", back_populates="entry", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<DiaryEntry id={self.id} title={self.title!r} created={self.created_at.date()}>"

    def to_dict(self):
        return {
            "id":           self.id,
            "title":        self.title,
            "content":      self.content,
            "mood":         self.mood,
            "weather":      self.weather,
            "is_encrypted": self.is_encrypted,
            "created_at":   self.created_at.isoformat() if self.created_at else None,
            "updated_at":   self.updated_at.isoformat() if self.updated_at else None,
            "tags":         [et.tag.name for et in self.tags if et.tag],
        }


class Tag(Base):
    __tablename__ = "tags"

    id   = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), unique=True, nullable=False)

    entries = relationship("EntryTag", back_populates="tag")


class EntryTag(Base):
    __tablename__ = "entry_tags"

    entry_id = Column(Integer, ForeignKey("entries.id", ondelete="CASCADE"), primary_key=True)
    tag_id   = Column(Integer, ForeignKey("tags.id",   ondelete="CASCADE"), primary_key=True)

    entry = relationship("DiaryEntry", back_populates="tags")
    tag   = relationship("Tag",        back_populates="entries")


# ── 引擎 & Session ────────────────────────────────────────────────────────────

engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db():
    """创建所有表（幂等）"""
    Base.metadata.create_all(engine)


def get_session() -> Session:
    return SessionLocal()


# ── CRUD 工具函数 ─────────────────────────────────────────────────────────────

def create_entry(title: str = "", content: str = "",
                 mood: str = "neutral", weather: str = "") -> DiaryEntry:
    session = get_session()
    try:
        entry = DiaryEntry(
            title=title, content=content,
            mood=mood, weather=weather,
            created_at=datetime.now(), updated_at=datetime.now()
        )
        session.add(entry)
        session.commit()
        session.refresh(entry)
        return entry
    finally:
        session.close()


def get_all_entries(limit: int = 200) -> list[DiaryEntry]:
    session = get_session()
    try:
        return (session.query(DiaryEntry)
                .order_by(DiaryEntry.created_at.desc())
                .limit(limit).all())
    finally:
        session.close()


def get_entry(entry_id: int) -> DiaryEntry | None:
    session = get_session()
    try:
        return session.get(DiaryEntry, entry_id)
    finally:
        session.close()


def save_entry(entry_id: int, title: str, content: str,
               mood: str = "neutral", weather: str = "") -> DiaryEntry | None:
    session = get_session()
    try:
        entry = session.get(DiaryEntry, entry_id)
        if not entry:
            return None
        entry.title      = title
        entry.content    = content
        entry.mood       = mood
        entry.weather    = weather
        entry.updated_at = datetime.now()
        session.commit()
        session.refresh(entry)
        return entry
    finally:
        session.close()


def delete_entry(entry_id: int) -> bool:
    session = get_session()
    try:
        entry = session.get(DiaryEntry, entry_id)
        if not entry:
            return False
        session.delete(entry)
        session.commit()
        return True
    finally:
        session.close()


def search_entries(keyword: str) -> list[DiaryEntry]:
    session = get_session()
    try:
        kw = f"%{keyword}%"
        return (session.query(DiaryEntry)
                .filter(
                    DiaryEntry.title.ilike(kw) |
                    DiaryEntry.content.ilike(kw)
                )
                .order_by(DiaryEntry.created_at.desc())
                .all())
    finally:
        session.close()
