from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.identity.model.user_session_orm import UserSessionORM


def add_user_session(db: Session, session: UserSessionORM) -> UserSessionORM:
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_session_by_token(db: Session, session_token: str) -> UserSessionORM | None:
    query = select(UserSessionORM).where(
        UserSessionORM.session_token == session_token
    )
    result = db.execute(query)
    return result.scalars().first()


def update_session_last_used(db: Session, session: UserSessionORM) -> UserSessionORM:
    session.last_used_at = datetime.now()
    db.commit()
    db.refresh(session)
    return session


def delete_session_by_token(db: Session, session_token: str) -> bool:
    query = delete(UserSessionORM).where(
        UserSessionORM.session_token == session_token
    )
    result = db.execute(query)
    db.commit()
    return result.rowcount > 0


def delete_session_by_id(db: Session, session_id: int) -> bool:
    query = delete(UserSessionORM).where(
        UserSessionORM.id == session_id
    )
    result = db.execute(query)
    db.commit()
    return result.rowcount > 0