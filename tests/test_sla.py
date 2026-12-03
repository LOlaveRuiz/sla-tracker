"""Tests unitarios de las reglas de SLA (sin base de datos)."""

from datetime import datetime, timedelta

import pytest

from app.models import Priority, Status, Ticket
from app.services import sla

T0 = datetime(2026, 1, 1, 9, 0, 0)


def make_ticket(priority=Priority.P1, **kwargs) -> Ticket:
    response_due, resolution_due = sla.compute_due_dates(priority, T0)
    defaults = dict(
        priority=priority,
        status=Status.open,
        created_at=T0,
        response_due_at=response_due,
        resolution_due_at=resolution_due,
        first_response_at=None,
        resolved_at=None,
    )
    defaults.update(kwargs)
    return Ticket(**defaults)


@pytest.mark.parametrize(
    ("priority", "response", "resolution"),
    [
        (Priority.P1, timedelta(minutes=15), timedelta(hours=4)),
        (Priority.P2, timedelta(hours=1), timedelta(hours=8)),
        (Priority.P3, timedelta(hours=4), timedelta(hours=24)),
        (Priority.P4, timedelta(hours=8), timedelta(hours=72)),
    ],
)
def test_due_dates_by_priority(priority, response, resolution):
    response_due, resolution_due = sla.compute_due_dates(priority, T0)
    assert response_due == T0 + response
    assert resolution_due == T0 + resolution


def test_response_not_breached_within_window():
    ticket = make_ticket()
    assert not sla.is_response_breached(ticket, T0 + timedelta(minutes=10))


def test_response_breached_after_window_without_answer():
    ticket = make_ticket()
    assert sla.is_response_breached(ticket, T0 + timedelta(minutes=16))


def test_response_uses_first_response_time_when_present():
    ticket = make_ticket(first_response_at=T0 + timedelta(minutes=5))
    # Aunque "ahora" sea mucho después, la respuesta se dio a tiempo
    assert not sla.is_response_breached(ticket, T0 + timedelta(days=1))


def test_resolution_breached_when_resolved_late():
    ticket = make_ticket(status=Status.resolved, resolved_at=T0 + timedelta(hours=5))
    assert sla.is_resolution_breached(ticket, T0 + timedelta(hours=6))


def test_resolution_ok_when_resolved_on_time():
    ticket = make_ticket(status=Status.resolved, resolved_at=T0 + timedelta(hours=3))
    assert not sla.is_resolution_breached(ticket, T0 + timedelta(days=2))


def test_time_remaining_for_open_ticket():
    ticket = make_ticket()
    assert sla.time_remaining(ticket, T0 + timedelta(hours=1)) == timedelta(hours=3)


def test_time_remaining_is_none_for_resolved_ticket():
    ticket = make_ticket(status=Status.resolved, resolved_at=T0)
    assert sla.time_remaining(ticket, T0) is None


@pytest.mark.parametrize(
    ("current", "new", "allowed"),
    [
        (Status.open, Status.in_progress, True),
        (Status.open, Status.resolved, True),
        (Status.open, Status.closed, False),
        (Status.in_progress, Status.resolved, True),
        (Status.resolved, Status.closed, True),
        (Status.resolved, Status.in_progress, True),
        (Status.closed, Status.open, False),
    ],
)
def test_status_transitions(current, new, allowed):
    assert sla.can_transition(current, new) is allowed
