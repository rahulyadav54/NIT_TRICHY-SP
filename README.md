# NIT Inventory — Institutional Resource & Inventory System

**NIT Tiruchirappalli** | v1.0

A full-stack procurement workflow, budget allocation, and asset tracking system built for academic departments and central administration.

## 🛠 Technology Stack

| Layer | Technology |
|-------|------------|
| **Frontend** | React 18 + TypeScript + Vite + Tailwind CSS |
| **Backend** | FastAPI + Python 3.12 + SQLAlchemy 2.0 (async) |
| **Database** | PostgreSQL 16 |
| **Authentication** | JWT in secure `HttpOnly`, `SameSite=Lax` cookies |
| **Containerization** | Docker & Docker Compose |

## 🚀 Quick Start (Windows)

Install and start Docker Desktop (WSL 2 backend enabled). Open PowerShell in the `SP` folder and run:

```bash
docker compose up --build
```

The Compose setup uses the included `backend/.env.example` with local demo credentials — no separate `.env` file is needed. The database is stored in a Docker volume, so data persists after stopping containers.

**Stop:** `Ctrl+C`, then `docker compose down`

**Fresh start (deletes database volume):** `docker compose down -v`, then `docker compose up --build`

### Services

| Service | Description | Port |
|---------|-------------|------|
| `nitinventory-db` | PostgreSQL database | `5432` |
| `nitinventory-backend` | FastAPI backend, runs `seed.py` on start | `8000` |
| `nitinventory-frontend` | React SPA dev server | `5174` |

Access the application at **http://localhost:5174/**.

Backend API documentation: **http://localhost:8000/docs**

The frontend proxy defaults to `localhost:8000` when running Vite directly outside Docker. PostgreSQL is available to other Compose services on the private Docker network and is not exposed on the Windows host port by default (avoids conflicts with an existing local PostgreSQL service).

## 🌱 Database Seeding

`seed.py` runs on every backend container start. By default it **preserves existing purchase requests** and only refreshes workflow definitions, master data, and demo users.

| Mode | Command | Behavior |
|------|---------|----------|
| **Preserve** (default) | `docker exec nitinventory-backend python seed.py` | Reseeds workflows/masters; skips truncating PRs, budgets, and related data if any PRs exist |
| **Full demo reset** | `docker exec nitinventory-backend env RESET_DEMO_DATA=true python seed.py` | Clears PRs, budgets, assets, and related tables, then reseeds 8 demo PRs and E2E budget files |

Set `RESET_DEMO_DATA=true` in `docker-compose.yml` only when you want a clean slate on every container restart (e.g. local E2E runs). Leaving it unset avoids purchase requests disappearing after restarts.

## 🔐 Demo Logins (Password: `password`)

| Email | Role | Scope |
|-------|------|-------|
| `admin@nitt.edu` | System Administrator | admin |
| `director@nitt.edu` | Director | apex_approver |
| `registrar@nitt.edu` | Registrar | apex_approver |
| `dean_pd@nitt.edu` | Dean P&D | dean_approver |
| `hod<dept>@nitt.edu` | Head of Department | hod |
| `faculty@nitt.edu` | Faculty | faculty |

Additional users (Deans, HODs, Faculty, Director/Registrar) are seeded from `Data_Of_Users/*.csv`.

## 📁 Project Structure

```
SP/
├── backend/                 # FastAPI application
│   ├── app/
│   │   ├── core/            # config, database, security, limiter, deps
│   │   ├── models/          # SQLAlchemy models
│   │   ├── routers/         # API route modules
│   │   ├── schemas/         # Pydantic schemas
│   │   ├── services/        # business logic services
│   │   ├── main.py          # FastAPI app entrypoint
│   │   └── seed_workflows.py
│   ├── alembic/             # DB migrations
│   ├── seed.py              # Database seeder
│   ├── requirements.txt     # Python dependencies
│   └── Dockerfile           # Backend container image
├── frontend/                # React + Vite application
│   ├── src/
│   │   ├── components/      # Reusable UI components
│   │   ├── pages/           # Page components
│   │   ├── services/        # API client
│   │   ├── context/         # React context (Auth)
│   │   ├── hooks/           # Custom hooks
│   │   ├── utils/           # Helper utilities
│   │   └── config/          # App configuration
│   ├── package.json         # Node dependencies
│   ├── vite.config.ts       # Vite config
│   ├── tailwind.config.js   # Tailwind config
│   └── Dockerfile           # Frontend container image
├── Data_Of_Users/           # Demo user CSV files
├── docker-compose.yml       # Multi-service orchestration
├── .env.example             # Backend environment template
└── README.md                # This file
```

## 📄 License

Internal project — NIT Tiruchirappalli.
