import argparse
import sys
from pathlib import Path

from app.automation.runner import TicketAutomationRunner
from app.cli.config_loader import load_request_from_yaml


def main() -> int:
    parser = argparse.ArgumentParser(description="12306 browser automation up to manual payment.")
    parser.add_argument("-c", "--config", default="config.example.yaml", help="Path to YAML config file.")
    parser.add_argument("--login-only", action="store_true", help="Only verify login flow and save storage state.")
    args = parser.parse_args()

    try:
        request = load_request_from_yaml(Path(args.config))
        if args.login_only:
            request.login_only = True
            request.trip = None

        runner = TicketAutomationRunner()
        result = runner.run(request)
        print(result.summary)
        if result.detail_message:
            print(result.detail_message)
        return 0 if result.status == "success" else 1
    except KeyboardInterrupt:
        print("已中断。")
        return 130
    except Exception as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
