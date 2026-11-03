"""Create the QA Sales team and three local users in the dedicated training CRM."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crm_lab.client import CrmClient, user_password


def ensure(client, entity, field, value, data):
    existing = client.find(entity, field, value)
    if existing:
        return existing
    return client.request("POST", entity, json=data)


def main():
    client = CrmClient()
    try:
        # A shared team has no role of its own, so own remains narrower than team.
        team = ensure(client, "Team", "name", "QA Sales", {"name": "QA Sales"})
        roles = {}
        for key, level in (("sales", "own"), ("lead", "team")):
            data = {scope: {"read": level, "edit": level, "delete": "no",
                            "create": "yes", "stream": level}
                    for scope in ("Lead", "Contact", "Account", "Opportunity", "Task")}
            role = ensure(client, "Role", "name", f"QA Sales {level}", {
                "name": f"QA Sales {level}", "data": data,
                "assignmentPermission": "team", "userPermission": "team",
                "exportPermission": "no", "massUpdatePermission": "no",
            })
            roles[key] = role["id"]
        for username, last_name, role in (
            ("sales_a", "Manager A", roles["sales"]),
            ("sales_b", "Manager B", roles["sales"]),
            ("sales_lead", "Team Lead", roles["lead"]),
        ):
            record = ensure(client, "User", "userName", username, {
                "userName": username, "type": "regular", "isActive": True,
                "firstName": "QA", "lastName": last_name,
                "password": user_password(), "passwordConfirm": user_password(),
                "sendAccessInfo": False, "teamsIds": [team["id"]],
                "defaultTeamId": team["id"], "rolesIds": [role],
            })
            if record.get("type") != "regular":
                raise RuntimeError(f"{username} is not a regular QA user")
            print(f"Ready: {username} ({record['id']})")
        print("QA Sales fixture is ready. Existing records were not overwritten.")
    finally:
        client.close()


if __name__ == "__main__":
    main()
