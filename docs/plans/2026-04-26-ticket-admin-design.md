# Flask + MySQL 12306 Management Design

## Goal

Build a deployable Flask management application that manages 12306 accounts and ticket tasks, and manually triggers ticket runs through a modular automation library shared by both the web UI and CLI.

## Architecture

- `app/automation`: Playwright-based 12306 automation logic.
- `app/models`: SQLAlchemy models for accounts, ticket tasks, task runs, and runner locks.
- `app/services`: orchestration layer that translates DB records into automation requests and persists run state.
- `app/web`: Flask routes, templates, and HTML forms.
- `app/cli`: command entry points that reuse the same automation runner.

## Key Decisions

- Use Flask with server-rendered Jinja pages.
- Use SQLAlchemy with a MySQL-compatible `DATABASE_URL`.
- Keep the automation runner reusable and database-agnostic.
- Allow only one active runner at a time through a database lock.
- Record each execution in `task_runs` and write detailed logs to `storage/logs`.

## Data Model

### accounts

- `id`
- `name`
- `username`
- `password`
- `is_active`
- `storage_state_path`
- `last_login_status`
- `last_login_message`
- `last_login_at`
- `created_at`
- `updated_at`

### ticket_tasks

- `id`
- `name`
- `account_id`
- `from_name`
- `from_code`
- `to_name`
- `to_code`
- `travel_date`
- `passenger_name`
- `ticket_type`
- `seat_type`
- `preferred_trains`
- `min_departure_time`
- `max_departure_time`
- `seat_preference`
- `prefer_quiet_carriage`
- `max_train_attempts`
- `status`
- `last_run_status`
- `last_run_at`
- `created_at`
- `updated_at`

### task_runs

- `id`
- `task_id`
- `account_id`
- `run_type`
- `status`
- `triggered_by`
- `started_at`
- `finished_at`
- `summary`
- `detail_message`
- `log_path`
- `result_payload`
- `created_at`
- `updated_at`

### system_locks

- `id`
- `lock_key`
- `owner`
- `acquired_at`
- `expires_at`

## Web Pages

### Accounts

- List, create, edit, enable, disable.
- Trigger a login test for a single account.
- Show last login status and login timestamp.

### Ticket Tasks

- List, create, edit, enable, disable.
- Bind a task to one account.
- Manually trigger a run.
- Show last run status.

### Runs

- List recent runs.
- Show run detail, status, summary, timestamps, and log contents.

## Execution Flow

1. User clicks manual run.
2. Service validates task and account state.
3. Service creates a `task_runs` record.
4. Executor acquires `ticket_runner` lock.
5. Executor builds an automation request and runs the automation module.
6. Events and final result are persisted to DB and file log.
7. Lock is released.

## Status Model

### Task status

- `draft`
- `ready`
- `disabled`

### Run status

- `queued`
- `running`
- `waiting_login`
- `waiting_manual_action`
- `success`
- `failed`
- `cancelled`

### Account login status

- `unknown`
- `active`
- `expired`
- `verification_required`
- `failed`

## Non-Goals For First Version

- No multi-user permission system.
- No scheduled runs.
- No distributed workers.
- No password encryption.
- No real-time WebSocket log streaming.
