from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from novelist.db.models import Volume, Part, Chapter, Scene


# ---------- Volume ----------
def list_volumes(session: Session) -> list[Volume]:
    return list(session.scalars(select(Volume).order_by(Volume.order, Volume.id)))


def create_volume(session: Session, title: str) -> Volume:
    order = session.query(Volume).count()
    v = Volume(title=title, order=order)
    session.add(v)
    session.commit()
    session.refresh(v)
    return v


def rename_volume(session: Session, volume_id: int, title: str) -> None:
    v = session.get(Volume, volume_id)
    if v:
        v.title = title
        session.commit()


def delete_volume(session: Session, volume_id: int) -> None:
    v = session.get(Volume, volume_id)
    if v:
        session.delete(v)
        session.commit()


# ---------- Part ----------
def create_part(session: Session, volume_id: int, title: str) -> Part:
    order = session.query(Part).filter_by(volume_id=volume_id).count()
    p = Part(volume_id=volume_id, title=title, order=order)
    session.add(p)
    session.commit()
    session.refresh(p)
    return p


def delete_part(session: Session, part_id: int) -> None:
    p = session.get(Part, part_id)
    if p:
        session.delete(p)
        session.commit()


# ---------- Chapter ----------
def create_chapter(session: Session, part_id: int, title: str) -> Chapter:
    order = session.query(Chapter).filter_by(part_id=part_id).count()
    c = Chapter(part_id=part_id, title=title, order=order)
    session.add(c)
    session.commit()
    session.refresh(c)
    return c


def delete_chapter(session: Session, chapter_id: int) -> None:
    c = session.get(Chapter, chapter_id)
    if c:
        session.delete(c)
        session.commit()


# ---------- Scene ----------
def create_scene(session: Session, chapter_id: int, title: str) -> Scene:
    order = session.query(Scene).filter_by(chapter_id=chapter_id).count()
    s = Scene(chapter_id=chapter_id, title=title, order=order, text="")
    session.add(s)
    session.commit()
    session.refresh(s)
    return s


def get_scene(session: Session, scene_id: int) -> Scene | None:
    return session.get(Scene, scene_id)


def save_scene_text(session: Session, scene_id: int, text: str) -> None:
    s = session.get(Scene, scene_id)
    if s:
        s.text = text
        session.commit()


def delete_scene(session: Session, scene_id: int) -> None:
    s = session.get(Scene, scene_id)
    if s:
        session.delete(s)
        session.commit()


def load_tree(session: Session) -> list[Volume]:
    """Загружает всё дерево рукописи одним запросом (для отрисовки)."""
    stmt = (
        select(Volume)
        .options(
            selectinload(Volume.parts)
            .selectinload(Part.chapters)
            .selectinload(Chapter.scenes)
        )
        .order_by(Volume.order, Volume.id)
    )
    return list(session.scalars(stmt))