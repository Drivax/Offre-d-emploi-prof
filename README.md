# Offre-d-emploi-prof

Outil de **web scraping** pour récupérer automatiquement les offres d'emploi de **professeur de mathématiques** en France (secteur public **et** privé), avec envoi des résultats **par e-mail sur demande**.

---

## Fonctionnalités

| Fonctionnalité | Détail |
|---|---|
| Scraping secteur **public** | [Place de l'emploi public](https://place-emploi-public.gouv.fr) (portail officiel de l'État, académies incluses) |
| Scraping secteur **privé** | [Indeed France](https://fr.indeed.com), [APEC](https://www.apec.fr), [HelloWork](https://www.hellowork.com), [Jobijoba](https://www.jobijoba.com) |
| **Envoi par e-mail** | Corps HTML + texte brut, tableau récapitulatif par secteur |
| **CLI** | Options `--sector` et `--send-email` |

---

## Installation

```bash
# 1. Cloner le dépôt
git clone https://github.com/Drivax/Offre-d-emploi-prof.git
cd Offre-d-emploi-prof

# 2. Installer les dépendances Python
pip install -r requirements.txt
```

---

## Configuration de l'e-mail

Copiez le fichier d'exemple et renseignez vos identifiants :

```bash
cp .env.example .env
```

Éditez `.env` :

```dotenv
EMAIL_SENDER=votre_adresse@gmail.com
EMAIL_PASSWORD=votre_mot_de_passe_application   # mot de passe d'application Gmail
EMAIL_RECIPIENT=destinataire@example.com

# Optionnel (Gmail par défaut)
# SMTP_HOST=smtp.gmail.com
# SMTP_PORT=587
```

> **Astuce Gmail** : utilisez un [mot de passe d'application](https://myaccount.google.com/apppasswords)
> (nécessite la validation en deux étapes activée sur votre compte).

---

## Utilisation

### Afficher les offres dans le terminal

```bash
# Tous les secteurs (défaut)
python main.py

# Secteur public uniquement
python main.py --sector public

# Secteur privé uniquement
python main.py --sector private
```

### Récupérer et envoyer par e-mail

```bash
python main.py --send-email

# Exemple : public uniquement + envoi e-mail
python main.py --sector public --send-email
```

### Exemple de sortie terminal

```
============================================================
  OFFRES D'EMPLOI – PROFESSEUR DE MATHÉMATIQUES
  Total : 12 offres
============================================================

--- SECTEUR PUBLIC (3 offres) ---

[1] Professeur de mathématiques – Lycée Victor Hugo
  Titre      : Professeur de mathématiques
  Employeur  : Académie de Paris
  Lieu       : Paris (75)
  Contrat    : Titulaire
  Source     : Place de l'emploi public
  URL        : https://place-emploi-public.gouv.fr/offre-emploi/prof-maths-paris-123

...
```

---

## Structure du projet

```
.
├── main.py                  # Point d'entrée CLI
├── config.py                # Configuration (variables d'environnement)
├── email_sender.py          # Formatage et envoi des e-mails
├── scraper/
│   ├── __init__.py
│   ├── base.py              # Classe de base + dataclass JobOffer
│   ├── public_sector.py     # Scraper secteur public
│   └── private_sector.py   # Scrapers secteur privé
├── tests/
│   └── test_scraper.py      # Tests unitaires (pytest)
├── requirements.txt
├── .env.example             # Modèle de configuration
└── README.md
```

---

## Tests

```bash
pip install pytest
python -m pytest tests/ -v
```

---

## Dépendances principales

| Bibliothèque | Usage |
|---|---|
| `requests` | Requêtes HTTP |
| `beautifulsoup4` + `lxml` | Parsing HTML |
| `python-dotenv` | Chargement du fichier `.env` |
