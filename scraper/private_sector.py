"""Scrapers for private-sector math teacher job offers in France.

Sources:
  - Indeed France   (https://fr.indeed.com)
  - APEC            (https://www.apec.fr)
  - HelloWork       (https://www.hellowork.com)
  - Jobijoba        (https://www.jobijoba.com)
"""

from __future__ import annotations

import logging
import urllib.parse
from typing import List

from scraper.base import BaseScraper, JobOffer

logger = logging.getLogger(__name__)


class IndeedScraper(BaseScraper):
    """Scrapes fr.indeed.com for math teacher job offers."""

    source_name = "Indeed France"

    _SEARCH_URL = (
        "https://fr.indeed.com/jobs"
        "?q={query}&l=France&sort=date&limit=25"
    )

    def scrape(self) -> List[JobOffer]:
        offers: List[JobOffer] = []
        for query in ("professeur mathématiques", "enseignant maths privé"):
            encoded = urllib.parse.quote(query)
            url = self._SEARCH_URL.format(query=encoded)
            resp = self.get(url)
            if resp is None:
                continue
            offers.extend(self._parse(resp.text))

        seen: set[str] = set()
        unique: List[JobOffer] = []
        for o in offers:
            if o.url not in seen:
                seen.add(o.url)
                unique.append(o)

        logger.info("[%s] %d offres trouvées", self.source_name, len(unique))
        return unique

    def _parse(self, html: str) -> List[JobOffer]:
        soup = self.parse(html)
        offers: List[JobOffer] = []

        # Indeed uses <div class="job_seen_beacon"> or <div class="tapItem"> cards
        cards = (
            soup.select("div.job_seen_beacon")
            or soup.select("div.tapItem")
            or soup.select("div[data-testid='slider_item']")
            or soup.select("li.css-1ac2h1w")
        )

        for card in cards:
            title_el = card.select_one("h2.jobTitle span, h2 a span, [data-testid='jobTitle']")
            employer_el = card.select_one(
                "span.companyName, [data-testid='company-name'], .css-1h7lukg"
            )
            location_el = card.select_one(
                "div.companyLocation, [data-testid='text-location'], .css-1restlb"
            )
            link_el = card.select_one("h2 a[href], a.jcs-JobTitle[href]")

            title = title_el.get_text(strip=True) if title_el else ""
            if not title:
                continue

            employer = employer_el.get_text(strip=True) if employer_el else ""
            location = location_el.get_text(strip=True) if location_el else ""
            href = link_el.get("href", "") if link_el else ""
            if href and not href.startswith("http"):
                href = "https://fr.indeed.com" + href

            offers.append(
                JobOffer(
                    title=title,
                    employer=employer,
                    location=location,
                    url=href,
                    source=self.source_name,
                )
            )
        return offers


class ApecScraper(BaseScraper):
    """Scrapes APEC for math teacher job offers via their public search API."""

    source_name = "APEC"

    # APEC exposes a REST/JSON search endpoint
    _API_URL = (
        "https://www.apec.fr/cms/webservices/rechercheOffre/results"
        "?motsCles={keyword}&lieu=0&niveauFormation=&typeContrat=&secteurActivite="
        "&fonctionnel=&experience=&salaire=&nombreOffresParPage=25&page=0&tri=0"
    )
    _OFFER_BASE = "https://www.apec.fr/candidat/recherche-emploi.html/emploi/"

    def scrape(self) -> List[JobOffer]:
        offers: List[JobOffer] = []
        for kw in ("professeur mathématiques", "enseignant mathématiques"):
            encoded = urllib.parse.quote(kw)
            url = self._API_URL.format(keyword=encoded)
            resp = self.get(url)
            if resp is None:
                continue

            try:
                data = resp.json()
            except ValueError:
                continue

            results = data.get("results") or data.get("offres") or []
            for item in results:
                if not isinstance(item, dict):
                    continue
                title = item.get("intitule") or item.get("title", "")
                employer = item.get("employeur") or item.get("societe", "")
                location = item.get("lieu") or item.get("ville", "")
                offer_id = item.get("offre") or item.get("id", "")
                href = self._OFFER_BASE + str(offer_id) if offer_id else ""
                description = item.get("description", "")

                if not title:
                    continue

                offers.append(
                    JobOffer(
                        title=title,
                        employer=str(employer),
                        location=str(location),
                        url=href,
                        source=self.source_name,
                        description=str(description),
                    )
                )

        logger.info("[%s] %d offres trouvées", self.source_name, len(offers))
        return offers


class HelloWorkScraper(BaseScraper):
    """Scrapes HelloWork for math teacher job offers."""

    source_name = "HelloWork"

    _SEARCH_URL = (
        "https://www.hellowork.com/fr-fr/emploi/recherche.html"
        "?k={query}&l=France&c=&ray=&p=1"
    )

    def scrape(self) -> List[JobOffer]:
        offers: List[JobOffer] = []
        for query in ("professeur mathématiques", "enseignant maths"):
            encoded = urllib.parse.quote(query)
            url = self._SEARCH_URL.format(query=encoded)
            resp = self.get(url)
            if resp is None:
                continue
            offers.extend(self._parse(resp.text))

        seen: set[str] = set()
        unique: List[JobOffer] = []
        for o in offers:
            if o.url not in seen:
                seen.add(o.url)
                unique.append(o)

        logger.info("[%s] %d offres trouvées", self.source_name, len(unique))
        return unique

    def _parse(self, html: str) -> List[JobOffer]:
        soup = self.parse(html)
        offers: List[JobOffer] = []

        # HelloWork uses <article> tags for job cards
        cards = (
            soup.select("article.tw-relative")
            or soup.select("article[data-id-offre]")
            or soup.select("li[data-id]")
            or soup.select("article")
        )

        for card in cards:
            title_el = card.select_one("h3, h2, .job-title, [data-testid='job-title']")
            employer_el = card.select_one(
                ".company-name, .employer, [data-testid='company']"
            )
            location_el = card.select_one(
                ".location, .city, [data-testid='location']"
            )
            contract_el = card.select_one(".contract-type, .contract, .tw-badge")
            link_el = card.select_one("a[href]")

            title = title_el.get_text(strip=True) if title_el else ""
            if not title:
                continue

            employer = employer_el.get_text(strip=True) if employer_el else ""
            location = location_el.get_text(strip=True) if location_el else ""
            contract = contract_el.get_text(strip=True) if contract_el else ""
            href = link_el.get("href", "") if link_el else ""
            if href and not href.startswith("http"):
                href = "https://www.hellowork.com" + href

            offers.append(
                JobOffer(
                    title=title,
                    employer=employer,
                    location=location,
                    url=href,
                    source=self.source_name,
                    contract_type=contract,
                )
            )
        return offers


class JobiJobaScraper(BaseScraper):
    """Scrapes Jobijoba for math teacher job offers."""

    source_name = "Jobijoba"

    _SEARCH_URL = (
        "https://www.jobijoba.com/fr/find_jobs/"
        "?q={query}&l=France&p=1"
    )

    def scrape(self) -> List[JobOffer]:
        offers: List[JobOffer] = []
        for query in ("professeur mathématiques", "enseignant maths"):
            encoded = urllib.parse.quote(query)
            url = self._SEARCH_URL.format(query=encoded)
            resp = self.get(url)
            if resp is None:
                continue
            offers.extend(self._parse(resp.text))

        seen: set[str] = set()
        unique: List[JobOffer] = []
        for o in offers:
            if o.url not in seen:
                seen.add(o.url)
                unique.append(o)

        logger.info("[%s] %d offres trouvées", self.source_name, len(unique))
        return unique

    def _parse(self, html: str) -> List[JobOffer]:
        soup = self.parse(html)
        offers: List[JobOffer] = []

        cards = (
            soup.select("article.job-item")
            or soup.select("div.job_offer")
            or soup.select("li.job-item")
            or soup.select("[data-job-id]")
        )

        for card in cards:
            title_el = card.select_one("h2, h3, .job-title, .title")
            employer_el = card.select_one(".company, .employer, .job-company")
            location_el = card.select_one(".location, .job-location, .city")
            contract_el = card.select_one(".contract, .job-contract")
            link_el = card.select_one("a[href]")

            title = title_el.get_text(strip=True) if title_el else ""
            if not title:
                continue

            employer = employer_el.get_text(strip=True) if employer_el else ""
            location = location_el.get_text(strip=True) if location_el else ""
            contract = contract_el.get_text(strip=True) if contract_el else ""
            href = link_el.get("href", "") if link_el else ""
            if href and not href.startswith("http"):
                href = "https://www.jobijoba.com" + href

            offers.append(
                JobOffer(
                    title=title,
                    employer=employer,
                    location=location,
                    url=href,
                    source=self.source_name,
                    contract_type=contract,
                )
            )
        return offers
