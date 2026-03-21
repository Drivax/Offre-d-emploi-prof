"""Living cost and salary estimates for teachers in France.

Data sources (approximate, 2024):
  - Cost of living: INSEE, Numbeo, APUR
  - Salary grids: Education Nationale grilles indiciaires 2024
"""

from __future__ import annotations

import re
from typing import Dict, Optional


# ---------------------------------------------------------------------------
# Living cost estimates by région (approximate monthly expenses in euros for
# a single person EXCLUDING rent, plus average studio/1-br rent, 2024 data)
# ---------------------------------------------------------------------------

LIVING_COST_BY_REGION: Dict[str, Dict] = {
    "Île-de-France": {
        "monthly_cost": 1400,
        "avg_rent_1br": 1150,
        "description": "Coût de vie très élevé. Loyer moyen studio/F1 : ~1 150 €/mois.",
    },
    "Auvergne-Rhône-Alpes": {
        "monthly_cost": 1050,
        "avg_rent_1br": 700,
        "description": "Coût de vie modéré. Loyer moyen studio/F1 : ~700 €/mois.",
    },
    "Provence-Alpes-Côte d'Azur": {
        "monthly_cost": 1150,
        "avg_rent_1br": 850,
        "description": "Coût de vie élevé (surtout côte). Loyer moyen studio/F1 : ~850 €/mois.",
    },
    "Occitanie": {
        "monthly_cost": 980,
        "avg_rent_1br": 600,
        "description": "Coût de vie modéré. Loyer moyen studio/F1 : ~600 €/mois.",
    },
    "Nouvelle-Aquitaine": {
        "monthly_cost": 970,
        "avg_rent_1br": 580,
        "description": "Coût de vie modéré. Loyer moyen studio/F1 : ~580 €/mois.",
    },
    "Grand Est": {
        "monthly_cost": 920,
        "avg_rent_1br": 550,
        "description": "Coût de vie abordable. Loyer moyen studio/F1 : ~550 €/mois.",
    },
    "Hauts-de-France": {
        "monthly_cost": 900,
        "avg_rent_1br": 520,
        "description": "Coût de vie abordable. Loyer moyen studio/F1 : ~520 €/mois.",
    },
    "Normandie": {
        "monthly_cost": 930,
        "avg_rent_1br": 540,
        "description": "Coût de vie abordable. Loyer moyen studio/F1 : ~540 €/mois.",
    },
    "Bretagne": {
        "monthly_cost": 960,
        "avg_rent_1br": 580,
        "description": "Coût de vie modéré. Loyer moyen studio/F1 : ~580 €/mois.",
    },
    "Pays de la Loire": {
        "monthly_cost": 950,
        "avg_rent_1br": 570,
        "description": "Coût de vie modéré. Loyer moyen studio/F1 : ~570 €/mois.",
    },
    "Centre-Val de Loire": {
        "monthly_cost": 890,
        "avg_rent_1br": 520,
        "description": "Coût de vie abordable. Loyer moyen studio/F1 : ~520 €/mois.",
    },
    "Bourgogne-Franche-Comté": {
        "monthly_cost": 880,
        "avg_rent_1br": 510,
        "description": "Coût de vie abordable. Loyer moyen studio/F1 : ~510 €/mois.",
    },
    "Corse": {
        "monthly_cost": 1050,
        "avg_rent_1br": 680,
        "description": "Coût de vie modéré à élevé. Loyer moyen studio/F1 : ~680 €/mois.",
    },
    "Guadeloupe": {
        "monthly_cost": 1000,
        "avg_rent_1br": 650,
        "description": "Coût de vie modéré (DOM). Loyer moyen studio/F1 : ~650 €/mois.",
    },
    "Martinique": {
        "monthly_cost": 1000,
        "avg_rent_1br": 650,
        "description": "Coût de vie modéré (DOM). Loyer moyen studio/F1 : ~650 €/mois.",
    },
    "Guyane": {
        "monthly_cost": 1050,
        "avg_rent_1br": 700,
        "description": "Coût de vie modéré à élevé (DOM). Loyer moyen studio/F1 : ~700 €/mois.",
    },
    "La Réunion": {
        "monthly_cost": 1000,
        "avg_rent_1br": 650,
        "description": "Coût de vie modéré (DOM). Loyer moyen studio/F1 : ~650 €/mois.",
    },
    "Mayotte": {
        "monthly_cost": 850,
        "avg_rent_1br": 500,
        "description": "Coût de vie moins élevé (DOM). Loyer moyen studio/F1 : ~500 €/mois.",
    },
}

# ---------------------------------------------------------------------------
# Mapping: département code or city name → région
# ---------------------------------------------------------------------------

DEPT_TO_REGION: Dict[str, str] = {
    # Île-de-France
    "75": "Île-de-France",
    "77": "Île-de-France",
    "78": "Île-de-France",
    "91": "Île-de-France",
    "92": "Île-de-France",
    "93": "Île-de-France",
    "94": "Île-de-France",
    "95": "Île-de-France",
    # Auvergne-Rhône-Alpes
    "01": "Auvergne-Rhône-Alpes",
    "03": "Auvergne-Rhône-Alpes",
    "07": "Auvergne-Rhône-Alpes",
    "15": "Auvergne-Rhône-Alpes",
    "26": "Auvergne-Rhône-Alpes",
    "38": "Auvergne-Rhône-Alpes",
    "42": "Auvergne-Rhône-Alpes",
    "43": "Auvergne-Rhône-Alpes",
    "63": "Auvergne-Rhône-Alpes",
    "69": "Auvergne-Rhône-Alpes",
    "73": "Auvergne-Rhône-Alpes",
    "74": "Auvergne-Rhône-Alpes",
    # Provence-Alpes-Côte d'Azur
    "04": "Provence-Alpes-Côte d'Azur",
    "05": "Provence-Alpes-Côte d'Azur",
    "06": "Provence-Alpes-Côte d'Azur",
    "13": "Provence-Alpes-Côte d'Azur",
    "83": "Provence-Alpes-Côte d'Azur",
    "84": "Provence-Alpes-Côte d'Azur",
    # Occitanie
    "09": "Occitanie",
    "11": "Occitanie",
    "12": "Occitanie",
    "30": "Occitanie",
    "31": "Occitanie",
    "32": "Occitanie",
    "34": "Occitanie",
    "46": "Occitanie",
    "48": "Occitanie",
    "65": "Occitanie",
    "66": "Occitanie",
    "81": "Occitanie",
    "82": "Occitanie",
    # Nouvelle-Aquitaine
    "16": "Nouvelle-Aquitaine",
    "17": "Nouvelle-Aquitaine",
    "19": "Nouvelle-Aquitaine",
    "23": "Nouvelle-Aquitaine",
    "24": "Nouvelle-Aquitaine",
    "33": "Nouvelle-Aquitaine",
    "40": "Nouvelle-Aquitaine",
    "47": "Nouvelle-Aquitaine",
    "64": "Nouvelle-Aquitaine",
    "79": "Nouvelle-Aquitaine",
    "86": "Nouvelle-Aquitaine",
    "87": "Nouvelle-Aquitaine",
    # Grand Est
    "08": "Grand Est",
    "10": "Grand Est",
    "51": "Grand Est",
    "52": "Grand Est",
    "54": "Grand Est",
    "55": "Grand Est",
    "57": "Grand Est",
    "67": "Grand Est",
    "68": "Grand Est",
    "88": "Grand Est",
    # Hauts-de-France
    "02": "Hauts-de-France",
    "59": "Hauts-de-France",
    "60": "Hauts-de-France",
    "62": "Hauts-de-France",
    "80": "Hauts-de-France",
    # Normandie
    "14": "Normandie",
    "27": "Normandie",
    "50": "Normandie",
    "61": "Normandie",
    "76": "Normandie",
    # Bretagne
    "22": "Bretagne",
    "29": "Bretagne",
    "35": "Bretagne",
    "56": "Bretagne",
    # Pays de la Loire
    "44": "Pays de la Loire",
    "49": "Pays de la Loire",
    "53": "Pays de la Loire",
    "72": "Pays de la Loire",
    "85": "Pays de la Loire",
    # Centre-Val de Loire
    "18": "Centre-Val de Loire",
    "28": "Centre-Val de Loire",
    "36": "Centre-Val de Loire",
    "37": "Centre-Val de Loire",
    "41": "Centre-Val de Loire",
    "45": "Centre-Val de Loire",
    # Bourgogne-Franche-Comté
    "21": "Bourgogne-Franche-Comté",
    "25": "Bourgogne-Franche-Comté",
    "39": "Bourgogne-Franche-Comté",
    "58": "Bourgogne-Franche-Comté",
    "70": "Bourgogne-Franche-Comté",
    "71": "Bourgogne-Franche-Comté",
    "89": "Bourgogne-Franche-Comté",
    "90": "Bourgogne-Franche-Comté",
    # Corse
    "2A": "Corse",
    "2B": "Corse",
    # DOM-TOM
    "971": "Guadeloupe",
    "972": "Martinique",
    "973": "Guyane",
    "974": "La Réunion",
    "976": "Mayotte",
}

# City name → région (lower-cased for matching)
_CITY_TO_REGION: Dict[str, str] = {
    "paris": "Île-de-France",
    "versailles": "Île-de-France",
    "créteil": "Île-de-France",
    "creteil": "Île-de-France",
    "bobigny": "Île-de-France",
    "nanterre": "Île-de-France",
    "évry": "Île-de-France",
    "evry": "Île-de-France",
    "cergy": "Île-de-France",
    "lyon": "Auvergne-Rhône-Alpes",
    "grenoble": "Auvergne-Rhône-Alpes",
    "saint-étienne": "Auvergne-Rhône-Alpes",
    "saint etienne": "Auvergne-Rhône-Alpes",
    "clermont-ferrand": "Auvergne-Rhône-Alpes",
    "clermont ferrand": "Auvergne-Rhône-Alpes",
    "annecy": "Auvergne-Rhône-Alpes",
    "chambéry": "Auvergne-Rhône-Alpes",
    "chambery": "Auvergne-Rhône-Alpes",
    "marseille": "Provence-Alpes-Côte d'Azur",
    "nice": "Provence-Alpes-Côte d'Azur",
    "toulon": "Provence-Alpes-Côte d'Azur",
    "avignon": "Provence-Alpes-Côte d'Azur",
    "aix-en-provence": "Provence-Alpes-Côte d'Azur",
    "aix en provence": "Provence-Alpes-Côte d'Azur",
    "toulouse": "Occitanie",
    "montpellier": "Occitanie",
    "nîmes": "Occitanie",
    "nimes": "Occitanie",
    "perpignan": "Occitanie",
    "bordeaux": "Nouvelle-Aquitaine",
    "limoges": "Nouvelle-Aquitaine",
    "pau": "Nouvelle-Aquitaine",
    "strasbourg": "Grand Est",
    "metz": "Grand Est",
    "reims": "Grand Est",
    "nancy": "Grand Est",
    "mulhouse": "Grand Est",
    "lille": "Hauts-de-France",
    "amiens": "Hauts-de-France",
    "roubaix": "Hauts-de-France",
    "tourcoing": "Hauts-de-France",
    "rouen": "Normandie",
    "caen": "Normandie",
    "le havre": "Normandie",
    "rennes": "Bretagne",
    "brest": "Bretagne",
    "quimper": "Bretagne",
    "nantes": "Pays de la Loire",
    "angers": "Pays de la Loire",
    "le mans": "Pays de la Loire",
    "orléans": "Centre-Val de Loire",
    "orleans": "Centre-Val de Loire",
    "tours": "Centre-Val de Loire",
    "dijon": "Bourgogne-Franche-Comté",
    "besançon": "Bourgogne-Franche-Comté",
    "besancon": "Bourgogne-Franche-Comté",
    "ajaccio": "Corse",
    "bastia": "Corse",
    "pointe-à-pitre": "Guadeloupe",
    "fort-de-france": "Martinique",
    "cayenne": "Guyane",
    "saint-denis": "La Réunion",
    "mamoudzou": "Mayotte",
}


def get_region_from_location(location: str) -> Optional[str]:
    """Infer the French région from a free-form location string.

    Tries, in order:
      1. Department code in parentheses, e.g. "Paris (75)" → "Île-de-France"
      2. Three-digit DOM code, e.g. "(971)" → "Guadeloupe"
      3. Well-known city name match
      4. Department name fragment match via DEPT_TO_REGION keys

    Parameters
    ----------
    location:
        Free-form location string scraped from a job listing.

    Returns
    -------
    str or None
        The région name, or None if it cannot be determined.
    """
    if not location:
        return None

    location_str = location.strip()

    # 1. Department code in parentheses (e.g. "Paris (75)", "Guadeloupe (971)", "Ajaccio (2A)")
    dept_match = re.search(r'\((\d{1,3}[AB]?)\)', location_str, re.IGNORECASE)
    if dept_match:
        raw = dept_match.group(1).upper()
        # Corse: 2A / 2B — keep as-is
        if raw in ("2A", "2B"):
            dept_code = raw
        # DOM 3-digit codes — keep as-is
        elif len(raw) == 3 and raw.isdigit():
            dept_code = raw
        # Metropolitan 2-digit codes — zero-pad single digits
        else:
            dept_code = raw.zfill(2)
        if dept_code in DEPT_TO_REGION:
            return DEPT_TO_REGION[dept_code]

    # 2. City name match (lower-cased)
    loc_lower = location_str.lower()
    for city, region in _CITY_TO_REGION.items():
        if city in loc_lower:
            return region

    return None


def get_living_cost(location: str) -> Optional[Dict]:
    """Return living cost estimate dict for a given location string, or None."""
    region = get_region_from_location(location)
    if region:
        return LIVING_COST_BY_REGION.get(region)
    return None


def format_living_cost(location: str) -> str:
    """Return a human-readable living cost estimate for a location."""
    cost = get_living_cost(location)
    region = get_region_from_location(location)
    if cost and region:
        total = cost["monthly_cost"] + cost["avg_rent_1br"]
        return (
            f"Coût de vie estimé près de {location} ({region}) :\n"
            f"  • Dépenses courantes (hors loyer) : ~{cost['monthly_cost']} €/mois\n"
            f"  • Loyer moyen studio/F1           : ~{cost['avg_rent_1br']} €/mois\n"
            f"  • Total estimé (1 personne)       : ~{total} €/mois\n"
            f"  ℹ {cost['description']}"
        )
    return f"Coût de vie pour « {location} » : données non disponibles."


# ---------------------------------------------------------------------------
# Salary estimates for French Éducation Nationale teachers (2024 grid)
# Net monthly amounts after ~30 years of service.
# ---------------------------------------------------------------------------

SALARY_ESTIMATES_30_YEARS: Dict[str, Dict] = {
    "Certifié·e (CAPES / CAPET)": {
        "min_net": 3100,
        "max_net": 3700,
        "typical_net": 3400,
        "grade": "Hors classe (HC) ou Classe exceptionnelle (CE)",
        "note": (
            "Après 30 ans de service, un·e certifié·e atteint généralement "
            "la hors-classe (échelons 3-5) voire la classe exceptionnelle. "
            "Salaire net : 3 100 – 3 700 €/mois selon échelon et primes."
        ),
    },
    "Agrégé·e (AGREG)": {
        "min_net": 3600,
        "max_net": 4300,
        "typical_net": 3950,
        "grade": "Hors classe (HC) ou Classe exceptionnelle (CE)",
        "note": (
            "Après 30 ans de service, un·e agrégé·e atteint généralement "
            "la hors-classe (échelons 4-6) voire la classe exceptionnelle. "
            "Salaire net : 3 600 – 4 300 €/mois selon échelon et primes."
        ),
    },
    "PLP (Lycée professionnel)": {
        "min_net": 2900,
        "max_net": 3500,
        "typical_net": 3200,
        "grade": "Hors classe (HC)",
        "note": (
            "Après 30 ans de service, un·e PLP atteint généralement "
            "la hors-classe. "
            "Salaire net : 2 900 – 3 500 €/mois selon échelon et primes."
        ),
    },
}


def format_salary_estimate() -> str:
    """Return a formatted multi-line salary estimate for 30 years of experience."""
    lines = [
        "Estimation salariale – enseignant·e avec 30 ans d'expérience (Éducation Nationale, 2024) :",
        "─" * 70,
    ]
    for profile, data in SALARY_ESTIMATES_30_YEARS.items():
        lines.append(
            f"  {profile}"
        )
        lines.append(
            f"    Grade       : {data['grade']}"
        )
        lines.append(
            f"    Salaire net : ~{data['typical_net']} €/mois "
            f"(fourchette : {data['min_net']} – {data['max_net']} €)"
        )
        lines.append(f"    ℹ  {data['note']}")
        lines.append("")
    lines.append(
        "  Sources : grilles indiciaires MEN 2024, simulateur fonction publique."
    )
    return "\n".join(lines)
