from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class ValidationError(Exception):
    pass


class ResourceNotFoundError(LookupError):
    pass


class StateTransitionError(Exception):
    pass


def validate_content(content: str):
    if not content or not content.strip():
        raise ValidationError("Notification content is required.")


def validate_recipient(recipient: str):
    if not recipient or not recipient.strip():
        raise ValidationError("Recipient is required.")


def validate_timezone(timezone_name: str | None):
    if timezone_name is None or not timezone_name.strip():
        return

    try:
        ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise ValidationError("Provided timezone is invalid.") from exc


def convert_to_utc(scheduled_at: datetime, timezone_name: str | None = None) -> datetime:
    if scheduled_at.tzinfo is None:
        if not timezone_name or not timezone_name.strip():
            raise ValidationError("Timezone is required for naive scheduled datetime.")

        zone = ZoneInfo(timezone_name)
        local_dt = scheduled_at.replace(tzinfo=zone)
        return local_dt.astimezone(timezone.utc)

    return scheduled_at.astimezone(timezone.utc)


def validate_scheduled_at(scheduled_at: datetime, timezone_name: str | None = None):
    scheduled_at_utc = convert_to_utc(scheduled_at, timezone_name)
    if scheduled_at_utc <= datetime.now(timezone.utc):
        raise ValidationError("Scheduled datetime must be in the future.")
