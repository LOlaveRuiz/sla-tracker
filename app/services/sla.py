"""Reglas de SLA por prioridad, al estilo ITIL.

Cada prioridad define un tiempo máximo de primera respuesta y de resolución.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.models import Priority, Status, Ticket


@dataclass(frozen=True)
class SlaPolicy:
    response: timedelta
    resolution: timedelta


SLA_POLICIES: dict[Priority, SlaPolicy] = {
    Priority.P1: SlaPolicy(response=timedelta(minutes=15), resolution=timedelta(hours=4)),
    Priority.P2: SlaPolicy(response=timedelta(hours=1), resolution=timedelta(hours=8)),
    Priority.P3: SlaPolicy(response=timedelta(hours=4), resolution=timedelta(hours=24)),
    Priority.P4: SlaPolicy(response=timedelta(hours=8), resolution=timedelta(hours=72)),
}


def compute_due_dates(priority: Priority, created_at: datetime) -> tuple[datetime, datetime]:
    policy = SLA_POLICIES[priority]
    return created_at + policy.response, created_at + policy.resolution


def is_response_breached(ticket: Ticket, now: datetime) -> bool:
    reference = ticket.first_response_at or now
    return reference > ticket.response_due_at


def is_resolution_breached(ticket: Ticket, now: datetime) -> bool:
    reference = ticket.resolved_at or now
    return reference > ticket.resolution_due_at


def time_remaining(ticket: Ticket, now: datetime) -> timedelta | None:
    """Tiempo restante para resolver. None si el ticket ya está resuelto/cerrado."""
    if ticket.status in (Status.resolved, Status.closed):
        return None
    return ticket.resolution_due_at - now


# Transiciones de estado permitidas
ALLOWED_TRANSITIONS: dict[Status, set[Status]] = {
    Status.open: {Status.in_progress, Status.resolved},
    Status.in_progress: {Status.resolved, Status.open},
    Status.resolved: {Status.closed, Status.in_progress},  # reabrir
    Status.closed: set(),
}


def can_transition(current: Status, new: Status) -> bool:
    return new in ALLOWED_TRANSITIONS[current]
