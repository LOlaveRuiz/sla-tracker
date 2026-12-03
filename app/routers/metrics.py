from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_roles
from app.models import Priority, Role, Status, Ticket
from app.schemas import MetricsOut, PriorityMetrics
from app.services import sla
from app.utils import utcnow

router = APIRouter(prefix="/metrics", tags=["metrics"])


def _pct(ok: int, total: int) -> float:
    return round(100 * ok / total, 2) if total else 100.0


@router.get("", response_model=MetricsOut, dependencies=[Depends(require_roles(Role.agent, Role.admin))])
def get_metrics(db: Session = Depends(get_db)):
    now = utcnow()
    tickets = db.query(Ticket).all()

    by_status = {s: 0 for s in Status}
    by_priority_total = {p: 0 for p in Priority}
    by_priority_breached = {p: 0 for p in Priority}
    resolution_hours: list[float] = []

    for t in tickets:
        by_status[t.status] += 1
        by_priority_total[t.priority] += 1
        if sla.is_resolution_breached(t, now):
            by_priority_breached[t.priority] += 1
        if t.resolved_at:
            resolution_hours.append((t.resolved_at - t.created_at).total_seconds() / 3600)

    total = len(tickets)
    breached = sum(by_priority_breached.values())

    return MetricsOut(
        total_tickets=total,
        by_status=by_status,
        by_priority={
            p: PriorityMetrics(
                total=by_priority_total[p],
                breached=by_priority_breached[p],
                compliance_pct=_pct(by_priority_total[p] - by_priority_breached[p], by_priority_total[p]),
            )
            for p in Priority
        },
        sla_compliance_pct=_pct(total - breached, total),
        mttr_hours=round(sum(resolution_hours) / len(resolution_hours), 2) if resolution_hours else None,
    )
