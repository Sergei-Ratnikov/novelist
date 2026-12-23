from __future__ import annotations
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from novelist.db.models import DraftEntity, DraftEntityUsage


def list_entities(session: Session, kind: str | None = None) -> list[DraftEntity]:
    stmt = select(DraftEntity).order_by(DraftEntity.kind, DraftEntity.title)
    if kind:
        stmt = stmt.where(DraftEntity.kind == kind)
    return list(session.scalars(stmt))


def get_entity(session: Session, entity_id: int) -> DraftEntity | None:
    return session.get(DraftEntity, entity_id)


def create_entity(
    session: Session,
    kind: str,
    title: str,
    body_md: str = "",
    status: str = "idea",
    notes: str | None = None,
) -> DraftEntity:
    e = DraftEntity(kind=kind, title=title, body_md=body_md, status=status, notes=notes)
    session.add(e)
    session.commit()
    session.refresh(e)
    return e


def update_entity(session: Session, entity_id: int, **fields) -> None:
    e = session.get(DraftEntity, entity_id)
    if not e:
        return
    for k, v in fields.items():
        if hasattr(e, k):
            setattr(e, k, v)
    session.commit()


def delete_entity(session: Session, entity_id: int) -> None:
    e = session.get(DraftEntity, entity_id)
    if not e:
        return
    session.query(DraftEntityUsage).filter_by(entity_id=entity_id).delete()
    session.delete(e)
    session.commit()


# ---------- Использования ----------
def usage_count(session: Session, entity_id: int) -> int:
    return session.scalar(
        select(func.count()).select_from(DraftEntityUsage)
        .where(DraftEntityUsage.entity_id == entity_id)
    ) or 0


def list_usages(session: Session, entity_id: int) -> list[DraftEntityUsage]:
    return list(session.scalars(
        select(DraftEntityUsage).where(DraftEntityUsage.entity_id == entity_id)
    ))


def add_usage(
    session: Session,
    entity_id: int,
    target_type: str,
    target_id: int,
    context: str | None = None,
) -> DraftEntityUsage:
    u = DraftEntityUsage(
        entity_id=entity_id,
        target_type=target_type,
        target_id=target_id,
        context=context,
    )
    session.add(u)
    session.commit()
    session.refresh(u)
    return u


def remove_usage(session: Session, usage_id: int) -> None:
    u = session.get(DraftEntityUsage, usage_id)
    if u:
        session.delete(u)
        session.commit()


def find_duplicates(session: Session, kind: str, title: str) -> list[DraftEntity]:
    return list(session.scalars(
        select(DraftEntity).where(
            DraftEntity.kind == kind,
            func.lower(DraftEntity.title) == title.lower(),
        )
    ))