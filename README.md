# ⚡ Crash Test

Simulateur de décisions financières catastrophiques, façon jeu vidéo rétro. Tu entres ta pire idée, l'IA te montre ta vie dans 5 ans — et tu partages ton Game Over.

## Fonctionnalités (MVP)

- **Simulation IA** : niveau de personnage, barre de santé financière, timeline sur 5 ans, verdict punchline, total perdu
- **Récompense variable** : jamais deux fois le même verdict pour la même décision (~2 % de survivants "enrichis")
- **Page résultat publique** `/s/<slug>/` : partageable sans compte, timeline floutée pour les visiteurs (boucle virale)
- **Image OpenGraph générée** : visuel de partage automatique pour WhatsApp/X
- **Décision random** 🎲 : 60+ décisions absurdes pré-écrites
- **Rate limit** : 5 simulations / visiteur / jour
- **Multi-fournisseurs IA** : Gemini, Mistral, Groq, OpenRouter — clés gérées depuis l'admin Django, chiffrées (Fernet), bascule automatique en cas d'erreur ou de quota épuisé + override manuel

## Démarrage

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # puis édite DJANGO_SECRET_KEY
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- Site : http://127.0.0.1:8000/
- Admin : http://127.0.0.1:8000/admin/ → **Fournisseurs IA** → ajouter une clé (ex : gratuite sur [aistudio.google.com](https://aistudio.google.com))
- Utilise l'action **⚡ Tester les clés sélectionnées** pour vérifier une clé sans jouer de simulation

## Clés API gratuites

| Fournisseur | Où créer la clé | Modèle suggéré |
|---|---|---|
| Google Gemini | aistudio.google.com | `gemini-2.0-flash` |
| Mistral AI | console.mistral.ai | `mistral-small-latest` |
| Groq | console.groq.com | `llama-3.1-8b-instant` |
| OpenRouter | openrouter.ai (modèles `:free`) | `meta-llama/llama-3.1-8b-instruct:free` |

Ordre de priorité conseillé : Gemini (1), Mistral (2), Groq (3). La bascule est automatique.

## Stack

Django 5 · SQLite · Pillow (image OG) · cryptography (chiffrement des clés) · templates + CSS rétro maison (aucun framework front)

## Tests

```bash
python manage.py test core
```
