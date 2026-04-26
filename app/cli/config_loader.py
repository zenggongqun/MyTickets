from pathlib import Path
from typing import Any

import yaml

from app.automation.types import AccountConfig, AutomationRequest, BrowserConfig, Station, TripRequest


def load_request_from_yaml(path: Path) -> AutomationRequest:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Config file must contain a YAML object.")

    trip = required_dict(data, "trip")
    passenger = required_dict(data, "passenger")
    browser = data.get("browser") or {}
    order = data.get("order") or {}
    auth = data.get("auth") or {}
    account = data.get("account") or {}

    return AutomationRequest(
        account=AccountConfig(
            username=str(account.get("username", "")),
            password=str(account.get("password", "")),
            storage_state_path=optional_str(auth, "storage_state_path"),
            save_storage_state=bool(auth.get("save_storage_state", True)),
        ),
        browser=BrowserConfig(
            headless=bool(browser.get("headless", False)),
            slow_mo_ms=int(browser.get("slow_mo_ms", 80)),
            channel=optional_str(browser, "channel"),
            user_data_dir=optional_str(auth, "user_data_dir"),
        ),
        login_timeout_seconds=int(data.get("login_timeout_seconds", 300)),
        order_timeout_seconds=int(data.get("order_timeout_seconds", 120)),
        trip=TripRequest(
            from_station=Station(name=required_str(trip, "from_name"), code=required_str(trip, "from_code")),
            to_station=Station(name=required_str(trip, "to_name"), code=required_str(trip, "to_code")),
            travel_date=required_str(trip, "date"),
            passenger_name=required_str(passenger, "name"),
            seat_type=str(order.get("seat_type", "二等座")),
            ticket_type=str(order.get("ticket_type", "成人票")),
            preferred_trains=[str(item) for item in order.get("preferred_trains", [])],
            min_departure_time=optional_str(order, "min_departure_time"),
            max_departure_time=optional_str(order, "max_departure_time"),
            seat_preference=optional_str(order, "seat_preference"),
            prefer_quiet_carriage=bool(order.get("prefer_quiet_carriage", False)),
            max_train_attempts=int(order.get("max_train_attempts", 6)),
        ),
    )


def required_dict(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key)
    if not isinstance(value, dict):
        raise ValueError(f"Missing required object: {key}")
    return value


def required_str(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing required string: {key}")
    return value.strip()


def optional_str(data: dict[str, Any], key: str) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    value = str(value).strip()
    return value or None
