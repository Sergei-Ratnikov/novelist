from __future__ import annotations
from pathlib import Path
from docx import Document
from sqlalchemy.orm import Session

from novelist.db.models import Volume, Part, Chapter, Scene


def import_docx(session: Session, path: str | Path) -> dict:
    """
    Импортирует .docx в структуру Том → Часть → Глава → Сцена.

    Правила разбивки:
      Heading 1 → Том
      Heading 2 → Часть
      Heading 3 → Глава
      Heading 4 → Сцена (заголовок сцены)
      обычные абзацы → текст текущей сцены

    Если сцена не открыта, а идёт текст — создаётся сцена «Без названия».
    """
    doc = Document(str(path))

    stats = {"volumes": 0, "parts": 0, "chapters": 0, "scenes": 0, "paragraphs": 0}

    current_volume: Volume | None = None
    current_part: Part | None = None
    current_chapter: Chapter | None = None
    current_scene: Scene | None = None

    def ensure_volume(title: str) -> Volume:
        nonlocal current_volume, current_part, current_chapter, current_scene
        # ищем существующий том с таким названием, иначе создаём
        existing = session.query(Volume).filter_by(title=title).first()
        if existing:
            current_volume = existing
        else:
            order = session.query(Volume).count()
            current_volume = Volume(title=title, order=order)
            session.add(current_volume)
            session.flush()
            stats["volumes"] += 1
        current_part = None
        current_chapter = None
        current_scene = None
        return current_volume

    def ensure_part(title: str) -> Part:
        nonlocal current_part, current_chapter, current_scene
        if current_volume is None:
            ensure_volume("Том 1")
        existing = (
            session.query(Part)
            .filter_by(volume_id=current_volume.id, title=title)
            .first()
        )
        if existing:
            current_part = existing
        else:
            order = session.query(Part).filter_by(volume_id=current_volume.id).count()
            current_part = Part(volume_id=current_volume.id, title=title, order=order)
            session.add(current_part)
            session.flush()
            stats["parts"] += 1
        current_chapter = None
        current_scene = None
        return current_part

    def ensure_chapter(title: str) -> Chapter:
        nonlocal current_chapter, current_scene
        if current_part is None:
            ensure_part("Часть 1")
        existing = (
            session.query(Chapter)
            .filter_by(part_id=current_part.id, title=title)
            .first()
        )
        if existing:
            current_chapter = existing
        else:
            order = session.query(Chapter).filter_by(part_id=current_part.id).count()
            current_chapter = Chapter(part_id=current_part.id, title=title, order=order)
            session.add(current_chapter)
            session.flush()
            stats["chapters"] += 1
        current_scene = None
        return current_chapter

    def ensure_scene(title: str) -> Scene:
        nonlocal current_scene
        if current_chapter is None:
            ensure_chapter("Глава 1")
        order = session.query(Scene).filter_by(chapter_id=current_chapter.id).count()
        current_scene = Scene(
            chapter_id=current_chapter.id,
            title=title,
            order=order,
            text="",
        )
        session.add(current_scene)
        session.flush()
        stats["scenes"] += 1
        return current_scene

    for para in doc.paragraphs:
        text = para.text.strip()
        style = para.style.name if para.style else ""

        if not text and style.startswith("Heading"):
            continue

        if style == "Heading 1":
            ensure_volume(text or "Том")
            continue

        if style == "Heading 2":
            ensure_part(text or "Часть")
            continue

        if style == "Heading 3":
            ensure_chapter(text or "Глава")
            continue

        if style == "Heading 4":
            ensure_scene(text or "Сцена")
            continue

        # обычный абзац
        if current_scene is None:
            ensure_scene("Без названия")
        current_scene.text = (current_scene.text or "") + (text + "\n\n")
        stats["paragraphs"] += 1

    session.commit()
    return stats