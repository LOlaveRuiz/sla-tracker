from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import Priority, Role, Status, Ticket, User
from app.schemas import TicketAssign, TicketCreate, TicketOut, TicketStatusUpdate
from app.services import sla
from app.utils import utcnow

router = APIRouter(prefix="/tickets", tags=["tickets"])

STAFF = (Role.agent, Role.admin)


def to_out(ticket: Ticket) -> TicketOut:
    now = utcnow()
    remaining = sla.time_remaining(ticket, now)
    out = TicketOut.model_validate(ticket)
    out.response_breached = sla.is_response_breached(ticket, now)
    out.resolution_breached = sla.is_resolution_breached(ticket, now)
    out.minutes_remaining = int(remaining.total_seconds() // 60) if remaining is not None else None
    return out


def get_ticket_or_404(db: Session, ticket_id: int, user: User) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket no encontrado")
    # Un solicitante solo puede ver sus propios tickets
    if user.role == Role.requester and ticket.requester_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket no encontrado")
    return ticket


@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def create_ticket(data: TicketCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    now = utcnow()
    response_due, resolution_due = sla.compute_due_dates(data.priority, now)
    ticket = Ticket(
        **data.model_dump(),
        requester_id=user.id,
        created_at=now,
        response_due_at=response_due,
        resolution_due_at=resolution_due,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return to_out(ticket)


@router.get("", response_model=list[TicketOut])
def list_tickets(
    status_filter: Status | None = Query(None, alias="status"),
    priority: Priority | None = None,
    breached: bool | None = Query(None, description="Filtrar por SLA de resolución vencido"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Ticket)
    if user.role == Role.requester:
        query = query.filter(Ticket.requester_id == user.id)
    if status_filter:
        query = query.filter(Ticket.status == status_filter)
    if priority:
        query = query.filter(Ticket.priority == priority)

    tickets = [to_out(t) for t in query.order_by(Ticket.resolution_due_at).all()]
    if breached is not None:
        tickets = [t for t in tickets if t.resolution_breached == breached]
    return tickets[offset : offset + limit]


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(ticket_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return to_out(get_ticket_or_404(db, ticket_id, user))


@router.patch("/{ticket_id}/assign", response_model=TicketOut)
def assign_ticket(
    ticket_id: int,
    data: TicketAssign,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF)),
):
    ticket = get_ticket_or_404(db, ticket_id, user)
    assignee = db.get(User, data.assignee_id)
    if not assignee or assignee.role not in STAFF:
        raise HTTPException(status_code=422, detail="El asignado debe ser agente o admin")
    ticket.assignee_id = assignee.id
    db.commit()
    db.refresh(ticket)
    return to_out(ticket)


@router.patch("/{ticket_id}/status", response_model=TicketOut)
def update_status(
    ticket_id: int,
    data: TicketStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF)),
):
    ticket = get_ticket_or_404(db, ticket_id, user)
    if not sla.can_transition(ticket.status, data.status):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Transición no permitida: {ticket.status.value} -> {data.status.value}",
        )
    now = utcnow()
    # La primera acción de un agente cuenta como primera respuesta
    if ticket.first_response_at is None:
        ticket.first_response_at = now
    if data.status == Status.resolved:
        ticket.resolved_at = now
    elif data.status in (Status.open, Status.in_progress):
        ticket.resolved_at = None  # reapertura
    ticket.status = data.status
    db.commit()
    db.refresh(ticket)
    return to_out(ticket)
