"""Flask CLI commands: flask init-db, flask create-admin."""
import os

import click
from sqlalchemy import func

from extensions import db


def register_cli(app):
    @app.cli.command("init-db")
    @click.option("--no-seed", is_flag=True, help="Create tables only, skip sample data.")
    def init_db(no_seed):
        """Create the tables (schema.sql) and load sample data when the DB is empty."""
        from models import Department

        conn = db.session.connection()
        conn.exec_driver_sql(app.config["SCHEMA_FILE"].read_text(encoding="utf-8"))
        db.session.commit()
        click.echo("Schema applied.")
        if no_seed:
            return
        if db.session.scalar(db.select(func.count(Department.id))) == 0:
            db.session.connection().exec_driver_sql(app.config["SEED_FILE"].read_text(encoding="utf-8"))
            db.session.commit()
            click.echo("Sample data loaded.")
        else:
            click.echo("Data already present: seed skipped.")

    @app.cli.command("create-admin")
    @click.option("--username", envvar="ADMIN_USERNAME", help="Admin username (or ADMIN_USERNAME).")
    @click.option("--password", envvar="ADMIN_PASSWORD", help="Admin password (or ADMIN_PASSWORD).")
    @click.option("--update", is_flag=True, help="Reset the password if the user already exists.")
    def create_admin(username, password, update):
        """Create an administrator with a hashed password."""
        from models import AdminUser

        username = username or click.prompt("Username")
        if not password:
            password = click.prompt("Password", hide_input=True, confirmation_prompt=True)
        username = username.strip()
        if not 3 <= len(username) <= 50:
            raise click.ClickException("Username must be 3-50 characters.")
        if len(password) < 10:
            raise click.ClickException("Password must be at least 10 characters.")

        user = db.session.scalar(db.select(AdminUser).where(AdminUser.username == username))
        if user and not update:
            click.echo(f"Admin '{username}' already exists (use --update to reset the password).")
            return
        if not user:
            user = AdminUser(username=username)
            db.session.add(user)
        user.set_password(password)
        db.session.commit()
        click.echo(f"Admin '{username}' saved.")
