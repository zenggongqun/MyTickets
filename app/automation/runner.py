import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError, sync_playwright

from app.automation.types import AutomationEvent, AutomationRequest, AutomationResult, TripRequest


LOGIN_URL = "https://kyfw.12306.cn/otn/resources/login.html"
LEFT_TICKET_URL = "https://kyfw.12306.cn/otn/leftTicket/init"
EventHandler = Callable[[AutomationEvent], None]


class TicketAutomationRunner:
    def run(self, request: AutomationRequest, event_handler: EventHandler | None = None) -> AutomationResult:
        self._validate_request(request)

        def emit(code: str, message: str, payload: dict[str, Any] | None = None) -> None:
            if event_handler:
                event_handler(AutomationEvent(code=code, message=message, payload=payload or {}))

        emit("RUN_STARTED", "Automation started.")

        with sync_playwright() as playwright:
            launch_kwargs: dict[str, Any] = {
                "headless": request.browser.headless,
                "slow_mo": request.browser.slow_mo_ms,
            }
            if request.browser.channel:
                launch_kwargs["channel"] = request.browser.channel

            storage_state = None
            if request.account.storage_state_path and Path(request.account.storage_state_path).exists():
                storage_state = request.account.storage_state_path

            if request.browser.user_data_dir:
                context = playwright.chromium.launch_persistent_context(
                    user_data_dir=request.browser.user_data_dir,
                    viewport={"width": 1440, "height": 1000},
                    **launch_kwargs,
                )
                browser = None
            else:
                browser = playwright.chromium.launch(**launch_kwargs)
                context = browser.new_context(viewport={"width": 1440, "height": 1000}, storage_state=storage_state)

            page = context.pages[0] if context.pages else context.new_page()

            try:
                saved = self._wait_for_login(page, request, emit)
                if request.login_only:
                    emit("RUN_FINISHED", "Login test completed.")
                    return AutomationResult(
                        status="success",
                        summary="登录成功",
                        detail_message="账号登录成功并完成登录态检查。",
                        current_url=page.url,
                        storage_state_saved=saved,
                    )

                trip = request.trip
                if trip is None:
                    raise RuntimeError("Trip request is required for ticket runs.")

                self._query_tickets(page, trip, emit)
                attempted: set[str] = set()
                for _ in range(trip.max_train_attempts):
                    train = self._choose_train(page, trip, attempted)
                    if not train:
                        raise RuntimeError("没有找到符合配置条件且可预订的车次。")

                    attempted.add(str(train["train"]))
                    self._click_order_for_train(page, train, emit)
                    if not self._wait_for_confirm_page(page):
                        self._recover_to_query(page, trip, emit)
                        continue

                    self._select_passenger(page, trip)
                    self._submit_order(page, trip, emit)
                    result = self._wait_for_pay_or_failure(page, request.order_timeout_seconds)
                    if result == "pay":
                        emit("PAYMENT_PAGE_REACHED", "Reached payment page.", {"url": page.url})
                        return AutomationResult(
                            status="success",
                            summary="已进入待支付页",
                            detail_message="订单已进入待支付页，请手动完成支付。",
                            current_url=page.url,
                            payment_reached=True,
                            selected_train=str(train["train"]),
                            storage_state_saved=saved,
                        )
                    if result == "failed":
                        emit("TRAIN_FAILED", "Train order failed, trying next candidate.", {"train": str(train["train"])})
                        self._recover_to_query(page, trip, emit)
                        continue
                    raise TimeoutError("订单提交后长时间未进入待支付页，也未检测到明确失败。")

                raise RuntimeError(f"已尝试 {trip.max_train_attempts} 个车次，仍未成功锁定席位。")
            finally:
                self._save_login_state(page, request.account)
                if request.browser.headless:
                    context.close()
                    if browser:
                        browser.close()

    def _validate_request(self, request: AutomationRequest) -> None:
        trip = request.trip
        if trip:
            self._validate_time(trip.min_departure_time, "order.min_departure_time")
            self._validate_time(trip.max_departure_time, "order.max_departure_time")

    def _emit_waiting_login(self, emit: Callable[[str, str, dict[str, Any] | None], None], page: Page) -> None:
        emit("WAITING_LOGIN", "Waiting for manual login.", {"url": page.url})

    def _wait_for_login(self, page: Page, request: AutomationRequest, emit: Callable[[str, str, dict[str, Any] | None], None]) -> bool:
        page.goto("https://kyfw.12306.cn/otn/view/index.html", wait_until="domcontentloaded")
        if self._is_logged_in(page):
            emit("LOGIN_STATE_REUSED", "Reused existing login state.")
            return False

        page.goto(LOGIN_URL, wait_until="domcontentloaded")
        self._autofill_account_credentials(page, request.account.username, request.account.password)
        self._emit_waiting_login(emit, page)

        deadline = time.monotonic() + request.login_timeout_seconds
        while time.monotonic() < deadline:
            if self._is_logged_in(page):
                emit("LOGIN_SUCCESS", "Detected logged-in state.")
                return self._save_login_state(page, request.account)
            time.sleep(1)
        raise TimeoutError("等待登录超时。请增大 login_timeout_seconds 或重新运行。")

    def _autofill_account_credentials(self, page: Page, username: str, password: str) -> None:
        selectors = {
            "username": ["#J-userName", "input[name='username']", "input[placeholder*='用户名']"],
            "password": ["#J-password", "input[type='password']", "input[placeholder*='密码']"],
        }
        for selector in selectors["username"]:
            try:
                locator = page.locator(selector).first
                if locator.count() > 0:
                    locator.fill(username, timeout=1000)
                    break
            except PlaywrightTimeoutError:
                continue
        for selector in selectors["password"]:
            try:
                locator = page.locator(selector).first
                if locator.count() > 0:
                    locator.fill(password, timeout=1000)
                    break
            except PlaywrightTimeoutError:
                continue
        for selector in ["#J-login", "#J-loginImg", "button:has-text('登录')", "a:has-text('登录')"]:
            try:
                locator = page.locator(selector).first
                if locator.count() > 0:
                    locator.click(timeout=1000)
                    break
            except PlaywrightTimeoutError:
                continue

    def _is_logged_in(self, page: Page) -> bool:
        try:
            text = page.locator("body").inner_text(timeout=1500)
        except PlaywrightTimeoutError:
            return False
        return "退出" in text and "您好" in text

    def _save_login_state(self, page: Page, account: Any) -> bool:
        if not account.save_storage_state or not account.storage_state_path:
            return False
        if not self._is_logged_in(page):
            return False
        path = Path(account.storage_state_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        page.context.storage_state(path=str(path))
        return True

    def _validate_time(self, value: str | None, field_name: str) -> None:
        if value is None:
            return
        try:
            datetime.strptime(value, "%H:%M")
        except ValueError as exc:
            raise ValueError(f"{field_name} must use HH:MM format") from exc

    def _minutes(self, value: str) -> int:
        hour, minute = value.split(":", 1)
        return int(hour) * 60 + int(minute)

    def _left_ticket_url(self, trip: TripRequest) -> str:
        fs = quote(f"{trip.from_station.name},{trip.from_station.code}")
        ts = quote(f"{trip.to_station.name},{trip.to_station.code}")
        date = quote(trip.travel_date)
        return f"{LEFT_TICKET_URL}?linktypeid=dc&fs={fs}&ts={ts}&date={date}&flag=N,N,Y"

    def _query_tickets(self, page: Page, trip: TripRequest, emit: Callable[[str, str, dict[str, Any] | None], None]) -> None:
        page.goto(self._left_ticket_url(trip), wait_until="domcontentloaded")
        page.wait_for_load_state("networkidle", timeout=30_000)
        page.wait_for_selector("#queryLeftTable", timeout=30_000)
        self._close_near_departure_warning(page)
        emit("QUERY_PAGE_OPENED", "Opened left ticket page.")

    def _close_near_departure_warning(self, page: Page) -> None:
        selectors = ["#qd_closeDefaultWarningWindowDialog_id", "text=确定"]
        for selector in selectors:
            try:
                locator = page.locator(selector).last
                if locator.is_visible(timeout=800):
                    locator.click(timeout=1500)
                    page.wait_for_timeout(500)
                    return
            except PlaywrightTimeoutError:
                continue

    def _extract_train_rows(self, page: Page) -> list[dict[str, Any]]:
        return page.evaluate(
            r"""
            () => Array.from(document.querySelectorAll('#queryLeftTable tr[id^="ticket_"]'))
              .map((row, index) => {
                const cells = Array.from(row.querySelectorAll('td')).map((td) => td.innerText.trim());
                const text = row.innerText.trim();
                const orderLink = Array.from(row.querySelectorAll('a')).find((a) => a.innerText.trim() === '预订');
                const train = (row.querySelector('.number')?.innerText || cells[0] || '').trim().split(/\s+/)[0];
                const times = text.match(/\b\d{2}:\d{2}\b/g) || [];
                return {
                  index,
                  id: row.id,
                  train,
                  text,
                  cells,
                  departure: times[0] || '',
                  arrival: times[1] || '',
                  canOrder: Boolean(orderLink),
                };
              })
              .filter((row) => row.train && row.canOrder)
            """
        )

    def _row_has_available_seat(self, row: dict[str, Any], seat_type: str) -> bool:
        text = str(row.get("text", ""))
        if seat_type not in text:
            return False
        blocked = [f"{seat_type}票价", f"{seat_type}（"]
        if not any(item in text for item in blocked):
            return False
        bad_patterns = [f"{seat_type}票价候补", f"{seat_type}余票候补", f"{seat_type}票价无", f"{seat_type}余票无"]
        return not any(pattern in text for pattern in bad_patterns)

    def _row_matches_trip(self, row: dict[str, Any], trip: TripRequest) -> bool:
        text = str(row.get("text", ""))
        departure = str(row.get("departure", ""))
        if trip.from_station.name not in text or trip.to_station.name not in text:
            return False
        if not self._row_has_available_seat(row, trip.seat_type):
            return False
        if departure:
            dep_minutes = self._minutes(departure)
            if trip.min_departure_time and dep_minutes < self._minutes(trip.min_departure_time):
                return False
            if trip.max_departure_time and dep_minutes > self._minutes(trip.max_departure_time):
                return False
        return True

    def _choose_train(self, page: Page, trip: TripRequest, attempted: set[str]) -> dict[str, Any] | None:
        rows = self._extract_train_rows(page)
        rows = [row for row in rows if row.get("train") not in attempted and self._row_matches_trip(row, trip)]
        if trip.preferred_trains:
            preferred = {train.upper() for train in trip.preferred_trains}
            preferred_rows = [row for row in rows if str(row.get("train", "")).upper() in preferred]
            if preferred_rows:
                rows = sorted(preferred_rows, key=lambda row: trip.preferred_trains.index(str(row["train"])) if str(row["train"]) in trip.preferred_trains else 999)
        return rows[0] if rows else None

    def _click_order_for_train(self, page: Page, row: dict[str, Any], emit: Callable[[str, str, dict[str, Any] | None], None]) -> None:
        train = row["train"]
        clicked = page.evaluate(
            """
            (rowId) => {
              const row = document.getElementById(rowId);
              if (!row) return false;
              const orderLink = Array.from(row.querySelectorAll('a')).find((a) => a.innerText.trim() === '预订');
              if (!orderLink) return false;
              orderLink.click();
              return true;
            }
            """,
            row["id"],
        )
        if not clicked:
            raise RuntimeError(f"无法点击车次 {train} 的预订按钮。")
        emit("TRAIN_SELECTED", "Selected train.", {"train": str(train), "departure": str(row.get("departure", ""))})

    def _wait_for_confirm_page(self, page: Page) -> bool:
        try:
            page.wait_for_url("**/confirmPassenger/initDc**", timeout=20_000)
            page.wait_for_selector("text=乘客信息", timeout=20_000)
            return True
        except PlaywrightTimeoutError:
            self._close_near_departure_warning(page)
            try:
                page.wait_for_url("**/confirmPassenger/initDc**", timeout=15_000)
                page.wait_for_selector("text=乘客信息", timeout=15_000)
                return True
            except PlaywrightTimeoutError:
                return False

    def _select_passenger(self, page: Page, trip: TripRequest) -> None:
        selected = page.evaluate(
            """
            (name) => {
              const candidates = Array.from(document.querySelectorAll('input[type="checkbox"]'));
              for (const checkbox of candidates) {
                const container = checkbox.closest('li, tr, div') || checkbox.parentElement;
                const text = container ? container.innerText : '';
                if (text && text.includes(name)) {
                  if (!checkbox.checked) checkbox.click();
                  return true;
                }
              }
              const textNode = Array.from(document.querySelectorAll('label, span, a, li')).find((el) => el.innerText.trim().includes(name));
              if (textNode) {
                textNode.click();
                return true;
              }
              return false;
            }
            """,
            trip.passenger_name,
        )
        if not selected:
            raise RuntimeError(f"未找到乘车人：{trip.passenger_name}")
        page.wait_for_timeout(800)
        if trip.ticket_type:
            self._select_option_by_text(page, "select[id^='ticketType_'], select", trip.ticket_type)
        if trip.seat_type:
            self._select_option_by_text(page, "select[id^='seatType_'], select", trip.seat_type)

    def _select_option_by_text(self, page: Page, selector: str, text: str) -> None:
        page.evaluate(
            """
            ({ selector, text }) => {
              const selects = Array.from(document.querySelectorAll(selector));
              for (const select of selects) {
                const option = Array.from(select.options).find((item) => item.text.includes(text));
                if (option) {
                  select.value = option.value;
                  select.dispatchEvent(new Event('change', { bubbles: true }));
                  return true;
                }
              }
              return false;
            }
            """,
            {"selector": selector, "text": text},
        )

    def _submit_order(self, page: Page, trip: TripRequest, emit: Callable[[str, str, dict[str, Any] | None], None]) -> None:
        page.locator("text=提交订单").last.click(timeout=10_000)
        page.wait_for_selector("text=请核对以下信息", timeout=30_000)
        if trip.seat_preference:
            page.evaluate(
                """
                (seat) => {
                  const links = Array.from(document.querySelectorAll('a'));
                  const target = links.find((link) => link.innerText.trim() === seat);
                  if (target) target.click();
                }
                """,
                trip.seat_preference.upper(),
            )
        if trip.prefer_quiet_carriage:
            page.evaluate(
                """
                () => {
                  const label = Array.from(document.querySelectorAll('label, span, div'))
                    .find((el) => el.innerText && el.innerText.includes('静音车厢'));
                  const checkbox = label?.querySelector('input[type="checkbox"]')
                    || document.querySelector('input[type="checkbox"][id*="quiet"], input[type="checkbox"]');
                  if (checkbox && !checkbox.checked) checkbox.click();
                }
                """
            )
        page.locator("text=确认").last.click(timeout=10_000)
        emit("ORDER_SUBMITTED", "Submitted order.")

    def _wait_for_pay_or_failure(self, page: Page, order_timeout_seconds: int) -> str:
        deadline = time.monotonic() + order_timeout_seconds
        while time.monotonic() < deadline:
            if "payOrder/init" in page.url:
                return "pay"
            body = ""
            try:
                body = page.locator("body").inner_text(timeout=1000)
            except PlaywrightTimeoutError:
                pass
            if "出票失败" in body or "停止办理业务" in body:
                return "failed"
            if "网上支付" in body and "席位已锁定" in body:
                return "pay"
            time.sleep(1)
        return "timeout"

    def _recover_to_query(self, page: Page, trip: TripRequest, emit: Callable[[str, str, dict[str, Any] | None], None]) -> None:
        page.goto(self._left_ticket_url(trip), wait_until="domcontentloaded")
        page.wait_for_load_state("networkidle", timeout=30_000)
        self._close_near_departure_warning(page)
        emit("RETURNED_TO_QUERY", "Returned to left ticket page.")
