#!/usr/bin/env bash
# Render build command — runs on every deploy
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate

# Seed demo data + owner login on first deploy only (safe to leave on; it's idempotent)
if [ "${SEED_ON_DEPLOY:-true}" = "true" ]; then
  python manage.py seed
fi
