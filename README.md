# MyStuff SaaS

A multi-tenant SaaS backend built with **Django, Django REST Framework, PostgreSQL, and Docker Compose**. MyStuff supports multiple organizations, with membership-based roles and organization-scoped access control.

The project focuses on backend fundamentals such as relational data modeling, authorization, database integrity, and automated testing. It can be demoed interactively through **Swagger UI at [`/docs/`](http://127.0.0.1:8000/docs/)**.

> **Authorship note:** this project was started and designed by me. Part of the API layer was later added with an AI coding assistant (Claude Code). See [Project History & Contributions](#project-history--contributions) for exactly what was written by me and what was added with AI assistance.

## Tech Stack

- **Language:** Python
- **Backend:** Django
- **API:** Django REST Framework, token authentication
- **API docs / demo UI:** drf-spectacular (OpenAPI 3, Swagger UI, ReDoc)
- **Database:** PostgreSQL 17
- **Database environment:** Docker Compose
- **Database driver:** Psycopg 3
- **Testing:** Django TestCase / DRF APITestCase

## Core Features

### Custom User Model

- Custom Django user model with username, email, first name, and last name.
- Password hashing through Django's password-management utilities.
- Unique username and email fields.

### Organization Management

- Organization model for representing separate tenants.
- Organization-scoped memberships, allowing a user to belong to different organizations.
- Membership relationships between users and organizations.

### Role-Based Memberships

Membership roles: `OWNER`, `ADMIN`, `MANAGER`, `MEMBER`

Membership statuses: `INVITED`, `ACTIVE`, `REMOVED`

The membership service implements invitation rules, including role-based restrictions and re-invitation of removed members.

### Database Integrity

- Unique constraint preventing duplicate membership records for the same user and organization.
- Database check constraints restricting membership roles and statuses to supported values.
- Foreign keys enforcing relationships between users, organizations, and inviters.
- Protected deletion behavior for related user and organization records.

### REST API and interactive docs *(added with AI assistance)*

- Token-authenticated REST API for auth, organizations, members, invitations, and projects.
- Full invitation lifecycle: invite → accept / decline → change role → remove / leave.
- Organization-scoped **Project** CRUD.
- Tenant isolation: non-members get `404` (not `403`), so other tenants can't discover an organization exists.
- Role hierarchy rules: ADMINs can only manage MANAGERs/MEMBERs, and an organization must always keep at least one active OWNER.
- `seed_demo` management command that creates a ready-made demo dataset.

### Permission matrix

| Action | OWNER | ADMIN | MANAGER | MEMBER |
|---|:-:|:-:|:-:|:-:|
| View organization, members, projects | ✅ | ✅ | ✅ | ✅ |
| Create / edit projects | ✅ | ✅ | ✅ | ❌ |
| Delete projects | ✅ | ✅ | ❌ | ❌ |
| Rename organization | ✅ | ✅ | ❌ | ❌ |
| Invite / manage members | ✅ | ✅ (MANAGER/MEMBER only) | ❌ | ❌ |
| Delete organization | ✅ | ❌ | ❌ | ❌ |
| Leave organization | ✅ (unless last owner) | ✅ | ✅ | ✅ |

The rules live in one place: `ROLE_PERMISSIONS` in [memberships/services.py](memberships/services.py).

## API Endpoints

All endpoints are under `/api/` and need `Authorization: Bearer <token>`, except register and login.

| Method | Path | Description |
|---|---|---|
| POST | `/api/auth/register/` | Create an account, returns a token |
| POST | `/api/auth/login/` | Log in, returns a token |
| POST | `/api/auth/logout/` | Revoke the current token |
| GET | `/api/auth/me/` | Current user and active memberships |
| GET, POST | `/api/organizations/` | List my organizations / create one (creator becomes OWNER) |
| GET, PATCH, DELETE | `/api/organizations/{id}/` | View / rename / delete an organization |
| GET, POST | `/api/organizations/{id}/members/` | List members (`?status=`) / invite by username or email |
| GET, PATCH, DELETE | `/api/organizations/{id}/members/{membership_id}/` | View / change role / remove or leave |
| GET | `/api/invitations/` | My pending invitations |
| POST | `/api/invitations/{id}/accept/` | Accept an invitation |
| POST | `/api/invitations/{id}/decline/` | Decline an invitation |
| GET, POST | `/api/organizations/{id}/projects/` | List / create projects |
| GET, PATCH, DELETE | `/api/organizations/{id}/projects/{project_id}/` | View / update / delete a project |

Other URLs: `/docs/` (Swagger UI), `/redoc/` (ReDoc), `/api/schema/` (OpenAPI schema), `/admin/` (Django admin).

Error responses use DRF's format, `{"detail": "..."}`. Business-rule failures also include a `code` (`forbidden`, `conflict`, `invalid_role`, `not_found`) and map to `403`, `409`, `400` and `404`.

## Architecture

| App | Responsibility |
|---|---|
| `accounts` | Custom user model, token auth, register/login/logout/me endpoints |
| `organizations` | Organization model and endpoints, `seed_demo` command |
| `memberships` | Membership model, role permissions, invitation and membership services, members/invitations endpoints |
| `projects` | Organization-scoped Project model and endpoints |
| `api` | API URL routing and end-to-end API tests |
| `config` | Django settings, root URLs, Swagger/ReDoc routes |

Business rules live in the **service layer** ([memberships/services.py](memberships/services.py)). Views stay thin: they validate input, call a service, and translate the result into an HTTP response. The `OrganizationPermission` class ([memberships/permissions.py](memberships/permissions.py)) applies tenant isolation and role checks to every `/organizations/{id}/...` route.

## Getting Started

### Prerequisites

- Python 3.12+ (developed on 3.13)
- Docker Desktop with Docker Compose
- Git

### 1. Clone the repository

```bash
git clone https://github.com/monishsaii/MyStuff-SaaS.git
cd MyStuff-SaaS
```

### 2. Create and activate a virtual environment

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` and fill in the values:

```dotenv
DJANGO_SECRET_KEY=change-me
DB_ENGINE=django.db.backends.postgresql
DB_NAME=mystuff
DB_USER=mystuff
DB_PASSWORD=change-me
DB_HOST=localhost
DB_PORT=5432

POSTGRES_DB=mystuff
POSTGRES_USER=mystuff
POSTGRES_PASSWORD=change-me
```

The `DB_*` values must match the `POSTGRES_*` values that Docker Compose uses. Keep `.env` out of version control.

### 5. Start PostgreSQL

```powershell
docker compose up -d db
```

### 6. Apply migrations

```powershell
python manage.py migrate
```

### 7. Load demo data and run the server

```powershell
python manage.py seed_demo
python manage.py runserver
```

Open **http://127.0.0.1:8000/docs/**.

### 8. Run tests

```powershell
python manage.py test
```

## Demo Walkthrough (Swagger UI)

`seed_demo` creates the following data. The password for every user is `demo-pass-123`.

| User | Acme Corp | Globex |
|---|---|---|
| alice | OWNER | — |
| bob | ADMIN | — |
| carol | MANAGER | — |
| dave | MEMBER | — |
| frank | *invited* (MEMBER) | — |
| eve | — | OWNER |

The command also prints an API token for each user. To act as a user, click **Authorize** in Swagger and paste their token, with no prefix. You can also get a token from `POST /api/auth/login/`.

1. **Log in as alice.** `GET /api/organizations/` shows Acme Corp with `my_role: OWNER`. `GET .../projects/` lists Acme's projects.
2. **Tenant isolation.** Authorize as **eve** and call `GET /api/organizations/{acme_id}/projects/`. It returns `404`, because Acme's existence isn't revealed to her.
3. **Invitation flow.** Authorize as **frank** and call `GET /api/invitations/`, then `POST /api/invitations/{id}/accept/`. Frank can now list Acme's projects.
4. **Role limits.** Authorize as **carol** (MANAGER). `POST .../projects/` succeeds, but `DELETE .../projects/{id}/` returns `403`.
5. **Admin hierarchy.** Authorize as **bob** (ADMIN). Inviting someone as `ADMIN` returns `403`, and inviting as `MEMBER` returns `201`.
6. **Last-owner protection.** Authorize as **alice** and `DELETE` her own membership. It returns `409`, because an organization must keep an owner.

Run `python manage.py seed_demo --reset` to start the demo over.

## Design Decisions

### Organization-scoped membership

A user's role belongs to their membership in a specific organization rather than being a single global role. This allows the same user to have different access levels across organizations.

### Database constraints as a second layer of protection

Application-level checks implement business rules, while database constraints protect membership uniqueness and valid role/status values.

### Invitation lifecycle

Membership records use explicit statuses to represent invitations, active membership, and removal. Re-inviting a removed member reuses the existing membership record rather than creating a duplicate. Accepting an invitation keeps the original `joined_at` when a former member re-joins.

### 404 for other tenants

Requests to an organization the caller doesn't belong to return `404` instead of `403`, so organization IDs can't be probed.

## Automated Tests

| Suite | Tests | Covers |
|---|---|---|
| [memberships/tests.py](memberships/tests.py) | 21 | Invitation permissions, membership status, re-invitation, duplicate invitations, organization isolation |
| [memberships/test_services.py](memberships/test_services.py) | 21 | Accept/decline, role changes, removal/leave, role hierarchy, last-owner protection |
| [api/tests.py](api/tests.py) | 26 | End-to-end HTTP tests: auth, tenant isolation, invite → accept flow, project permissions by role |

## Project History & Contributions

To be transparent about authorship, the work is split into two parts.

### Written by me (initial commit `0bdc914`)

- Project setup: Django project, apps layout, PostgreSQL via Docker Compose, environment-based settings.
- Custom `User` model and `UserManager` in `accounts`.
- `Organization` model.
- `Membership` model with roles, statuses, the unique user/organization constraint, role/status check constraints, and protected foreign keys.
- Membership service functions `get_active_membership`, `has_permission` and `invite_member`, including the invitation rules (ADMIN can't invite OWNER/ADMIN, re-inviting removed members, rejecting duplicates).
- The original 21-test membership suite in `memberships/tests.py`.
- The original README and design decisions.

### Added later with AI assistance (Claude Code)

- **API layer:** Django REST Framework, token auth (`Bearer` keyword), and all serializers, views and URL routing under `/api/`.
- **Interactive docs:** drf-spectacular with Swagger UI at `/docs/` and ReDoc at `/redoc/`.
- **Fixes to my user manager:** switched to `BaseUserManager` (login was failing without `get_by_natural_key`), fixed `create_superuser` not passing the password, added `REQUIRED_FIELDS`.
- **Settings:** renamed DB env vars to `DB_*` (avoids clashing with OS variables like `USER`), env-driven `DEBUG` and `ALLOWED_HOSTS`, `.env.example`.
- **Service layer extensions:** `has_permission` refactored to a `ROLE_PERMISSIONS` table with the same behaviour for my existing actions. Added `accept_invitation`, `decline_invitation`, `change_role`, `remove_member`, `create_organization` and `delete_organization`. Added transaction handling for concurrent invites.
- **`OrganizationPermission`** DRF permission class (tenant isolation and role checks).
- **`projects` app** (Project model, CRUD endpoints).
- **`seed_demo`** management command.
- **Admin registrations** for all models.
- **New tests:** `memberships/test_services.py` and `api/tests.py`.
- The README sections covering the above (API, permissions, demo walkthrough, this history).

My original membership tests were left unchanged and still pass.

## Current Scope and Limitations

MyStuff is an ongoing backend learning and portfolio project.

- Invitations are accepted in-app by the invited user. Invitation emails and token links are not implemented.
- No pagination, rate limiting, or production deployment configuration yet.
- No frontend besides the generated Swagger UI / ReDoc docs.

## Future Improvements

- Email-based invitations with expiring tokens.
- Pagination and filtering on list endpoints.
- Production configuration: deployment, logging, and security hardening.
- CI pipeline running the test suite against PostgreSQL.
