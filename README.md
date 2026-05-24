# Breathe ESG — Emissions Ingestion & Review Platform

A Django REST + React application for ingesting, normalizing, and reviewing enterprise emissions data from three source types: SAP fuel/procurement, utility electricity, and corporate travel.

## Live Demo
- **App:** https://breathe-esg.onrender.com  
- **API:** https://breathe-esg-api.onrender.com/api/

**Demo credentials:**  
`analyst / demo1234` · `admin / demo1234`

## Architecture

```
frontend/     React SPA (CRA, recharts, react-router-dom)
backend/
  core/       Django project settings, URL root
  emissions/  Data models, serializers, views (EmissionRecord, IngestionBatch, AuditLog)
  ingestion/  File upload endpoint + three source parsers
docs/         MODEL.md, DECISIONS.md, TRADEOFFS.md, SOURCES.md
```

## Local Setup

```bash
# Backend
cd backend
pip install -r requirements.txt
python manage.py migrate
python seed.py          # creates demo tenant, users, sample data
python manage.py runserver

# Frontend (separate terminal)
cd frontend
npm install
REACT_APP_API_URL=http://localhost:8000/api npm start
```

## Key Design Decisions

See [MODEL.md](docs/MODEL.md), [DECISIONS.md](docs/DECISIONS.md), [TRADEOFFS.md](docs/TRADEOFFS.md), [SOURCES.md](docs/SOURCES.md).

Brief summary:
- **SAP:** Tab-delimited flat file, German/English headers, European decimal format
- **Utility:** CSV portal export, billing period aware, CEA 2023 grid EF for India
- **Travel:** Concur-style CSV, derives flight distance from IATA airport pair table, DEFRA 2023 cabin class multipliers
- **Data model:** Multi-tenant from day 1, dual raw/normalized quantities, full source_raw_json preservation, append-only audit log
