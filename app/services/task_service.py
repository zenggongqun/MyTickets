from datetime import datetime, time as time_value

from flask import current_app

from app.automation.types import AutomationRequest, BrowserConfig, Station, TripRequest
from app.extensions import db
from app.models import Account, TicketTask
from app.services.account_service import AccountService


class TaskService:
    def __init__(self) -> None:
        self.account_service = AccountService()

    def list_tasks(self) -> list[TicketTask]:
        return TicketTask.query.order_by(TicketTask.created_at.desc()).all()

    def get_task(self, task_id: int) -> TicketTask:
        return TicketTask.query.get_or_404(task_id)

    def create_task(self, form: dict[str, str]) -> TicketTask:
        task = TicketTask(
            name=form["name"].strip(),
            account_id=int(form["account_id"]),
            from_name=form["from_name"].strip(),
            from_code=form["from_code"].strip(),
            to_name=form["to_name"].strip(),
            to_code=form["to_code"].strip(),
            travel_date=datetime.strptime(form["travel_date"], "%Y-%m-%d").date(),
            passenger_name=form["passenger_name"].strip(),
            ticket_type=form.get("ticket_type", "成人票").strip() or "成人票",
            seat_type=form.get("seat_type", "二等座").strip() or "二等座",
            preferred_trains=form.get("preferred_trains", "").strip(),
            min_departure_time=self._parse_optional_time(form.get("min_departure_time", "")),
            max_departure_time=self._parse_optional_time(form.get("max_departure_time", "")),
            seat_preference=(form.get("seat_preference") or "").strip() or None,
            prefer_quiet_carriage=form.get("prefer_quiet_carriage") == "on",
            max_train_attempts=int(form.get("max_train_attempts", "6") or 6),
            status=form.get("status", "draft"),
        )
        db.session.add(task)
        db.session.commit()
        return task

    def update_task(self, task_id: int, form: dict[str, str]) -> TicketTask:
        task = self.get_task(task_id)
        task.name = form["name"].strip()
        task.account_id = int(form["account_id"])
        task.from_name = form["from_name"].strip()
        task.from_code = form["from_code"].strip()
        task.to_name = form["to_name"].strip()
        task.to_code = form["to_code"].strip()
        task.travel_date = datetime.strptime(form["travel_date"], "%Y-%m-%d").date()
        task.passenger_name = form["passenger_name"].strip()
        task.ticket_type = form.get("ticket_type", "成人票").strip() or "成人票"
        task.seat_type = form.get("seat_type", "二等座").strip() or "二等座"
        task.preferred_trains = form.get("preferred_trains", "").strip()
        task.min_departure_time = self._parse_optional_time(form.get("min_departure_time", ""))
        task.max_departure_time = self._parse_optional_time(form.get("max_departure_time", ""))
        task.seat_preference = (form.get("seat_preference") or "").strip() or None
        task.prefer_quiet_carriage = form.get("prefer_quiet_carriage") == "on"
        task.max_train_attempts = int(form.get("max_train_attempts", "6") or 6)
        task.status = form.get("status", "draft")
        db.session.commit()
        return task

    def toggle_task(self, task_id: int) -> TicketTask:
        task = self.get_task(task_id)
        task.status = "disabled" if task.status != "disabled" else "ready"
        db.session.commit()
        return task

    def list_accounts(self) -> list[Account]:
        return Account.query.filter_by(is_active=True).order_by(Account.name.asc()).all()

    def build_automation_request(self, task: TicketTask) -> AutomationRequest:
        account = self.account_service.get_account(task.account_id)
        return AutomationRequest(
            account=self.account_service.build_account_config(account),
            browser=BrowserConfig(
                headless=current_app.config["DEFAULT_BROWSER_HEADLESS"],
                slow_mo_ms=current_app.config["DEFAULT_BROWSER_SLOW_MO_MS"],
                channel=current_app.config["DEFAULT_BROWSER_CHANNEL"],
            ),
            login_timeout_seconds=current_app.config["DEFAULT_LOGIN_TIMEOUT_SECONDS"],
            order_timeout_seconds=current_app.config["DEFAULT_ORDER_TIMEOUT_SECONDS"],
            trip=TripRequest(
                from_station=Station(name=task.from_name, code=task.from_code),
                to_station=Station(name=task.to_name, code=task.to_code),
                travel_date=task.travel_date.isoformat(),
                passenger_name=task.passenger_name,
                ticket_type=task.ticket_type,
                seat_type=task.seat_type,
                preferred_trains=self._split_trains(task.preferred_trains),
                min_departure_time=task.min_departure_time.strftime("%H:%M") if task.min_departure_time else None,
                max_departure_time=task.max_departure_time.strftime("%H:%M") if task.max_departure_time else None,
                seat_preference=task.seat_preference,
                prefer_quiet_carriage=task.prefer_quiet_carriage,
                max_train_attempts=task.max_train_attempts,
            ),
        )

    def mark_last_run(self, task_id: int, status: str) -> None:
        task = self.get_task(task_id)
        task.last_run_status = status
        task.last_run_at = datetime.utcnow()
        db.session.commit()

    def _split_trains(self, text: str | None) -> list[str]:
        if not text:
            return []
        return [part.strip() for part in text.replace(",", "\n").splitlines() if part.strip()]

    def _parse_optional_time(self, value: str) -> time_value | None:
        value = value.strip()
        if not value:
            return None
        return datetime.strptime(value, "%H:%M").time()
