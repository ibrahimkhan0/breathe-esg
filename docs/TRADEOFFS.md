# Tradeoffs

Three things I deliberately didn't build, and why.

---

## 1. Versioned emission factors table

**What's missing:** A proper `EmissionFactor` table keyed by `(category, unit, country, year, source)` that records reference by FK. DEFRA publishes updated factors every year. Right now, updating factors means a code change.

**What I built instead:** Factors are hardcoded constants in `ingestion/parsers.py`. The string source name ("DEFRA 2023") is stored on each record.

**Why I made this call:** Building a versioned EF table correctly is more complex than it looks. You need to handle annual updates, retroactive recalculation when factors change, and market-based vs location-based variants for Scope 2. Getting the schema wrong creates silent errors in reported totals that are hard to audit. The hardcoded approach is at least transparent — every record has its factor baked in and visible. Changing factors requires a deliberate decision, not an accidental join.

For production with clients whose data is already locked: this needs to change.

---

## 2. Hard audit lock and multi-stage approval

**What's missing:** A second approval tier (senior analyst or finance sign-off) and a lock state that prevents edits after data goes to auditors.

**What I built instead:** Single-stage approve/reject, analyst notes, and an append-only audit log that records everything.

**Why I made this call:** The GHG Protocol requires an audit trail and sign-off, but doesn't mandate a specific workflow structure. Multi-stage approval requires role hierarchy, email notifications, a "submit for audit" action, and a way to handle auditor queries without unlocking everything. That workflow gets designed with the client's compliance team — building it speculatively usually means building the wrong thing. The current model supports it as an additive change.

The gap: without a hard lock, an admin can technically edit a record after an analyst approved it. The `edit_history` field catches this after the fact, but doesn't prevent it.

---

## 3. PDF utility bill parsing

**What's missing:** A parser for PDF electricity bills — text extraction, table detection, field mapping per utility layout.

**What I built instead:** CSV-only ingestion for the utility source.

**Why I made this call:** PDF parsing for utility bills is a 3× harder problem than it sounds. BESCOM, MSEDCL, TPDDL, and CESC all have different layouts. Bills can be scanned images (needing OCR) or digital PDFs with inconsistent table structures. A robust parser needs per-utility layout config, table detection (camelot or tabula), and validation. Building that generically in the time available would produce something that works on two sample bills and breaks on the third client's files. The CSV portal export is available everywhere I checked and is the path that actually scales across clients.

The gap: clients who receive only PDF bills — some smaller vendors, some utilities without portal downloads — can't use this ingestion path without manual data entry.
