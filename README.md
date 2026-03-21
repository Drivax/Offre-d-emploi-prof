# Offre-d-emploi-prof

Outil de **web scraping** pour récupérer automatiquement les offres d'emploi de **professeur de mathématiques** en France (secteur public **et** privé), avec envoi des résultats **par e-mail sur demande ou de façon planifiée**.

---

## Fonctionnalités

| Fonctionnalité | Détail |
|---|---|
| Scraping secteur **public** | [Place de l'emploi public](https://place-emploi-public.gouv.fr) (portail officiel de l'État, académies incluses) |
| Scraping secteur **privé** | [Indeed France](https://fr.indeed.com), [APEC](https://www.apec.fr), [HelloWork](https://www.hellowork.com), [Jobijoba](https://www.jobijoba.com) |
| **Envoi par e-mail** | Corps HTML + texte brut, tableau récapitulatif par secteur |
| **Nouvelles offres uniquement** | `--only-new` n'envoie l'e-mail que si des offres inédites ont été trouvées |
| **Planification automatique** | GitHub Actions (gratuit) : hebdomadaire ou quotidien, configurable via cron |
| **CLI** | Options `--sector`, `--send-email`, `--only-new`, `--sort-by`, etc. |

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

# Optionnel : chemin du fichier de suivi des offres déjà vues (défaut : seen_offers.json)
# SEEN_OFFERS_FILE=seen_offers.json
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

### Envoyer uniquement si nouvelles offres (`--only-new`)

Avec ce drapeau, l'e-mail n'est envoyé **que si au moins une offre est inédite**
par rapport à la dernière exécution.  Les offres déjà vues sont mémorisées dans
`seen_offers.json` (ignoré par Git, géré automatiquement).

```bash
# En local
python main.py --send-email --only-new

# Exemple complet
python main.py --sector all --sort-by region --send-email --only-new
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

## Automatisation de l'envoi d'e-mail (GitHub Actions)

Le workflow `.github/workflows/email_schedule.yml` utilise **GitHub Actions**
(gratuit pour les dépôts publics, 2 000 min/mois pour les privés) pour scraper
et envoyer l'e-mail automatiquement selon un planning.

### 1 – Configurer les secrets GitHub

Dans **Settings → Secrets and variables → Actions**, ajoutez les secrets suivants :

| Secret | Description |
|---|---|
| `EMAIL_SENDER` | Adresse e-mail expéditrice |
| `EMAIL_PASSWORD` | Mot de passe d'application Gmail |
| `EMAIL_RECIPIENT` | Adresse e-mail destinataire |
| `SMTP_HOST` | *(optionnel)* Serveur SMTP, défaut : `smtp.gmail.com` |
| `SMTP_PORT` | *(optionnel)* Port SMTP, défaut : `587` |

### 2 – Choisir la fréquence

Ouvrez `.github/workflows/email_schedule.yml` et ajustez la section `schedule` :

```yaml
on:
  schedule:
    # Hebdomadaire : chaque lundi à 07:00 UTC  (actif par défaut)
    - cron: "0 7 * * 1"
    # Quotidien   : chaque jour   à 07:00 UTC  (décommentez pour activer)
    # - cron: "0 7 * * *"
```

| Fréquence | Cron | Description |
|---|---|---|
| Hebdomadaire | `0 7 * * 1` | Lundi à 07:00 UTC |
| Quotidien | `0 7 * * *` | Chaque jour à 07:00 UTC |
| Personnalisé | `0 8 * * 2` | Mardi à 08:00 UTC, par exemple |

> Utilisez [crontab.guru](https://crontab.guru/) pour générer vos expressions cron.

### 3 – Déclenchement manuel

Dans **Actions → Scheduled Email Scraper → Run workflow**, vous pouvez lancer
manuellement le workflow et choisir si vous souhaitez envoyer uniquement les
nouvelles offres (`only_new = true/false`).

### Fonctionnement du filtre « nouvelles offres »

À chaque exécution, le workflow restaure un cache contenant `seen_offers.json`
(les empreintes des offres déjà envoyées).  Si aucune nouvelle offre n'est
détectée, **aucun e-mail n'est envoyé**, ce qui évite les doublons.  Le cache
est mis à jour automatiquement après chaque exécution.

---

## Structure du projet

```
.
├── main.py                   # Point d'entrée CLI
├── config.py                 # Configuration (variables d'environnement)
├── email_sender.py           # Formatage et envoi des e-mails
├── seen_offers.py            # Suivi des offres déjà vues (--only-new)
├── scraper/
│   ├── __init__.py
│   ├── base.py               # Classe de base + dataclass JobOffer
│   ├── public_sector.py      # Scraper secteur public
│   └── private_sector.py    # Scrapers secteur privé
├── .github/
│   └── workflows/
│       └── email_schedule.yml  # Workflow GitHub Actions planifié
├── tests/
│   └── test_scraper.py       # Tests unitaires (pytest)
├── requirements.txt
├── .env.example              # Modèle de configuration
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

