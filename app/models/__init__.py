from datetime import datetime

from app.extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )


class Account(db.Model, TimestampMixin):
    __tablename__ = "accounts"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    username = db.Column(db.String(100), nullable=False, unique=True)
    password = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    storage_state_path = db.Column(db.String(255), nullable=False)
    last_login_status = db.Column(db.String(50))
    last_login_message = db.Column(db.String(255))
    last_login_at = db.Column(db.DateTime)

    tasks = db.relationship("TicketTask", back_populates="account", lazy=True)
    runs = db.relationship("TaskRun", back_populates="account", lazy=True)


class TicketTask(db.Model, TimestampMixin):
    __tablename__ = "ticket_tasks"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    account_id = db.Column(db.Integer, db.ForeignKey("accounts.id"), nullable=False)
    from_name = db.Column(db.String(50), nullable=False)
    from_code = db.Column(db.String(20), nullable=False)
    to_name = db.Column(db.String(50), nullable=False)
    to_code = db.Column(db.String(20), nullable=False)
    travel_date = db.Column(db.Date, nullable=False)
    passenger_name = db.Column(db.String(50), nullable=False)
    ticket_type = db.Column(db.String(50), nullable=False, default="成人票")
    seat_type = db.Column(db.String(50), nullable=False, default="二等座")
    preferred_trains = db.Column(db.Text)
    min_departure_time = db.Column(db.Time)
    max_departure_time = db.Column(db.Time)
    seat_preference = db.Column(db.String(5))
    prefer_quiet_carriage = db.Column(db.Boolean, nullable=False, default=False)
    max_train_attempts = db.Column(db.Integer, nullable=False, default=6)
    status = db.Column(db.String(20), nullable=False, default="draft")
    last_run_status = db.Column(db.String(50))
    last_run_at = db.Column(db.DateTime)

    account = db.relationship("Account", back_populates="tasks")
    runs = db.relationship("TaskRun", back_populates="task", lazy=True)


class TaskRun(db.Model, TimestampMixin):
    __tablename__ = "task_runs"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("ticket_tasks.id"), nullable=True)
    account_id = db.Column(db.Integer, db.ForeignKey("accounts.id"), nullable=False)
    run_type = db.Column(db.String(20), nullable=False, default="manual")
    status = db.Column(db.String(30), nullable=False)
    triggered_by = db.Column(db.String(100))
    started_at = db.Column(db.DateTime)
    finished_at = db.Column(db.DateTime)
    summary = db.Column(db.String(255))
    detail_message = db.Column(db.Text)
    log_path = db.Column(db.String(255))
    result_payload = db.Column(db.JSON)

    task = db.relationship("TicketTask", back_populates="runs")
    account = db.relationship("Account", back_populates="runs")


class SystemLock(db.Model):
    __tablename__ = "system_locks"

    id = db.Column(db.Integer, primary_key=True)
    lock_key = db.Column(db.String(100), nullable=False, unique=True)
    owner = db.Column(db.String(100), nullable=False)
    acquired_at = db.Column(db.DateTime, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
