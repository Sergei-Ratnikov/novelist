from __future__ import annotations
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session
from novelist.db.models import Relation, GraphLayout


def list_relations(session: Session) -> list[Relation]:
    return list(session.scalars(select(Relation).order_by(Relation.id)))


def list_relations_for_character(session: Session, character_id: int) -> list[Relation]:
    return list(session.scalars(
        select(Relation).where(
            (Relation.char_a_id == character_id) | (Relation.char_b_id == character_id)
        )
    ))


def list_relations_at_date(session: Session, world_date: date | None) -> list[Relation]:
    """Отношения, активные на указанную дату.
    Если дата None — все отношения."""
    if world_date is None:
        return list_relations(session)
    return list(session.scalars(
        select(Relation).where(
            ((Relation.since_date.is_(None)) | (Relation.since_date <= world_date)) &
            ((Relation.until_date.is_(None)) | (Relation.until_date >= world_date))
        )
    ))


def create_relation(
    session: Session,
    char_a_id: int,
    char_b_id: int,
    type: str,
    since_date: date | None = None,
    until_date: date | None = None,
    notes: str | None = None,
) -> Relation:
    r = Relation(
        char_a_id=char_a_id,
        char_b_id=char_b_id,
        type=type,
        since_date=since_date,
        until_date=until_date,
        notes=notes,
    )
    session.add(r)
    session.commit()
    session.refresh(r)
    return r


def update_relation(session: Session, relation_id: int, **fields) -> None:
    r = session.get(Relation, relation_id)
    if not r:
        return
    for k, v in fields.items():
        if hasattr(r, k):
            setattr(r, k, v)
    session.commit()


def delete_relation(session: Session, relation_id: int) -> None:
    r = session.get(Relation, relation_id)
    if r:
        session.delete(r)
        session.commit()


# ---------- Раскладка графов ----------
def get_layout(session: Session, graph: str) -> dict[tuple[str, int], tuple[float, float]]:
    rows = session.scalars(
        select(GraphLayout).where(GraphLayout.graph == graph)
    ).all()
    return {(r.node_type, r.node_id): (r.x, r.y) for r in rows}


def save_layout(
    session: Session, graph: str, node_type: str, node_id: int, x: float, y: float
) -> None:
    existing = session.scalars(
        select(GraphLayout).where(
            GraphLayout.graph == graph,
            GraphLayout.node_type == node_type,
            GraphLayout.node_id == node_id,
        )
    ).first()
    if existing:
        existing.x = x
        existing.y = y
    else:
        session.add(GraphLayout(
            graph=graph, node_type=node_type, node_id=node_id, x=x, y=y
        ))
    session.commit()