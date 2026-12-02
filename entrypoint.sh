#!/bin/sh
# Container start-up: wait for DB -> create tables/sample data -> admin user -> gunicorn
set -e
cd /app/backend
export FLASK_APP=wsgi.py

python wait_for_db.py
flask init-db

if [ -n "$ADMIN_USERNAME" ] && [ -n "$ADMIN_PASSWORD" ]; then
  flask create-admin            # no-op if the user already exists
else
  echo "ADMIN_USERNAME / ADMIN_PASSWORD not set: no admin account created."
fi

exec gunicorn wsgi:app \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --access-logfile - --error-logfile -
