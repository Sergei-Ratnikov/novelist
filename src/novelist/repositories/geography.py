from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.orm import Session
from novelist.db.models import Location, Route


# ---------- Локации ----------
def list_locations(session: Session) -> list[Location]:
    return list(session.scalars(select(Location).order_by(Location.name)))


def get_location(session: Session, location_id: int) -> Location | None:
    return session.get(Location, location_id)


def create_location(
    session: Session,
    name: str,
    type: str | None = None,
    parent_id: int | None = None,
    description: str | None = None,
) -> Location:
    loc = Location(
        name=name,
        type=type,
        parent_id=parent_id,
        description=description,
    )
    session.add(loc)
    session.commit()
    session.refresh(loc)
    return loc


def update_location(session: Session, location_id: int, **fields) -> None:
    loc = session.get(Location, location_id)
    if not loc:
        return
    for k, v in fields.items():
        if hasattr(loc, k):
            setattr(loc, k, v)
    session.commit()


def delete_location(session: Session, location_id: int) -> None:
    loc = session.get(Location, location_id)
    if not loc:
        return
    session.query(Route).filter(
        (Route.from_location_id == location_id) |
        (Route.to_location_id == location_id)
    ).delete(synchronize_session=False)
    session.delete(loc)
    session.commit()


# ---------- Маршруты ----------
def list_routes(session: Session) -> list[Route]:
    return list(session.scalars(select(Route).order_by(Route.id)))


def get_route(session: Session, route_id: int) -> Route | None:
    return session.get(Route, route_id)


def create_route(
    session: Session,
    from_location_id: int,
    to_location_id: int,
    distance_km: float | None = None,
    bidirectional: bool = True,
) -> Route:
    r = Route(
        from_location_id=from_location_id,
        to_location_id=to_location_id,
        distance_km=distance_km,
        bidirectional=bidirectional,
    )
    session.add(r)
    session.commit()
    session.refresh(r)
    return r


def update_route(session: Session, route_id: int, **fields) -> None:
    r = session.get(Route, route_id)
    if not r:
        return
    for k, v in fields.items():
        if hasattr(r, k):
            setattr(r, k, v)
    session.commit()


def delete_route(session: Session, route_id: int) -> None:
    r = session.get(Route, route_id)
    if r:
        session.delete(r)
        session.commit()