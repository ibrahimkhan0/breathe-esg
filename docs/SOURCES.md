# Sources

What I researched about each source format, what the sample data looks like and why, and what would break in a real deployment.

---

## SAP — Fuel & Procurement

### What I researched

SAP stores procurement and fuel data across several tables: EKKO/EKPO for purchase orders, MSEG/MKPF for goods movements, BSEG for GL postings. Companies get this data out via SE16N table exports, MB51 (material document list), ME2M/ME2N purchase order reports, or custom ABAP jobs that dump to SFTP on a schedule.

The most common real-world format is a tab-delimited flat file from MB51 or a custom extract. Column headers vary by the system's language setting — a German SAP installation ships: Werk (Plant), Kostenstelle (Cost Centre), Menge (Quantity), Mengeneinheit (Unit of Measure), Buchungsdatum (Posting Date), Lieferant (Vendor). An English installation ships the English equivalents. Both need to be handled.

Number format follows the system locale. German locale uses periods as thousands separators and commas as decimal separators: `1.234,56` means one thousand two hundred thirty-four point five six. US locale is the reverse. The parser detects the pattern.

### Why the sample data looks the way it does

```
Belegnummer	Buchungsdatum	Werk	Kostenstelle	Materialbeschreibung	Menge	Mengeneinheit	Wert	Wahrung	Lieferant
5100012301	15.01.2024	WK01	CC-MFG-01	Diesel Kraftstoff	1.234,56	L	98765	INR	BP India Ltd
```

- German headers because the client's SAP is configured in German — realistic for Indian subsidiaries of European companies
- European decimal format because SAP follows the system locale
- Plant codes (WK01, WK02) because that's how SAP identifies facilities — not human-readable without a lookup table
- Mix of fuel rows (diesel, petrol, gas) and procurement rows (steel, chemicals) in the same extract — they come from the same GL table

### What would break in production

Plant codes mean nothing without the client's plant master data. WK01 could be a factory in Pune or a warehouse in Chennai — we'd need a mapping table. Classification by material description keywords is also fragile: "Gas" could mean natural gas, LPG, or an unrelated material. Production needs material group codes from SAP master data. Credit memos (negative quantities) appear as reversals — we flag them but don't automatically match them to original postings.

---

## Utility — Electricity

### What I researched

Indian utility portals (BESCOM Karnataka, MSEDCL Maharashtra, TPDDL Delhi, CESC Kolkata) all offer a consumption history download — CSV with meter ID, billing period dates, kWh consumed, tariff category, and cost. Some also export reactive units (kVAh), maximum demand (kW), and power factor, but these aren't needed for emissions calculations.

The Central Electricity Authority (CEA) publishes annual CO₂ emission factors by state and for the national grid. 2022-23 national average: 0.708 kgCO₂e/kWh (CEA CO2 Baseline Database, Version 18). State-level factors vary significantly — Karnataka is hydro-heavy and much lower; states like Bihar are coal-heavy and higher.

Key real-world complexity: billing periods don't start on the first of the month. BESCOM bills on ~32-day cycles from the meter installation date. A bill covering Jan 5 – Feb 7 spans parts of two months. GHG reporting needs calendar-month totals. I use the midpoint as `activity_date` and store both period dates — analysts can see the approximation rather than having it hidden.

### Why the sample data looks the way it does

```
MTR-BLR-002,Bangalore Factory,2024-01-05,2024-02-07,128450,Industrial HT,IN,1027600,INR
```

- Multiple meters per site (office vs factory vs data centre) — large facilities have separate meters on different tariff categories
- HT (High Tension) vs LT (Low Tension) tariff codes — HT is above 11kV, used by industrial customers, billed differently
- Billing periods of 32-34 days — not 30 or 31, to reflect real utility cycles
- Data centre meter with 215,400 kWh — deliberately high to represent realistic DC consumption, which an analyst should scrutinize

### What would break in production

We use the national average EF. State-level factors would be more accurate but require knowing which state each meter is in. Market-based vs location-based Scope 2 isn't modeled — if the client has a PPA or RECs, market-based could be zero. Net metering rows (negative consumption from rooftop solar) would appear as negative quantities and get auto-flagged rather than handled correctly.

---

## Corporate Travel

### What I researched

The two dominant T&E platforms for Indian enterprises are Concur (SAP) and Navan (formerly TripActions). Both export trip data as CSV from their reporting modules. A standard Concur report includes: Trip ID, Traveler, Travel Type (Air/Hotel/Ground), Origin, Destination, Travel Date, Cabin Class, Amount, Currency, Cost Centre.

What Concur doesn't reliably include: distance. The booking system stores the route, not the computed kilometers. I derive distance from an IATA airport pair lookup table covering ~40 common routes. Pairs not in the table fall back to 2,000 km and get flagged for analyst review.

DEFRA 2023 provides per-passenger-km emission factors by haul length and cabin class, including a Radiative Forcing Index (RFI) of 1.9× for aviation to account for contrails and high-altitude effects. Cabin class multipliers are based on floor area per seat: economy 1×, premium economy 1.6×, business 2.9×, first 4×. Hotel factor: 31 kgCO₂e/room-night (DEFRA 2023 average).

### Why the sample data looks the way it does

```
TRP-2024-004,Amit Patel,flight,BOM,LHR,2024-01-20,2024-01-27,business,,,,285000,INR,CC-EXEC
```

- BOM→LHR in business class — realistic long-haul executive travel, ~9,358 km, comes out around 5,400 kgCO₂e for one trip. That's the kind of number an analyst should see and verify
- No distance column — left blank to show that the parser derives it from airport codes
- Separate hotel rows — Concur books flights and hotels as separate line items with the same date range
- Mix of cabin classes — economy for domestic short-haul, business for international, to show the multiplier effect in practice
- Train row (DEL→BOM, 1,400 km) — with explicit distance, to show ground transport handling

### What would break in production

The airport pair table covers common routes. Anything not in it gets 2,000 km, which could be badly wrong (DEL→SYD is actually ~10,000 km). Multi-leg connections are recorded as a single OD pair in Concur — the emission factor should apply per leg. Personal car mileage claims don't appear in Concur at all; they come from expense reports in a different system. Ground transport mode is often just "taxi" in Concur regardless of actual mode — train and taxi have very different emission factors (0.041 vs 0.209 kgCO₂e/km).
