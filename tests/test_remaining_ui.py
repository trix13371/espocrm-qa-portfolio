"""Previously unexecuted UI checks; historical manual results stay separate."""
import re

from playwright.sync_api import expect

from crm_lab.client import CrmClient, user_password


def test_change_phone_and_status_survives_reload(sales, lead_record):
    sales.open(f"Lead/view/{lead_record['id']}")
    sales.edit()
    sales.field("phoneNumber").locator("input.phone-number").fill("5550102026")
    sales.choose_enum("status", "Assigned")
    sales.save()
    sales.page.reload()
    expect(sales.field("phoneNumber")).to_contain_text(re.compile(r"555[\s()-]*010[\s()-]*2026"))
    expect(sales.field("status")).to_have_text("Assigned")
    expect(sales.field("emailAddress")).to_contain_text(lead_record["emailAddress"])
    expect(sales.field("accountName")).to_have_text(lead_record["accountName"])
    client = CrmClient("sales_a", user_password())
    try:
        assert client.request("GET", f"Lead/{lead_record['id']}")["phoneNumber"] == "+15550102026"
    finally:
        client.close()


def test_cancel_conversion_does_not_create_related_records(sales, lead_record, unique_name):
    sales.open(f"Lead/view/{lead_record['id']}")
    sales.main.get_by_role("button", name="Convert", exact=True).click()
    expect(sales.main.get_by_role("checkbox", name="Account", exact=True)).to_be_visible()
    for entity in ("Account", "Contact", "Opportunity"):
        sales.main.get_by_role("checkbox", name=entity, exact=True).check()
    cancelled_name = f"{unique_name} Cancelled Deal"
    sales.main.locator('[id^="opportunity-edit-"] input[data-name="name"]').fill(cancelled_name)
    sales.main.get_by_role("button", name="Cancel", exact=True).click()
    sales.page.reload()
    expect(sales.field("status")).to_have_text("New")
    client = CrmClient("sales_a", user_password())
    try:
        saved = client.request("GET", f"Lead/{lead_record['id']}")
        assert not any(saved.get(key) for key in (
            "createdAccountId", "createdContactId", "createdOpportunityId"))
        assert client.find("Account", "name", lead_record["accountName"]) is None
        assert client.find("Contact", "lastName", lead_record["lastName"]) is None
        assert client.find("Opportunity", "name", cancelled_name) is None
    finally:
        client.close()


def test_closed_lost_stage_survives_reload(sales, unique_name):
    client = CrmClient("sales_a", user_password())
    try:
        record = client.create_owned("Opportunity", {
            "name": unique_name, "amount": 25000, "amountCurrency": "USD",
            "closeDate": "2026-12-30", "stage": "Negotiation",
        })
    finally:
        client.close()
    sales.open(f"Opportunity/view/{record['id']}")
    sales.edit()
    sales.choose_enum("stage", "Closed Lost")
    sales.save()
    sales.page.reload()
    expect(sales.field("stage")).to_have_text("Closed Lost")
    expect(sales.field("probability")).to_have_text("0")
    expect(sales.field("name")).to_have_text(unique_name)


def test_manager_cannot_open_administration(ui):
    ui.login("sales_a", user_password())
    ui.expect_logged_in()
    ui.page.locator("#nav-menu-dropdown").click()
    expect(ui.page.get_by_role("link", name="Administration", exact=True)).not_to_be_visible()
    ui.open("Admin")
    expect(ui.page.get_by_role("heading", name="403", exact=True)).to_be_visible()
