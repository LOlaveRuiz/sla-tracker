from datetime import timedelta

from app.models import Ticket


def create_ticket(client, headers, payload):
    resp = client.post("/tickets", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_create_ticket_sets_sla_dates(client, requester_headers, ticket_payload):
    ticket = create_ticket(client, requester_headers, ticket_payload)
    assert ticket["status"] == "open"
    assert ticket["response_breached"] is False
    assert ticket["resolution_breached"] is False
    # P1 = 4 horas para resolver
    assert 238 <= ticket["minutes_remaining"] <= 240


def test_create_ticket_requires_auth(client, ticket_payload):
    assert client.post("/tickets", json=ticket_payload).status_code == 401


def test_create_ticket_validates_payload(client, requester_headers):
    bad = {"title": "x", "description": "corto", "priority": "P9"}
    resp = client.post("/tickets", json=bad, headers=requester_headers)
    assert resp.status_code == 422


def test_requester_only_sees_own_tickets(client, requester_headers, agent_headers, ticket_payload):
    create_ticket(client, requester_headers, ticket_payload)
    create_ticket(client, agent_headers, ticket_payload)

    assert len(client.get("/tickets", headers=requester_headers).json()) == 1
    assert len(client.get("/tickets", headers=agent_headers).json()) == 2


def test_requester_cannot_read_others_ticket(client, requester_headers, agent_headers, ticket_payload):
    ticket = create_ticket(client, agent_headers, ticket_payload)
    assert client.get(f"/tickets/{ticket['id']}", headers=requester_headers).status_code == 404


def test_get_unknown_ticket_returns_404(client, agent_headers):
    assert client.get("/tickets/999", headers=agent_headers).status_code == 404


def test_filter_by_priority_and_status(client, agent_headers, ticket_payload):
    create_ticket(client, agent_headers, ticket_payload)
    create_ticket(client, agent_headers, {**ticket_payload, "priority": "P3"})

    p3 = client.get("/tickets", params={"priority": "P3"}, headers=agent_headers).json()
    assert len(p3) == 1 and p3[0]["priority"] == "P3"

    open_tickets = client.get("/tickets", params={"status": "open"}, headers=agent_headers).json()
    assert len(open_tickets) == 2


def test_list_is_ordered_by_resolution_deadline(client, agent_headers, ticket_payload):
    create_ticket(client, agent_headers, {**ticket_payload, "priority": "P4"})
    create_ticket(client, agent_headers, {**ticket_payload, "priority": "P1"})
    tickets = client.get("/tickets", headers=agent_headers).json()
    assert [t["priority"] for t in tickets] == ["P1", "P4"]


def test_requester_cannot_change_status(client, requester_headers, ticket_payload):
    ticket = create_ticket(client, requester_headers, ticket_payload)
    resp = client.patch(f"/tickets/{ticket['id']}/status", json={"status": "resolved"}, headers=requester_headers)
    assert resp.status_code == 403


def test_full_lifecycle(client, requester_headers, agent_headers, ticket_payload):
    ticket = create_ticket(client, requester_headers, ticket_payload)
    tid = ticket["id"]

    resp = client.patch(f"/tickets/{tid}/status", json={"status": "in_progress"}, headers=agent_headers)
    assert resp.status_code == 200
    assert resp.json()["first_response_at"] is not None

    resp = client.patch(f"/tickets/{tid}/status", json={"status": "resolved"}, headers=agent_headers)
    body = resp.json()
    assert body["status"] == "resolved"
    assert body["resolved_at"] is not None
    assert body["minutes_remaining"] is None

    resp = client.patch(f"/tickets/{tid}/status", json={"status": "closed"}, headers=agent_headers)
    assert resp.json()["status"] == "closed"


def test_invalid_transition_returns_409(client, agent_headers, ticket_payload):
    ticket = create_ticket(client, agent_headers, ticket_payload)
    resp = client.patch(f"/tickets/{ticket['id']}/status", json={"status": "closed"}, headers=agent_headers)
    assert resp.status_code == 409


def test_reopen_clears_resolved_at(client, agent_headers, ticket_payload):
    tid = create_ticket(client, agent_headers, ticket_payload)["id"]
    client.patch(f"/tickets/{tid}/status", json={"status": "resolved"}, headers=agent_headers)
    resp = client.patch(f"/tickets/{tid}/status", json={"status": "in_progress"}, headers=agent_headers)
    assert resp.json()["resolved_at"] is None


def test_assign_to_agent(client, db, agent_headers, ticket_payload):
    tid = create_ticket(client, agent_headers, ticket_payload)["id"]
    agent_id = client.get("/auth/me", headers=agent_headers).json()["id"]
    resp = client.patch(f"/tickets/{tid}/assign", json={"assignee_id": agent_id}, headers=agent_headers)
    assert resp.status_code == 200
    assert resp.json()["assignee_id"] == agent_id


def test_cannot_assign_to_requester(client, requester_headers, agent_headers, ticket_payload):
    tid = create_ticket(client, agent_headers, ticket_payload)["id"]
    requester_id = client.get("/auth/me", headers=requester_headers).json()["id"]
    resp = client.patch(f"/tickets/{tid}/assign", json={"assignee_id": requester_id}, headers=agent_headers)
    assert resp.status_code == 422


def test_breached_filter_and_metrics(client, db, agent_headers, ticket_payload):
    t1 = create_ticket(client, agent_headers, ticket_payload)["id"]
    create_ticket(client, agent_headers, {**ticket_payload, "priority": "P4"})

    # Simulamos que el ticket P1 se creó hace 5 horas (SLA de 4h vencido)
    ticket = db.get(Ticket, t1)
    ticket.created_at -= timedelta(hours=5)
    ticket.response_due_at -= timedelta(hours=5)
    ticket.resolution_due_at -= timedelta(hours=5)
    db.commit()

    breached = client.get("/tickets", params={"breached": True}, headers=agent_headers).json()
    assert [t["id"] for t in breached] == [t1]

    metrics = client.get("/metrics", headers=agent_headers).json()
    assert metrics["total_tickets"] == 2
    assert metrics["sla_compliance_pct"] == 50.0
    assert metrics["by_priority"]["P1"]["breached"] == 1
    assert metrics["by_status"]["open"] == 2
    assert metrics["mttr_hours"] is None


def test_mttr_is_computed(client, agent_headers, ticket_payload):
    tid = create_ticket(client, agent_headers, ticket_payload)["id"]
    client.patch(f"/tickets/{tid}/status", json={"status": "resolved"}, headers=agent_headers)
    metrics = client.get("/metrics", headers=agent_headers).json()
    assert metrics["mttr_hours"] is not None
    assert metrics["sla_compliance_pct"] == 100.0


def test_metrics_forbidden_for_requester(client, requester_headers):
    assert client.get("/metrics", headers=requester_headers).status_code == 403


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
