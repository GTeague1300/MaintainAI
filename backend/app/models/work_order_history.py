from datetime import datetime, timezone

from app.extensions import db


class WorkOrderHistory(db.Model):
    __tablename__ = "work_order_history"

    id = db.Column(db.Integer, primary_key=True)

    work_order_id = db.Column(
        db.Integer,
        db.ForeignKey("work_orders.id"),
        nullable=False
    )

    changed_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    action = db.Column(
        db.String(50),
        nullable=False
    )

    details = db.Column(db.Text)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    work_order = db.relationship(
        "WorkOrder",
        backref="history"
    )

    user = db.relationship(
        "User",
        foreign_keys=[changed_by]
    )

    def __repr__(self):
        return f"<WorkOrderHistory {self.action}>"