"""Scraper package – exposes all scrapers for convenience."""

from scraper.base import BaseScraper, JobOffer
from scraper.public_sector import PlaceEmploiPublicScraper
from scraper.private_sector import (
    ApecScraper,
    HelloWorkScraper,
    IndeedScraper,
    JobiJobaScraper,
)

__all__ = [
    "BaseScraper",
    "JobOffer",
    "PlaceEmploiPublicScraper",
    "ApecScraper",
    "HelloWorkScraper",
    "IndeedScraper",
    "JobiJobaScraper",
]
