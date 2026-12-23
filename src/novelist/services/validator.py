from __future__ import annotations
from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.orm import Session

from novelist.db.models import (
    Scene, Line, CharacterState, SceneEvent, WorldEvent, EventParticipant
)
from novelist.repositories import timeline as tl_repo


@dataclass
class Issue:
    severity: str      # "error" | "warning"
    message: str
    target_type: str   # "scene" | "line" | "character" | "event"
    target_id: int | None = None


def run_all(session: Session) -> list[Issue]:
    issues: list[Issue] = []
    issues.extend(check_dead_in_scene(session))
    issues.extend(check_dead_speaking(session))
    issues.extend(check_two_places(session))
    issues.extend(check_scene_event_dates(session))
    return issues


def _state_at(session: Session, character_id: int, world_date) -> CharacterState | None:
    return tl_repo.get_state_at(session, character_id, world_date)


def _scene_participants(session: Session, scene: Scene) -> set[int]:
    """Все персонажи, которые «участвуют» в сцене:
    POV + говорящие в репликах + участники привязанных событий."""
    participants: set[int] = set()
    if scene.pov_character_id:
        participants.add(scene.pov_character_id)
    for line in session.scalars(select(Line).where(Line.scene_id == scene.id)):
        participants.add(line.speaker_id)
    # участники событий, привязанных к сцене
    event_ids = session.scalars(
        select(SceneEvent.event_id).where(SceneEvent.scene_id == scene.id)
    ).all()
    if event_ids:
        for ep in session.scalars(
            select(EventParticipant).where(EventParticipant.event_id.in_(event_ids))
        ):
            participants.add(ep.character_id)
    return participants


def check_dead_in_scene(session: Session) -> list[Issue]:
    """Персонаж участвует в сцене, но на дату сцены мёртв."""
    issues: list[Issue] = []
    scenes = session.scalars(
        select(Scene).where(Scene.world_date.is_not(None))
    ).all()
    for scene in scenes:
        for cid in _scene_participants(session, scene):
            state = _state_at(session, cid, scene.world_date)
            if state and not state.alive:
                issues.append(Issue(
                    severity="error",
                    message=(
                        f"Сцена «{scene.title}» ({scene.world_date}): "
                        f"участвует мёртвый персонаж #{cid}"
                    ),
                    target_type="scene",
                    target_id=scene.id,
                ))
    return issues


def check_dead_speaking(session: Session) -> list[Issue]:
    """Реплика персонажа, который на дату сцены мёртв."""
    issues: list[Issue] = []
    rows = session.execute(
        select(Line, Scene)
        .join(Scene, Scene.id == Line.scene_id)
        .where(Scene.world_date.is_not(None))
    ).all()
    for line, scene in rows:
        state = _state_at(session, line.speaker_id, scene.world_date)
        if state and not state.alive:
            issues.append(Issue(
                severity="error",
                message=(
                    f"Сцена «{scene.title}» ({scene.world_date}): реплика мёртвого "
                    f"персонажа #{line.speaker_id} (Line #{line.id})"
                ),
                target_type="line",
                target_id=line.id,
            ))
    return issues


def check_two_places(session: Session) -> list[Issue]:
    """Персонаж в двух сценах с одной датой, но в разных локациях."""
    issues: list[Issue] = []
    rows = session.scalars(
        select(Scene).where(Scene.world_date.is_not(None))
    ).all()
    by_date: dict = {}
    for s in rows:
        by_date.setdefault(s.world_date, []).append(s)

    for world_date, scenes in by_date.items():
        if len(scenes) < 2:
            continue
        char_locations: dict[int, set] = {}
        for s in scenes:
            if s.location_id is None:
                continue
            for cid in _scene_participants(session, s):
                char_locations.setdefault(cid, set()).add(s.location_id)

        for cid, locs in char_locations.items():
            if len(locs) > 1:
                issues.append(Issue(
                    severity="error",
                    message=(
                        f"Персонаж #{cid} в один день ({world_date}) "
                        f"в разных локациях: {sorted(locs)}"
                    ),
                    target_type="character",
                    target_id=cid,
                ))
    return issues


def check_scene_event_dates(session: Session) -> list[Issue]:
    """Сцена и событие, к которому она привязана, имеют разные даты."""
    issues: list[Issue] = []
    rows = session.execute(
        select(Scene, WorldEvent)
        .join(SceneEvent, SceneEvent.scene_id == Scene.id)
        .join(WorldEvent, WorldEvent.id == SceneEvent.event_id)
        .where(Scene.world_date.is_not(None))
    ).all()
    for scene, event in rows:
        if scene.world_date != event.world_date:
            issues.append(Issue(
                severity="warning",
                message=(
                    f"Сцена «{scene.title}» ({scene.world_date}) привязана к событию "
                    f"«{event.title}» ({event.world_date}) — даты не совпадают"
                ),
                target_type="scene",
                target_id=scene.id,
            ))
    return issues