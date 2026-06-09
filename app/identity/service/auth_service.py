# app/identity/service/auth_service.py
import secrets
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.identity.data.user_repository import (
    add_user,
    get_user_by_email,
    get_user_by_id,
)
from app.identity.data.user_session_repository import (
    add_user_session,
    delete_session_by_id,
    delete_session_by_token,
    get_session_by_token,
    update_session_last_used,
)
from app.identity.model.user_orm import UserORM
from app.identity.model.user_session_orm import UserSessionORM
from app.identity.service.auth_exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
)
from app.identity.service.auth_validators import (
    validate_name,
    validate_password_strength,
)
from app.identity.service.password_hasher import hash_password, verify_password


SESSION_MAX_AGE_SECONDS = 900


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def is_session_expired(last_used_at: datetime) -> bool:
    return datetime.now() - last_used_at > timedelta(seconds=SESSION_MAX_AGE_SECONDS)


def register_user(
    db: Session,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
) -> UserORM:
    existing_user = get_user_by_email(db, email)
    if existing_user is not None:
        raise ConflictError("Konto z takim adresem email już istnieje.")

    validate_password_strength(password)
    validate_name(first_name, "Imię")
    validate_name(last_name, "Nazwisko")

    user = UserORM(
        email=email,
        password_hash=hash_password(password),
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        is_active=True,
    )

    return add_user(db, user)


def login_user(db: Session, email: str, password: str) -> tuple[UserORM, str]:
    user = get_user_by_email(db, email)

    if user is None:
        raise AuthenticationError("Niepoprawny email lub hasło.")

    if not user.is_active:
        raise AuthorizationError("Konto użytkownika jest nieaktywne.")

    if not verify_password(password, user.password_hash):
        raise AuthenticationError("Niepoprawny email lub hasło.")

    session_token = generate_session_token()

    session = UserSessionORM(
        user_id=user.id,
        session_token=session_token,
    )
    add_user_session(db, session)

    return user, session_token


def get_current_user(db: Session, session_token: str) -> UserORM:
    session = get_session_by_token(db, session_token)
    if session is None:
        raise AuthorizationError("Brak aktywnej sesji.")

    if is_session_expired(session.last_used_at):
        delete_session_by_id(db, session.id)
        raise AuthorizationError("Sesja wygasła.")

    user = get_user_by_id(db, session.user_id)
    if user is None:
        delete_session_by_id(db, session.id)
        raise AuthorizationError("Użytkownik przypisany do sesji nie istnieje.")

    if not user.is_active:
        delete_session_by_id(db, session.id)
        raise AuthorizationError("Konto użytkownika jest nieaktywne.")

    update_session_last_used(db, session)
    return user


def logout_user(db: Session, session_token: str) -> bool:
    return delete_session_by_token(db, session_token)