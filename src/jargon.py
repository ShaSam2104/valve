"""HVAC abbreviation dictionary and size conversion utilities."""

import re

# Common HVAC abbreviations
ABBREVIATIONS = {
    "CI": "Cast Iron",
    "DI": "Ductile Iron",
    "SS": "Stainless Steel",
    "SGI": "Spheroidal Graphite Iron",
    "EPDM": "Ethylene Propylene Diene Monomer",
    "PTFE": "Polytetrafluoroethylene",
    "B/F": "Butterfly",
    "BFV": "Butterfly Valve",
    "NRV": "Non Return Valve",
    "PRV": "Pressure Reducing Valve",
    "GV": "Gate Valve",
    "GLV": "Globe Valve",
    "BV": "Ball Valve",
    "CV": "Control Valve",
    "ABV": "Auto Balancing Valve",
    "FCU": "Fan Coil Unit",
    "AHU": "Air Handling Unit",
    "BMS": "Building Management System",
    "PN": "Pressure Nominal",
    "DN": "Diameter Nominal",
    "SRR": "Spherical Rubber Ring",
    "GI": "Galvanized Iron",
    "MS": "Mild Steel",
}

# Pipe size: inch string → mm
INCH_TO_MM = {
    '1/4': 8,
    '3/8': 10,
    '1/2': 15,
    '3/4': 20,
    '1': 25,
    '1-1/4': 32,
    '1.25': 32,
    '1-1/2': 40,
    '1.5': 40,
    '2': 50,
    '2-1/2': 65,
    '2.5': 65,
    '3': 80,
    '4': 100,
    '5': 125,
    '6': 150,
    '8': 200,
    '10': 250,
    '12': 300,
    '14': 350,
    '16': 400,
    '18': 450,
    '20': 500,
    '24': 600,
}


def parse_size_mm(size_str: str) -> float | None:
    """Parse a size string and return numeric mm value, or None if unparseable.

    Handles: '50 MM', '50MM', 'DN50', '2"', '2 inch', '2 Inch', '50mm dia', etc.
    """
    if not size_str:
        return None
    s = size_str.strip()

    # Try DN format: DN50, DN 50
    m = re.match(r'DN\s*(\d+)', s, re.IGNORECASE)
    if m:
        return float(m.group(1))

    # Try inch format: 2", 2 inch, 2-1/2", 1/2"
    # Fractional inches like 1-1/2" or 1/2"
    m = re.match(r'(\d+)\s*[-]\s*(\d+)/(\d+)\s*["\']?\s*(?:inch|in)?', s, re.IGNORECASE)
    if m:
        val = int(m.group(1)) + int(m.group(2)) / int(m.group(3))
        key = f'{m.group(1)}-{m.group(2)}/{m.group(3)}'
        return INCH_TO_MM.get(key, val * 25.4)

    m = re.match(r'(\d+)/(\d+)\s*["\']?\s*(?:inch|in)?', s, re.IGNORECASE)
    if m:
        val = int(m.group(1)) / int(m.group(2))
        key = f'{m.group(1)}/{m.group(2)}'
        return INCH_TO_MM.get(key, val * 25.4)

    # Whole inch: 2", 3", 2 inch
    m = re.match(r'(\d+(?:\.\d+)?)\s*["\']', s)
    if m:
        key = m.group(1).rstrip('0').rstrip('.')
        return INCH_TO_MM.get(key, float(m.group(1)) * 25.4)

    # Plain number with inch keyword
    m = re.match(r'(\d+(?:\.\d+)?)\s+inch', s, re.IGNORECASE)
    if m:
        key = m.group(1).rstrip('0').rstrip('.')
        return INCH_TO_MM.get(key, float(m.group(1)) * 25.4)

    # MM format: 50 MM, 50MM, 50mm, 50 mm dia
    m = re.match(r'(\d+(?:\.\d+)?)\s*(?:mm|MM)\b', s, re.IGNORECASE)
    if m:
        return float(m.group(1))

    # Just a number (assume mm if > 8, could be ambiguous)
    m = re.match(r'^(\d+(?:\.\d+)?)$', s.strip())
    if m:
        return float(m.group(1))

    return None


def normalize_rating(rating_str: str) -> str | None:
    """Normalize rating strings to canonical form.

    'PN 16', 'PN-16', 'PN16', 'Pn16' → 'PN16'
    'Class 150', 'CLASS-150', 'Class - 150' → 'CLASS150'
    """
    if not rating_str:
        return None
    s = rating_str.strip().upper()

    # PN format
    m = re.match(r'PN\s*[-]?\s*(\d+)', s)
    if m:
        return f'PN{m.group(1)}'

    # Class format
    m = re.match(r'CLASS\s*[-]?\s*(\d+)', s)
    if m:
        return f'CLASS{m.group(1)}'

    # If it's just a number, return as-is
    if s and s != '':
        return s

    return None
