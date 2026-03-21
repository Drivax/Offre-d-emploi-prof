"""Base scraper class shared by all source-specific scrapers."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List

import requests
from bs4 import BeautifulSoup

from config import REQUEST_HEADERS, REQUEST_TIMEOUT

logger = logging.getLogger(__name__)


@dataclass
class JobOffer:
    """Represents a single job offer."""

    title: str
    employer: str
    location: str
    url: str
    source: str
    description: str = ""
    contract_type: str = ""

    def __str__(self) -> str:
        parts = [
            f"  Titre      : {self.title}",
            f"  Employeur  : {self.employer}",
            f"  Lieu       : {self.location}",
            f"  Contrat    : {self.contract_type}",
            f"  Source     : {self.source}",
            f"  URL        : {self.url}",
        ]
        if self.description:
            short_desc = self.description[:200].replace("\n", " ")
            parts.append(f"  Description: {short_desc}…")
        return "\n".join(parts)


class BaseScraper:
    """Base class providing a shared HTTP session and helper methods."""

    source_name: str = "Unknown"

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(REQUEST_HEADERS)

    def get(self, url: str, **kwargs) -> requests.Response | None:
        """Perform a GET request; return None on error."""
        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT, **kwargs)
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            logger.warning("GET %s failed: %s", url, exc)
            return None

    def parse(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    def scrape(self) -> List[JobOffer]:
        """Override in subclasses to return a list of JobOffer objects."""
        raise NotImplementedError
