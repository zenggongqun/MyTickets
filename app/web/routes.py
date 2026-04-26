from pathlib import Path

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.services.account_service import AccountService
from app.services.executor_service import ExecutorService
from app.services.run_service import RunService
from app.services.task_service import TaskService


web_bp = Blueprint("web", __name__)
account_service = AccountService()
task_service = TaskService()
run_service = RunService()
executor_service = ExecutorService()


@web_bp.route("/")
def dashboard():
    accounts = account_service.list_accounts()
    tasks = task_service.list_tasks()
    runs = run_service.list_runs()
    ready_tasks = [task for task in tasks if task.status == "ready"]
    success_runs = [run for run in runs if run.status == "success"]
    active_accounts = [account for account in accounts if account.is_active]
    return render_template(
        "dashboard.html",
        accounts=accounts,
        tasks=tasks,
        runs=runs[:10],
        stats={
            "active_accounts": len(active_accounts),
            "ready_tasks": len(ready_tasks),
            "recent_runs": len(runs[:10]),
            "recent_successes": len(success_runs[:10]),
        },
    )


@web_bp.route("/accounts")
def accounts():
    accounts = account_service.list_accounts()
    selected_account = _pick_selected(accounts, request.args.get("selected"), "account")
    linked_tasks = []
    if selected_account:
        linked_tasks = [task for task in task_service.list_tasks() if task.account_id == selected_account.id]
    return render_template(
        "accounts/list.html",
        accounts=accounts,
        selected_account=selected_account,
        linked_tasks=linked_tasks,
    )


@web_bp.route("/accounts/new")
def new_account():
    return render_template("accounts/form.html", account=None)


@web_bp.route("/accounts", methods=["POST"])
def create_account():
    account = account_service.create_account(request.form)
    flash("账号已创建。")
    return redirect(url_for("web.accounts", selected=account.id))


@web_bp.route("/accounts/<int:account_id>/edit")
def edit_account(account_id: int):
    return render_template("accounts/form.html", account=account_service.get_account(account_id))


@web_bp.route("/accounts/<int:account_id>", methods=["POST"])
def update_account(account_id: int):
    account = account_service.update_account(account_id, request.form)
    flash("账号已更新。")
    return redirect(url_for("web.accounts", selected=account.id))


@web_bp.route("/accounts/<int:account_id>/toggle", methods=["POST"])
def toggle_account(account_id: int):
    account = account_service.toggle_account(account_id)
    flash("账号状态已更新。")
    return redirect(url_for("web.accounts", selected=account.id))


@web_bp.route("/accounts/<int:account_id>/test-login", methods=["POST"])
def test_login(account_id: int):
    try:
        run = executor_service.start_login_test(account_id, "web")
    except ValueError as exc:
        flash(str(exc))
        return redirect(url_for("web.accounts", selected=account_id))
    flash(f"登录测试已启动，运行记录 #{run.id}。")
    return redirect(url_for("web.runs", selected=run.id))


@web_bp.route("/tasks")
def tasks():
    tasks = task_service.list_tasks()
    selected_task = _pick_selected(tasks, request.args.get("selected"), "task")
    related_runs = []
    if selected_task:
        related_runs = [run for run in run_service.list_runs() if run.task_id == selected_task.id][:8]
    return render_template(
        "tasks/list.html",
        tasks=tasks,
        selected_task=selected_task,
        related_runs=related_runs,
    )


@web_bp.route("/tasks/new")
def new_task():
    return render_template("tasks/form.html", task=None, accounts=task_service.list_accounts())


@web_bp.route("/tasks", methods=["POST"])
def create_task():
    task = task_service.create_task(request.form)
    flash("任务已创建。")
    return redirect(url_for("web.tasks", selected=task.id))


@web_bp.route("/tasks/<int:task_id>/edit")
def edit_task(task_id: int):
    return render_template("tasks/form.html", task=task_service.get_task(task_id), accounts=task_service.list_accounts())


@web_bp.route("/tasks/<int:task_id>", methods=["POST"])
def update_task(task_id: int):
    task = task_service.update_task(task_id, request.form)
    flash("任务已更新。")
    return redirect(url_for("web.tasks", selected=task.id))


@web_bp.route("/tasks/<int:task_id>/toggle", methods=["POST"])
def toggle_task(task_id: int):
    task = task_service.toggle_task(task_id)
    flash("任务状态已更新。")
    return redirect(url_for("web.tasks", selected=task.id))


@web_bp.route("/tasks/<int:task_id>/run", methods=["POST"])
def run_task(task_id: int):
    try:
        run = executor_service.start_manual_run(task_id, "web")
    except ValueError as exc:
        flash(str(exc))
        return redirect(url_for("web.tasks", selected=task_id))
    flash(f"任务已触发，运行记录 #{run.id}。")
    return redirect(url_for("web.runs", selected=run.id))


@web_bp.route("/runs")
def runs():
    runs = run_service.list_runs()
    selected_run = _pick_selected(runs, request.args.get("selected"), "run")
    log_text = _read_log_text(selected_run.log_path) if selected_run else ""
    return render_template(
        "runs/list.html",
        runs=runs,
        selected_run=selected_run,
        log_text=log_text,
    )


@web_bp.route("/runs/<int:run_id>")
def run_detail(run_id: int):
    return redirect(url_for("web.runs", selected=run_id))


def _pick_selected(items: list[object], selected_value: str | None, item_name: str) -> object | None:
    if not items:
        return None
    if selected_value is None:
        return items[0]
    try:
        selected_id = int(selected_value)
    except ValueError:
        abort(404)

    for item in items:
        if getattr(item, "id", None) == selected_id:
            return item
    abort(404, description=f"Unknown {item_name} id.")


def _read_log_text(log_path: str | None) -> str:
    if not log_path:
        return ""
    path = Path(log_path)
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")
