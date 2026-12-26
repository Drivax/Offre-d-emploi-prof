"""Store offer fingerprints between runs. CI restores the JSON file from cache."""

from __future__ import annotations

import json
import logging
import os
from typing import List, Set

from scraper.base import JobOffer

logger = logging.getLogger(__name__)

SEEN_OFFERS_FILE = os.getenv("SEEN_OFFERS_FILE", "seen_offers.json")


def _fingerprint(offer: JobOffer) -> str:
    return offer.url or f"{offer.title}|{offer.employer}|{offer.location}"


def load_seen_fingerprints() -> Set[str]:
    try:
        with open(SEEN_OFFERS_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
            if isinstance(data, list):
                return set(data)
    except FileNotFoundError:
        return set()
    except (OSError, ValueError) as exc:
        logger.warning("Impossible de lire %s : %s", SEEN_OFFERS_FILE, exc)
    return set()


def save_seen_fingerprints(fingerprints: Set[str]) -> None:
    try:
        with open(SEEN_OFFERS_FILE, "w", encoding="utf-8") as fh:
            json.dump(sorted(fingerprints), fh, ensure_ascii=False, indent=2)
        logger.debug("%d empreinte(s) sauvegardée(s) dans %s", len(fingerprints), SEEN_OFFERS_FILE)
    except OSError as exc:
        logger.warning("Impossible d'écrire %s : %s", SEEN_OFFERS_FILE, exc)


def filter_new_offers(offers: List[JobOffer]) -> List[JobOffer]:
    """Keep duplicates within this batch, then record it for the next run."""
    seen = load_seen_fingerprints()
    current = set()
    new_offers = []
    for offer in offers:
        key = _fingerprint(offer)
        if key not in seen:
            new_offers.append(offer)
        current.add(key)
    seen.update(current)
    save_seen_fingerprints(seen)

    logger.info(
        "%d offre(s) au total, %d nouvelle(s) depuis la dernière exécution.",
        len(offers),
        len(new_offers),
    )
    return new_offers
