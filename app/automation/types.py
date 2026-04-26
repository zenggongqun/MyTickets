from dataclasses import dataclass, field
from typing import Any


@dataclass
class Station:
    name: str
    code: str


@dataclass
class AccountConfig:
    username: str
    password: str
    storage_state_path: str | None
    save_storage_state: bool = True


@dataclass
class BrowserConfig:
    headless: bool = False
    slow_mo_ms: int = 80
    channel: str | None = None
    user_data_dir: str | None = None


@dataclass
class TripRequest:
    from_station: Station
    to_station: Station
    travel_date: str
    passenger_name: str
    seat_type: str = "二等座"
    ticket_type: str = "成人票"
    preferred_trains: list[str] = field(default_factory=list)
    min_departure_time: str | None = None
    max_departure_time: str | None = None
    seat_preference: str | None = None
    prefer_quiet_carriage: bool = False
    max_train_attempts: int = 6


@dataclass
class AutomationRequest:
    account: AccountConfig
    browser: BrowserConfig
    login_timeout_seconds: int = 300
    order_timeout_seconds: int = 120
    trip: TripRequest | None = None
    login_only: bool = False


@dataclass
class AutomationEvent:
    code: str
    message: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class AutomationResult:
    status: str
    summary: str
    detail_message: str = ""
    current_url: str = ""
    payment_reached: bool = False
    selected_train: str | None = None
    selected_seat: str | None = None
    storage_state_saved: bool = False
    payload: dict[str, Any] = field(default_factory=dict)
