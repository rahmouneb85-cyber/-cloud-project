# Campus University

Projet Cloud Computing : site web d'une université fictive avec Flask et PostgreSQL.

## Pages

- Accueil
- Départements
- Annonces
- À propos
- Admin : ajouter, modifier et supprimer des annonces

## Lancer le projet en local

1. Créer une base PostgreSQL vide.
2. Copier `.env.example` en `.env` et remplir les valeurs.
3. Installer les bibliothèques :

```
pip install -r backend/requirements.txt
```

4. Créer les tables et l'admin, puis lancer le site :

```
cd backend
flask --app wsgi.py init-db
flask --app wsgi.py create-admin
flask --app wsgi.py run
```

Le site est sur http://127.0.0.1:5000

## Docker (VM Ubuntu)

```
docker compose up --build -d
```

Le site est sur http://IP-DE-LA-VM:8000

## Render

- Build Command : `pip install -r backend/requirements.txt`
- Start Command : `cd backend && flask --app wsgi.py init-db && flask --app wsgi.py create-admin && gunicorn wsgi:app`
- Variables : `DATABASE_URL`, `SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `SESSION_COOKIE_SECURE`, `BEHIND_PROXY`, `PYTHON_VERSION`
