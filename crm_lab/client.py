"""Small API helper for fixtures, not a replacement for UI assertions."""
import os
from pathlib import Path
from urllib.parse import urlsplit

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def local_base_url():
    value = os.environ.get("CRM_BASE_URL", "http://127.0.0.1:8095").rstrip("/")
    parsed = urlsplit(value)
    if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}
            or parsed.port != 8095 or parsed.path or parsed.query or parsed.fragment
            or parsed.username or parsed.password):
        raise ValueError("This QA project requires its own local CRM on port 8095")
    return value


def user_password():
    return os.environ.get("CRM_USER_PASSWORD", "Local_sales_training_123!")


class CrmClient:
    def __init__(self, username="admin", password=None):
        self.base_url = local_base_url()
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.auth = (username, password or os.environ.get(
            "CRM_ADMIN_PASSWORD", "Local_admin_training_123!"))
        self.session.headers["Accept"] = "application/json"

    def request(self, method, resource, **kwargs):
        if resource.startswith("/") or ":" in resource or ".." in resource:
            raise ValueError("Expected a relative CRM resource")
        response = self.session.request(method, f"{self.base_url}/api/v1/{resource}",
                                        timeout=30, allow_redirects=False, **kwargs)
        response.raise_for_status()
        if response.is_redirect:
            raise RuntimeError("Unexpected redirect from the local CRM")
        return response.json() if response.content else None

    def find(self, entity, field, value):
        result = self.request("GET", entity, params={
            "where[0][type]": "equals", "where[0][attribute]": field,
            "where[0][value]": value, "maxSize": 10,
        })
        records = result["list"]
        if len(records) > 1:
            raise RuntimeError(f"More than one {entity} matches {field}={value}")
        return records[0] if records else None

    def create_owned(self, entity, data):
        user = self.request("GET", "App/user")["user"]
        team_ids = [user["defaultTeamId"]] if user.get("defaultTeamId") else []
        return self.request("POST", entity, json={
            **data, "assignedUserId": user["id"], "teamsIds": team_ids,
        })

    def close(self):
        self.session.close()
