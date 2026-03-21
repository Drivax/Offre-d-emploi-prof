#!/usr/bin/env python3
"""Main entry point.

Usage
-----
  # Scrape and display offers in the terminal
  python main.py

  # Scrape and send the results by email
  python main.py --send-email

  # Scrape only the public sector
  python main.py --sector public

  # Scrape only the private sector
  python main.py --sector private

  # Combine flags
  python main.py --sector all --send-email
"""

from __future__ import annotations

import argparse
import logging
import sys
from typing import List

from scraper.base import JobOffer
from scraper.public_sector import PlaceEmploiPublicScraper
from scraper.private_sector import (
    ApecScraper,
    HelloWorkScraper,
    IndeedScraper,
    JobiJobaScraper,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scrape les offres d'emploi de professeur de maths en France."
    )
    parser.add_argument(
        "--sector",
        choices=["public", "private", "all"],
        default="all",
        help="Secteur à scraper : public, private ou all (défaut : all).",
    )
    parser.add_argument(
        "--send-email",
        action="store_true",
        help="Envoyer les résultats par e-mail (nécessite un fichier .env configuré).",
    )
    return parser.parse_args()


def run_scrapers(sector: str) -> List[JobOffer]:
    offers: List[JobOffer] = []

    public_scrapers = [PlaceEmploiPublicScraper()]
    private_scrapers = [
        IndeedScraper(),
        ApecScraper(),
        HelloWorkScraper(),
        JobiJobaScraper(),
    ]

    if sector in ("public", "all"):
        logger.info("=== Scraping secteur PUBLIC ===")
        for scraper in public_scrapers:
            try:
                results = scraper.scrape()
                offers.extend(results)
            except Exception as exc:
                logger.error("Erreur lors du scraping %s : %s", scraper.source_name, exc)

    if sector in ("private", "all"):
        logger.info("=== Scraping secteur PRIVÉ ===")
        for scraper in private_scrapers:
            try:
                results = scraper.scrape()
                offers.extend(results)
            except Exception as exc:
                logger.error("Erreur lors du scraping %s : %s", scraper.source_name, exc)

    return offers


def display_offers(offers: List[JobOffer]) -> None:
    if not offers:
        print("\nAucune offre trouvée.")
        return

    public = [o for o in offers if o.source == "Place de l'emploi public"]
    private = [o for o in offers if o.source != "Place de l'emploi public"]

    print(f"\n{'=' * 60}")
    print(f"  OFFRES D'EMPLOI – PROFESSEUR DE MATHÉMATIQUES")
    print(f"  Total : {len(offers)} offres")
    print(f"{'=' * 60}")

    if public:
        print(f"\n--- SECTEUR PUBLIC ({len(public)} offres) ---\n")
        for i, offer in enumerate(public, 1):
            print(f"[{i}] {offer.title}")
            print(offer)
            print()

    if private:
        print(f"\n--- SECTEUR PRIVÉ ({len(private)} offres) ---\n")
        for i, offer in enumerate(private, 1):
            print(f"[{i}] {offer.title}")
            print(offer)
            print()


def main() -> None:
    args = parse_args()

    logger.info("Démarrage du scraping (secteur : %s)", args.sector)
    offers = run_scrapers(args.sector)
    logger.info("Total : %d offres trouvées", len(offers))

    display_offers(offers)

    if args.send_email:
        from email_sender import send_email

        try:
            send_email(offers)
        except ValueError as exc:
            logger.error("Configuration e-mail manquante : %s", exc)
            sys.exit(1)
        except Exception as exc:
            logger.error("Échec de l'envoi de l'e-mail : %s", exc)
            sys.exit(1)


if __name__ == "__main__":
    main()
