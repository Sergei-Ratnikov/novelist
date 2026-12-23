from __future__ import annotations
from datetime import date, datetime
from sqlalchemy import (
    Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


# ---------- Рукопись ----------
class Volume(Base):
    __tablename__ = "volume"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    order: Mapped[int] = mapped_column(Integer, default=0)
    parts: Mapped[list["Part"]] = relationship(back_populates="volume", cascade="all, delete-orphan")


class Part(Base):
    __tablename__ = "part"
    id: Mapped[int] = mapped_column(primary_key=True)
    volume_id: Mapped[int] = mapped_column(ForeignKey("volume.id"))
    title: Mapped[str] = mapped_column(String(255))
    order: Mapped[int] = mapped_column(Integer, default=0)
    volume: Mapped["Volume"] = relationship(back_populates="parts")
    chapters: Mapped[list["Chapter"]] = relationship(back_populates="part", cascade="all, delete-orphan")


class Chapter(Base):
    __tablename__ = "chapter"
    id: Mapped[int] = mapped_column(primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("part.id"))
    title: Mapped[str] = mapped_column(String(255))
    order: Mapped[int] = mapped_column(Integer, default=0)
    part: Mapped["Part"] = relationship(back_populates="chapters")
    scenes: Mapped[list["Scene"]] = relationship(back_populates="chapter", cascade="all, delete-orphan")


class Scene(Base):
    __tablename__ = "scene"
    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapter.id"))
    title: Mapped[str] = mapped_column(String(255))
    order: Mapped[int] = mapped_column(Integer, default=0)
    pov_character_id: Mapped[int | None] = mapped_column(ForeignKey("character.id"), nullable=True)
    location_id: Mapped[int | None] = mapped_column(ForeignKey("location.id"), nullable=True)
    world_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    text: Mapped[str] = mapped_column(Text, default="")
    draft_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="draft")
    chapter: Mapped["Chapter"] = relationship(back_populates="scenes")
    lines: Mapped[list["Line"]] = relationship(back_populates="scene", cascade="all, delete-orphan")


# ---------- Персонажи ----------
class Character(Base):
    __tablename__ = "character"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    age: Mapped[str | None] = mapped_column(String(64), nullable=True)
    appearance: Mapped[str | None] = mapped_column(Text, nullable=True)
    personality: Mapped[str | None] = mapped_column(Text, nullable=True)
    goals: Mapped[str | None] = mapped_column(Text, nullable=True)
    fears: Mapped[str | None] = mapped_column(Text, nullable=True)
    arc: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    speech_profile: Mapped["SpeechProfile | None"] = relationship(
        back_populates="character", uselist=False, cascade="all, delete-orphan"
    )


class SpeechProfile(Base):
    __tablename__ = "speech_profile"
    id: Mapped[int] = mapped_column(primary_key=True)
    character_id: Mapped[int] = mapped_column(ForeignKey("character.id"), unique=True)
    register: Mapped[str | None] = mapped_column(String(128), nullable=True)
    favorite_words: Mapped[str | None] = mapped_column(Text, nullable=True)
    forbidden_words: Mapped[str | None] = mapped_column(Text, nullable=True)
    address_forms: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    character: Mapped["Character"] = relationship(back_populates="speech_profile")


class CharacterState(Base):
    __tablename__ = "character_state"
    id: Mapped[int] = mapped_column(primary_key=True)
    character_id: Mapped[int] = mapped_column(ForeignKey("character.id"))
    world_date: Mapped[date] = mapped_column(Date)
    alive: Mapped[bool] = mapped_column(Boolean, default=True)
    location_id: Mapped[int | None] = mapped_column(ForeignKey("location.id"), nullable=True)
    status_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    knows: Mapped[str | None] = mapped_column(Text, nullable=True)


# ---------- Реплики ----------
class Line(Base):
    __tablename__ = "line"
    id: Mapped[int] = mapped_column(primary_key=True)
    scene_id: Mapped[int | None] = mapped_column(ForeignKey("scene.id"), nullable=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("document.id"), nullable=True)
    order: Mapped[int] = mapped_column(Integer, default=0)
    speaker_id: Mapped[int] = mapped_column(ForeignKey("character.id"))
    text: Mapped[str] = mapped_column(Text)
    style_checked: Mapped[bool] = mapped_column(Boolean, default=False)
    scene: Mapped["Scene | None"] = relationship(back_populates="lines")


# ---------- Хронология ----------
class WorldEvent(Base):
    __tablename__ = "world_event"
    id: Mapped[int] = mapped_column(primary_key=True)
    world_date: Mapped[date] = mapped_column(Date)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    location_id: Mapped[int | None] = mapped_column(ForeignKey("location.id"), nullable=True)


class EventParticipant(Base):
    __tablename__ = "event_participant"
    event_id: Mapped[int] = mapped_column(ForeignKey("world_event.id"), primary_key=True)
    character_id: Mapped[int] = mapped_column(ForeignKey("character.id"), primary_key=True)
    role: Mapped[str | None] = mapped_column(String(128), nullable=True)


class SceneEvent(Base):
    __tablename__ = "scene_event"
    scene_id: Mapped[int] = mapped_column(ForeignKey("scene.id"), primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("world_event.id"), primary_key=True)


# ---------- География ----------
class Location(Base):
    __tablename__ = "location"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("location.id"), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    map_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    map_y: Mapped[float | None] = mapped_column(Float, nullable=True)


class Route(Base):
    __tablename__ = "route"
    id: Mapped[int] = mapped_column(primary_key=True)
    from_location_id: Mapped[int] = mapped_column(ForeignKey("location.id"))
    to_location_id: Mapped[int] = mapped_column(ForeignKey("location.id"))
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    bidirectional: Mapped[bool] = mapped_column(Boolean, default=True)

    
# ---------- Рабочие документы ----------
class Document(Base):
    __tablename__ = "document"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(64), default="notes")
    body_md: Mapped[str] = mapped_column(Text, default="")
    order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


# ---------- Контекст мира ----------
class LoreArticle(Base):
    __tablename__ = "lore_article"
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str | None] = mapped_column(String(128), nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    body_md: Mapped[str] = mapped_column(Text, default="")


# ---------- Отношения ----------
class Relation(Base):
    __tablename__ = "relation"
    id: Mapped[int] = mapped_column(primary_key=True)
    char_a_id: Mapped[int] = mapped_column(ForeignKey("character.id"))
    char_b_id: Mapped[int] = mapped_column(ForeignKey("character.id"))
    type: Mapped[str] = mapped_column(String(64))
    since_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    until_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


# ---------- Раскладка графов ----------
class GraphLayout(Base):
    __tablename__ = "graph_layout"
    id: Mapped[int] = mapped_column(primary_key=True)
    graph: Mapped[str] = mapped_column(String(64))
    node_type: Mapped[str] = mapped_column(String(64))
    node_id: Mapped[int] = mapped_column(Integer)
    x: Mapped[float] = mapped_column(Float)
    y: Mapped[float] = mapped_column(Float)


# ---------- Хранилище сущностей черновика ----------
class DraftEntity(Base):
    __tablename__ = "draft_entity"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(255))
    body_md: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="idea")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class DraftEntityUsage(Base):
    __tablename__ = "draft_entity_usage"
    id: Mapped[int] = mapped_column(primary_key=True)
    entity_id: Mapped[int] = mapped_column(ForeignKey("draft_entity.id"))
    target_type: Mapped[str] = mapped_column(String(64))
    target_id: Mapped[int] = mapped_column(Integer)
    context: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())