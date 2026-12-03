# SLA Tracker API

![CI](https://github.com/TU_USUARIO/sla-tracker/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Coverage](https://img.shields.io/badge/coverage-98%25-brightgreen)

Es una API REST para gestionar incidentes de soporte TI con **control de SLA por prioridad**, al estilo ITIL. Nació de mi experiencia en soporte L2 de sistemas críticos, donde lo que importa no es solo resolver un ticket sino resolverlo **a tiempo**.

## ¿Qué hace?

- **Tickets con prioridad P1–P4.** Al crear un ticket se calculan automáticamente los plazos de primera respuesta y de resolución.
- **Detección de SLA vencidos** en tiempo real, más los minutos restantes para cada ticket abierto.
- **Ciclo de vida con transiciones validadas:** `open → in_progress → resolved → closed`, con posibilidad de reapertura.
- **Roles** (`requester`, `agent`, `admin`) con autenticación JWT. Un solicitante solo ve sus propios tickets.
- **Métricas:** cumplimiento de SLA global y por prioridad, tickets por estado y MTTR (tiempo medio de resolución).

### Política de SLA

| Prioridad | Descripción | Primera respuesta | Resolución |
|---|---|---|---|
| P1 | Crítica: servicio caído | 15 min | 4 h |
| P2 | Alta: funcionalidad clave degradada | 1 h | 8 h |
| P3 | Media | 4 h | 24 h |
| P4 | Baja / consulta | 8 h | 72 h |

## Stack

**Python 3.12 · FastAPI · SQLAlchemy 2 · PostgreSQL · Pydantic v2 · JWT · pytest · Docker · GitHub Actions · Ruff**

## Arquitectura

```
app/
├── main.py            # App FastAPI y registro de routers
├── config.py          # Configuración por variables de entorno
├── database.py        # Engine y sesión SQLAlchemy
├── models.py          # Modelos ORM (User, Ticket) y enums
├── schemas.py         # Esquemas Pydantic de entrada/salida
├── security.py        # Hash de contraseñas y tokens JWT
├── deps.py            # Dependencias: usuario actual y control de roles
├── services/sla.py    # Reglas de negocio del SLA (lógica pura, testeable)
└── routers/           # Endpoints: auth, tickets, metrics
tests/                 # 47 tests: unitarios (SLA) + integración (API)
```

La lógica de SLA vive en `services/sla.py`, separada de los endpoints. Así se puede testear de forma unitaria sin base de datos ni HTTP.

## Cómo correrlo

### Con Docker (API + PostgreSQL)

```bash
docker compose up --build
```

La documentación interactiva (Swagger) queda en http://localhost:8000/docs

### En local (SQLite)

```bash
python -m venv .venv && source .venv/bin/activate   # En Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload
```

## Tests

```bash
pytest
```

- **47 tests**: unitarios para las reglas de SLA y transiciones, y de integración para todos los endpoints (auth, permisos, ciclo de vida, filtros, métricas).
- **~98 % de cobertura**. El CI falla si baja del 90 %.
- Cada push corre **lint + tests** en GitHub Actions.

## Ejemplo de uso

```bash
# 1. Registrar (el primer usuario queda como admin)
curl -X POST localhost:8000/auth/register -H "Content-Type: application/json" \
  -d '{"email":"admin@demo.cl","full_name":"Admin","password":"secret123"}'

# 2. Login
TOKEN=$(curl -s -X POST localhost:8000/auth/login \
  -d "username=admin@demo.cl&password=secret123" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 3. Crear un incidente crítico
curl -X POST localhost:8000/tickets -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title":"POS sin conexión en local 123","description":"El POS no conecta al servidor central","priority":"P1"}'

# 4. Ver tickets con SLA vencido y métricas
curl "localhost:8000/tickets?breached=true" -H "Authorization: Bearer $TOKEN"
curl localhost:8000/metrics -H "Authorization: Bearer $TOKEN"
```

## Endpoints

| Método | Ruta | Rol | Descripción |
|---|---|---|---|
| POST | `/auth/register` | público | Crear usuario |
| POST | `/auth/login` | público | Obtener token JWT |
| GET | `/auth/me` | cualquiera | Usuario actual |
| PATCH | `/auth/users/{id}/role` | admin | Cambiar rol |
| POST | `/tickets` | cualquiera | Crear ticket |
| GET | `/tickets` | cualquiera | Listar (filtros: `status`, `priority`, `breached`) |
| GET | `/tickets/{id}` | cualquiera* | Detalle |
| PATCH | `/tickets/{id}/assign` | agent/admin | Asignar |
| PATCH | `/tickets/{id}/status` | agent/admin | Cambiar estado |
| GET | `/metrics` | agent/admin | Métricas de SLA y MTTR |

\* Un solicitante solo accede a sus propios tickets.

## Próximos pasos

- [ ] Migraciones con Alembic
- [ ] Notificaciones cuando un ticket esté por vencer
- [ ] Horario hábil en el cálculo de SLA
- [ ] Dashboard en Vue.js + TypeScript

---

Autor: **Leonardo Olave**, [LinkedIn](https://www.linkedin.com/in/leonardo-olave-8025ba241)
