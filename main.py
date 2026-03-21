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

  # Sort offers by region (groups offers by French région)
  python main.py --sort-by region

  # Sort offers alphabetically by location
  python main.py --sort-by location

  # Filter by département code or name
  python main.py --filter-department 75
  python main.py --filter-department "Seine-et-Marne"

  # Filter by région
  python main.py --filter-region "Île-de-France"

  # Filter by teaching level
  python main.py --filter-level lycée
  python main.py --filter-level collège

  # Filter by subject
  python main.py --filter-subject mathématiques
  python main.py --filter-subject physique

  # Show salary estimates for 30 years of experience
  python main.py --show-salary-estimate

  # Send email only when new offers exist (avoids duplicate emails)
  python main.py --send-email --only-new

  # Combine flags
  python main.py --sector all --sort-by region --filter-level lycée --send-email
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
from scraper.filters import (
    filter_by_department,
    filter_by_region,
    filter_by_level,
    filter_by_subject,
    sort_by_location,
    sort_by_region,
    group_by_region,
    detect_level,
    detect_subject,
)
from scraper.estimates import (
    format_salary_estimate,
    format_living_cost,
    get_region_from_location,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scrape les offres d'emploi de professeur en France."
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
    parser.add_argument(
        "--sort-by",
        choices=["location", "region"],
        default=None,
        dest="sort_by",
        help="Trier les offres : par lieu (location) ou par région (region).",
    )
    parser.add_argument(
        "--filter-department",
        default=None,
        dest="filter_department",
        metavar="DEPT",
        help=(
            "Filtrer les offres par département (code ou nom), "
            "ex. : 75, 'Bouches-du-Rhône'."
        ),
    )
    parser.add_argument(
        "--filter-region",
        default=None,
        dest="filter_region",
        metavar="REGION",
        help="Filtrer les offres par région, ex. : 'Île-de-France'.",
    )
    parser.add_argument(
        "--filter-level",
        default=None,
        dest="filter_level",
        metavar="LEVEL",
        help="Filtrer par niveau d'enseignement : collège, lycée, etc.",
    )
    parser.add_argument(
        "--filter-subject",
        default=None,
        dest="filter_subject",
        metavar="SUBJECT",
        help="Filtrer par matière : mathématiques, physique, etc.",
    )
    parser.add_argument(
        "--show-salary-estimate",
        action="store_true",
        dest="show_salary_estimate",
        help="Afficher une estimation de salaire pour 30 ans d'expérience.",
    )
    parser.add_argument(
        "--only-new",
        action="store_true",
        dest="only_new",
        help=(
            "N'envoyer l'e-mail que si de nouvelles offres ont été trouvées "
            "depuis la dernière exécution (compare avec seen_offers.json)."
        ),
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


def display_offers(offers: List[JobOffer], sort_by: str | None = None) -> None:
    if not offers:
        print("\nAucune offre trouvée.")
        return

    print(f"\n{'=' * 60}")
    print(f"  OFFRES D'EMPLOI – PROFESSEUR")
    print(f"  Total : {len(offers)} offres")
    print(f"{'=' * 60}")

    if sort_by == "region":
        # Group and display by région
        groups = group_by_region(offers)
        for region_name, region_offers in groups.items():
            print(f"\n{'─' * 60}")
            print(f"  RÉGION : {region_name} ({len(region_offers)} offre(s))")
            print(f"{'─' * 60}")
            for i, offer in enumerate(region_offers, 1):
                _print_offer(i, offer)
    else:
        # Default: group by sector (public / private)
        public = [o for o in offers if o.source == "Place de l'emploi public"]
        private = [o for o in offers if o.source != "Place de l'emploi public"]

        if public:
            print(f"\n--- SECTEUR PUBLIC ({len(public)} offres) ---\n")
            for i, offer in enumerate(public, 1):
                _print_offer(i, offer)

        if private:
            print(f"\n--- SECTEUR PRIVÉ ({len(private)} offres) ---\n")
            for i, offer in enumerate(private, 1):
                _print_offer(i, offer)


def _print_offer(index: int, offer: JobOffer) -> None:
    """Print a single offer with detected level, subject and living cost."""
    print(f"[{index}] {offer.title}")
    print(offer)

    level = detect_level(offer)
    subject = detect_subject(offer)
    if level:
        print(f"  Niveau     : {level}")
    if subject:
        print(f"  Matière    : {subject}")

    region = get_region_from_location(offer.location)
    if region:
        living = format_living_cost(offer.location)
        print(f"  {living}")

    print()


def main() -> None:
    args = parse_args()

    # Optionally show salary estimate before scraping
    if args.show_salary_estimate:
        print()
        print(format_salary_estimate())
        print()

    logger.info("Démarrage du scraping (secteur : %s)", args.sector)
    offers = run_scrapers(args.sector)
    logger.info("Total : %d offres trouvées", len(offers))

    # Apply filters
    if args.filter_department:
        offers = filter_by_department(offers, args.filter_department)
        logger.info(
            "Après filtre département '%s' : %d offres", args.filter_department, len(offers)
        )
    if args.filter_region:
        offers = filter_by_region(offers, args.filter_region)
        logger.info(
            "Après filtre région '%s' : %d offres", args.filter_region, len(offers)
        )
    if args.filter_level:
        offers = filter_by_level(offers, args.filter_level)
        logger.info(
            "Après filtre niveau '%s' : %d offres", args.filter_level, len(offers)
        )
    if args.filter_subject:
        offers = filter_by_subject(offers, args.filter_subject)
        logger.info(
            "Après filtre matière '%s' : %d offres", args.filter_subject, len(offers)
        )

    # Apply sort
    if args.sort_by == "location":
        offers = sort_by_location(offers)
    elif args.sort_by == "region":
        offers = sort_by_region(offers)

    display_offers(offers, sort_by=args.sort_by)

    if args.send_email:
        from email_sender import send_email

        email_offers = offers

        if args.only_new:
            from seen_offers import filter_new_offers

            email_offers = filter_new_offers(offers)
            if not email_offers:
                logger.info(
                    "Aucune nouvelle offre depuis la dernière exécution – "
                    "e-mail non envoyé."
                )
                return

        try:
            send_email(email_offers)
        except ValueError as exc:
            logger.error("Configuration e-mail manquante : %s", exc)
            sys.exit(1)
        except Exception as exc:
            logger.error("Échec de l'envoi de l'e-mail : %s", exc)
            sys.exit(1)


if __name__ == "__main__":
    main()
