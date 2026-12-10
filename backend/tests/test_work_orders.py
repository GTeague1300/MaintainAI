
import pytest

from app.extensions import db
from app.models import User, Equipment, MaintenanceRequest, WorkOrder
from flask_jwt_extended import create_access_token


@pytest.fixture
def setup_records(app):
    with app.app_context():
        reporter = User(
            email="reporter@test.com",
            password_hash="test_hash",
            first_name="Test",
            last_name="Reporter",
            role="reporter"
        )

        engineer = User(
            email="engineer@test.com",
            password_hash="test_hash",
            first_name="Test",
            last_name="Engineer",
            role="engineer"
        )

        equipment = Equipment(
            name="Industrial Pump",
            description="Test pump",
            serial_number="PUMP-001",
            location="Factory",
            status="operational"
        )

        db.session.add_all([reporter, engineer, equipment])
        db.session.commit()

        maintenance_request = MaintenanceRequest(
            title="Pump making noise",
            description="Unusual noise coming from the pump",
            priority="high",
            status="open",
            user_id=reporter.id,
            equipment_id=equipment.id
        )

        db.session.add(maintenance_request)
        db.session.commit()

        return {
            "reporter_id": reporter.id,
            "engineer_id": engineer.id,
            "maintenance_request_id": maintenance_request.id
        }


@pytest.fixture
def assigned_engineer_client(app, setup_records):
    with app.app_context():
        access_token = create_access_token(
            identity=str(setup_records["engineer_id"]),
            additional_claims={"role": "engineer"}
        )

    test_client = app.test_client()
    test_client.environ_base["HTTP_AUTHORIZATION"] = (
        f"Bearer {access_token}"
    )
    return test_client


def test_get_work_orders_empty(admin_client):
    response = admin_client.get("/api/work-orders/")

    assert response.status_code == 200
    assert response.json == []


def test_create_work_order(admin_client, setup_records):
    response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect industrial pump",
        "description": "Investigate the unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"],
        "assigned_to": setup_records["engineer_id"]
    })

    assert response.status_code == 201
    assert response.json["work_order"]["title"] == "Inspect industrial pump"
    assert response.json["work_order"]["status"] == "assigned"
    assert response.json["work_order"]["assigned_to"] == setup_records["engineer_id"]


def test_create_work_order_without_engineer(admin_client, setup_records):
    response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect industrial pump",
        "description": "Investigate the unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    assert response.status_code == 201
    assert response.json["work_order"]["status"] == "open"
    assert response.json["work_order"]["assigned_to"] is None


def test_create_work_order_invalid_request(admin_client):
    response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Test description",
        "maintenance_request_id": 999
    })

    assert response.status_code == 404


def test_create_work_order_invalid_engineer(admin_client, setup_records):
    response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Test description",
        "maintenance_request_id": setup_records["maintenance_request_id"],
        "assigned_to": setup_records["reporter_id"]
    })

    assert response.status_code == 400


def test_get_work_order(admin_client, setup_records):
    create_response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Investigate unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    work_order_id = create_response.json["work_order"]["id"]

    response = admin_client.get(f"/api/work-orders/{work_order_id}")

    assert response.status_code == 200
    assert response.json["title"] == "Inspect pump"


def test_get_work_order_not_found(admin_client):
    response = admin_client.get("/api/work-orders/999")

    assert response.status_code == 404


def test_update_work_order(admin_client, setup_records):
    create_response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Investigate unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    work_order_id = create_response.json["work_order"]["id"]

    response = admin_client.put(
        f"/api/work-orders/{work_order_id}",
        json={
            "status": "in_progress",
            "title": "Repair industrial pump"
        }
    )

    assert response.status_code == 200
    assert response.json["work_order"]["title"] == "Repair industrial pump"
    assert response.json["work_order"]["status"] == "in_progress"


def test_complete_work_order(admin_client, setup_records):
    create_response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Investigate unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    work_order_id = create_response.json["work_order"]["id"]

    response = admin_client.put(
        f"/api/work-orders/{work_order_id}",
        json={"status": "completed"}
    )

    assert response.status_code == 200
    assert response.json["work_order"]["completed_at"] is not None


def test_update_work_order_invalid_status(admin_client, setup_records):
    create_response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Investigate unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    work_order_id = create_response.json["work_order"]["id"]

    response = admin_client.put(
        f"/api/work-orders/{work_order_id}",
        json={"status": "invalid"}
    )

    assert response.status_code == 400


def test_delete_work_order(admin_client, setup_records):
    create_response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Investigate unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    work_order_id = create_response.json["work_order"]["id"]

    response = admin_client.delete(f"/api/work-orders/{work_order_id}")

    # Work orders with history cannot be deleted.
    assert response.status_code == 409
    assert "cannot be deleted" in response.json["error"]

    get_response = admin_client.get(f"/api/work-orders/{work_order_id}")
    assert get_response.status_code == 200


def test_create_work_order_records_history(admin_client, setup_records):
    create_response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Investigate unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    work_order_id = create_response.json["work_order"]["id"]

    response = admin_client.get(
        f"/api/work-orders/{work_order_id}/history"
    )

    assert response.status_code == 200
    assert len(response.json) == 1
    assert response.json[0]["action"] == "created"
    assert response.json[0]["details"] == "Work order created"
    assert response.json[0]["changed_by"] is not None


def test_work_order_records_engineer_assignment(admin_client, setup_records):
    create_response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Investigate unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    work_order_id = create_response.json["work_order"]["id"]

    response = admin_client.put(
        f"/api/work-orders/{work_order_id}",
        json={"assigned_to": setup_records["engineer_id"]}
    )

    assert response.status_code == 200

    history_response = admin_client.get(
        f"/api/work-orders/{work_order_id}/history"
    )

    assert history_response.status_code == 200
    assert len(history_response.json) == 2
    assert history_response.json[0]["action"] == "engineer_assigned"
    assert "Test Engineer" in history_response.json[0]["details"]


def test_work_order_records_status_change(admin_client, setup_records):
    create_response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Investigate unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    work_order_id = create_response.json["work_order"]["id"]

    response = admin_client.put(
        f"/api/work-orders/{work_order_id}",
        json={"status": "in_progress"}
    )

    assert response.status_code == 200

    history_response = admin_client.get(
        f"/api/work-orders/{work_order_id}/history"
    )

    assert history_response.status_code == 200
    assert len(history_response.json) == 2

    status_entry = history_response.json[0]

    assert status_entry["action"] == "status_changed"
    assert status_entry["details"] == "Status changed from open to in_progress"


def test_get_history_for_nonexistent_work_order(admin_client):
    response = admin_client.get("/api/work-orders/999/history")

    assert response.status_code == 404
    assert response.json["error"] == "Work order not found"


# Authentication and permission tests

def test_get_work_orders_unauthenticated(client):
    response = client.get("/api/work-orders/")

    assert response.status_code == 401


def test_reporter_cannot_access_work_orders(reporter_client):
    response = reporter_client.get("/api/work-orders/")

    assert response.status_code == 403


def test_engineer_only_sees_assigned_work_orders(
    admin_client, assigned_engineer_client, setup_records
):
    admin_client.post("/api/work-orders/", json={
        "title": "Assigned pump inspection",
        "description": "Inspect the pump",
        "maintenance_request_id": setup_records["maintenance_request_id"],
        "assigned_to": setup_records["engineer_id"]
    })

    admin_client.post("/api/work-orders/", json={
        "title": "Unassigned pump inspection",
        "description": "Another inspection",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    response = assigned_engineer_client.get("/api/work-orders/")

    assert response.status_code == 200
    assert len(response.json) == 1
    assert response.json[0]["title"] == "Assigned pump inspection"


def test_engineer_can_update_assigned_work_order_status(
    admin_client, assigned_engineer_client, setup_records
):
    create_response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Investigate unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"],
        "assigned_to": setup_records["engineer_id"]
    })

    work_order_id = create_response.json["work_order"]["id"]

    response = assigned_engineer_client.put(
        f"/api/work-orders/{work_order_id}",
        json={"status": "in_progress"}
    )

    assert response.status_code == 200
    assert response.json["work_order"]["status"] == "in_progress"


def test_engineer_cannot_change_work_order_title(
    admin_client, assigned_engineer_client, setup_records
):
    create_response = admin_client.post("/api/work-orders/", json={
        "title": "Inspect pump",
        "description": "Investigate unusual noise",
        "maintenance_request_id": setup_records["maintenance_request_id"],
        "assigned_to": setup_records["engineer_id"]
    })

    work_order_id = create_response.json["work_order"]["id"]

    response = assigned_engineer_client.put(
        f"/api/work-orders/{work_order_id}",
        json={"title": "Change the title"}
    )

    assert response.status_code == 403


def test_engineer_cannot_create_work_order(
    assigned_engineer_client, setup_records
):
    response = assigned_engineer_client.post("/api/work-orders/", json={
        "title": "New work order",
        "description": "Test description",
        "maintenance_request_id": setup_records["maintenance_request_id"]
    })

    assert response.status_code == 403
