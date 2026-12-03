from tests.conftest import register_and_login


def test_first_user_is_admin(client):
    resp = client.post(
        "/auth/register",
        json={"email": "first@example.com", "full_name": "Primero", "password": "secret123"},
    )
    assert resp.status_code == 201
    assert resp.json()["role"] == "admin"


def test_second_user_is_requester(client, admin_headers):
    resp = client.post(
        "/auth/register",
        json={"email": "second@example.com", "full_name": "Segundo", "password": "secret123"},
    )
    assert resp.json()["role"] == "requester"


def test_duplicate_email_returns_409(client, admin_headers):
    resp = client.post(
        "/auth/register",
        json={"email": "admin@example.com", "full_name": "Otro", "password": "secret123"},
    )
    assert resp.status_code == 409


def test_short_password_is_rejected(client):
    resp = client.post("/auth/register", json={"email": "a@example.com", "full_name": "A B", "password": "123"})
    assert resp.status_code == 422


def test_login_with_wrong_password(client, admin_headers):
    resp = client.post("/auth/login", data={"username": "admin@example.com", "password": "wrong-pass"})
    assert resp.status_code == 401


def test_me_requires_token(client):
    assert client.get("/auth/me").status_code == 401


def test_me_with_invalid_token(client):
    assert client.get("/auth/me", headers={"Authorization": "Bearer invalid"}).status_code == 401


def test_me_returns_current_user(client):
    headers = register_and_login(client, "me@example.com", name="Leonardo")
    resp = client.get("/auth/me", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["email"] == "me@example.com"


def test_admin_can_change_role(client, admin_headers, requester_headers):
    user_id = client.get("/auth/me", headers=requester_headers).json()["id"]
    resp = client.patch(f"/auth/users/{user_id}/role", json={"role": "agent"}, headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["role"] == "agent"


def test_requester_cannot_change_role(client, requester_headers):
    resp = client.patch("/auth/users/1/role", json={"role": "admin"}, headers=requester_headers)
    assert resp.status_code == 403


def test_change_role_unknown_user(client, admin_headers):
    resp = client.patch("/auth/users/999/role", json={"role": "agent"}, headers=admin_headers)
    assert resp.status_code == 404
