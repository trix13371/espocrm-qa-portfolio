from uuid import uuid4

import pytest
from playwright.sync_api import expect

from crm_lab.client import CrmClient, local_base_url, user_password
from pages.sales import SalesUI


@pytest.fixture(scope="session", autouse=True)
def lab_ready():
    admin = CrmClient()
    try:
        settings = admin.request("GET", "Settings")
        assert settings["version"] == "10.0.11", "Use the version pinned in compose.yaml"
        assert settings["dateFormat"] == "DD.MM.YYYY", "Tests expect the documented date format"
        assert settings["aclAllowDeleteCreated"] is False, "This lab disables the creator deletion exception"
        for username, level in (("sales_a", "own"), ("sales_b", "own"), ("sales_lead", "team")):
            client = CrmClient(username, user_password())
            try:
                data = client.request("GET", "App/user")
                assert data["user"]["userName"] == username
                acl = data["acl"]["table"]["Lead"]
                assert acl["read"] == acl["edit"] == level
                assert acl["delete"] == "no"
            finally:
                client.close()
    finally:
        admin.close()


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "viewport": {"width": 1440, "height": 1000}, "locale": "en-US"}


@pytest.fixture
def configure_waits(page):
    page.set_default_timeout(15000)
    page.set_default_navigation_timeout(30000)
    expect.set_options(timeout=15000)


@pytest.fixture
def unique_name():
    return f"QA-UI-{uuid4().hex[:12]}"


@pytest.fixture
def ui(page, configure_waits):
    return SalesUI(page, local_base_url())


@pytest.fixture
def sales(ui):
    ui.login("sales_a", user_password())
    ui.expect_logged_in()
    return ui


@pytest.fixture
def lead_record(unique_name):
    client = CrmClient("sales_a", user_password())
    try:
        return client.create_owned("Lead", {
            "firstName": "QA", "lastName": unique_name,
            "accountName": f"{unique_name} Company", "emailAddress": f"{unique_name.lower()}@example.test",
        })
    finally:
        client.close()
