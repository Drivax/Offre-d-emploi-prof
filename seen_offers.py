"""Track previously seen job offers to avoid sending duplicate emails.

The fingerprints of all seen offers are persisted in a local JSON file
(default: ``seen_offers.json``).  In CI/CD the file is typically restored
from a cache so it survives across workflow runs without being committed to
the repository.
"""

from __future__ import annotations

import json
import logging
import os
from typing import List, Set

from scraper.base import JobOffer

logger = logging.getLogger(__name__)

# Path to the persistence file; can be overridden via environment variable.
SEEN_OFFERS_FILE = os.getenv("SEEN_OFFERS_FILE", "seen_offers.json")


def _fingerprint(offer: JobOffer) -> str:
    """Return a unique string that identifies *offer*.

    The URL is used when available because it is the most reliable identifier.
    For offers without a URL a composite key is built from title, employer and
    location.
    """
    if offer.url:
        return offer.url
    return f"{offer.title}|{offer.employer}|{offer.location}"


def load_seen_fingerprints() -> Set[str]:
    """Load previously seen offer fingerprints from the persistence file.

    Returns an empty set when the file does not exist or is unreadable.
    """
    if not os.path.exists(SEEN_OFFERS_FILE):
        return set()
    try:
        with open(SEEN_OFFERS_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
            if isinstance(data, list):
                return set(data)
    except (json.JSONDecodeError, IOError, ValueError) as exc:
        logger.warning("Impossible de lire %s : %s", SEEN_OFFERS_FILE, exc)
    return set()


def save_seen_fingerprints(fingerprints: Set[str]) -> None:
    """Persist *fingerprints* to the JSON file."""
    try:
        with open(SEEN_OFFERS_FILE, "w", encoding="utf-8") as fh:
            json.dump(sorted(fingerprints), fh, ensure_ascii=False, indent=2)
        logger.debug("%d empreinte(s) sauvegardée(s) dans %s", len(fingerprints), SEEN_OFFERS_FILE)
    except IOError as exc:
        logger.warning("Impossible d'écrire %s : %s", SEEN_OFFERS_FILE, exc)


def filter_new_offers(offers: List[JobOffer]) -> List[JobOffer]:
    """Return only the offers that have not been seen before.

    As a side-effect the seen-fingerprints file is updated with *all* offers
    in *offers* (both new and previously seen) so that subsequent runs do not
    re-report already-known offers.
    """
    seen = load_seen_fingerprints()
    new_offers = [o for o in offers if _fingerprint(o) not in seen]

    # Persist the union of old and current fingerprints.
    seen.update(_fingerprint(o) for o in offers)
    save_seen_fingerprints(seen)

    logger.info(
        "%d offre(s) au total, %d nouvelle(s) depuis la dernière exécution.",
        len(offers),
        len(new_offers),
    )
    return new_offers
