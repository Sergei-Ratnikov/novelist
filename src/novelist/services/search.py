from __future__ import annotations
from dataclasses import dataclass
from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from novelist.db.models import (
    Character, Scene, LoreArticle, DraftEntity, Location, Line, Volume, Part, Chapter
)


@dataclass
class SearchHit:
    kind: str          # "character" | "scene" | "lore" | "draft" | "location" | "line"
    id: int
    title: str
    snippet: str
    extra: str = ""    # дополнительный контекст (например, глава для сцены)


def search_all(session: Session, query: str, limit: int = 100) -> list[SearchHit]:
    q = query.strip()
    if not q:
        return []
    like = f"%{q}%"
    hits: list[SearchHit] = []

    # Персонажи
    for c in session.scalars(
        select(Character).where(
            or_(
                Character.name.ilike(like),
                Character.appearance.ilike(like),
                Character.personality.ilike(like),
                Character.goals.ilike(like),
                Character.notes.ilike(like),
            )
        ).limit(limit)
    ):
        snippet = _first_match(c.appearance or c.personality or c.notes or "", q)
        hits.append(SearchHit("character", c.id, c.name, snippet))

    # Сцены
    for s in session.scalars(
        select(Scene).where(
            or_(
                Scene.title.ilike(like),
                Scene.text.ilike(like),
                Scene.draft_text.ilike(like),
                Scene.tags.ilike(like),
            )
        ).limit(limit)
    ):
        extra = _scene_path(session, s)
        snippet = _first_match(s.text or s.draft_text or "", q)
        hits.append(SearchHit("scene", s.id, s.title, snippet, extra))

    # Статьи вики
    for a in session.scalars(
        select(LoreArticle).where(
            or_(
                LoreArticle.title.ilike(like),
                LoreArticle.body_md.ilike(like),
                LoreArticle.category.ilike(like),
            )
        ).limit(limit)
    ):
        snippet = _first_match(a.body_md or "", q)
        hits.append(SearchHit("lore", a.id, a.title, snippet, a.category or ""))

    # Черновик
    for e in session.scalars(
        select(DraftEntity).where(
            or_(
                DraftEntity.title.ilike(like),
                DraftEntity.body_md.ilike(like),
                DraftEntity.notes.ilike(like),
            )
        ).limit(limit)
    ):
        snippet = _first_match(e.body_md or e.notes or "", q)
        hits.append(SearchHit("draft", e.id, e.title, snippet, e.kind))

    # Локации
    for loc in session.scalars(
        select(Location).where(
            or_(
                Location.name.ilike(like),
                Location.description.ilike(like),
            )
        ).limit(limit)
    ):
        snippet = _first_match(loc.description or "", q)
        hits.append(SearchHit("location", loc.id, loc.name, snippet, loc.type or ""))

    # Реплики
    for line in session.scalars(
        select(Line).where(Line.text.ilike(like)).limit(limit)
    ):
        speaker = session.get(Character, line.speaker_id)
        speaker_name = speaker.name if speaker else "?"
        hits.append(SearchHit(
            "line", line.id, f"Реплика: {speaker_name}",
            _first_match(line.text or "", q)
        ))

    return hits


def _first_match(text: str, q: str, radius: int = 60) -> str:
    """Возвращает фрагмент вокруг первого вхождения q."""
    if not text:
        return ""
    low = text.lower()
    idx = low.find(q.lower())
    if idx < 0:
        return text[:radius * 2].strip()
    start = max(0, idx - radius)
    end = min(len(text), idx + len(q) + radius)
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "…" + snippet
    if end < len(text):
        snippet = snippet + "…"
    return snippet


def _scene_path(session: Session, scene: Scene) -> str:
    ch = session.get(Chapter, scene.chapter_id)
    if not ch:
        return ""
    part = session.get(Part, ch.part_id)
    vol = session.get(Volume, part.volume_id) if part else None
    parts = []
    if vol:
        parts.append(f"Том «{vol.title}»")
    if part:
        parts.append(f"Часть «{part.title}»")
    parts.append(f"Глава «{ch.title}»")
    return " / ".join(parts)