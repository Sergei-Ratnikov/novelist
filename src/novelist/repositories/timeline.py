from __future__ import annotations
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session
from novelist.db.models import (
    WorldEvent, EventParticipant, SceneEvent, CharacterState
)


# ---------- События ----------
def list_events(session: Session) -> list[WorldEvent]:
    return list(session.scalars(
        select(WorldEvent).order_by(WorldEvent.world_date, WorldEvent.id)
    ))


def get_event(session: Session, event_id: int) -> WorldEvent | None:
    return session.get(WorldEvent, event_id)


def create_event(
    session: Session,
    world_date: date,
    title: str,
    description: str | None = None,
    location_id: int | None = None,
) -> WorldEvent:
    e = WorldEvent(
        world_date=world_date,
        title=title,
        description=description,
        location_id=location_id,
    )
    session.add(e)
    session.commit()
    session.refresh(e)
    return e


def update_event(session: Session, event_id: int, **fields) -> None:
    e = session.get(WorldEvent, event_id)
    if not e:
        return
    for k, v in fields.items():
        if hasattr(e, k):
            setattr(e, k, v)
    session.commit()


def delete_event(session: Session, event_id: int) -> None:
    e = session.get(WorldEvent, event_id)
    if not e:
        return
    # удалить участников и связи со сценами
    session.query(EventParticipant).filter_by(event_id=event_id).delete()
    session.query(SceneEvent).filter_by(event_id=event_id).delete()
    session.delete(e)
    session.commit()


# ---------- Участники ----------
def list_participants(session: Session, event_id: int) -> list[EventParticipant]:
    return list(session.scalars(
        select(EventParticipant).where(EventParticipant.event_id == event_id)
    ))


def add_participant(
    session: Session, event_id: int, character_id: int, role: str | None = None
) -> EventParticipant:
    existing = session.get(EventParticipant, (event_id, character_id))
    if existing:
        existing.role = role
        session.commit()
        return existing
    p = EventParticipant(event_id=event_id, character_id=character_id, role=role)
    session.add(p)
    session.commit()
    return p


def remove_participant(session: Session, event_id: int, character_id: int) -> None:
    p = session.get(EventParticipant, (event_id, character_id))
    if p:
        session.delete(p)
        session.commit()


# ---------- Связь сцен с событиями ----------
def list_events_for_scene(session: Session, scene_id: int) -> list[WorldEvent]:
    return list(session.scalars(
        select(WorldEvent)
        .join(SceneEvent, SceneEvent.event_id == WorldEvent.id)
        .where(SceneEvent.scene_id == scene_id)
        .order_by(WorldEvent.world_date)
    ))


def link_scene_event(session: Session, scene_id: int, event_id: int) -> None:
    if not session.get(SceneEvent, (scene_id, event_id)):
        session.add(SceneEvent(scene_id=scene_id, event_id=event_id))
        session.commit()


def unlink_scene_event(session: Session, scene_id: int, event_id: int) -> None:
    link = session.get(SceneEvent, (scene_id, event_id))
    if link:
        session.delete(link)
        session.commit()


# ---------- Состояния персонажей ----------
def list_states(session: Session, character_id: int) -> list[CharacterState]:
    return list(session.scalars(
        select(CharacterState)
        .where(CharacterState.character_id == character_id)
        .order_by(CharacterState.world_date)
    ))


def create_state(
    session: Session,
    character_id: int,
    world_date: date,
    alive: bool = True,
    location_id: int | None = None,
    status_text: str | None = None,
    knows: str | None = None,
) -> CharacterState:
    s = CharacterState(
        character_id=character_id,
        world_date=world_date,
        alive=alive,
        location_id=location_id,
        status_text=status_text,
        knows=knows,
    )
    session.add(s)
    session.commit()
    session.refresh(s)
    return s


def update_state(session: Session, state_id: int, **fields) -> None:
    s = session.get(CharacterState, state_id)
    if not s:
        return
    for k, v in fields.items():
        if hasattr(s, k):
            setattr(s, k, v)
    session.commit()


def delete_state(session: Session, state_id: int) -> None:
    s = session.get(CharacterState, state_id)
    if s:
        session.delete(s)
        session.commit()


def get_state_at(
    session: Session, character_id: int, world_date: date
) -> CharacterState | None:
    """Последнее состояние персонажа на указанную дату (≤ даты)."""
    return session.scalars(
        select(CharacterState)
        .where(
            CharacterState.character_id == character_id,
            CharacterState.world_date <= world_date,
        )
        .order_by(CharacterState.world_date.desc())
        .limit(1)
    ).first()