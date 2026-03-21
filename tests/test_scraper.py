"""Unit tests for the job offer scraper and email sender."""

from __future__ import annotations

import textwrap
import urllib.parse
from unittest.mock import MagicMock, patch

import pytest

from scraper.base import JobOffer
from scraper.public_sector import PlaceEmploiPublicScraper
from scraper.private_sector import IndeedScraper, HelloWorkScraper
from email_sender import _build_text_body, _build_html_body


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_offer(**kwargs) -> JobOffer:
    defaults = dict(
        title="Professeur de Mathématiques",
        employer="Lycée Victor Hugo",
        location="Paris (75)",
        url="https://example.com/offre/1",
        source="Place de l'emploi public",
        description="Poste de professeur de mathématiques.",
        contract_type="CDI",
    )
    defaults.update(kwargs)
    return JobOffer(**defaults)


# ---------------------------------------------------------------------------
# JobOffer
# ---------------------------------------------------------------------------

class TestJobOffer:
    def test_str_contains_key_fields(self):
        offer = make_offer()
        text = str(offer)
        assert "Professeur de Mathématiques" in text
        assert "Lycée Victor Hugo" in text
        assert "Paris (75)" in text
        assert "https://example.com/offre/1" in text

    def test_str_truncates_description(self):
        long_desc = "A" * 300
        offer = make_offer(description=long_desc)
        text = str(offer)
        assert "…" in text


# ---------------------------------------------------------------------------
# PlaceEmploiPublicScraper – JSON API path
# ---------------------------------------------------------------------------

FAKE_JSON_RESPONSE = [
    {
        "intitule": "Professeur de mathématiques",
        "employeur": {"nom": "Académie de Paris"},
        "lieuTravail": {"libelle": "Paris (75)"},
        "slug": "prof-maths-paris-123",
        "description": "Enseignement de mathématiques en lycée.",
        "typeContrat": "Titulaire",
    }
]


class TestPlaceEmploiPublicScraper:
    def _mock_response(self, json_data=None, text=None, status=200):
        resp = MagicMock()
        resp.status_code = status
        resp.raise_for_status = MagicMock()
        if json_data is not None:
            resp.json.return_value = json_data
            resp.text = ""
        else:
            resp.json.side_effect = ValueError("not json")
            resp.text = text or ""
        return resp

    def test_scrape_json_returns_offers(self):
        scraper = PlaceEmploiPublicScraper()
        with patch.object(scraper, "get", return_value=self._mock_response(json_data=FAKE_JSON_RESPONSE)):
            offers = scraper.scrape()

        assert len(offers) >= 1
        offer = offers[0]
        assert offer.title == "Professeur de mathématiques"
        assert offer.employer == "Académie de Paris"
        assert offer.location == "Paris (75)"
        assert offer.source == "Place de l'emploi public"
        assert "prof-maths-paris-123" in offer.url

    def test_scrape_deduplicates(self):
        scraper = PlaceEmploiPublicScraper()
        # Both keyword searches return the same item → should be deduped
        with patch.object(scraper, "get", return_value=self._mock_response(json_data=FAKE_JSON_RESPONSE)):
            offers = scraper.scrape()

        urls = [o.url for o in offers]
        assert len(urls) == len(set(urls))

    def test_scrape_handles_network_error(self):
        scraper = PlaceEmploiPublicScraper()
        with patch.object(scraper, "get", return_value=None):
            # Falls back to HTML scrape which also returns None → empty list
            with patch.object(scraper, "_scrape_html", return_value=[]):
                offers = scraper.scrape()
        assert offers == []

    def test_scrape_html_fallback(self):
        html = textwrap.dedent("""\
            <html><body>
              <article class="offre-emploi-card">
                <h2>Professeur de Maths</h2>
                <span class="employer">Lycée Carnot</span>
                <span class="location">Lyon (69)</span>
                <a href="/offre-emploi/prof-maths-1">Voir l'offre</a>
                <p>Poste en CDI</p>
              </article>
            </body></html>""")
        scraper = PlaceEmploiPublicScraper()
        resp = self._mock_response(text=html)
        with patch.object(scraper, "get", return_value=resp):
            offers = scraper._scrape_html("")
        assert len(offers) >= 1
        assert offers[0].title == "Professeur de Maths"
        assert offers[0].location == "Lyon (69)"
        assert "place-emploi-public.gouv.fr" in offers[0].url

    def _make_scraper_with_html(self, html: str):
        """Helper: return offers parsed from raw HTML via _scrape_html logic."""
        scraper = PlaceEmploiPublicScraper()
        soup = scraper.parse(html)
        offers = []
        cards = (
            soup.select("article.offre-emploi-card")
            or soup.select("li.offer-item")
            or soup.select("div.offer-card")
        )
        for card in cards:
            title_el = card.select_one("h2, h3, .offer-title")
            employer_el = card.select_one(".employer, .structure")
            location_el = card.select_one(".location, .lieu")
            link_el = card.select_one("a[href]")
            title = title_el.get_text(strip=True) if title_el else ""
            if not title:
                continue
            href = link_el["href"] if link_el else ""
            if href and not href.startswith("http"):
                href = "https://place-emploi-public.gouv.fr" + href
            offers.append(JobOffer(
                title=title,
                employer=employer_el.get_text(strip=True) if employer_el else "",
                location=location_el.get_text(strip=True) if location_el else "",
                url=href,
                source=scraper.source_name,
            ))
        return offers



# ---------------------------------------------------------------------------
# IndeedScraper
# ---------------------------------------------------------------------------

INDEED_HTML = textwrap.dedent("""\
    <html><body>
      <div class="job_seen_beacon">
        <h2 class="jobTitle"><a href="/rc/clk?jk=abc123"><span>Prof de Maths H/F</span></a></h2>
        <span class="companyName">Institut Privé Dupont</span>
        <div class="companyLocation">Marseille, Bouches-du-Rhône</div>
      </div>
    </body></html>""")


class TestIndeedScraper:
    def _mock_response(self, html: str):
        resp = MagicMock()
        resp.status_code = 200
        resp.raise_for_status = MagicMock()
        resp.text = html
        return resp

    def test_parse_indeed_html(self):
        scraper = IndeedScraper()
        offers = scraper._parse(INDEED_HTML)
        assert len(offers) == 1
        assert offers[0].title == "Prof de Maths H/F"
        assert offers[0].employer == "Institut Privé Dupont"
        assert offers[0].location == "Marseille, Bouches-du-Rhône"
        assert urllib.parse.urlparse(offers[0].url).netloc == "fr.indeed.com"

    def test_scrape_handles_network_error(self):
        scraper = IndeedScraper()
        with patch.object(scraper, "get", return_value=None):
            offers = scraper.scrape()
        assert offers == []


# ---------------------------------------------------------------------------
# HelloWorkScraper
# ---------------------------------------------------------------------------

HELLOWORK_HTML = textwrap.dedent("""\
    <html><body>
      <article>
        <h3>Enseignant Mathématiques CDI</h3>
        <span class="company-name">École Saint-Exupéry</span>
        <span class="location">Toulouse (31)</span>
        <span class="contract-type">CDI</span>
        <a href="/jobs/enseignant-maths-123">Voir l'offre</a>
      </article>
    </body></html>""")


class TestHelloWorkScraper:
    def test_parse_hellowork_html(self):
        scraper = HelloWorkScraper()
        offers = scraper._parse(HELLOWORK_HTML)
        assert len(offers) == 1
        assert offers[0].title == "Enseignant Mathématiques CDI"
        assert offers[0].contract_type == "CDI"
        assert urllib.parse.urlparse(offers[0].url).netloc == "www.hellowork.com"


# ---------------------------------------------------------------------------
# Email sender
# ---------------------------------------------------------------------------

class TestEmailBuilder:
    def test_text_body_empty_offers(self):
        body = _build_text_body([])
        assert "Aucune offre" in body

    def test_text_body_with_offers(self):
        offers = [
            make_offer(source="Place de l'emploi public"),
            make_offer(source="Indeed France"),
        ]
        body = _build_text_body(offers)
        assert "SECTEUR PUBLIC" in body
        assert "SECTEUR PRIVÉ" in body
        assert "Professeur de Mathématiques" in body

    def test_html_body_empty_offers(self):
        body = _build_html_body([])
        assert "Aucune offre" in body

    def test_html_body_with_offers(self):
        offers = [make_offer(), make_offer(source="Indeed France")]
        body = _build_html_body(offers)
        assert "<table" in body
        assert "Secteur Public" in body
        assert "Secteur Privé" in body
        assert urllib.parse.urlparse(offers[0].url).netloc == "example.com"

    def test_html_body_escapes_long_description(self):
        long_desc = "B" * 400
        offers = [make_offer(description=long_desc)]
        body = _build_html_body(offers)
        assert "…" in body


class TestSendEmail:
    def test_raises_when_no_credentials(self):
        from email_sender import send_email
        with patch("email_sender.EMAIL_SENDER", ""), \
             patch("email_sender.EMAIL_PASSWORD", ""), \
             patch("email_sender.EMAIL_RECIPIENT", ""):
            with pytest.raises(ValueError, match="EMAIL_SENDER"):
                send_email([])

    def test_sends_correctly_with_mock_smtp(self):
        from email_sender import send_email
        offers = [make_offer()]
        with patch("email_sender.EMAIL_SENDER", "sender@example.com"), \
             patch("email_sender.EMAIL_PASSWORD", "secret"), \
             patch("email_sender.EMAIL_RECIPIENT", "recipient@example.com"), \
             patch("smtplib.SMTP") as mock_smtp_class:
            mock_smtp = MagicMock()
            mock_smtp_class.return_value.__enter__ = MagicMock(return_value=mock_smtp)
            mock_smtp_class.return_value.__exit__ = MagicMock(return_value=False)
            send_email(offers)
            mock_smtp.sendmail.assert_called_once()
            args = mock_smtp.sendmail.call_args[0]
            assert args[0] == "sender@example.com"
            assert args[1] == "recipient@example.com"
