# Decisions

Every ambiguity I hit, what I chose, and why.

---

## SAP: flat file, not OData or BAPI

SAP has three realistic integration paths: OData services via SAP Gateway, BAPIs over RFC, or flat file exports. I chose flat file.

OData requires client-specific configuration, certificates, and RFC access — none of which a new client will have set up for an external tool on day one. BAPIs need an RFC SDK that's painful to deploy. Flat files (exported from MB51, SE16N, or a scheduled ABAP job) are what a sustainability lead actually attaches to an email. That's the realistic input.

I modeled the format after MB51 / BSEG exports — tab-delimited, mixed German/English headers depending on the system's language config, European decimal format (1.234,56), DD.MM.YYYY dates. Supporting both German and English column names was necessary because SAP's language setting is per-system and we have no control over it.

**What I'd ask the PM:** Which SAP module and version are they on? Does their basis team have a standard extract job, or will we need to spec one? Do they have material master data we can join to, or are we classifying by description text only?

---

## Utility: CSV portal export, not PDF or API

Three options: PDF bill parsing, utility API (Green Button, state APIs), or CSV portal export.

PDF parsing is fragile — every utility has a different bill layout, and Indian utilities (BESCOM, MSEDCL, TPDDL) have inconsistent formats even across billing periods. Green Button and similar APIs are US-centric; most Indian utilities don't offer them. The CSV export is available on every utility portal I checked and is what a facilities manager actually downloads.

One real complexity: billing periods don't align with calendar months. BESCOM bills on ~32-day cycles from the meter installation date. A bill covering Jan 5 – Feb 7 needs to be placed somewhere on a monthly timeline. I store both period dates and use the midpoint as `activity_date`, which is an approximation I surface to analysts rather than hide.

Emission factor: CEA 2023 national grid average for India, 0.708 kgCO₂e/kWh. State-level factors would be more accurate but require knowing which state each meter is in — that's a data quality problem for the client.

**What I'd ask the PM:** Do any sites have rooftop solar or PPAs? If so, market-based Scope 2 could be zero even when location-based isn't. Do they want both methods?

---

## Travel: Concur-style CSV, not API

Concur and Navan both have APIs but both require OAuth approval and often a partner agreement. The CSV export from their reporting modules is available to any admin today with no setup.

The main challenge is distance — Concur stores routes, not computed distances. When a flight row has no distance column (common), I derive it from an IATA airport pair lookup table. Pairs not in the table fall back to 2,000 km, which I flag for analyst review.

Cabin class matters a lot. A business class seat emits ~2.9× economy per DEFRA 2023 (floor area per seat ratio). I apply that multiplier at ingestion. The factor and multiplier are both stored on the record so analysts can see how the number was reached.

**What I'd ask the PM:** Concur or Navan? Do they want per-employee reporting or just aggregate? Is there a travel policy capping cabin class by flight duration?

---

## Review workflow: single-stage

I built approve/reject/flag with analyst notes, but not a second sign-off stage or a hard audit lock. The data model supports both — `status` can gain a `locked` value, and `reviewed_by` can become a join table — but multi-stage approval is something you'd design with the client's compliance team, not build speculatively.

Auto-flagging fires on: negative quantities (credit memos or reversals), zero quantities (likely a data error), and CO₂e over 500 tonnes on a single row (scale error). These are conservative — I'd tune thresholds once I'd seen real client data.

---

## Authentication: JWT, 8-hour access tokens

Stateless, works for both the Django admin and the React SPA. 8 hours covers a working day. Missing: SSO via SAML/OIDC, which every enterprise client will eventually ask for.
