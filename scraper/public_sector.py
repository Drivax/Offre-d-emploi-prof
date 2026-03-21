"""Scrapers for public-sector math teacher job offers in France.

Sources:
  - Place de l'emploi public  (https://place-emploi-public.gouv.fr)
  - MENJ académies portals    (via the place-emploi-public search API)
"""

from __future__ import annotations

import logging
import urllib.parse
from typing import List

from scraper.base import BaseScraper, JobOffer

logger = logging.getLogger(__name__)


class PlaceEmploiPublicScraper(BaseScraper):
    """Scrapes https://place-emploi-public.gouv.fr for math teacher vacancies.

    The portal exposes a JSON search endpoint used by its own front-end, which
    we re-use here to avoid parsing the full SPA.
    """

    source_name = "Place de l'emploi public"

    _SEARCH_URL = (
        "https://place-emploi-public.gouv.fr/api/offre-emploi/search"
        "?keyword={keyword}&limit=50&offset=0"
    )
    _BASE_OFFER_URL = "https://place-emploi-public.gouv.fr/offre-emploi/"

    # Fallback HTML search page (when the JSON API is unavailable)
    _HTML_SEARCH_URL = (
        "https://place-emploi-public.gouv.fr/offre-emploi/"
        "?keyword={keyword}&limit=50"
    )

    def scrape(self) -> List[JobOffer]:
        offers: List[JobOffer] = []

        for keyword in ("professeur mathématiques", "enseignant mathématiques"):
            encoded = urllib.parse.quote(keyword)
            offers.extend(self._scrape_json(encoded))

        # De-duplicate by URL
        seen: set[str] = set()
        unique: List[JobOffer] = []
        for offer in offers:
            if offer.url not in seen:
                seen.add(offer.url)
                unique.append(offer)

        logger.info("[%s] %d offres trouvées", self.source_name, len(unique))
        return unique

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _scrape_json(self, encoded_keyword: str) -> List[JobOffer]:
        url = self._SEARCH_URL.format(keyword=encoded_keyword)
        resp = self.get(url)
        if resp is None:
            return self._scrape_html(encoded_keyword)

        try:
            data = resp.json()
        except ValueError:
            return self._scrape_html(encoded_keyword)

        # The API may return a dict with a "results" or "items" key,
        # or a raw list – handle both.
        raw_items = data if isinstance(data, list) else (
            data.get("results") or data.get("items") or data.get("offres") or []
        )

        offers: List[JobOffer] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            title = item.get("intitule") or item.get("title") or item.get("libelle", "")
            employer = (
                item.get("employeur", {}).get("nom")
                or item.get("employer")
                or item.get("structure", "")
            )
            location = (
                item.get("lieuTravail", {}).get("libelle")
                or item.get("location")
                or item.get("localisation", "")
            )
            slug = item.get("slug") or item.get("id") or ""
            offer_url = (
                item.get("url")
                or item.get("urlOffre")
                or (self._BASE_OFFER_URL + str(slug) if slug else "")
            )
            description = item.get("description") or item.get("descriptif", "")
            contract = (
                item.get("typeContrat")
                or item.get("contrat")
                or item.get("nature_emploi", "")
            )

            if not title:
                continue

            offers.append(
                JobOffer(
                    title=title,
                    employer=str(employer),
                    location=str(location),
                    url=offer_url,
                    source=self.source_name,
                    description=str(description),
                    contract_type=str(contract),
                )
            )
        return offers

    def _scrape_html(self, encoded_keyword: str) -> List[JobOffer]:
        """Fallback: parse the HTML search results page."""
        url = self._HTML_SEARCH_URL.format(keyword=encoded_keyword)
        resp = self.get(url)
        if resp is None:
            return []

        soup = self.parse(resp.text)
        offers: List[JobOffer] = []

        # The HTML structure uses <article> cards or <li> items with class
        # containing "offre" – we try multiple selectors for resilience.
        cards = (
            soup.select("article.offre-emploi-card")
            or soup.select("li.offer-item")
            or soup.select("div.offer-card")
            or soup.select("[data-testid='offer-card']")
        )

        for card in cards:
            title_el = card.select_one("h2, h3, .offer-title, .title")
            employer_el = card.select_one(".employer, .structure, .organisme")
            location_el = card.select_one(".location, .lieu, .localisation")
            link_el = card.select_one("a[href]")
            desc_el = card.select_one(".description, .excerpt, p")

            title = title_el.get_text(strip=True) if title_el else ""
            if not title:
                continue

            employer = employer_el.get_text(strip=True) if employer_el else ""
            location = location_el.get_text(strip=True) if location_el else ""
            href = link_el["href"] if link_el else ""
            if href and not href.startswith("http"):
                href = "https://place-emploi-public.gouv.fr" + href
            description = desc_el.get_text(strip=True) if desc_el else ""

            offers.append(
                JobOffer(
                    title=title,
                    employer=employer,
                    location=location,
                    url=href,
                    source=self.source_name,
                    description=description,
                )
            )
        return offers
