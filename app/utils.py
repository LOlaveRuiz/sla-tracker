from datetime import UTC, datetime


def utcnow() -> datetime:
    """Fecha/hora actual en UTC sin tzinfo (formato que guarda la BD)."""
    return datetime.now(UTC).replace(tzinfo=None)
