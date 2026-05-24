# Breathe ESG

Emissions data ingestion and analyst review tool. Built for the Breathe ESG intern assignment.

**Live app:** https://breathe-esg-u3cq.onrender.com  
**API:** https://breathe-esg-api-56aw.onrender.com/api  
**Login:** `analyst / demo1234` or `admin / demo1234`

---

## What it does

Enterprise clients have emissions data scattered across three systems that don't talk to each other — SAP for fuel and procurement, utility portals for electricity bills, and Concur/Navan for travel. This tool ingests all three, normalizes them into comparable CO₂e figures, and gives analysts a place to review and sign off before data goes to auditors.

The hard part isn't the carbon math. It's that every client's data is shaped differently, uses different units, has gaps, and comes with zero guarantee of cleanliness. The parsers here are built around what these files actually look like, not idealized versions.

---

## Stack

- **Backend:** Django REST Framework, JWT auth, SQLite (swappable to Postgres)
- **Frontend:** React, Recharts for charts, React Router
- **Deployment:** Render (backend as web service, frontend as static site)

---

## Running locally

```bash
# Backend
cd backend
pip install -r requirements.txt
python manage.py migrate
python seed.py
python manage.py runserver
```

```bash
# Frontend (separate terminal)
cd frontend
npm install
REACT_APP_API_URL=http://localhost:8000/api npm start
```

App runs at `http://localhost:3000`.

---

## Project structure

```
backend/
  emissions/     # models, serializers, views
  ingestion/     # file upload endpoint + three source parsers
  core/          # Django settings and URLs
  seed.py        # creates demo tenant, users, sample data

frontend/
  src/pages/     # Dashboard, Ingest, ReviewQueue, AuditLog, Login

docs/
  MODEL.md       # data model decisions
  DECISIONS.md   # every ambiguity I resolved and why
  TRADEOFFS.md   # three things I deliberately didn't build
  SOURCES.md     # what I researched about each source format
```

---

## The three data sources

**SAP (Scope 1 + 3)** — flat file export, tab-delimited. Handles German column headers (Werk, Kostenstelle, Menge), European decimal format (1.234,56 = 1234.56), DD.MM.YYYY dates, and plant codes that mean nothing without a lookup table. I chose flat file over OData or BAPI because it's what a sustainability lead actually attaches to an email.

**Utility electricity (Scope 2)** — CSV portal export from providers like BESCOM or MSEDCL. Billing periods don't align with calendar months (a real quirk that matters for time-series reporting). Uses CEA 2023 India grid factor: 0.708 kgCO₂e/kWh.

**Corporate travel (Scope 3)** — Concur/Navan-style export. Flight distance is derived from IATA airport codes when not provided. Cabin class multipliers from DEFRA 2023 (business = 2.9× economy). Hotels billed by room-night at 31 kgCO₂e/night.

---

## Docs

- [MODEL.md](docs/MODEL.md) — data model and why
- [DECISIONS.md](docs/DECISIONS.md) — ambiguities resolved
- [TRADEOFFS.md](docs/TRADEOFFS.md) — what I skipped and why
- [SOURCES.md](docs/SOURCES.md) — source format research
