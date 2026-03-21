"""Unit tests for the job offer scraper and email sender."""

from __future__ import annotations

import textwrap
import urllib.parse
from unittest.mock import MagicMock, patch

import pytest

from scraper.base import JobOffer
from scraper.public_sector import PlaceEmploiPublicScraper
from scraper.private_sector import IndeedScraper, HelloWorkScraper
from scraper.estimates import (
    get_region_from_location,
    get_living_cost,
    format_living_cost,
    format_salary_estimate,
    SALARY_ESTIMATES_30_YEARS,
    LIVING_COST_BY_REGION,
)
from scraper.filters import (
    detect_level,
    detect_subject,
    filter_by_department,
    filter_by_region,
    filter_by_level,
    filter_by_subject,
    sort_by_location,
    sort_by_region,
    group_by_region,
)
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


# ---------------------------------------------------------------------------
# Estimates – region detection, living cost, salary
# ---------------------------------------------------------------------------

class TestGetRegionFromLocation:
    def test_dept_code_in_parens(self):
        assert get_region_from_location("Paris (75)") == "Île-de-France"

    def test_dept_code_two_digits_padded(self):
        assert get_region_from_location("Lyon (69)") == "Auvergne-Rhône-Alpes"

    def test_dom_dept_code(self):
        assert get_region_from_location("Pointe-à-Pitre (971)") == "Guadeloupe"

    def test_corse_2a_code(self):
        assert get_region_from_location("Ajaccio (2A)") == "Corse"

    def test_corse_2b_code(self):
        assert get_region_from_location("Bastia (2B)") == "Corse"

    def test_city_name_match(self):
        assert get_region_from_location("Marseille") == "Provence-Alpes-Côte d'Azur"

    def test_city_name_case_insensitive(self):
        assert get_region_from_location("TOULOUSE") == "Occitanie"

    def test_unknown_location_returns_none(self):
        assert get_region_from_location("Nowhere Special") is None

    def test_empty_string_returns_none(self):
        assert get_region_from_location("") is None


class TestGetLivingCost:
    def test_known_location_returns_dict(self):
        cost = get_living_cost("Paris (75)")
        assert cost is not None
        assert "monthly_cost" in cost
        assert "avg_rent_1br" in cost
        assert cost["monthly_cost"] > 0
        assert cost["avg_rent_1br"] > 0

    def test_unknown_location_returns_none(self):
        assert get_living_cost("Ville Inconnue") is None

    def test_all_regions_have_valid_data(self):
        for region, data in LIVING_COST_BY_REGION.items():
            assert data["monthly_cost"] > 0, f"monthly_cost missing for {region}"
            assert data["avg_rent_1br"] > 0, f"avg_rent_1br missing for {region}"
            assert data["description"], f"description missing for {region}"


class TestFormatLivingCost:
    def test_known_location_contains_amounts(self):
        text = format_living_cost("Paris (75)")
        assert "€" in text
        assert "Île-de-France" in text

    def test_unknown_location_fallback_message(self):
        text = format_living_cost("Nowhere")
        assert "non disponibles" in text


class TestFormatSalaryEstimate:
    def test_returns_string_with_profiles(self):
        text = format_salary_estimate()
        assert "Certifié" in text
        assert "Agrégé" in text
        assert "€" in text

    def test_salary_data_is_consistent(self):
        for profile, data in SALARY_ESTIMATES_30_YEARS.items():
            assert data["min_net"] <= data["typical_net"] <= data["max_net"], (
                f"Inconsistent salary range for {profile}"
            )


# ---------------------------------------------------------------------------
# Filters – detect_level, detect_subject, filter_*, sort_*, group_*
# ---------------------------------------------------------------------------

class TestDetectLevel:
    def test_detects_college(self):
        offer = make_offer(title="Professeur de Maths en collège")
        assert detect_level(offer) == "collège"

    def test_detects_lycee(self):
        offer = make_offer(title="Enseignant lycée – Mathématiques")
        assert detect_level(offer) == "lycée"

    def test_detects_lycee_professionnel(self):
        offer = make_offer(title="PLP Mathématiques lycée professionnel")
        assert detect_level(offer) == "lycée professionnel"

    def test_returns_none_when_no_level(self):
        offer = make_offer(title="Cours particuliers de maths", description="")
        assert detect_level(offer) is None

    def test_detects_level_from_description(self):
        offer = make_offer(
            title="Professeur de Maths",
            description="Poste en terminale et première.",
        )
        assert detect_level(offer) == "lycée"


class TestDetectSubject:
    def test_detects_maths(self):
        offer = make_offer(title="Professeur de Mathématiques")
        assert detect_subject(offer) == "mathématiques"

    def test_detects_physique_chimie(self):
        offer = make_offer(title="Enseignant Physique-Chimie", description="")
        assert detect_subject(offer) == "physique-chimie"

    def test_detects_svt(self):
        offer = make_offer(title="Prof SVT en collège", description="")
        assert detect_subject(offer) == "sciences de la vie et de la terre"

    def test_detects_informatique(self):
        offer = make_offer(title="Professeur NSI / Informatique", description="")
        assert detect_subject(offer) == "informatique"

    def test_returns_none_when_unknown(self):
        offer = make_offer(title="Poste administratif", description="")
        assert detect_subject(offer) is None


class TestFilterFunctions:
    def _offers(self):
        return [
            make_offer(title="Prof Maths lycée",    location="Paris (75)",   source="Place de l'emploi public"),
            make_offer(title="Prof Physique lycée", location="Lyon (69)",    source="Indeed France"),
            make_offer(title="Prof Maths collège",  location="Marseille (13)", source="HelloWork"),
        ]

    def test_filter_by_department_code(self):
        offers = self._offers()
        result = filter_by_department(offers, "75")
        assert len(result) == 1
        assert "Paris" in result[0].location

    def test_filter_by_department_name(self):
        offers = self._offers()
        result = filter_by_department(offers, "Lyon")
        assert len(result) == 1
        assert "Lyon" in result[0].location

    def test_filter_by_region(self):
        offers = self._offers()
        result = filter_by_region(offers, "Île-de-France")
        assert len(result) == 1
        assert "Paris" in result[0].location

    def test_filter_by_level_lycee(self):
        offers = self._offers()
        result = filter_by_level(offers, "lycée")
        assert all("lycée" in o.title.lower() for o in result)

    def test_filter_by_level_college(self):
        offers = self._offers()
        result = filter_by_level(offers, "collège")
        assert len(result) == 1
        assert "collège" in result[0].title.lower()

    def test_filter_by_subject_maths(self):
        offers = [
            make_offer(title="Prof Maths lycée",     location="Paris (75)",    description="Cours de mathématiques.", source="Place de l'emploi public"),
            make_offer(title="Prof Physique lycée",  location="Lyon (69)",     description="Cours de physique.",      source="Indeed France"),
            make_offer(title="Prof Maths collège",   location="Marseille (13)", description="Cours de mathématiques.", source="HelloWork"),
        ]
        result = filter_by_subject(offers, "math")
        assert len(result) == 2
        assert all("math" in o.title.lower() for o in result)

    def test_filter_returns_empty_when_no_match(self):
        offers = self._offers()
        result = filter_by_department(offers, "999")
        assert result == []


class TestSortAndGroup:
    def _offers(self):
        return [
            make_offer(title="A", location="Paris (75)"),
            make_offer(title="B", location="Lyon (69)"),
            make_offer(title="C", location="Marseille (13)"),
        ]

    def test_sort_by_location(self):
        offers = self._offers()
        sorted_offers = sort_by_location(offers)
        locations = [o.location for o in sorted_offers]
        assert locations == sorted(locations, key=str.lower)

    def test_sort_by_region(self):
        offers = self._offers()
        sorted_offers = sort_by_region(offers)
        # Should not raise and should return same count
        assert len(sorted_offers) == len(offers)

    def test_group_by_region(self):
        offers = self._offers()
        groups = group_by_region(offers)
        assert "Île-de-France" in groups
        assert "Auvergne-Rhône-Alpes" in groups
        assert "Provence-Alpes-Côte d'Azur" in groups
        # Each offer appears exactly once
        total = sum(len(v) for v in groups.values())
        assert total == len(offers)


# ---------------------------------------------------------------------------
# Email sender – updated bodies include level/subject/living cost/salary
# ---------------------------------------------------------------------------

class TestUpdatedEmailBodies:
    def test_text_body_includes_salary_estimate(self):
        offers = [make_offer(source="Place de l'emploi public")]
        body = _build_text_body(offers)
        assert "30 ans" in body
        assert "Certifié" in body

    def test_text_body_includes_living_cost_for_known_location(self):
        offers = [make_offer(location="Paris (75)", source="Place de l'emploi public")]
        body = _build_text_body(offers)
        assert "Île-de-France" in body
        assert "€" in body

    def test_html_body_includes_salary_table(self):
        offers = [make_offer()]
        body = _build_html_body(offers)
        assert "30 ans" in body
        assert "Certifié" in body
        assert "<table" in body

    def test_html_body_includes_level_and_subject_columns(self):
        offers = [make_offer()]
        body = _build_html_body(offers)
        assert "Niveau" in body
        assert "Matière" in body

    def test_html_body_includes_living_cost_for_known_location(self):
        offers = [make_offer(location="Paris (75)")]
        body = _build_html_body(offers)
        assert "Île-de-France" in body


# ---------------------------------------------------------------------------
# seen_offers – fingerprinting and deduplication
# ---------------------------------------------------------------------------

import json
import os
import tempfile

import seen_offers as so


class TestSeenOffers:
    """Tests for the seen_offers deduplication module."""

    def test_fingerprint_uses_url_when_present(self):
        offer = make_offer(url="https://example.com/job/42")
        assert so._fingerprint(offer) == "https://example.com/job/42"

    def test_fingerprint_falls_back_to_composite_key(self):
        offer = make_offer(url="")
        fp = so._fingerprint(offer)
        assert offer.title in fp
        assert offer.employer in fp
        assert offer.location in fp

    def test_load_seen_fingerprints_empty_when_no_file(self, tmp_path, monkeypatch):
        monkeypatch.setattr(so, "SEEN_OFFERS_FILE", str(tmp_path / "seen.json"))
        result = so.load_seen_fingerprints()
        assert result == set()

    def test_save_and_reload_fingerprints(self, tmp_path, monkeypatch):
        path = str(tmp_path / "seen.json")
        monkeypatch.setattr(so, "SEEN_OFFERS_FILE", path)
        fps = {"https://a.com", "https://b.com"}
        so.save_seen_fingerprints(fps)
        loaded = so.load_seen_fingerprints()
        assert loaded == fps

    def test_load_returns_empty_set_on_corrupt_file(self, tmp_path, monkeypatch):
        path = str(tmp_path / "seen.json")
        monkeypatch.setattr(so, "SEEN_OFFERS_FILE", path)
        with open(path, "w") as fh:
            fh.write("not valid json{{")
        result = so.load_seen_fingerprints()
        assert result == set()

    def test_filter_new_offers_returns_all_when_no_history(self, tmp_path, monkeypatch):
        monkeypatch.setattr(so, "SEEN_OFFERS_FILE", str(tmp_path / "seen.json"))
        offers = [make_offer(url=f"https://example.com/{i}") for i in range(3)]
        new = so.filter_new_offers(offers)
        assert new == offers

    def test_filter_new_offers_returns_empty_on_second_run(self, tmp_path, monkeypatch):
        monkeypatch.setattr(so, "SEEN_OFFERS_FILE", str(tmp_path / "seen.json"))
        offers = [make_offer(url="https://example.com/1")]
        so.filter_new_offers(offers)      # first run – marks as seen
        new = so.filter_new_offers(offers)  # second run – nothing new
        assert new == []

    def test_filter_new_offers_detects_only_genuinely_new(self, tmp_path, monkeypatch):
        monkeypatch.setattr(so, "SEEN_OFFERS_FILE", str(tmp_path / "seen.json"))
        old_offer = make_offer(url="https://example.com/old")
        new_offer = make_offer(url="https://example.com/new")
        so.filter_new_offers([old_offer])          # mark old_offer as seen
        new = so.filter_new_offers([old_offer, new_offer])
        assert new == [new_offer]

    def test_filter_new_offers_updates_seen_file(self, tmp_path, monkeypatch):
        path = str(tmp_path / "seen.json")
        monkeypatch.setattr(so, "SEEN_OFFERS_FILE", path)
        offers = [make_offer(url="https://example.com/1")]
        so.filter_new_offers(offers)
        assert os.path.exists(path)
        with open(path) as fh:
            data = json.load(fh)
        assert "https://example.com/1" in data

