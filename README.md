# ⚡ Crash Test

Simulateur de décisions financières catastrophiques, façon jeu vidéo rétro. Tu entres ta pire idée, l'IA te montre ta vie dans 5 ans — et tu partages ton Game Over.

## Fonctionnalités (MVP)

- **Simulation IA** : niveau de personnage, barre de santé financière, timeline sur 5 ans, verdict punchline, total perdu
- **Récompense variable** : jamais deux fois le même verdict pour la même décision (~2 % de survivants "enrichis")
- **Page résultat publique** `/s/<slug>/` : partageable sans compte, timeline floutée pour les visiteurs (boucle virale)
- **Image OpenGraph** générée et **stockée en base** (servie via `/og/<slug>.png`) — compatible avec les disques éphémères type Render free
- **Décision random** 🎲 : 60+ décisions absurdes pré-écrites
- **Rate limit** : 5 simulations / visiteur / jour
- **Multi-fournisseurs IA** : Gemini, Mistral, Groq, OpenRouter — clés gérées depuis l'admin Django, chiffrées (Fernet), bascule automatique en cas d'erreur ou de quota épuisé + override manuel

## Démarrage local

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # puis édite DJANGO_SECRET_KEY
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- Site : http://127.0.0.1:8000/ (SQLite par défaut, rien à configurer)
- Admin : http://127.0.0.1:8000/admin/ → **Fournisseurs IA** → ajouter une clé (gratuite sur [aistudio.google.com](https://aistudio.google.com))
- Action **⚡ Tester les clés sélectionnées** pour vérifier une clé sans jouer de simulation

## Clés API gratuites

| Fournisseur | Où créer la clé | Modèle suggéré |
|---|---|---|
| Google Gemini | aistudio.google.com | `gemini-2.0-flash` |
| Mistral AI | console.mistral.ai | `mistral-small-latest` |
| Groq | console.groq.com | `llama-3.1-8b-instant` |
| OpenRouter | openrouter.ai (modèles `:free`) | `meta-llama/llama-3.1-8b-instruct:free` |

Ordre de priorité conseillé : Gemini (1), Mistral (2), Groq (3). La bascule est automatique.

## Déploiement : Neon (base) + Render (site)

### 1. Créer la base Neon

1. Crée un projet sur [neon.tech](https://neon.tech) (offre gratuite)
2. Copie l'**URL de connexion "pooled"** (avec `-pooler` dans le host) :
   `postgresql://user:pass@ep-xxx-pooler.region.aws.neon.tech/crashitt?sslmode=require`

### 2. Déployer sur Render

**Option Blueprint (recommandée)** : le repo contient `render.yaml`.
Sur Render → **New → Blueprint** → sélectionne le repo → Render crée le service,
génère `DJANGO_SECRET_KEY` et `FERNET_MASTER_KEY` automatiquement.
Il ne reste qu'à coller la valeur de `DATABASE_URL` (l'URL Neon pooled) puis **Create**.

**Option manuelle** : New → Web Service → repo `josiace/crashitt` :
- Build command : `./build.sh`
- Start command : `gunicorn config.wsgi:application --workers 2 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT`
- Variables d'environnement :
  | Clé | Valeur |
  |---|---|
  | `DATABASE_URL` | l'URL Neon **pooled** |
  | `DJANGO_DEBUG` | `0` |
  | `DJANGO_SECRET_KEY` | un secret aléatoire |
  | `FERNET_MASTER_KEY` | un secret aléatoire (32+ caractères) |
  | `DJANGO_DB_SSL_REQUIRE` | `1` |

Les migrations et collectstatic tournent automatiquement à chaque déploiement (`build.sh`).

### 3. Créer le compte admin (sans Shell)

Ajoute ces variables d'environnement dans Render **avant le premier déploiement** :

```
DJANGO_SUPERUSER_USERNAME=ton-nom
DJANGO_SUPERUSER_EMAIL=toi@exemple.fr
DJANGO_SUPERUSER_PASSWORD=mot-de-passe-fort
```

Le build crée le superuser automatiquement (idempotent — ignoré s'il existe déjà).
Une fois ton compte créé, tu peux supprimer ces trois variables de Render.

Alternative avec Shell (si disponible) : `python manage.py createsuperuser`.

### Notes Neon
- Neon suspend les bases inactives (offre gratuite) : la première requête peut prendre ~1 s de plus
- L'URL **pooled** est celle qu'il faut utiliser côté Django (PgBouncer inclus)

## Stack

Django 5 · Postgres (Neon) · Whitenoise · Gunicorn · Pillow (image OG) · cryptography (chiffrement des clés) · templates + CSS rétro maison (aucun framework front)

## Tests

```bash
python manage.py test core
```
