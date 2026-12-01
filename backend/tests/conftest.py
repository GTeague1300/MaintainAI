
import pytest

from app import create_app
from app.extensions import db
from app.models import User
from flask_jwt_extended import create_access_token


@pytest.fixture
def app():
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-secret-key-for-maintainai-tests-123"
    })

    with app.app_context():
        db.create_all()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def admin_client(app):
    with app.app_context():
        admin = User(
            email="admin@test.com",
            password_hash="test-password-hash",
            first_name="Test",
            last_name="Admin",
            role="admin"
        )

        db.session.add(admin)
        db.session.commit()

        access_token = create_access_token(
            identity=str(admin.id),
            additional_claims={"role": admin.role}
        )

    test_client = app.test_client()
    test_client.environ_base["HTTP_AUTHORIZATION"] = (
        f"Bearer {access_token}"
    )

    return test_client


@pytest.fixture
def reporter_client(app):
    with app.app_context():
        reporter = User(
            email="reporter@test.com",
            password_hash="test-password-hash",
            first_name="Test",
            last_name="Reporter",
            role="reporter"
        )

        db.session.add(reporter)
        db.session.commit()

        access_token = create_access_token(
            identity=str(reporter.id),
            additional_claims={"role": reporter.role}
        )

    test_client = app.test_client()
    test_client.environ_base["HTTP_AUTHORIZATION"] = (
        f"Bearer {access_token}"
    )

    return test_client
