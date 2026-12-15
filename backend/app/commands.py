
import click
from flask.cli import with_appcontext
from argon2 import PasswordHasher
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import User


password_hasher = PasswordHasher()


@click.command("create-admin")
@with_appcontext
def create_admin():
    """Create an administrator account."""

    click.echo("Create MaintainAI administrator")

    first_name = click.prompt("First name").strip()
    last_name = click.prompt("Last name").strip()
    email = click.prompt("Email address").strip().lower()
    password = click.prompt(
        "Password",
        hide_input=True,
        confirmation_prompt=True
    )

    if not first_name or not last_name or not email:
        raise click.ClickException("Fields cannot be empty.")

    if len(password) < 8:
        raise click.ClickException(
            "Password must be at least 8 characters long."
        )

    existing_user = User.query.filter_by(email=email).first()

    if existing_user:
        raise click.ClickException(
            "An account with this email already exists."
        )

    admin = User(
        first_name=first_name,
        last_name=last_name,
        email=email,
        password_hash=password_hasher.hash(password),
        role="admin"
    )

    try:
        db.session.add(admin)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise click.ClickException(
            "Could not create administrator account."
        )

    click.echo(f"Administrator account created for {email}.")
