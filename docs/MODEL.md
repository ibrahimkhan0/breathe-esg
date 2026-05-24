# Data Model

## The core question

Every design choice here comes back to one thing: when an auditor asks "where did this number come from and did anyone touch it?", we need a complete answer. That shaped everything.

---

## Tables

### Tenant
One row per client company. Every other table has a tenant FK. Querysets are always filtered by tenant — there's no global view of data. I built this in from the start because retrofitting multi-tenancy later is genuinely painful.

### TenantUser
Links Django's built-in User to a tenant and a role (analyst, admin, viewer). Kept separate from User so the same login can't accidentally belong to two tenants.

### IngestionBatch
One row per upload session. Tracks the source type, filename, who uploaded it, when, and how many rows succeeded vs failed. Batches can partially succeed — 47 rows parsed fine, 3 errored — and both numbers are recorded separately. Analysts review data at the batch level before approving individual rows.

### EmissionRecord
This is where most of the design work is.

**Two quantity fields, not one:**
```
raw_quantity / raw_unit          what came out of the source file
normalized_quantity / normalized_unit    after unit conversion
```
Both are stored. The raw values are never overwritten. If an SAP file says `1.234,56 L` (European format), that's what's in `raw_quantity`. After parsing it becomes `1234.56 L` normalized. An auditor can see both.

**Scope and category:**
```
scope: 1 | 2 | 3
category: stationary_combustion | purchased_electricity | business_travel_air | ...
```
Set at ingestion based on source type and material description. Editable by analysts, but edits go into `edit_history`, not silently over the original.

**Emission calculation:**
```
emission_factor          kgCO2e per normalized unit
emission_factor_source   "DEFRA 2023", "CEA India 2023", etc.
co2e_kg                  normalized_quantity × emission_factor
```
The factor source is a string, not a FK to a factors table. That's a deliberate tradeoff — see TRADEOFFS.md.

**Provenance:**
```
source_row_id        SAP document number, trip ID, meter ID
source_plant_code    SAP Werk
source_cost_center   SAP Kostenstelle
source_vendor        supplier name or traveler
source_raw_json      the complete original row, untouched
```
`source_raw_json` is the most useful field for debugging. When something looks wrong, you can see exactly what came in from the source system.

**Review workflow:**
```
status: pending → flagged | approved | rejected
flag_reason      why auto-flagging fired
reviewed_by      FK to User
analyst_note     free text for auditors
```

**Edit trail:**
```
is_manually_edited    boolean, set on first analyst edit
edit_history          [{field, old, new, by, at}, ...]
```
Distinguishes between what the parser produced and what an analyst changed afterward. Important for audit — "was this the number the source sent, or did someone modify it?"

### AuditLog
Append-only. Every approve, reject, flag, bulk approve, and file upload writes one row. Never updated, never deleted. In production this would be a separate DB user with INSERT-only permissions.

---

## Indexes

```python
(tenant, scope, status)     main review queue filter
(tenant, activity_date)     time-range reporting
(batch, status)             batch-level review
```

---

## Scope mapping

| Source | Scope | Category |
|--------|-------|----------|
| SAP fuel (diesel, petrol, gas) | 1 | Stationary/Mobile Combustion |
| SAP procurement (materials) | 3 | Purchased Goods |
| Utility electricity | 2 | Purchased Electricity |
| Flights | 3 | Business Travel |
| Hotels | 3 | Business Travel |
| Ground transport | 3 | Business Travel |

---

## What I'd change for production

- PostgreSQL instead of SQLite
- Versioned emission factors table (EFs update annually)
- `source_raw_json` to S3 for large files
- AuditLog on a write-only DB user
- Multi-stage approval before data locks for audit
