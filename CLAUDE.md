# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

**Run the development server:**
```bash
uvicorn main:app --reload --port 8000
```

**Run with Docker:**
```bash
docker build -t collection-api .
docker run -p 8000:8000 -e DATABASE_URL=<url> collection-api
```

**Initialize the database (MS SQL Server local only):**
```bash
python init_db.py
```

**Seed the default admin user:**
```bash
python seed_admin.py
```

**Interactive API docs:** `http://localhost:8000/docs`

## Architecture

This is a FastAPI backend for a loan collection ERP. There are no tests.

### File roles

- `main.py` — all route definitions; thin layer that calls into `crud.py`
- `crud.py` — all database logic; the only place that touches the ORM session
- `models.py` — SQLAlchemy ORM models mapping to DB tables
- `schemas.py` — Pydantic models for request validation and response serialization
- `database.py` — engine/session setup; reads `DATABASE_URL` env var

### Database

Defaults to MS SQL Server via ODBC (`mssql+pyodbc`) when `DATABASE_URL` is not set. Set `DATABASE_URL` to a `postgresql://` connection string for Postgres (the `postgres://` prefix is normalized automatically). `init_db.py` is MS SQL Server-specific and creates the database + tables; for PostgreSQL, use `models.Base.metadata.create_all(bind=engine)` directly.

### Domain model

Three core entities with a fixed relationship chain: **PartyDetails → LoanDetails → CollectionDetails**.

- A `PartyDetails` record represents a borrower. `Balance` and `LastPayment` are denormalized fields kept in sync by `crud.py` whenever a `CollectionDetails` record is created, updated, or deleted.
- A `LoanDetails` record belongs to one party. `InstallPeriod` is `"day"`, `"week"`, or `"month"`.
- A `CollectionDetails` record is a payment against a loan. Creating/updating/deleting one also adjusts the parent party's `Balance`.

### List endpoints vs detail endpoints

List endpoints (`GET /api/loans`, `GET /api/collections`) return enriched list schemas (`LoanListItem`, `CollectionListItem`) that include denormalized fields like `PartyName` and `LoanAmount` via joined queries in `crud.py`. Detail endpoints return the raw ORM-backed schemas.

### Auth

Two separate auth paths:
- **Staff**: `POST /api/auth/login` checks `Username`/`Password` against `Login.PasswordHash` (PBKDF2-hashed via `security.py`, with a legacy plain-text fallback for pre-hashing rows). No token — the frontend just receives the user record.
- **Customer (party) self-service**: staff set/reset a party's login PIN via `PUT /api/parties/{id}/pin` (4-6 digits, PBKDF2-hashed into `PartyDetails.PinHash`). The party then logs in themselves with `POST /api/customer-auth/login` (phone + PIN; failed attempts lock the party out for 15 min after 5 tries — see `crud.authenticate_party`), which issues a signed JWT (`security.create_customer_token`, needs `JWT_SECRET`) scoped to that `PartyId`. They can change their own PIN via `POST /api/customer/change-pin`. All `GET /api/customer/*` and `/api/customer/change-pin` routes require that bearer token via the `get_current_party_id` dependency and only ever act on the token's own `PartyId` — the party can never touch another party's data by ID. (An earlier OTP-via-SMS design was dropped since SMS delivery required DLT telecom registration.)

### File storage

`storage.py` uploads party profile photos/documents to Supabase Storage (needs `SUPABASE_URL` / `SUPABASE_SERVICE_KEY` / `SUPABASE_STORAGE_BUCKET`) via `/api/parties/{id}/photo` and `/api/parties/{id}/documents`.

### CORS

Configured to allow only `http://localhost:3000` (the React frontend). Update `allow_origins` in `main.py` when deploying.
