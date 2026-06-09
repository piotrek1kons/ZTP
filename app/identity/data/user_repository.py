from sqlalchemy import select
from sqlalchemy.orm import Session

from app.identity.model.user_orm import UserORM


def get_user_by_email(db: Session, email: str) -> UserORM | None:
    query = select(UserORM).where(UserORM.email == email)
    result = db.execute(query)
    return result.scalars().first()


def get_user_by_id(db: Session, user_id: int) -> UserORM | None:
    query = select(UserORM).where(UserORM.id == user_id)
    result = db.execute(query)
    return result.scalars().first()


def add_user(db: Session, user: UserORM) -> UserORM:
    db.add(user)
    db.commit()
    db.refresh(user)
    return user