# MODEL.md — Data Model

## Design Philosophy

Every design choice here is intentional. The hardest part of ESG data ingestion isn't computing CO₂e — it's preserving provenance, enabling correction without destroying audit trail, and handling the genuine messiness of real enterprise data sources.

---

## Core Tables

### `Tenant`
Multi-tenancy at the root. Every record, batch, and audit event belongs to a tenant. The slug is used in API routing (not implemented in this prototype but designed for it). Row-level isolation is enforced in every queryset via `filter(tenant=tenant)`.

Why: Enterprise ESG tools always serve multiple clients. Without tenant isolation from day one, retrofitting it is painful and error-prone.

### `TenantUser`
Associates Django's built-in `User` with a `Tenant` and a `role` (`analyst`, `admin`, `viewer`). Decoupled from `User` so the same Django user cannot accidentally be a member of two tenants.

### `IngestionBatch`
One row per upload session. Tracks:
- Which source system it came from (`source_type`)
- Original filename (for auditability)
- Who uploaded it, when
- Processing status: `processing → ready_for_review → approved | failed`
- `row_count` and `error_count` (separate: a batch can partially succeed)

Why not just tag records? Because analysts need to review an entire batch together. Batch-level status also feeds auditor reports.

### `EmissionRecord` — The Core Table

This is where the design carries real weight.

**Dual quantity fields (raw + normalized):**
```
raw_quantity / raw_unit         — exactly what came out of the source
normalized_quantity / normalized_unit — after unit conversion (L, kWh, km, USD)
```
Both are preserved. A query that sums `raw_quantity` is meaningless. A query that sums `normalized_quantity` is meaningful. An auditor who asks "what did the original SAP file say?" gets the raw values. An auditor who asks "what was the carbon footprint?" gets the normalized ones. We never overwrite the raw data.

**Scope + Category classification:**
```
scope: '1' | '2' | '3'
category: stationary_combustion | mobile_combustion | purchased_electricity |
          business_travel_air | business_travel_ground | business_travel_hotel |
          purchased_goods | fuel_energy_upstream
```
Scope/category drives which emission factor is applied and which GHG Protocol boundary the record falls under. Both are set at ingestion time, but are editable by analysts (with edit history preserved).

**Emission calculation fields:**
```
emission_factor         — kgCO₂e per normalized unit
emission_factor_source  — "DEFRA 2023", "CEA India 2023", etc.
co2e_kg                 — normalized_quantity × emission_factor
```
The factor source is stored because EF databases update annually. In a real deployment, you'd want a versioned EF table; here we record the string reference.

**Provenance fields (`source_*`):**
```
source_row_id       — identifier from source system (SAP doc number, trip ID)
source_plant_code   — SAP Werk
source_cost_center  — SAP Kostenstelle
source_vendor       — supplier or traveler name
source_location     — site, meter location, or route
source_raw_json     — full original row as JSON (immutable)
```
`source_raw_json` is the most important of these. When an analyst asks "why does this row look weird?", we can show them exactly what came in from the source system, byte for byte.

**Review workflow:**
```
status: pending → flagged | approved | rejected
flag_reason     — why auto-flagging fired (negative qty, zero qty, outlier co2e)
reviewed_by     — FK to User
reviewed_at     — timestamp
analyst_note    — free-text for auditors
```
The workflow is intentionally simple: pending → approved or rejected, with flagged as a holding state. We don't implement multi-stage approval in this prototype (see TRADEOFFS.md).

**Edit history:**
```
is_manually_edited  — boolean, set on first edit
edit_history        — JSON array: [{field, old_value, new_value, edited_by, edited_at}]
```
We distinguish between what the parser produced and what an analyst subsequently changed. This matters for auditors: "the number you approved — was it what the source said, or did someone change it?"

### `AuditLog`
Append-only event log. Every `approve`, `reject`, `flag`, `bulk_approve`, `ingest_file` action writes one row. Never deleted, never updated. In production this would be a write-once table with no UPDATE/DELETE permissions for the application user.

---

## Indexes

```python
Index(fields=['tenant', 'scope', 'status'])      # main review queue filter
Index(fields=['tenant', 'activity_date'])         # time-range reporting
Index(fields=['batch', 'status'])                 # batch-level review
```

---

## Scope Classification

| Source | Scope | GHG Protocol Category |
|--------|-------|----------------------|
| SAP fuel (diesel, petrol, gas) | 1 | Stationary/Mobile Combustion |
| SAP procurement (materials) | 3 | Category 1: Purchased Goods |
| Utility electricity | 2 | Purchased Electricity |
| Travel – flights | 3 | Category 6: Business Travel |
| Travel – hotels | 3 | Category 6: Business Travel |
| Travel – ground | 3 | Category 6: Business Travel |

---

## What Would Change in Production

1. Replace SQLite with PostgreSQL — JSONField, proper index support, row-level locking
2. `source_raw_json` would be stored in S3 for large files
3. Emission factors would move to a versioned `EmissionFactor` table, not inline strings
4. `AuditLog` would use a separate DB user with INSERT-only permission
5. Multi-stage approval workflow (analyst → senior analyst → locked for audit)
