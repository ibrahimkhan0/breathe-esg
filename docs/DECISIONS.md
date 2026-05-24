# DECISIONS.md — Ambiguity Resolution

## SAP: Format Choice

**Decision:** Tab-delimited flat-file IDoc/BSEG-derived extract, not OData or BAPI.

**Why:** SAP's OData services (via SAP Gateway) require client-specific configuration, certificates, and RFC access — none of which a new client onboarding day 1 will have set up for us. BAPIs require an RFC SDK that is a pain to deploy. Flat-file exports (SM35, FB03 exports, or scheduled ABAP jobs producing tab-delimited dumps) are what sustainability leads actually attach to emails. IDoc flat files are the path of least resistance for the SAP operator and the realistic deliverable we'd receive.

**Column headers:** I chose to support both German (Werk, Kostenstelle, Menge, Mengeneinheit, Buchungsdatum) and English aliases, because SAP's language configuration is set per system and we have no control over it. A client in Germany will ship German headers. A multinational may ship English. We handle both via a column alias dictionary.

**Decimal format:** European format (1.234,56) vs US format (1,234.56) is a real problem in SAP exports. The parser detects the pattern and normalises before parsing.

**Date format:** SAP defaults to DD.MM.YYYY in German locale, YYYY-MM-DD in technical extracts. We try both.

**Subset handled:** MM-to-GL (goods movement to general ledger) rows for fuel materials and procurement line items. Excluded: asset accounting, payroll, inter-company postings, credit memos (negative values get auto-flagged for analyst review, not silently ignored).

**What I'd ask the PM:** Which SAP module is the client running? Which extract transaction is their basis team using? Do they have material master data we can join to, or do we rely on material descriptions only?

---

## Utility: Format Choice

**Decision:** CSV portal export (not PDF, not API).

**Why:** PDF parsing for utility bills is error-prone — every utility has a different bill layout, multi-page tables, scanned vs digital PDFs. Utility APIs exist (Green Button, some state-level APIs) but are US-centric, require OAuth, and most Indian utilities don't offer them. The realistic scenario for an Indian enterprise client is: the facilities manager logs into the BESCOM / MSEDCL / TPDDL portal, clicks "Download consumption history", gets a CSV. That's what we accept.

**Billing period handling:** Utility billing periods don't align with calendar months. A bill might cover Jan 5 – Feb 7. We preserve `period_start` and `period_end`, and use the midpoint as `activity_date` for time-series placement. This is explicitly flagged in the UX — analysts know it's an approximation.

**Emission factors:** Country-level grid average (CEA 2023 for India: 0.7082 kgCO₂e/kWh). We store the country code from the source file. In a real deployment, we'd want state-level factors (e.g., Karnataka vs Maharashtra have very different grids) and market-based vs location-based factors for Scope 2.

**What I'd ask the PM:** Do any facilities have renewable energy certificates (RECs) or PPAs that would reduce Scope 2 under the market-based method? Do they want location-based, market-based, or both?

---

## Corporate Travel: Format Choice

**Decision:** Concur/Navan-style CSV export.

**Why:** Concur is the dominant T&E platform for Indian enterprises. Navan is growing. Both support CSV exports of trip data from their reporting modules. Unlike their APIs (which require OAuth, sandbox approval, and often a partner agreement), the CSV is what a travel manager can pull today.

**Distance derivation:** Concur sometimes provides distance, sometimes doesn't. When absent, we derive from a hardcoded table of IATA airport pair distances. This is an approximation — we use great-circle distance, not actual flight path. For pairs not in our table, we fall back to 2,000 km. Both the derivation method and the fallback are preserved in `source_raw_json` and surfaced to analysts.

**Cabin class multipliers:** DEFRA 2023 provides per-cabin emission factors. Business class at 2.9× economy is the commonly cited figure (it occupies ~2.9× the floor area per seat). We store the multiplier in the emission factor field.

**Hotel emissions:** We use a flat 31 kgCO₂e/room-night (DEFRA 2023 hotel average). A real implementation would want city-level or hotel-specific factors.

**What I'd ask the PM:** Does the client use Concur or Navan? Do they want employee-level reporting, or just aggregate? Do they have a travel policy that caps cabin class by flight duration?

---

## Review Workflow

**Decision:** Single-stage analyst approval (pending → approved/rejected), with optional flagging.

**Why:** Multi-stage approval (analyst → manager → locked) adds complexity that isn't warranted for a prototype. The data model supports it (we have `reviewed_by` and `reviewed_at`), so it's an additive change.

**Auto-flagging:** We auto-flag rows with negative quantities (likely credit memos or reversals), zero quantities (data error), and CO₂e > 500 tonnes on a single row (scale error). These are conservative thresholds — we'd tune them based on client data in production.

**Bulk approve:** Supported for pending records, not for flagged ones. A flagged record needs individual analyst attention before approval.

---

## Authentication

**Decision:** JWT with access + refresh tokens.

**Why:** Stateless, works for both the Django admin and the React SPA. Access token lifetime is 8 hours (a working day). Refresh is 7 days.

**What's missing:** SSO (SAML/OIDC) integration for enterprise clients. Every large client will want to authenticate via their corporate IdP, not a username/password.
