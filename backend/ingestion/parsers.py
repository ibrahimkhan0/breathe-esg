"""
Ingestion parsers for three real-world ESG data sources.

SAP: Flat-file IDoc/BSEG extract (tab-delimited, German/English mixed headers)
Utility: CSV portal export with kWh/billing period columns
Travel: Concur/Navan-style JSON-ish CSV with airport codes, cabin class
"""

import csv
import io
import json
import re
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from typing import List, Dict, Tuple, Any


# ─── Emission factors (kg CO2e per unit) ─────────────────────────────────
# Sources: DEFRA 2023, IPCC AR6, EPA 2023
EMISSION_FACTORS = {
    # Fuel combustion (kg CO2e per litre)
    'diesel_L': Decimal('2.6765'),
    'petrol_L': Decimal('2.3117'),
    'natural_gas_m3': Decimal('2.0400'),
    'lpg_L': Decimal('1.5550'),
    # Electricity (kg CO2e per kWh) - India grid average 2023
    'electricity_kWh_IN': Decimal('0.7082'),
    'electricity_kWh_UK': Decimal('0.2293'),
    'electricity_kWh_US': Decimal('0.3860'),
    'electricity_kWh_DE': Decimal('0.4006'),
    'electricity_kWh_default': Decimal('0.4900'),
    # Aviation (kg CO2e per passenger-km, incl RFI 1.9x)
    'flight_short_pkm': Decimal('0.2551'),   # <3h
    'flight_medium_pkm': Decimal('0.1955'),  # 3-6h
    'flight_long_pkm': Decimal('0.1952'),    # >6h
    # Hotels (kg CO2e per room-night)
    'hotel_room_night': Decimal('31.00'),
    # Ground transport (kg CO2e per km)
    'taxi_km': Decimal('0.2090'),
    'train_km': Decimal('0.0410'),
    'car_rental_km': Decimal('0.1680'),
    # Procurement / purchased goods (kg CO2e per USD spend)
    'procurement_usd': Decimal('0.4400'),
}

# Airport → city distance approximations (km, one-way)
AIRPORT_PAIRS_KM = {
    ('DEL', 'BOM'): 1148, ('DEL', 'BLR'): 1740, ('DEL', 'MAA'): 1765,
    ('BOM', 'BLR'): 843, ('LHR', 'JFK'): 5541, ('LHR', 'CDG'): 344,
    ('LHR', 'DXB'): 5475, ('JFK', 'LAX'): 3983, ('SFO', 'JFK'): 4152,
    ('DEL', 'LHR'): 6729, ('DEL', 'DXB'): 2194, ('BOM', 'DXB'): 1927,
    ('FRA', 'JFK'): 6197, ('SIN', 'LHR'): 10841, ('SIN', 'SYD'): 6312,
}

def get_flight_distance_km(orig: str, dest: str) -> Decimal:
    key = tuple(sorted([orig.upper(), dest.upper()]))
    # Try both orders
    for pair in [(orig.upper(), dest.upper()), (dest.upper(), orig.upper())]:
        if pair in AIRPORT_PAIRS_KM:
            return Decimal(str(AIRPORT_PAIRS_KM[pair]))
        sorted_pair = tuple(sorted(pair))
        if sorted_pair in AIRPORT_PAIRS_KM:
            return Decimal(str(AIRPORT_PAIRS_KM[sorted_pair]))
    return Decimal('2000')  # fallback average


def normalize_date(raw: str) -> date:
    """Parse SAP/utility/travel date formats: DD.MM.YYYY, YYYY-MM-DD, MM/DD/YYYY, YYYYMMDD."""
    raw = str(raw).strip()
    for fmt in ['%d.%m.%Y', '%Y-%m-%d', '%m/%d/%Y', '%Y%m%d', '%d-%m-%Y',
                '%Y/%m/%d', '%b %d, %Y', '%d %b %Y']:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Cannot parse date: {raw!r}")


def normalize_quantity(raw: Any, unit: str) -> Tuple[Decimal, str]:
    """
    Convert raw quantity + unit to canonical (quantity, unit).
    Handles European decimals (1.234,56 → 1234.56), unit aliases.
    """
    raw_str = str(raw).strip().replace('\xa0', '').replace(' ', '')
    # European number format: 1.234,56
    if re.match(r'^\d{1,3}(\.\d{3})*(,\d+)?$', raw_str):
        raw_str = raw_str.replace('.', '').replace(',', '.')
    else:
        raw_str = raw_str.replace(',', '')
    try:
        qty = Decimal(raw_str)
    except InvalidOperation:
        raise ValueError(f"Cannot parse quantity: {raw!r}")

    unit = str(unit).strip().upper()
    unit_map = {
        'L': 'L', 'LTR': 'L', 'LITRE': 'L', 'LITER': 'L', 'LITRES': 'L', 'LITERS': 'L',
        'KWH': 'kWh', 'KW-H': 'kWh', 'KILOWATT-HOUR': 'kWh',
        'MWH': 'kWh',  # will multiply by 1000
        'GJ': 'kWh',   # GJ → kWh: ×277.778
        'M3': 'm3', 'M³': 'm3', 'CBM': 'm3', 'CUBIC METER': 'm3',
        'KG': 'kg', 'KGS': 'kg',
        'T': 'tonne', 'MT': 'tonne', 'TONNE': 'tonne',
        'KM': 'km', 'MI': 'km',
        'USD': 'USD', 'INR': 'USD', 'EUR': 'USD', 'GBP': 'USD',
    }
    canonical = unit_map.get(unit, unit)

    # Unit conversions
    if unit == 'MWH':
        qty = qty * 1000
        canonical = 'kWh'
    elif unit == 'GJ':
        qty = qty * Decimal('277.778')
        canonical = 'kWh'
    elif unit == 'T' or unit == 'MT' or unit == 'TONNE':
        qty = qty * 1000
        canonical = 'kg'
    elif unit == 'MI':
        qty = qty * Decimal('1.60934')
        canonical = 'km'
    elif unit == 'INR':
        qty = qty / Decimal('83')  # approx INR→USD
        canonical = 'USD'
    elif unit == 'EUR':
        qty = qty * Decimal('1.08')
        canonical = 'USD'
    elif unit == 'GBP':
        qty = qty * Decimal('1.27')
        canonical = 'USD'

    return qty, canonical


# ─── FLAGS ────────────────────────────────────────────────────────────────

def auto_flag(record: dict, threshold_multiplier: float = 5.0) -> str:
    """Return flag reason string, or empty string if clean."""
    flags = []
    q = record.get('normalized_quantity', Decimal('0'))
    if q < 0:
        flags.append("Negative quantity – likely a credit/reversal, confirm intent.")
    if q == 0:
        flags.append("Zero quantity row – possible data error.")
    if record.get('co2e_kg') and float(record['co2e_kg']) > 500000:
        flags.append("Emissions > 500 tCO2e on single row – verify scale.")
    if not record.get('activity_date'):
        flags.append("Missing activity date.")
    return ' | '.join(flags)


# ════════════════════════════════════════════════════════════════════════════
# SOURCE 1: SAP Fuel & Procurement – Flat file IDoc-derived BSEG extract
# Format: Tab-delimited, mixed German/English headers, DD.MM.YYYY dates,
#         European decimal format, plant codes, cost centers
# ════════════════════════════════════════════════════════════════════════════

SAP_COLUMN_ALIASES = {
    # German → English mappings (common SAP export columns)
    'Buchungsdatum': 'posting_date',
    'Belegdatum': 'document_date',
    'Buchungskreis': 'company_code',
    'Werk': 'plant_code',
    'Kostenstelle': 'cost_center',
    'Material': 'material_code',
    'Materialbeschreibung': 'material_description',
    'Menge': 'quantity',
    'Mengeneinheit': 'unit',
    'Wert': 'value',
    'Wahrung': 'currency',
    'Lieferant': 'vendor',
    'Belegnummer': 'document_number',
    # English variants
    'posting_date': 'posting_date',
    'Posting Date': 'posting_date',
    'plant': 'plant_code',
    'Plant': 'plant_code',
    'Cost Center': 'cost_center',
    'Material Description': 'material_description',
    'Quantity': 'quantity',
    'Unit': 'unit',
    'UoM': 'unit',
    'Vendor': 'vendor',
    'Amount': 'value',
    'Currency': 'currency',
    'Document Number': 'document_number',
}

FUEL_KEYWORDS = ['diesel', 'petrol', 'gasoline', 'benzin', 'kraftstoff', 'fuel',
                  'natural gas', 'erdgas', 'lpg', 'cng']
PROCUREMENT_KEYWORDS = ['material', 'purchase', 'procurement', 'einkauf', 'lieferant']

def classify_sap_row(desc: str, unit: str) -> Tuple[str, str, str, str]:
    """Returns (scope, category, ef_key, normalized_unit)"""
    desc_lower = desc.lower()
    unit_upper = unit.upper()

    if any(k in desc_lower for k in ['diesel', 'benzin']):
        return '1', 'mobile_combustion', 'diesel_L', 'L'
    if any(k in desc_lower for k in ['petrol', 'gasoline']):
        return '1', 'mobile_combustion', 'petrol_L', 'L'
    if any(k in desc_lower for k in ['natural gas', 'erdgas', 'gas']):
        return '1', 'stationary_combustion', 'natural_gas_m3', 'm3'
    if any(k in desc_lower for k in ['lpg', 'propane', 'butane']):
        return '1', 'stationary_combustion', 'lpg_L', 'L'
    # Default for procurement
    return '3', 'purchased_goods', 'procurement_usd', 'USD'


def parse_sap(content: str) -> List[Dict]:
    """Parse SAP flat file export. Returns list of normalized record dicts."""
    results = []
    errors = []

    # Detect delimiter
    sample = content[:2000]
    delimiter = '\t' if '\t' in sample else ';' if ';' in sample else ','

    reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)

    for i, row in enumerate(reader):
        try:
            # Normalize column names
            normalized_row = {}
            for k, v in row.items():
                alias = SAP_COLUMN_ALIASES.get(k.strip(), k.strip().lower().replace(' ', '_'))
                normalized_row[alias] = str(v).strip() if v else ''

            # Get required fields
            raw_date = normalized_row.get('posting_date') or normalized_row.get('document_date', '')
            raw_qty = normalized_row.get('quantity', '0')
            raw_unit = normalized_row.get('unit', 'L')
            desc = normalized_row.get('material_description', normalized_row.get('material_code', 'Unknown'))
            plant = normalized_row.get('plant_code', '')
            cost_center = normalized_row.get('cost_center', '')
            vendor = normalized_row.get('vendor', '')
            doc_num = normalized_row.get('document_number', f'ROW_{i}')
            currency = normalized_row.get('currency', 'USD')
            raw_value = normalized_row.get('value', '0')

            act_date = normalize_date(raw_date)
            norm_qty, norm_unit = normalize_quantity(raw_qty, raw_unit)
            scope, category, ef_key, expected_unit = classify_sap_row(desc, raw_unit)

            # If it's a procurement row with value (USD), use value for emissions
            if category == 'purchased_goods' and raw_value:
                try:
                    norm_qty, norm_unit = normalize_quantity(raw_value, currency)
                except Exception:
                    pass

            ef = EMISSION_FACTORS.get(ef_key, Decimal('0'))
            co2e = norm_qty * ef

            rec = {
                'scope': scope,
                'category': category,
                'activity_date': act_date,
                'activity_description': desc,
                'raw_quantity': float(Decimal(raw_qty.replace(',', '.').replace(' ', '')) if raw_qty else 0),
                'raw_unit': raw_unit,
                'normalized_quantity': float(norm_qty),
                'normalized_unit': norm_unit,
                'emission_factor': float(ef),
                'emission_factor_source': 'DEFRA 2023 / EPA 2023',
                'co2e_kg': float(co2e),
                'source_plant_code': plant,
                'source_cost_center': cost_center,
                'source_vendor': vendor,
                'source_row_id': doc_num,
                'source_location': plant,
                'source_raw_json': {k: v for k, v in row.items()},
            }
            flag = auto_flag(rec)
            rec['status'] = 'flagged' if flag else 'pending'
            rec['flag_reason'] = flag
            results.append(rec)

        except Exception as e:
            errors.append({'row': i + 2, 'error': str(e), 'data': dict(row)})

    return results, errors


# ════════════════════════════════════════════════════════════════════════════
# SOURCE 2: Utility Electricity – CSV portal export
# Format: Meter ID, billing period, kWh reading, tariff, location
# Billing periods don't align with calendar months (quirk of real utility data)
# ════════════════════════════════════════════════════════════════════════════

def parse_utility(content: str) -> List[Dict]:
    """Parse utility electricity CSV portal export."""
    results = []
    errors = []

    reader = csv.DictReader(io.StringIO(content))
    col_map = {
        'meter_id': ['meter_id', 'Meter ID', 'MeterID', 'meter', 'Meter'],
        'location': ['location', 'Location', 'Site', 'site', 'Facility'],
        'period_start': ['period_start', 'Billing Period Start', 'Start Date', 'from_date', 'Period Start'],
        'period_end': ['period_end', 'Billing Period End', 'End Date', 'to_date', 'Period End'],
        'kwh': ['kwh', 'kWh', 'KWH', 'Units (kWh)', 'Consumption', 'Energy (kWh)', 'usage_kwh'],
        'tariff': ['tariff', 'Tariff', 'Rate', 'Tariff Code'],
        'country': ['country', 'Country', 'country_code'],
        'cost': ['cost', 'Cost', 'Amount', 'Bill Amount'],
        'currency': ['currency', 'Currency'],
    }

    def find_col(row, aliases):
        for alias in aliases:
            if alias in row:
                return row[alias]
        return ''

    for i, row in enumerate(reader):
        try:
            meter_id = find_col(row, col_map['meter_id'])
            location = find_col(row, col_map['location'])
            period_start_raw = find_col(row, col_map['period_start'])
            period_end_raw = find_col(row, col_map['period_end'])
            kwh_raw = find_col(row, col_map['kwh'])
            tariff = find_col(row, col_map['tariff'])
            country = find_col(row, col_map['country']) or 'IN'
            cost_raw = find_col(row, col_map['cost'])
            currency = find_col(row, col_map['currency']) or 'INR'

            period_start = normalize_date(period_start_raw)
            period_end = normalize_date(period_end_raw) if period_end_raw else period_start
            norm_qty, norm_unit = normalize_quantity(kwh_raw, 'kWh')

            # Billing periods may span partial months; use midpoint as activity_date
            from datetime import timedelta
            mid = period_start + (period_end - period_start) / 2
            activity_date = mid

            # Select grid emission factor by country
            ef_key = f'electricity_kWh_{country.upper()}'
            ef = EMISSION_FACTORS.get(ef_key, EMISSION_FACTORS['electricity_kWh_default'])
            co2e = norm_qty * ef

            rec = {
                'scope': '2',
                'category': 'purchased_electricity',
                'activity_date': activity_date,
                'activity_description': f"Electricity – {location or meter_id} ({tariff or 'standard tariff'})",
                'raw_quantity': float(norm_qty),
                'raw_unit': 'kWh',
                'normalized_quantity': float(norm_qty),
                'normalized_unit': 'kWh',
                'emission_factor': float(ef),
                'emission_factor_source': f'Grid EF {country.upper()} – CEA/IEA 2023',
                'co2e_kg': float(co2e),
                'source_row_id': f"{meter_id}_{period_start_raw}",
                'source_location': location,
                'source_raw_json': dict(row),
                'source_vendor': tariff,
            }
            flag = auto_flag(rec)
            rec['status'] = 'flagged' if flag else 'pending'
            rec['flag_reason'] = flag
            results.append(rec)

        except Exception as e:
            errors.append({'row': i + 2, 'error': str(e), 'data': dict(row)})

    return results, errors


# ════════════════════════════════════════════════════════════════════════════
# SOURCE 3: Corporate Travel – Concur/Navan-style CSV export
# Columns: trip_id, traveler, travel_type, origin, destination, travel_date,
#          return_date, cabin_class, distance_km, hotel_name, nights, transport_mode
# Distance not always given; we derive from airport codes when absent.
# ════════════════════════════════════════════════════════════════════════════

CABIN_CLASS_MULTIPLIER = {
    'economy': Decimal('1.0'),
    'economy_plus': Decimal('1.2'),
    'premium_economy': Decimal('1.6'),
    'business': Decimal('2.9'),
    'first': Decimal('4.0'),
}

TRANSPORT_MODE_MAP = {
    'flight': ('3', 'business_travel_air'),
    'air': ('3', 'business_travel_air'),
    'hotel': ('3', 'business_travel_hotel'),
    'accommodation': ('3', 'business_travel_hotel'),
    'taxi': ('3', 'business_travel_ground'),
    'car': ('3', 'business_travel_ground'),
    'car_rental': ('3', 'business_travel_ground'),
    'train': ('3', 'business_travel_ground'),
    'ground': ('3', 'business_travel_ground'),
    'rail': ('3', 'business_travel_ground'),
    'bus': ('3', 'business_travel_ground'),
}

def parse_travel(content: str) -> List[Dict]:
    """Parse Concur/Navan-style corporate travel CSV."""
    results = []
    errors = []

    reader = csv.DictReader(io.StringIO(content))

    col_map = {
        'trip_id': ['trip_id', 'Trip ID', 'TripID', 'booking_ref', 'Booking Ref'],
        'traveler': ['traveler', 'Traveler', 'Employee', 'employee_name', 'Name'],
        'travel_type': ['travel_type', 'Travel Type', 'Type', 'mode', 'Mode'],
        'origin': ['origin', 'Origin', 'From', 'departure', 'Origin Airport'],
        'destination': ['destination', 'Destination', 'To', 'arrival', 'Destination Airport'],
        'travel_date': ['travel_date', 'Travel Date', 'Date', 'departure_date', 'Check-in Date'],
        'return_date': ['return_date', 'Return Date', 'checkout_date', 'Check-out Date'],
        'cabin_class': ['cabin_class', 'Cabin Class', 'Class', 'class', 'Fare Class'],
        'distance_km': ['distance_km', 'Distance (km)', 'Distance', 'km'],
        'nights': ['nights', 'Nights', 'Num Nights', 'num_nights'],
        'transport_mode': ['transport_mode', 'Transport Mode', 'Ground Mode'],
        'amount': ['amount', 'Amount', 'Cost', 'cost'],
        'currency': ['currency', 'Currency'],
        'hotel_name': ['hotel_name', 'Hotel', 'Property', 'Accommodation'],
        'cost_center': ['cost_center', 'Cost Center', 'Department'],
    }

    def find(row, aliases):
        for alias in aliases:
            if alias in row:
                return str(row[alias]).strip()
        return ''

    for i, row in enumerate(reader):
        try:
            trip_id = find(row, col_map['trip_id']) or f'ROW_{i}'
            traveler = find(row, col_map['traveler'])
            travel_type = find(row, col_map['travel_type']).lower()
            origin = find(row, col_map['origin']).upper()
            destination = find(row, col_map['destination']).upper()
            travel_date_raw = find(row, col_map['travel_date'])
            return_date_raw = find(row, col_map['return_date'])
            cabin_class = find(row, col_map['cabin_class']).lower().replace(' ', '_')
            distance_raw = find(row, col_map['distance_km'])
            nights_raw = find(row, col_map['nights'])
            amount_raw = find(row, col_map['amount'])
            currency = find(row, col_map['currency']) or 'USD'
            hotel_name = find(row, col_map['hotel_name'])
            cost_center = find(row, col_map['cost_center'])

            activity_date = normalize_date(travel_date_raw)

            scope, category = TRANSPORT_MODE_MAP.get(travel_type, ('3', 'business_travel_air'))

            if category == 'business_travel_air':
                # Flight
                if distance_raw and float(distance_raw.replace(',', '')) > 0:
                    distance_km = Decimal(distance_raw.replace(',', ''))
                elif origin and destination:
                    distance_km = get_flight_distance_km(origin, destination)
                else:
                    distance_km = Decimal('2000')  # fallback

                # Duration-based factor
                if distance_km < 1000:
                    ef_base = EMISSION_FACTORS['flight_short_pkm']
                elif distance_km < 3500:
                    ef_base = EMISSION_FACTORS['flight_medium_pkm']
                else:
                    ef_base = EMISSION_FACTORS['flight_long_pkm']

                cabin_mult = CABIN_CLASS_MULTIPLIER.get(cabin_class, Decimal('1.0'))
                ef = ef_base * cabin_mult
                co2e = distance_km * ef
                norm_qty = distance_km
                norm_unit = 'km'
                desc = f"Flight {origin}→{destination} ({cabin_class or 'economy'})"
                ef_source = 'DEFRA 2023 Aviation (incl. RFI 1.9x)'

            elif category == 'business_travel_hotel':
                nights = Decimal(nights_raw) if nights_raw and nights_raw.replace('.', '').isdigit() else Decimal('1')
                if not nights or nights <= 0:
                    # Derive from date range
                    if return_date_raw:
                        checkout = normalize_date(return_date_raw)
                        nights = Decimal(str((checkout - activity_date).days)) or Decimal('1')
                    else:
                        nights = Decimal('1')
                ef = EMISSION_FACTORS['hotel_room_night']
                co2e = nights * ef
                norm_qty = nights
                norm_unit = 'nights'
                desc = f"Hotel – {hotel_name or destination} ({nights} night(s))"
                ef_source = 'DEFRA 2023 Hotels'

            else:  # ground
                if distance_raw and distance_raw.replace(',', '').replace('.', '').isdigit():
                    distance_km = Decimal(distance_raw.replace(',', ''))
                else:
                    distance_km = Decimal('50')  # default urban trip
                mode = travel_type if travel_type in ['taxi', 'train', 'car_rental', 'bus'] else 'taxi'
                ef_key = f'{mode}_km' if f'{mode}_km' in EMISSION_FACTORS else 'taxi_km'
                ef = EMISSION_FACTORS.get(ef_key, EMISSION_FACTORS['taxi_km'])
                co2e = distance_km * ef
                norm_qty = distance_km
                norm_unit = 'km'
                desc = f"Ground transport ({travel_type}) – {origin} to {destination}"
                ef_source = 'DEFRA 2023 Ground Transport'

            rec = {
                'scope': scope,
                'category': category,
                'activity_date': activity_date,
                'activity_description': desc,
                'raw_quantity': float(norm_qty),
                'raw_unit': norm_unit,
                'normalized_quantity': float(norm_qty),
                'normalized_unit': norm_unit,
                'emission_factor': float(ef),
                'emission_factor_source': ef_source,
                'co2e_kg': float(co2e),
                'source_row_id': trip_id,
                'source_location': f"{origin} → {destination}",
                'source_vendor': traveler,
                'source_cost_center': cost_center,
                'source_raw_json': dict(row),
            }
            flag = auto_flag(rec)
            rec['status'] = 'flagged' if flag else 'pending'
            rec['flag_reason'] = flag
            results.append(rec)

        except Exception as e:
            errors.append({'row': i + 2, 'error': str(e), 'data': dict(row)})

    return results, errors
