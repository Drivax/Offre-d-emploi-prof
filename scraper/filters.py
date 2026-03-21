"""Filtering and sorting utilities for job offers.

Functions
---------
detect_level(offer)     → teaching level string (collège, lycée…) or None
detect_subject(offer)   → subject string (mathématiques, physique…) or None
filter_by_department    → keep offers whose location contains the dept string
filter_by_region        → keep offers whose inferred région matches
filter_by_level         → keep offers whose detected level matches
filter_by_subject       → keep offers whose detected subject matches
sort_by_location        → sort alphabetically by location
sort_by_region          → sort by inferred région name
group_by_region         → {région: [JobOffer, …]} dict
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional

from scraper.base import JobOffer
from scraper.estimates import get_region_from_location


# ---------------------------------------------------------------------------
# Teaching level detection patterns
# ---------------------------------------------------------------------------

_LEVEL_PATTERNS: Dict[str, List[str]] = {
    "lycée professionnel": [
        r"\blyc[eé]e\s+professionnel\b",
        r"\bplp\b",
    ],
    "collège": [
        r"\bcoll[eè]ge\b",
        r"\b6[eè]me\b",
        r"\b5[eè]me\b",
        r"\b4[eè]me\b",
        r"\b3[eè]me\b",
    ],
    "lycée": [
        r"\blyc[eé]e\b",
        r"\b2nde\b",
        r"\bseconde\b",
        r"\bpremi[eè]re\b",
        r"\bterminale\b",
        r"\bbaccalaur[eé]at\b",
    ],
    "classes préparatoires": [
        r"\bclasses?\s+pr[eé]paratoires?\b",
        r"\bcpge\b",
        r"\bpr[eé]pa\b",
    ],
    "BTS / STS": [
        r"\bbts\b",
        r"\bsts\b",
    ],
    "enseignement supérieur": [
        r"\buniversit[eé]\b",
        r"\bsup[eé]rieur\b",
        r"\bfacult[eé]\b",
        r"\blicence\b",
        r"\bmaster\b",
        r"\bdoctorat\b",
    ],
}

# ---------------------------------------------------------------------------
# Subject detection patterns
# ---------------------------------------------------------------------------

_SUBJECT_PATTERNS: Dict[str, List[str]] = {
    "mathématiques": [
        r"\bmath[eé]matiques?\b",
        r"\bmaths?\b",
    ],
    "physique-chimie": [
        r"\bphysique[-\s]chimie\b",
        r"\bphysique\b",
        r"\bchimie\b",
    ],
    "sciences de la vie et de la terre": [
        r"\bsvt\b",
        r"\bsciences?\s+(?:de\s+la\s+)?vie\b",
        r"\bbiologie\b",
        r"\bg[eé]ologie\b",
    ],
    "informatique": [
        r"\binformatique\b",
        r"\bnsi\b",
        r"\bnum[eé]rique\b",
        r"\bprogrammation\b",
    ],
    "économie": [
        r"\b[eé]conomie\b",
        r"\bses\b",
        r"\bsciences?\s+[eé]conomiques?\b",
    ],
    "lettres / français": [
        r"\blettres?\b",
        r"\bfran[cç]ais\b",
        r"\blitt[eé]rature\b",
    ],
    "histoire-géographie": [
        r"\bhistoire[-\s]g[eé]ographie\b",
        r"\bhistoire\b",
        r"\bg[eé]ographie\b",
    ],
    "langues vivantes": [
        r"\blangues?\s+vivantes?\b",
        r"\banglais\b",
        r"\bespagnol\b",
        r"\ballemand\b",
        r"\bitalien\b",
        r"\bchinois\b",
    ],
    "éducation physique et sportive": [
        r"\beps\b",
        r"\b[eé]ducation\s+physique\b",
    ],
    "arts plastiques": [
        r"\barts?\s+plastiques?\b",
    ],
    "musique": [
        r"\bmusique\b",
    ],
    "philosophie": [
        r"\bphilosophie\b",
        r"\bphilo\b",
    ],
    "technologie": [
        r"\btechnologie\b",
    ],
}


def detect_level(offer: JobOffer) -> Optional[str]:
    """Detect the teaching level from an offer's title and description.

    Returns the first matching level key (e.g. "collège", "lycée"), or None.
    """
    text = f"{offer.title} {offer.description}"
    for level, patterns in _LEVEL_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return level
    return None


def detect_subject(offer: JobOffer) -> Optional[str]:
    """Detect the taught subject from an offer's title and description.

    Returns the first matching subject key (e.g. "mathématiques"), or None.
    """
    text = f"{offer.title} {offer.description}"
    for subject, patterns in _SUBJECT_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return subject
    return None


# ---------------------------------------------------------------------------
# Filter functions
# ---------------------------------------------------------------------------

def filter_by_department(offers: List[JobOffer], department: str) -> List[JobOffer]:
    """Keep offers whose location contains *department* (case-insensitive)."""
    dept_lower = department.lower().strip()
    return [o for o in offers if dept_lower in o.location.lower()]


def filter_by_region(offers: List[JobOffer], region: str) -> List[JobOffer]:
    """Keep offers whose inferred région matches *region* (case-insensitive partial)."""
    region_lower = region.lower().strip()
    result = []
    for offer in offers:
        offer_region = get_region_from_location(offer.location)
        if (offer_region and region_lower in offer_region.lower()) or (
            region_lower in offer.location.lower()
        ):
            result.append(offer)
    return result


def filter_by_level(offers: List[JobOffer], level: str) -> List[JobOffer]:
    """Keep offers whose detected teaching level matches *level* (partial, case-insensitive)."""
    level_lower = level.lower().strip()
    return [
        o for o in offers
        if (detected := detect_level(o)) is not None and level_lower in detected.lower()
    ]


def filter_by_subject(offers: List[JobOffer], subject: str) -> List[JobOffer]:
    """Keep offers whose detected subject matches *subject* (partial, case-insensitive)."""
    subject_lower = subject.lower().strip()
    result = []
    for offer in offers:
        detected = detect_subject(offer)
        if (detected and subject_lower in detected.lower()) or (
            subject_lower in offer.title.lower()
        ):
            result.append(offer)
    return result


# ---------------------------------------------------------------------------
# Sort functions
# ---------------------------------------------------------------------------

def sort_by_location(offers: List[JobOffer]) -> List[JobOffer]:
    """Return a new list sorted alphabetically by location string."""
    return sorted(offers, key=lambda o: o.location.lower())


def sort_by_region(offers: List[JobOffer]) -> List[JobOffer]:
    """Return a new list sorted by inferred région name, then by location."""
    def _key(offer: JobOffer) -> str:
        region = get_region_from_location(offer.location)
        return (region or "ZZZ") + offer.location.lower()

    return sorted(offers, key=_key)


def group_by_region(offers: List[JobOffer]) -> Dict[str, List[JobOffer]]:
    """Group offers into a dict keyed by région name (sorted)."""
    groups: Dict[str, List[JobOffer]] = {}
    for offer in offers:
        region = get_region_from_location(offer.location) or "Région inconnue"
        groups.setdefault(region, []).append(offer)
    return dict(sorted(groups.items()))
