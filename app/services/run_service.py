from datetime import datetime

from app.extensions import db
from app.models import TaskRun


class RunService:
    def list_runs(self) -> list[TaskRun]:
        return TaskRun.query.order_by(TaskRun.created_at.desc()).limit(100).all()

    def get_run(self, run_id: int) -> TaskRun:
        return TaskRun.query.get_or_404(run_id)

    def create_run(self, account_id: int, task_id: int | None, run_type: str, triggered_by: str | None) -> TaskRun:
        run = TaskRun(
            account_id=account_id,
            task_id=task_id,
            run_type=run_type,
            status="queued",
            triggered_by=triggered_by,
        )
        db.session.add(run)
        db.session.commit()
        return run

    def mark_running(self, run_id: int, log_path: str) -> TaskRun:
        run = self.get_run(run_id)
        run.status = "running"
        run.started_at = datetime.utcnow()
        run.log_path = log_path
        db.session.commit()
        return run

    def mark_waiting(self, run_id: int, status: str, message: str) -> None:
        run = self.get_run(run_id)
        run.status = status
        run.detail_message = message
        db.session.commit()

    def mark_finished(self, run_id: int, status: str, summary: str, detail_message: str, payload: dict) -> TaskRun:
        run = self.get_run(run_id)
        run.status = status
        run.summary = summary[:255]
        run.detail_message = detail_message
        run.result_payload = payload
        run.finished_at = datetime.utcnow()
        db.session.commit()
        return run
