#!/usr/bin/env bash
set -euo pipefail

pip install --upgrade pip
pip install -r requirements.txt

python manage.py migrate --no-input
python manage.py collectstatic --no-input

# Création du superuser admin au premier déploiement (idempotent).
if [ -n "${DJANGO_SUPERUSER_USERNAME:-}" ] && [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
    python manage.py createsuperuser --noinput 2>/dev/null \
        || echo "Superuser déjà existant — ignoré."
fi
