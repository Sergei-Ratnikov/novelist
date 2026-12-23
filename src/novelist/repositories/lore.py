from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.orm import Session
from novelist.db.models import LoreArticle


def list_articles(session: Session, category: str | None = None) -> list[LoreArticle]:
    stmt = select(LoreArticle).order_by(LoreArticle.category, LoreArticle.title)
    if category:
        stmt = stmt.where(LoreArticle.category == category)
    return list(session.scalars(stmt))


def list_categories(session: Session) -> list[str]:
    rows = session.scalars(
        select(LoreArticle.category).distinct().where(LoreArticle.category.is_not(None))
    ).all()
    return sorted(set(r for r in rows if r))


def get_article(session: Session, article_id: int) -> LoreArticle | None:
    return session.get(LoreArticle, article_id)


def create_article(
    session: Session,
    title: str,
    category: str | None = None,
    body_md: str = "",
) -> LoreArticle:
    a = LoreArticle(title=title, category=category, body_md=body_md)
    session.add(a)
    session.commit()
    session.refresh(a)
    return a


def update_article(session: Session, article_id: int, **fields) -> None:
    a = session.get(LoreArticle, article_id)
    if not a:
        return
    for k, v in fields.items():
        if hasattr(a, k):
            setattr(a, k, v)
    session.commit()


def delete_article(session: Session, article_id: int) -> None:
    a = session.get(LoreArticle, article_id)
    if a:
        session.delete(a)
        session.commit()


def find_duplicates(session: Session, title: str) -> list[LoreArticle]:
    return list(session.scalars(
        select(LoreArticle).where(LoreArticle.title == title)
    ))