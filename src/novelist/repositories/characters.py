from __future__ import annotations
import random
from datetime import date, datetime
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from novelist.db.models import Character, SpeechProfile


PALE_COLORS = [
    "#ffcbbb", "#dbd7d2", "#c9e4de", "#f7d6e0", "#d6e2e9",
    "#e2f0cb", "#f9e79f", "#f5cba7", "#d2b4de", "#aed6f1",
    "#fadbd8", "#d5f5e3", "#fdebd0", "#e8daef", "#d4efdf",
    "#f6ddcc", "#d0ece7", "#fad7a0", "#d7bde2", "#a9cce3",
]

DATE_FORMAT = "%d.%m.%Y"


def random_pale_color() -> str:
    return random.choice(PALE_COLORS)


def format_date(d: date | None) -> str:
    return d.strftime(DATE_FORMAT) if d else ""


def parse_date(text: str | None) -> date | None:
    """Парсит дд.мм.гггг. Возвращает None, если пусто или не распознано."""
    if not text:
        return None
    text = text.strip()
    if not text:
        return None
    for fmt in (DATE_FORMAT, "%d.%m.%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def list_characters(session: Session) -> list[Character]:
    return list(session.scalars(
        select(Character)
        .options(selectinload(Character.speech_profile))
        .order_by(Character.name)
    ))


def create_character(session: Session, name: str) -> Character:
    c = Character(name=name, color=random_pale_color())
    session.add(c)
    session.commit()
    session.refresh(c)
    return c


def get_character(session: Session, character_id: int) -> Character | None:
    return session.get(Character, character_id)


def update_character(session: Session, character_id: int, **fields) -> None:
    c = session.get(Character, character_id)
    if not c:
        return
    for key, value in fields.items():
        if hasattr(c, key):
            setattr(c, key, value)
    session.commit()


def delete_character(session: Session, character_id: int) -> None:
    c = session.get(Character, character_id)
    if c:
        session.delete(c)
        session.commit()


def get_or_create_speech_profile(session: Session, character_id: int) -> SpeechProfile:
    c = session.get(Character, character_id)
    if c is None:
        raise ValueError("Character not found")
    if c.speech_profile is None:
        c.speech_profile = SpeechProfile(character_id=character_id)
        session.commit()
        session.refresh(c.speech_profile)
    return c.speech_profile


def update_speech_profile(session: Session, profile_id: int, **fields) -> None:
    p = session.get(SpeechProfile, profile_id)
    if not p:
        return
    for key, value in fields.items():
        if hasattr(p, key):
            setattr(p, key, value)
    session.commit()