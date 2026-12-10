
from flask import Blueprint, jsonify, request
from datetime import datetime, timezone
from flask_jwt_extended import jwt_required, get_jwt, get_jwt_identity

from app.extensions import db
from app.models import (
    WorkOrder,
    MaintenanceRequest,
    User,
    WorkOrderHistory
)


work_orders_bp = Blueprint("work_orders", __name__)


def current_user_id():
    return int(get_jwt_identity())


def require_admin():
    if get_jwt().get("role") != "admin":
        return jsonify({
            "error": "Administrator permissions required"
        }), 403

    return None


def engineer_can_access(work_order):
    return (
        get_jwt().get("role") == "engineer"
        and work_order.assigned_to == current_user_id()
    )


def serialize_work_order(work_order):
    return {
        "id": work_order.id,
        "title": work_order.title,
        "description": work_order.description,
        "status": work_order.status,
        "maintenance_request_id": work_order.maintenance_request_id,
        "assigned_to": work_order.assigned_to,
        "assigned_engineer": (
            f"{work_order.assigned_engineer.first_name} "
            f"{work_order.assigned_engineer.last_name}"
            if work_order.assigned_engineer else None
        ),
        "created_at": work_order.created_at.isoformat(),
        "completed_at": (
            work_order.completed_at.isoformat()
            if work_order.completed_at else None
        )
    }


def record_history(work_order_id, changed_by, action, details):
    history_entry = WorkOrderHistory(
        work_order_id=work_order_id,
        changed_by=changed_by,
        action=action,
        details=details
    )

    db.session.add(history_entry)


def serialize_history(history_entry):
    return {
        "id": history_entry.id,
        "work_order_id": history_entry.work_order_id,
        "changed_by": history_entry.changed_by,
        "changed_by_name": (
            f"{history_entry.user.first_name} "
            f"{history_entry.user.last_name}"
            if history_entry.user else None
        ),
        "action": history_entry.action,
        "details": history_entry.details,
        "created_at": history_entry.created_at.isoformat()
    }


# GET all work orders
@work_orders_bp.route("/", methods=["GET"])
@jwt_required()
def get_work_orders():
    role = get_jwt().get("role")

    if role == "admin":
        query = WorkOrder.query

    elif role == "engineer":
        query = WorkOrder.query.filter_by(
            assigned_to=current_user_id()
        )

    else:
        return jsonify({
            "error": "You do not have permission to view work orders"
        }), 403

    work_orders = query.order_by(
        WorkOrder.created_at.desc()
    ).all()

    return jsonify([
        serialize_work_order(work_order)
        for work_order in work_orders
    ]), 200


# GET one work order
@work_orders_bp.route("/<int:work_order_id>", methods=["GET"])
@jwt_required()
def get_work_order(work_order_id):
    work_order = db.session.get(WorkOrder, work_order_id)

    if not work_order:
        return jsonify({
            "error": "Work order not found"
        }), 404

    role = get_jwt().get("role")

    if role != "admin" and not engineer_can_access(work_order):
        return jsonify({
            "error": "You do not have permission to view this work order"
        }), 403

    return jsonify(serialize_work_order(work_order)), 200


# GET work order history
@work_orders_bp.route("/<int:work_order_id>/history", methods=["GET"])
@jwt_required()
def get_work_order_history(work_order_id):
    work_order = db.session.get(WorkOrder, work_order_id)

    if not work_order:
        return jsonify({
            "error": "Work order not found"
        }), 404

    role = get_jwt().get("role")

    if role != "admin" and not engineer_can_access(work_order):
        return jsonify({
            "error": "You do not have permission to view this work order"
        }), 403

    history = WorkOrderHistory.query.filter_by(
        work_order_id=work_order_id
    ).order_by(
        WorkOrderHistory.created_at.desc()
    ).all()

    return jsonify([
        serialize_history(entry)
        for entry in history
    ]), 200


# CREATE a work order (admin only)
@work_orders_bp.route("/", methods=["POST"])
@jwt_required()
def create_work_order():
    admin_error = require_admin()

    if admin_error:
        return admin_error

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Request body must contain a JSON object"
        }), 400

    title = data.get("title")
    description = data.get("description")
    maintenance_request_id = data.get("maintenance_request_id")
    assigned_to = data.get("assigned_to")

    if not isinstance(title, str) or not title.strip():
        return jsonify({"error": "A valid title is required"}), 400

    if not isinstance(description, str) or not description.strip():
        return jsonify({"error": "A valid description is required"}), 400

    if (
        not isinstance(maintenance_request_id, int)
        or isinstance(maintenance_request_id, bool)
    ):
        return jsonify({
            "error": "A valid maintenance request ID is required"
        }), 400

    maintenance_request = db.session.get(
        MaintenanceRequest,
        maintenance_request_id
    )

    if not maintenance_request:
        return jsonify({
            "error": "Maintenance request not found"
        }), 404

    engineer = None

    if assigned_to is not None:
        if (
            not isinstance(assigned_to, int)
            or isinstance(assigned_to, bool)
        ):
            return jsonify({
                "error": "Invalid assigned engineer ID"
            }), 400

        engineer = db.session.get(User, assigned_to)

        if (
            not engineer
            or engineer.role != "engineer"
            or not engineer.is_active
        ):
            return jsonify({
                "error": "Assigned user must be an active engineer"
            }), 400

    work_order = WorkOrder(
        title=title.strip(),
        description=description.strip(),
        maintenance_request_id=maintenance_request_id,
        assigned_to=assigned_to,
        status="assigned" if assigned_to else "open"
    )

    db.session.add(work_order)
    db.session.flush()

    user_id = current_user_id()

    record_history(
        work_order.id,
        user_id,
        "created",
        "Work order created"
    )

    if assigned_to is not None:
        engineer_name = f"{engineer.first_name} {engineer.last_name}"

        record_history(
            work_order.id,
            user_id,
            "engineer_assigned",
            f"Work order assigned to {engineer_name}"
        )

    db.session.commit()

    return jsonify({
        "message": "Work order created successfully",
        "work_order": serialize_work_order(work_order)
    }), 201


# UPDATE a work order
@work_orders_bp.route("/<int:work_order_id>", methods=["PUT"])
@jwt_required()
def update_work_order(work_order_id):
    work_order = db.session.get(WorkOrder, work_order_id)

    if not work_order:
        return jsonify({
            "error": "Work order not found"
        }), 404

    role = get_jwt().get("role")

    if role == "engineer":
        if not engineer_can_access(work_order):
            return jsonify({
                "error": "You can only update work orders assigned to you"
            }), 403

    elif role != "admin":
        return jsonify({
            "error": "You do not have permission to update work orders"
        }), 403

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "Request body must contain update fields"
        }), 400

    if role == "engineer":
        allowed_fields = ["status"]
        allowed_statuses = ["in_progress", "completed"]
    else:
        allowed_fields = [
            "title",
            "description",
            "assigned_to",
            "maintenance_request_id",
            "status"
        ]
        allowed_statuses = [
            "open",
            "assigned",
            "in_progress",
            "completed",
            "cancelled"
        ]

    # Engineers can only update the status of their assigned work orders.
    if role == "engineer" and any(key != "status" for key in data):
        return jsonify({
        "error": "Engineers can only update work order status"
    }), 403

    if any(key not in allowed_fields for key in data):
        return jsonify({
        "error": "Invalid update fields"
    }), 400

    # Store existing values to identify changes
    old_title = work_order.title
    old_description = work_order.description
    old_assigned_to = work_order.assigned_to
    old_request_id = work_order.maintenance_request_id
    old_status = work_order.status

    if "title" in data:
        if not isinstance(data["title"], str) or not data["title"].strip():
            return jsonify({"error": "A valid title is required"}), 400

        work_order.title = data["title"].strip()

    if "description" in data:
        if (
            not isinstance(data["description"], str)
            or not data["description"].strip()
        ):
            return jsonify({
                "error": "A valid description is required"
            }), 400

        work_order.description = data["description"].strip()

    if "assigned_to" in data:
        assigned_to = data["assigned_to"]

        if assigned_to is not None:
            if (
                not isinstance(assigned_to, int)
                or isinstance(assigned_to, bool)
            ):
                return jsonify({
                    "error": "Invalid assigned engineer ID"
                }), 400

            engineer = db.session.get(User, assigned_to)

            if (
                not engineer
                or engineer.role != "engineer"
                or not engineer.is_active
            ):
                return jsonify({
                    "error": "Assigned user must be an active engineer"
                }), 400

        work_order.assigned_to = assigned_to

    if "maintenance_request_id" in data:
        request_id = data["maintenance_request_id"]

        if (
            not isinstance(request_id, int)
            or isinstance(request_id, bool)
        ):
            return jsonify({
                "error": "Invalid maintenance request ID"
            }), 400

        maintenance_request = db.session.get(
            MaintenanceRequest, request_id
        )

        if not maintenance_request:
            return jsonify({
                "error": "Maintenance request not found"
            }), 404

        work_order.maintenance_request_id = request_id

    if "status" in data:
        if data["status"] not in allowed_statuses:
            return jsonify({
                "error": "Invalid work order status"
            }), 400

        work_order.status = data["status"]

    # Update completion timestamp
    if work_order.status == "completed":
        if work_order.completed_at is None:
            work_order.completed_at = datetime.now(timezone.utc)
    else:
        work_order.completed_at = None

    user_id = current_user_id()

    # Record changes in the history table
    if old_title != work_order.title:
        record_history(
            work_order.id,
            user_id,
            "details_updated",
            f"Title changed from '{old_title}' to '{work_order.title}'"
        )

    if old_description != work_order.description:
        record_history(
            work_order.id,
            user_id,
            "details_updated",
            "Work order description updated"
        )

    if old_assigned_to != work_order.assigned_to:
        if work_order.assigned_to is None:
            details = "Engineer assignment removed"
            action = "engineer_unassigned"
        else:
            new_engineer = db.session.get(User, work_order.assigned_to)
            engineer_name = (
                f"{new_engineer.first_name} {new_engineer.last_name}"
            )
            details = f"Work order assigned to {engineer_name}"
            action = "engineer_assigned"

        record_history(
            work_order.id,
            user_id,
            action,
            details
        )

    if old_request_id != work_order.maintenance_request_id:
        record_history(
            work_order.id,
            user_id,
            "request_changed",
            f"Linked maintenance request changed from {old_request_id} "
            f"to {work_order.maintenance_request_id}"
        )

    if old_status != work_order.status:
        record_history(
            work_order.id,
            user_id,
            "status_changed",
            f"Status changed from {old_status} to {work_order.status}"
        )

    db.session.commit()

    return jsonify({
        "message": "Work order updated successfully",
        "work_order": serialize_work_order(work_order)
    }), 200


# DELETE a work order (admin only)
@work_orders_bp.route("/<int:work_order_id>", methods=["DELETE"])
@jwt_required()
def delete_work_order(work_order_id):
    admin_error = require_admin()

    if admin_error:
        return admin_error

    work_order = db.session.get(WorkOrder, work_order_id)

    if not work_order:
        return jsonify({
            "error": "Work order not found"
        }), 404

    history_exists = WorkOrderHistory.query.filter_by(
        work_order_id=work_order_id
    ).first()

    if history_exists:
        return jsonify({
            "error": "Work orders with history cannot be deleted. "
                    "Cancel the work order instead."
        }), 409

    db.session.delete(work_order)
    db.session.commit()

    return jsonify({
        "message": "Work order deleted successfully"
    }), 200
