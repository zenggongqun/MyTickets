from datetime import datetime

from flask import current_app

from app.automation.types import AccountConfig, AutomationRequest, BrowserConfig
from app.extensions import db
from app.models import Account


class AccountService:
    def list_accounts(self) -> list[Account]:
        return Account.query.order_by(Account.created_at.desc()).all()

    def get_account(self, account_id: int) -> Account:
        return Account.query.get_or_404(account_id)

    def create_account(self, form: dict[str, str]) -> Account:
        account = Account(
            name=form["name"].strip(),
            username=form["username"].strip(),
            password=form["password"],
            is_active=form.get("is_active") == "on",
            storage_state_path=form.get("storage_state_path") or self.default_storage_state_path(form["username"].strip()),
        )
        db.session.add(account)
        db.session.commit()
        return account

    def update_account(self, account_id: int, form: dict[str, str]) -> Account:
        account = self.get_account(account_id)
        account.name = form["name"].strip()
        account.username = form["username"].strip()
        if form.get("password"):
            account.password = form["password"]
        account.is_active = form.get("is_active") == "on"
        account.storage_state_path = form.get("storage_state_path") or self.default_storage_state_path(account.username)
        db.session.commit()
        return account

    def toggle_account(self, account_id: int) -> Account:
        account = self.get_account(account_id)
        account.is_active = not account.is_active
        db.session.commit()
        return account

    def build_account_config(self, account: Account) -> AccountConfig:
        return AccountConfig(
            username=account.username,
            password=account.password,
            storage_state_path=account.storage_state_path,
            save_storage_state=True,
        )

    def build_login_test_request(self, account: Account) -> AutomationRequest:
        return AutomationRequest(
            account=self.build_account_config(account),
            browser=BrowserConfig(
                headless=current_app.config["DEFAULT_BROWSER_HEADLESS"],
                slow_mo_ms=current_app.config["DEFAULT_BROWSER_SLOW_MO_MS"],
                channel=current_app.config["DEFAULT_BROWSER_CHANNEL"],
            ),
            login_timeout_seconds=current_app.config["DEFAULT_LOGIN_TIMEOUT_SECONDS"],
            login_only=True,
        )

    def update_login_status(self, account_id: int, status: str, message: str) -> None:
        account = self.get_account(account_id)
        account.last_login_status = status
        account.last_login_message = message[:255]
        account.last_login_at = datetime.utcnow()
        db.session.commit()

    def default_storage_state_path(self, username: str) -> str:
        safe_name = username.replace("@", "_").replace("/", "_").replace("\\", "_")
        root = current_app.config["AUTH_STORAGE_ROOT"]
        root.mkdir(parents=True, exist_ok=True)
        return str(root / f"{safe_name}_storage_state.json")
