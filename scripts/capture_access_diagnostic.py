"""Capture an expected 403 through Chromium CDP, exporting no auth material."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import requests
from playwright.sync_api import expect, sync_playwright

from crm_lab.client import CrmClient, local_base_url, user_password
from pages.sales import SalesUI


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=root / "evidence")
    evidence = parser.parse_args().output_dir
    evidence.mkdir(parents=True, exist_ok=True)
    owner = CrmClient("sales_a", user_password())
    other = CrmClient("sales_b", user_password())
    try:
        marker = uuid4().hex[:12]
        record = owner.create_owned("Lead", {
            "firstName": "QA", "lastName": f"QA-DIAG-{marker}",
            "accountName": "QA Diagnostic Company", "emailAddress": f"diag-{marker}@example.test",
        })
        resource = f"Lead/{record['id']}"
        target = f"{local_base_url()}/api/v1/{resource}"
        controls = {}
        for label, client in (("owner", owner), ("other_manager", other)):
            response = client.session.get(target, timeout=15, allow_redirects=False)
            controls[label] = response.status_code
        with requests.Session() as anonymous:
            anonymous.trust_env = False
            controls["anonymous"] = anonymous.get(target, timeout=15, allow_redirects=False).status_code
        missing = owner.session.get(f"{local_base_url()}/api/v1/Lead/00000000000000000",
                                    timeout=15, allow_redirects=False)
        controls["missing_record_as_owner"] = missing.status_code
        assert controls == {"owner": 200, "other_manager": 403,
                            "anonymous": 401, "missing_record_as_owner": 404}

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={"width": 1440, "height": 1000})
            page = context.new_page()
            ui = SalesUI(page, local_base_url())
            ui.login("sales_b", user_password())
            ui.expect_logged_in()
            cdp = context.new_cdp_session(page)
            cdp.send("Network.enable")
            captured = []

            def observe(event):
                response = event["response"]
                if response["url"] == target:
                    # Strict allowlist: never serialize the raw event/headers.
                    captured.append({"path": f"/api/v1/{resource}",
                                     "status": response["status"],
                                     "mime_type": response["mimeType"]})

            cdp.on("Network.responseReceived", observe)
            with page.expect_response(lambda response: response.url == target) as pending:
                ui.open(f"Lead/view/{record['id']}")
            response = pending.value
            assert response.status == 403
            body = response.body()
            assert record["emailAddress"].encode() not in body
            expect(page.get_by_role("heading", name="403", exact=True)).to_be_visible()
            expect(ui.main.get_by_text(record["emailAddress"], exact=True)).not_to_be_visible()
            assert captured and captured[-1]["status"] == 403
            page.screenshot(path=str(evidence / "access-diagnostic-403.png"), full_page=True)
            browser_version = browser.version
            context.close()
            browser.close()

        artifact = {
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),
            "product": "EspoCRM 10.0.11", "browser": f"Chromium {browser_version}",
            "capture_method": "Chromium DevTools Protocol Network.responseReceived",
            "record_id": record["id"], "actor": "sales_b", "owner": "sales_a",
            "method": "GET", "network": captured, "controls": controls,
            "response_body_bytes": len(body), "private_email_visible": False,
            "conclusion": "Expected role-based denial; not a product defect",
        }
        (evidence / "access-diagnostic.json").write_text(
            json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Saved allowlisted CDP evidence and screenshot; expected 403 confirmed.")
        print("The synthetic diagnostic lead remains in this local lab for reproduction.")
    finally:
        owner.close()
        other.close()


if __name__ == "__main__":
    main()
