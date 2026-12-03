import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Role, User

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture()
def db():
    Base.metadata.create_all(bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register_and_login(client, email: str, password: str = "secret123", name: str = "Test User") -> dict:
    client.post("/auth/register", json={"email": email, "full_name": name, "password": password})
    resp = client.post("/auth/login", data={"username": email, "password": password})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def set_role(db, email: str, role: Role) -> None:
    user = db.query(User).filter(User.email == email).first()
    user.role = role
    db.commit()


@pytest.fixture()
def admin_headers(client):
    # El primer usuario registrado queda como admin
    return register_and_login(client, "admin@example.com", name="Admin")


@pytest.fixture()
def agent_headers(client, db, admin_headers):
    headers = register_and_login(client, "agent@example.com", name="Agente")
    set_role(db, "agent@example.com", Role.agent)
    return headers


@pytest.fixture()
def requester_headers(client, admin_headers):
    return register_and_login(client, "user@example.com", name="Usuario")


@pytest.fixture()
def ticket_payload():
    return {
        "title": "POS sin conexión en local 123",
        "description": "El POS no se conecta al servidor central desde las 09:00.",
        "priority": "P1",
    }
