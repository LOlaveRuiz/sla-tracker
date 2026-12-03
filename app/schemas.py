from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import Priority, Role, Status


# ---------- Usuarios / Auth ----------
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: Role


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RoleUpdate(BaseModel):
    role: Role


# ---------- Tickets ----------
class TicketCreate(BaseModel):
    title: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10)
    priority: Priority


class TicketStatusUpdate(BaseModel):
    status: Status


class TicketAssign(BaseModel):
    assignee_id: int


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    priority: Priority
    status: Status
    requester_id: int
    assignee_id: int | None
    created_at: datetime
    first_response_at: datetime | None
    resolved_at: datetime | None
    response_due_at: datetime
    resolution_due_at: datetime
    response_breached: bool = False
    resolution_breached: bool = False
    minutes_remaining: int | None = None


# ---------- Métricas ----------
class PriorityMetrics(BaseModel):
    total: int
    breached: int
    compliance_pct: float


class MetricsOut(BaseModel):
    total_tickets: int
    by_status: dict[Status, int]
    by_priority: dict[Priority, PriorityMetrics]
    sla_compliance_pct: float
    mttr_hours: float | None = Field(description="Tiempo medio de resolución (horas)")
