"""Independent HTTP checks of the documented own/team roles on the local CRM."""
from uuid import uuid4

import pytest
import requests

from crm_lab.client import CrmClient, local_base_url, user_password

pytestmark = pytest.mark.api


@pytest.fixture
def clients():
    result = {name: CrmClient(name, user_password())
              for name in ("sales_a", "sales_b", "sales_lead")}
    result["admin"] = CrmClient()
    try:
        yield result
    finally:
        for client in result.values():
            client.close()


@pytest.fixture(params=["sales_a", "sales_b"])
def owned_lead(request, clients):
    owner = request.param
    record = clients[owner].create_owned("Lead", {
        "firstName": "QA", "lastName": f"QA-API-{uuid4().hex[:12]}",
        "accountName": "QA Original Company", "emailAddress": "private@example.test",
    })
    try:
        yield owner, record
    finally:
        clients["admin"].request("DELETE", f"Lead/{record['id']}")


def send(client, method, resource, **kwargs):
    return client.session.request(method, f"{client.base_url}/api/v1/{resource}",
                                  timeout=15, allow_redirects=False, **kwargs)


@pytest.mark.parametrize("actor", ["sales_a", "sales_b", "sales_lead"])
def test_read_access_matches_own_and_team_levels(clients, owned_lead, actor):
    owner, record = owned_lead
    response = send(clients[actor], "GET", f"Lead/{record['id']}")
    permitted = actor in (owner, "sales_lead")
    assert response.status_code == (200 if permitted else 403)
    if permitted:
        saved = response.json()
        assert saved["id"] == record["id"]
        assert saved["emailAddress"] == record["emailAddress"]
    else:
        assert record["emailAddress"] not in response.text
        assert record["accountName"] not in response.text


@pytest.mark.parametrize("actor", ["sales_a", "sales_b", "sales_lead"])
def test_update_permission_and_stored_state(clients, owned_lead, actor):
    owner, record = owned_lead
    resource = f"Lead/{record['id']}"
    response = send(clients[actor], "PUT", resource, json={"accountName": "QA Changed Company"})
    permitted = actor in (owner, "sales_lead")
    assert response.status_code == (200 if permitted else 403)
    saved = clients[owner].request("GET", resource)
    assert saved["accountName"] == ("QA Changed Company" if permitted else record["accountName"])
    assert saved["emailAddress"] == record["emailAddress"]
    assert saved["assignedUserId"] == record["assignedUserId"]


@pytest.mark.parametrize("actor", ["sales_a", "sales_b", "sales_lead"])
def test_delete_is_denied_even_to_creator_when_exception_disabled(clients, owned_lead, actor):
    owner, record = owned_lead
    response = send(clients[actor], "DELETE", f"Lead/{record['id']}")
    assert response.status_code == 403
    saved = clients[owner].request("GET", f"Lead/{record['id']}")
    assert saved["id"] == record["id"]
    assert saved["accountName"] == record["accountName"]


@pytest.mark.parametrize("actor", ["sales_a", "sales_b"])
def test_manager_cannot_read_administrative_roles(clients, actor):
    response = send(clients[actor], "GET", "Role")
    assert response.status_code == 403
    assert "QA Sales own" not in response.text


def test_anonymous_request_is_rejected():
    with requests.Session() as session:
        session.trust_env = False
        response = session.get(f"{local_base_url()}/api/v1/Lead", timeout=15,
                               allow_redirects=False)
    assert response.status_code == 401
