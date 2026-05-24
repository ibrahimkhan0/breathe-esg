# TRADEOFFS.md — Deliberate Omissions

## 1. Versioned Emission Factors Table

**What I didn't build:** A normalised `EmissionFactor` table keyed by `(category, unit, country, year, source)` that `EmissionRecord` references by foreign key.

**What I built instead:** Emission factors are hardcoded constants in `ingestion/parsers.py`, and the string source name is stored on each record.

**Why:** Building a versioned EF table correctly is a non-trivial schema design problem. You need to handle: EF updates (DEFRA publishes annually), retroactive recalculation when factors change, market-based vs location-based variants for Scope 2, fuel-specific vs spend-based factors for Scope 3. Getting this wrong creates silent errors in reported totals. The hardcoded approach is auditable — every record has its factor and source baked in. A change to the EF table would require a deliberate recalculation job, not an accidental join.

**What breaks:** When DEFRA 2024 comes out, updating factors requires a code change + re-ingestion rather than a DB update. For a prototype this is acceptable. For production with clients already locked data, it's not.

---

## 2. Multi-Stage Approval Workflow and Lock-for-Audit

**What I didn't build:** A second approval stage (senior analyst or finance sign-off), and a hard lock that prevents edits once data goes to auditors.

**What I built instead:** Single-stage approve/reject, with an analyst note field. The `AuditLog` table records all approvals.

**Why:** The GHG Protocol and ISO 14064 require an audit trail and sign-off, but don't mandate a specific workflow. Multi-stage approval requires: role hierarchy, email notifications, a "submit to audit" action that locks the batch, and a way to handle auditor queries without unlocking everything. This is the kind of workflow that typically gets designed with the client's compliance team, not built speculatively. The data model is ready for it — `status` can gain a `locked` value, and `reviewed_by` can be extended to a `approvals` join table.

**What breaks:** Without a hard lock, a careless analyst can approve a record and then an admin can still edit it before the auditor sees it. The `edit_history` JSON on each record provides an after-the-fact trail, but not a preventive one.

---

## 3. PDF Ingestion for Utility Bills

**What I didn't build:** A PDF parser for utility bill PDFs (text extraction + table detection + field mapping).

**What I built instead:** CSV-only ingestion for the utility source.

**Why:** PDF parsing for utility bills is a 3x harder problem than it looks. Each utility (BESCOM, MSEDCL, TPDDL, CESC) has a different bill layout. Bills can be scanned images (requiring OCR) or digital PDFs (varying table structures). A robust parser needs a per-utility layout configuration, table detection (camelot/tabula), field mapping, and validation. Building this generically in 4 days would produce something that works on two bills and breaks on the third. The CSV portal export is available on every utility portal we checked and is the path that actually scales.

**What breaks:** Clients who receive only PDF bills (some smaller vendors, some utilities that don't offer portal downloads) cannot use this ingestion path. They would need a manual data entry UI, which we also didn't build.
