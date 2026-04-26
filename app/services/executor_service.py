import threading
import traceback
from datetime import datetime, timedelta
from pathlib import Path

from flask import current_app

from app.automation.runner import TicketAutomationRunner
from app.extensions import db
from app.models import Account, SystemLock, TaskRun, TicketTask
from app.services.account_service import AccountService
from app.services.run_service import RunService
from app.services.task_service import TaskService


class ExecutorService:
    LOCK_KEY = "ticket_runner"

    def __init__(self) -> None:
        self.run_service = RunService()
        self.task_service = TaskService()
        self.account_service = AccountService()

    def start_manual_run(self, task_id: int, triggered_by: str | None = None) -> TaskRun:
        task = self.task_service.get_task(task_id)
        if task.status != "ready":
            raise ValueError("Only ready tasks can be run.")
        if not task.account.is_active:
            raise ValueError("The linked account is disabled.")

        run = self.run_service.create_run(task.account_id, task.id, "manual", triggered_by)
        self._start_thread(run.id)
        return run

    def start_login_test(self, account_id: int, triggered_by: str | None = None) -> TaskRun:
        account = self.account_service.get_account(account_id)
        if not account.is_active:
            raise ValueError("Only active accounts can be tested.")

        run = self.run_service.create_run(account.id, None, "login_test", triggered_by)
        self._start_thread(run.id)
        return run

    def _start_thread(self, run_id: int) -> None:
        app = current_app._get_current_object()
        thread = threading.Thread(target=self._run_in_background, args=(app, run_id), daemon=True)
        thread.start()

    def _run_in_background(self, app, run_id: int) -> None:
        with app.app_context():
            owner = f"run-{run_id}"
            if not self.acquire_runner_lock(owner):
                self.run_service.mark_finished(run_id, "failed", "已有任务运行中", "当前已有另一个任务占用执行器。", {})
                return

            log_path = self._log_path_for_run(run_id)
            self.run_service.mark_running(run_id, str(log_path))
            try:
                self._execute_run(run_id, log_path)
            finally:
                self.release_runner_lock(owner)

    def _execute_run(self, run_id: int, log_path: Path) -> None:
        run = self.run_service.get_run(run_id)
        logger = FileRunLogger(log_path)

        def handle_event(event) -> None:
            logger.write(f"[{event.code}] {event.message} {event.payload}\n")
            if event.code == "WAITING_LOGIN":
                self.run_service.mark_waiting(run_id, "waiting_login", event.message)
            elif event.code in {"ORDER_SUBMITTED", "PAYMENT_PAGE_REACHED"}:
                self.run_service.mark_waiting(run_id, "waiting_manual_action", event.message)

        try:
            runner = TicketAutomationRunner()
            if run.run_type == "login_test":
                account = self.account_service.get_account(run.account_id)
                request = self.account_service.build_login_test_request(account)
                result = runner.run(request, event_handler=handle_event)
                self.account_service.update_login_status(account.id, "active", result.summary)
            else:
                task = self.task_service.get_task(run.task_id)
                request = self.task_service.build_automation_request(task)
                result = runner.run(request, event_handler=handle_event)
                self.task_service.mark_last_run(task.id, result.status)
                self.account_service.update_login_status(task.account_id, "active", result.summary)

            logger.write(f"[RESULT] {result.summary} {result.payload}\n")
            self.run_service.mark_finished(run_id, result.status, result.summary, result.detail_message, result.payload)
        except Exception as exc:
            logger.write(f"[ERROR] {exc}\n")
            logger.write(traceback.format_exc())
            if run.run_type == "login_test":
                self.account_service.update_login_status(run.account_id, "failed", str(exc))
            elif run.task_id:
                self.task_service.mark_last_run(run.task_id, "failed")
                self.account_service.update_login_status(run.account_id, "failed", str(exc))
            self.run_service.mark_finished(run_id, "failed", "执行失败", str(exc), {"traceback": traceback.format_exc()})

    def acquire_runner_lock(self, owner: str, ttl_minutes: int = 30) -> bool:
        now = datetime.utcnow()
        expires_at = now + timedelta(minutes=ttl_minutes)
        lock = SystemLock.query.filter_by(lock_key=self.LOCK_KEY).first()
        if lock and lock.expires_at > now and lock.owner != owner:
            return False
        if not lock:
            lock = SystemLock(lock_key=self.LOCK_KEY, owner=owner, acquired_at=now, expires_at=expires_at)
            db.session.add(lock)
        else:
            lock.owner = owner
            lock.acquired_at = now
            lock.expires_at = expires_at
        db.session.commit()
        return True

    def release_runner_lock(self, owner: str) -> None:
        lock = SystemLock.query.filter_by(lock_key=self.LOCK_KEY, owner=owner).first()
        if not lock:
            return
        db.session.delete(lock)
        db.session.commit()

    def _log_path_for_run(self, run_id: int) -> Path:
        root = current_app.config["LOG_STORAGE_ROOT"]
        root.mkdir(parents=True, exist_ok=True)
        return root / f"run_{run_id}.log"


class FileRunLogger:
    def __init__(self, path: Path) -> None:
        self.path = path

    def write(self, message: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(message)
