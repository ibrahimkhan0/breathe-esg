# SOURCES.md — Data Source Research

## Source 1: SAP Fuel & Procurement

### What We Researched
SAP stores procurement and fuel data primarily in:
- **EKKO/EKPO** — purchase order headers and line items
- **MSEG/MKPF** — material documents (goods receipts/issues)
- **BSEG** — accounting document line items (the GL posting)

Companies export this data via:
- **SE16/SE16N** — table browser exports (CSV/XLSX)
- **MB51** — material document list (standard report, exportable)
- **ME2M/ME2N** — purchase order reports
- **Scheduled ABAP jobs** — background jobs that dump BSEG + MARA joins to SFTP

The most common format we found in real usage: **tab-delimited flat files** from MB51 or custom ABAP reports. Column headers vary by language setting. German SAP installations ship: Werk (Plant), Kostenstelle (Cost Centre), Menge (Quantity), Mengeneinheit (Unit of Measure), Buchungsdatum (Posting Date), Belegdatum (Document Date), Lieferant (Vendor).

### What Our Sample Data Looks Like and Why

```
Belegnummer	Buchungsdatum	Werk	Kostenstelle	Materialbeschreibung	Menge	Mengeneinheit	Wert	Wahrung	Lieferant
5100012301	15.01.2024	WK01	CC-MFG-01	Diesel Kraftstoff	1.234,56	L	98765	INR	BP India Ltd
```

- **German headers** because the client's SAP is configured in German (realistic for subsidiaries of European companies operating in India)
- **European decimal format** (1.234,56 = one thousand two hundred thirty-four point five six litres) because SAP's number format follows the system locale
- **DD.MM.YYYY dates** for same reason
- **Plant codes** (WK01, WK02, WK03) because SAP uses plant codes as the primary facility identifier, not human-readable names — a lookup table would be needed in production
- **Material descriptions** in German (Diesel Kraftstoff = diesel fuel, Erdgas = natural gas) for the same locale reason
- **Mix of fuel and procurement rows** in the same export — the parser classifies based on material description keywords

### What Would Break in Real Deployment
1. **Plant code lookup table** — WK01 means nothing without master data. We'd need the client to share their plant-to-facility mapping.
2. **Material master** — classification by description keywords is fragile. "Gas" could mean natural gas, gasoline, or cooking gas. Production needs SAP material group codes.
3. **Credit memos** — negative quantities appear as reversals/corrections. We auto-flag them but don't automatically match them to the original posting.
4. **Multi-currency** — we convert INR→USD at a fixed rate. Real deployments need daily FX rates for accurate spend-based Scope 3 factors.
5. **Compressed IDocs** — if the client uses IDoc format (SAP-to-SAP transfer), the format is XML or positional flat-file with segment definitions, not CSV.

---

## Source 2: Utility Electricity

### What We Researched
Indian utility portal exports (BESCOM Karnataka, MSEDCL Maharashtra, TPDDL Delhi, CESC Kolkata) typically offer:
- **Download consumption history** — CSV with meter ID, billing period, kWh
- Some portals also export: reactive units (kVAh), maximum demand (kW), power factor, tariff slab breakdowns

The CEA (Central Electricity Authority) publishes annual CO₂ emission factors by state and for the national grid. 2022-23 national average: **0.708 kgCO₂e/kWh** (CEA CO2 Baseline Database, Version 18).

Key complexity: **billing periods don't align with calendar months.** BESCOM bills on a 30-35 day cycle starting from meter installation date, not the first of the month. A billing period of Jan 5 – Feb 7 spans parts of two months. GHG reporting requires calendar-month or calendar-year totals. We use the period midpoint as the `activity_date` and note this as an approximation.

### What Our Sample Data Looks Like and Why

```
Meter ID,Location,Billing Period Start,Billing Period End,kWh,Tariff,Country,Cost,Currency
MTR-BLR-001,Bangalore Office,2024-01-05,2024-02-07,45230,Commercial HT,IN,361840,INR
```

- **Multiple meters per location** — large facilities have multiple meters (office vs factory vs data center), each with different tariff categories
- **High Tension (HT) vs Low Tension (LT)** tariff categories — HT is above 11kV, used by industrial/large commercial customers; different tariff structures
- **Data center meter** (MTR-BLR-003, 215,400 kWh) — deliberately high to represent a realistic data center draw, which would warrant scrutiny from an analyst
- **Billing periods of 32-34 days** — not 30, not 31, to represent real utility billing cycles

### What Would Break in Real Deployment
1. **State-level EFs** — we use a national average. Karnataka (hydro-heavy) has a much lower EF than Bihar (coal-heavy). A sophisticated client would want state-level factors.
2. **Market-based vs location-based Scope 2** — if the client has a PPA or RECs, the market-based Scope 2 could be zero even if the location-based factor is 0.708. We don't model this.
3. **PDF bills** — clients without portal access send PDF bills. Not handled (see TRADEOFFS.md).
4. **MWh/GJ units** — some industrial utility exports use MWh. We handle unit conversion, but GJ requires an assumption about energy content.
5. **Net metering** — clients with rooftop solar will have bills with negative net consumption in some months. We auto-flag negative quantities but don't model solar generation.

---

## Source 3: Corporate Travel

### What We Researched
The two dominant T&E platforms in Indian enterprises are **Concur (SAP)** and **Navan (formerly TripActions)**. Both offer:
- Trip booking records with origin/destination, traveler, class, cost
- Report exports (CSV/XLSX) from their analytics/reporting modules
- APIs (OAuth2, REST) for direct integration

Concur's standard report includes: Trip ID, Traveler Name, Travel Type (Air/Hotel/Ground), Origin, Destination, Travel Date, Cabin Class (Economy/Business/First), Amount, Currency, Cost Center.

**What Concur doesn't always include:** distance. When booking a flight, Concur stores the route, not the computed distance. We derive distance from an IATA airport pair lookup table.

DEFRA 2023 provides:
- Per-passenger-km EFs by haul and class (short <3h, medium 3-6h, long >6h)
- Radiative Forcing Index (RFI) of 1.9× for aviation (accounts for contrail and high-altitude effects)
- Hotel EFs (kgCO₂e/room-night) at 31 kg average
- Ground transport EFs (taxi, train, car rental)

Cabin class multipliers (relative to economy, by floor area per seat):
- Economy: 1.0×, Premium Economy: 1.6×, Business: 2.9×, First: 4.0×

### What Our Sample Data Looks Like and Why

```
TRP-2024-004,Amit Patel,flight,BOM,LHR,2024-01-20,2024-01-27,business,,,,285000,INR,CC-EXEC
```

- **BOM→LHR business class** — realistic long-haul executive travel, distance derived from our lookup (~9,358 km), emissions ~5,400 kgCO₂e for a single trip (this flags as a potential outlier)
- **No distance column** — left blank to demonstrate derivation from airport codes
- **Separate hotel rows** — Concur books flights and hotels as separate line items; they share a trip date range but have different `travel_type` values
- **Mix of cabin classes** — economy for domestic, business for long-haul, to show the multiplier effect
- **Train travel** (DEL→BOM, 1,400 km) — ground transport row with explicit distance

### What Would Break in Real Deployment
1. **Unknown airport pairs** — our lookup table covers ~40 common pairs. Any pair not in the table gets the 2,000 km fallback, which could be wildly wrong (DEL→SYD is 10,000 km).
2. **Multi-leg flights** — Concur often records connections as a single trip or as separate legs. The emission factor should apply per leg, not per OD pair if connecting.
3. **Navan vs Concur column names** — both platforms have slightly different export schemas. We handle common column aliases but a real integration would need platform-specific adapters.
4. **Personal car mileage claims** — employees driving personal cars for business don't appear in Concur. They appear in expense reports (different system).
5. **Rail vs bus vs metro** — ground transport in Concur is often just "taxi" regardless of actual mode. Emission factors differ significantly (train: 0.041 vs taxi: 0.209 kgCO₂e/km).
