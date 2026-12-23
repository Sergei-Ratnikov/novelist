from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.orm import Session
from novelist.db.models import Line


def list_lines_for_scene(session: Session, scene_id: int) -> list[Line]:
    return list(session.scalars(
        select(Line).where(Line.scene_id == scene_id).order_by(Line.order, Line.id)
    ))


def list_lines_for_character(session: Session, character_id: int) -> list[Line]:
    return list(session.scalars(
        select(Line).where(Line.speaker_id == character_id).order_by(Line.id)
    ))


def create_line(session: Session, scene_id: int, speaker_id: int, text: str) -> Line:
    order = session.query(Line).filter_by(scene_id=scene_id).count()
    line = Line(scene_id=scene_id, speaker_id=speaker_id, text=text, order=order)
    session.add(line)
    session.commit()
    session.refresh(line)
    return line


def update_line_text(session: Session, line_id: int, text: str) -> None:
    line = session.get(Line, line_id)
    if line:
        line.text = text
        session.commit()


def set_style_checked(session: Session, line_id: int, checked: bool) -> None:
    line = session.get(Line, line_id)
    if line:
        line.style_checked = checked
        session.commit()


def delete_line(session: Session, line_id: int) -> None:
    line = session.get(Line, line_id)
    if line:
        session.delete(line)
        session.commit()