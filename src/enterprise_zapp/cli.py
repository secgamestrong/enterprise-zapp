from __future__ import annotations

import argparse
from pathlib import Path

from .graph import GraphAPIError, GraphClient, acquire_device_token
from .inventory import build_inventory
from .reports import write_csv, write_html, write_pdf
from .risk import assess_all


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(
        prog="enterprise-zapp",
        description="Read-only Entra app-registration and enterprise-app risk inventory.",
    )
    command.add_argument("--tenant-id", required=True, help="Tenant GUID or verified tenant domain.")
    command.add_argument("--client-id", required=True, help="Client ID of your public-client app registration.")
    command.add_argument("--output-dir", type=Path, default=Path("reports"))
    command.add_argument("--pdf", action="store_true", help="Also write an optional PDF summary.")
    command.add_argument("--name-filter", help="Only include app names containing this text.")
    return command


def main() -> int:
    args = parser().parse_args()
    try:
        token = acquire_device_token(args.tenant_id, args.client_id)
        client = GraphClient(token)
        try:
            inventory = build_inventory(client)
        finally:
            client.close()
        if args.name_filter:
            needle = args.name_filter.casefold()
            inventory = [app for app in inventory if needle in app.display_name.casefold()]
        assessments = assess_all(inventory)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        write_html(assessments, args.output_dir / "enterprise-zapp-report.html")
        write_csv(assessments, args.output_dir / "enterprise-zapp-report.csv")
        if args.pdf:
            write_pdf(assessments, args.output_dir / "enterprise-zapp-report.pdf")
        print(f"Reviewed {len(assessments)} apps. Reports written to {args.output_dir.resolve()}")
        return 0
    except (GraphAPIError, OSError, RuntimeError) as error:
        print(f"Enterprise-Zapp: {error}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

