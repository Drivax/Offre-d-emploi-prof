"""Email sender – formats job offers and sends them via SMTP."""

from __future__ import annotations

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List

from scraper.base import JobOffer
from scraper.filters import detect_level, detect_subject
from scraper.estimates import (
    format_salary_estimate,
    format_living_cost,
    get_region_from_location,
    get_living_cost,
    SALARY_ESTIMATES_30_YEARS,
)
from config import EMAIL_PASSWORD, EMAIL_RECIPIENT, EMAIL_SENDER, SMTP_HOST, SMTP_PORT

logger = logging.getLogger(__name__)


def _build_text_body(offers: List[JobOffer]) -> str:
    """Build a plain-text email body from a list of job offers."""
    if not offers:
        return "Aucune offre d'emploi trouvée pour professeur de mathématiques."

    lines = [
        "Offres d'emploi – Professeur",
        "=" * 50,
        f"Nombre d'offres trouvées : {len(offers)}",
        "",
    ]

    public = [o for o in offers if o.source == "Place de l'emploi public"]
    private = [o for o in offers if o.source != "Place de l'emploi public"]

    if public:
        lines += [
            "SECTEUR PUBLIC",
            "-" * 40,
            "",
        ]
        for i, offer in enumerate(public, 1):
            lines.append(f"[{i}] {offer.title}")
            lines.append(str(offer))
            level = detect_level(offer)
            subject = detect_subject(offer)
            if level:
                lines.append(f"  Niveau     : {level}")
            if subject:
                lines.append(f"  Matière    : {subject}")
            if get_region_from_location(offer.location):
                lines.append(f"  {format_living_cost(offer.location)}")
            lines.append("")

    if private:
        lines += [
            "SECTEUR PRIVÉ",
            "-" * 40,
            "",
        ]
        for i, offer in enumerate(private, 1):
            lines.append(f"[{i}] {offer.title}")
            lines.append(str(offer))
            level = detect_level(offer)
            subject = detect_subject(offer)
            if level:
                lines.append(f"  Niveau     : {level}")
            if subject:
                lines.append(f"  Matière    : {subject}")
            if get_region_from_location(offer.location):
                lines.append(f"  {format_living_cost(offer.location)}")
            lines.append("")

    lines += [
        "",
        "=" * 50,
        format_salary_estimate(),
    ]

    return "\n".join(lines)


def _build_html_body(offers: List[JobOffer]) -> str:
    """Build an HTML email body from a list of job offers."""
    if not offers:
        return "<p>Aucune offre d'emploi trouvée pour professeur de mathématiques.</p>"

    public = [o for o in offers if o.source == "Place de l'emploi public"]
    private = [o for o in offers if o.source != "Place de l'emploi public"]

    def offer_rows(offer_list: List[JobOffer]) -> str:
        rows = []
        for offer in offer_list:
            url_html = (
                f'<a href="{offer.url}">{offer.url}</a>' if offer.url else "N/A"
            )
            desc = offer.description[:300] + "…" if len(offer.description) > 300 else offer.description
            level = detect_level(offer) or "–"
            subject = detect_subject(offer) or "–"

            # Living cost cells
            cost = get_living_cost(offer.location)
            region = get_region_from_location(offer.location)
            if cost and region:
                total = cost["monthly_cost"] + cost["avg_rent_1br"]
                living_html = (
                    f"<strong>{region}</strong><br>"
                    f"Dépenses courantes : ~{cost['monthly_cost']} €/mois<br>"
                    f"Loyer studio/F1 : ~{cost['avg_rent_1br']} €/mois<br>"
                    f"<em>Total estimé : ~{total} €/mois</em>"
                )
            else:
                living_html = "Données non disponibles"

            rows.append(
                f"""
                <tr>
                  <td style="padding:8px;border:1px solid #ddd;font-weight:bold">
                    {offer.title}
                  </td>
                  <td style="padding:8px;border:1px solid #ddd">{offer.employer}</td>
                  <td style="padding:8px;border:1px solid #ddd">{offer.location}</td>
                  <td style="padding:8px;border:1px solid #ddd">{level}</td>
                  <td style="padding:8px;border:1px solid #ddd">{subject}</td>
                  <td style="padding:8px;border:1px solid #ddd">{offer.contract_type}</td>
                  <td style="padding:8px;border:1px solid #ddd">{offer.source}</td>
                  <td style="padding:8px;border:1px solid #ddd">{url_html}</td>
                </tr>
                <tr>
                  <td colspan="5" style="padding:8px;border:1px solid #ddd;
                      font-size:0.9em;color:#555">
                    {desc}
                  </td>
                  <td colspan="3" style="padding:8px;border:1px solid #ddd;
                      font-size:0.9em;color:#2c7a4b">
                    🏠 {living_html}
                  </td>
                </tr>"""
            )
        return "\n".join(rows)

    def section(title: str, offer_list: List[JobOffer]) -> str:
        if not offer_list:
            return ""
        return f"""
        <h2 style="color:#2c3e50">{title} ({len(offer_list)} offres)</h2>
        <table style="border-collapse:collapse;width:100%;font-family:Arial,sans-serif;
                      font-size:0.95em">
          <thead>
            <tr style="background:#2c3e50;color:#fff">
              <th style="padding:8px;border:1px solid #ddd">Intitulé</th>
              <th style="padding:8px;border:1px solid #ddd">Employeur</th>
              <th style="padding:8px;border:1px solid #ddd">Lieu</th>
              <th style="padding:8px;border:1px solid #ddd">Niveau</th>
              <th style="padding:8px;border:1px solid #ddd">Matière</th>
              <th style="padding:8px;border:1px solid #ddd">Contrat</th>
              <th style="padding:8px;border:1px solid #ddd">Source</th>
              <th style="padding:8px;border:1px solid #ddd">Lien</th>
            </tr>
          </thead>
          <tbody>
            {offer_rows(offer_list)}
          </tbody>
        </table>
        <br>"""

    # Salary estimate section
    salary_rows = ""
    for profile, data in SALARY_ESTIMATES_30_YEARS.items():
        salary_rows += f"""
        <tr>
          <td style="padding:8px;border:1px solid #ddd;font-weight:bold">{profile}</td>
          <td style="padding:8px;border:1px solid #ddd">{data['grade']}</td>
          <td style="padding:8px;border:1px solid #ddd">{data['typical_net']} €/mois</td>
          <td style="padding:8px;border:1px solid #ddd">
            {data['min_net']} – {data['max_net']} €/mois
          </td>
        </tr>"""

    salary_section = f"""
    <h2 style="color:#2c3e50">
      Estimation salariale – 30 ans d'expérience (Éducation Nationale, 2024)
    </h2>
    <table style="border-collapse:collapse;width:100%;font-family:Arial,sans-serif;
                  font-size:0.95em">
      <thead>
        <tr style="background:#2c7a4b;color:#fff">
          <th style="padding:8px;border:1px solid #ddd">Profil</th>
          <th style="padding:8px;border:1px solid #ddd">Grade</th>
          <th style="padding:8px;border:1px solid #ddd">Salaire typique</th>
          <th style="padding:8px;border:1px solid #ddd">Fourchette</th>
        </tr>
      </thead>
      <tbody>{salary_rows}</tbody>
    </table>
    <p style="font-size:0.85em;color:#666">
      Sources : grilles indiciaires MEN 2024, simulateur fonction publique.
    </p>
    <br>"""

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head><meta charset="utf-8"></head>
<body style="font-family:Arial,sans-serif;color:#333">
  <h1 style="color:#1a252f">
    Offres d'emploi – Professeur
  </h1>
  <p>Nombre total d'offres : <strong>{len(offers)}</strong></p>
  {section("Secteur Public", public)}
  {section("Secteur Privé", private)}
  {salary_section}
  <hr>
  <p style="font-size:0.8em;color:#999">
    Généré automatiquement par le scraper d'offres d'emploi.
  </p>
</body>
</html>"""
    return html


def send_email(offers: List[JobOffer]) -> None:
    """Send job offers by email using the credentials from config.

    Raises:
        ValueError: if email credentials are not configured.
        smtplib.SMTPException: on SMTP errors.
    """
    if not EMAIL_SENDER or not EMAIL_PASSWORD or not EMAIL_RECIPIENT:
        raise ValueError(
            "Les variables d'environnement EMAIL_SENDER, EMAIL_PASSWORD et "
            "EMAIL_RECIPIENT doivent être définies dans le fichier .env."
        )

    subject = f"Offres d'emploi – Professeur de Maths ({len(offers)} offres)"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECIPIENT

    text_part = MIMEText(_build_text_body(offers), "plain", "utf-8")
    html_part = MIMEText(_build_html_body(offers), "html", "utf-8")
    msg.attach(text_part)
    msg.attach(html_part)

    logger.info("Connexion à %s:%s …", SMTP_HOST, SMTP_PORT)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_SENDER, EMAIL_RECIPIENT, msg.as_string())

    logger.info("E-mail envoyé à %s", EMAIL_RECIPIENT)
