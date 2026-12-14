
from app.extensions import db
from app.models import User
from argon2 import PasswordHasher


def test_register_user(client):
    response = client.post("/api/auth/register", json={
        "first_name": "John",
        "last_name": "Smith",
        "email": "john@example.com",
        "password": "password123"
    })

    assert response.status_code == 201
    assert response.json["user"]["email"] == "john@example.com"
    assert response.json["user"]["role"] == "reporter"
    assert "password" not in response.json["user"]
    assert "password_hash" not in response.json["user"]


def test_register_password_is_hashed(client, app):
    client.post("/api/auth/register", json={
        "first_name": "John",
        "last_name": "Smith",
        "email": "john@example.com",
        "password": "password123"
    })

    with app.app_context():
        user = User.query.filter_by(email="john@example.com").first()

        assert user.password_hash != "password123"
        assert PasswordHasher().verify(
            user.password_hash, "password123"
        )


def test_register_duplicate_email(client):
    user_data = {
        "first_name": "John",
        "last_name": "Smith",
        "email": "john@example.com",
        "password": "password123"
    }

    client.post("/api/auth/register", json=user_data)

    response = client.post("/api/auth/register", json=user_data)

    assert response.status_code == 409


def test_register_duplicate_email_case_insensitive(client):
    client.post("/api/auth/register", json={
        "first_name": "John",
        "last_name": "Smith",
        "email": "john@example.com",
        "password": "password123"
    })

    response = client.post("/api/auth/register", json={
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "JOHN@EXAMPLE.COM",
        "password": "password123"
    })

    assert response.status_code == 409


def test_register_missing_fields(client):
    response = client.post("/api/auth/register", json={
        "first_name": "John",
        "email": "john@example.com"
    })

    assert response.status_code == 400


def test_register_short_password(client):
    response = client.post("/api/auth/register", json={
        "first_name": "John",
        "last_name": "Smith",
        "email": "john@example.com",
        "password": "short"
    })

    assert response.status_code == 400


def test_register_cannot_choose_admin_role(client):
    response = client.post("/api/auth/register", json={
        "first_name": "John",
        "last_name": "Smith",
        "email": "john@example.com",
        "password": "password123",
        "role": "admin"
    })

    assert response.status_code == 201
    assert response.json["user"]["role"] == "reporter"


def test_register_invalid_json_type(client):
    response = client.post(
        "/api/auth/register",
        json=["John", "Smith", "john@example.com", "password123"]
    )

    assert response.status_code == 400


def test_login_success(client):
    client.post("/api/auth/register", json={
        "first_name": "John",
        "last_name": "Smith",
        "email": "john@example.com",
        "password": "password123"
    })

    response = client.post("/api/auth/login", json={
        "email": "john@example.com",
        "password": "password123"
    })

    assert response.status_code == 200
    assert "access_token" in response.json
    assert response.json["user"]["email"] == "john@example.com"


def test_login_wrong_password(client):
    client.post("/api/auth/register", json={
        "first_name": "John",
        "last_name": "Smith",
        "email": "john@example.com",
        "password": "password123"
    })

    response = client.post("/api/auth/login", json={
        "email": "john@example.com",
        "password": "wrongpassword"
    })

    assert response.status_code == 401


def test_login_unknown_email(client):
    response = client.post("/api/auth/login", json={
        "email": "unknown@example.com",
        "password": "password123"
    })

    assert response.status_code == 401


def test_login_inactive_account(client, app):
    with app.app_context():
        user = User(
            first_name="John",
            last_name="Smith",
            email="john@example.com",
            password_hash=PasswordHasher().hash("password123"),
            role="reporter",
            is_active=False
        )

        db.session.add(user)
        db.session.commit()

    response = client.post("/api/auth/login", json={
        "email": "john@example.com",
        "password": "password123"
    })

    assert response.status_code == 403


def test_login_missing_fields(client):
    response = client.post("/api/auth/login", json={
        "email": "john@example.com"
    })

    assert response.status_code == 400


def test_login_invalid_json_type(client):
    response = client.post(
        "/api/auth/login",
        json=["john@example.com", "password123"]
    )

    assert response.status_code == 400
