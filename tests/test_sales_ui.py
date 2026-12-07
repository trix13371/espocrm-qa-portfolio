import re

import pytest
from playwright.sync_api import expect

from crm_lab.client import CrmClient, user_password


@pytest.mark.smoke
def test_login_logout(ui):
    ui.login("sales_a", user_password())
    ui.expect_logged_in()
    ui.logout()
    ui.page.reload()
    expect(ui.page.get_by_label("Username", exact=True)).to_be_visible()


@pytest.mark.regression
def test_wrong_password_is_rejected(ui):
    ui.login("sales_a", "Incorrect_local_training_password")
    expect(ui.page.get_by_text("Wrong username/password", exact=False)).to_be_visible()
    expect(ui.page.get_by_label("Username", exact=True)).to_be_visible()
    expect(ui.page.locator("#nav-menu-dropdown")).not_to_be_visible()


@pytest.mark.smoke
def test_create_lead_and_reload(sales, unique_name):
    sales.new_lead()
    sales.lead_fields(unique_name, email=f"{unique_name.lower()}@example.test")
    sales.save()
    sales.expect_detail(unique_name)
    sales.page.reload()
    sales.expect_detail(unique_name)
    expect(sales.field("accountName")).to_have_text("QA Industrial Supplies")
    expect(sales.field("emailAddress")).to_contain_text(f"{unique_name.lower()}@example.test")
    expect(sales.field("assignedUser")).to_contain_text("QA Manager A")


@pytest.mark.regression
def test_empty_name_is_rejected(sales):
    sales.new_lead()
    sales.save()
    expect(sales.page.get_by_text("Name is required", exact=True)).to_be_visible()
    expect(sales.page).to_have_url(re.compile(r"/#Lead/create$"))


@pytest.mark.regression
def test_invalid_email_is_rejected(sales, unique_name):
    sales.new_lead()
    sales.lead_fields(unique_name, email="qa@@example.test")
    sales.save()
    expect(sales.page.get_by_text("Email should be a valid email", exact=True)).to_be_visible()
    expect(sales.page).to_have_url(re.compile(r"/#Lead/create$"))


@pytest.mark.regression
def test_cancel_keeps_previous_value(sales, lead_record):
    sales.open(f"Lead/view/{lead_record['id']}")
    sales.expect_detail(lead_record["lastName"])
    sales.edit()
    sales.main.locator('input[data-name="accountName"]').fill("QA CANCELLED")
    sales.cancel()
    sales.page.reload()
    sales.expect_detail(lead_record["lastName"])
    expect(sales.field("accountName")).to_have_text(lead_record["accountName"])


@pytest.mark.regression
def test_rejected_edit_does_not_partially_save(sales, lead_record):
    sales.open(f"Lead/view/{lead_record['id']}")
    sales.expect_detail(lead_record["lastName"])
    sales.edit()
    sales.main.locator('input[data-name="accountName"]').fill("QA MUST NOT SAVE")
    sales.main.locator('input[type="email"]').fill("qa@@example.test")
    sales.save()
    expect(sales.page.get_by_text("Email should be a valid email", exact=True)).to_be_visible()
    sales.cancel()
    sales.page.reload()
    sales.expect_detail(lead_record["lastName"])
    expect(sales.field("accountName")).to_have_text(lead_record["accountName"])
    expect(sales.field("emailAddress")).to_contain_text(lead_record["emailAddress"])


@pytest.mark.smoke
def test_conversion_preserves_customer_data(sales, lead_record, unique_name):
    sales.open(f"Lead/view/{lead_record['id']}")
    sales.expect_detail(lead_record["lastName"])
    sales.convert(f"{unique_name} Deal")
    sales.expect_detail(lead_record["lastName"])
    expect(sales.field("status")).to_have_text("Converted")
    for entity in ("Account", "Contact", "Opportunity"):
        expect(sales.main.locator(f'a[href^="#{entity}/view/"]')).to_have_count(1)
    links = {entity: sales.main.locator(f'a[href^="#{entity}/view/"]').get_attribute("href")
             for entity in ("Account", "Contact", "Opportunity")}
    sales.open(links["Account"].lstrip("#"))
    expect(sales.field("name")).to_have_text(lead_record["accountName"])
    expect(sales.field("emailAddress")).to_contain_text(lead_record["emailAddress"])
    sales.open(links["Opportunity"].lstrip("#"))
    expect(sales.field("name")).to_have_text(f"{unique_name} Deal")
    expect(sales.field("account")).to_contain_text(lead_record["accountName"])
    expect(sales.field("amount")).to_contain_text("25,000.00")
    sales.edit()
    expect(sales.main.locator('input[data-name="closeDate"]')).to_have_value("30.11.2026")
    sales.cancel()
    sales.open(links["Contact"].lstrip("#"))
    expect(sales.field("name")).to_contain_text(lead_record["lastName"])
    expect(sales.field("emailAddress")).to_contain_text(lead_record["emailAddress"])
    expect(sales.field("accounts")).to_contain_text(lead_record["accountName"])


@pytest.mark.regression
def test_change_opportunity_stage(sales, unique_name):
    client = CrmClient("sales_a", user_password())
    try:
        record = client.create_owned("Opportunity", {
            "name": unique_name, "amount": 25000, "amountCurrency": "USD",
            "closeDate": "2026-11-30", "stage": "Prospecting",
        })
    finally:
        client.close()
    sales.open(f"Opportunity/view/{record['id']}")
    expect(sales.field("name")).to_have_text(unique_name)
    sales.edit()
    sales.choose_enum("stage", "Negotiation")
    sales.save()
    expect(sales.field("stage")).to_have_text("Negotiation")
    sales.page.reload()
    expect(sales.field("stage")).to_have_text("Negotiation")
    expect(sales.field("probability")).to_contain_text("80")
    expect(sales.field("name")).to_have_text(unique_name)


@pytest.mark.smoke
def test_other_salesperson_cannot_read_lead(ui, lead_record):
    ui.login("sales_b", user_password())
    ui.expect_logged_in()
    ui.open(f"Lead/view/{lead_record['id']}")
    expect(ui.page.get_by_role("heading", name="403", exact=True)).to_be_visible()
    expect(ui.page.get_by_text("You don't have access to this area.", exact=True)).to_be_visible()
    expect(ui.main.get_by_text(lead_record["emailAddress"], exact=True)).not_to_be_visible()
    client = CrmClient("sales_a", user_password())
    try:
        saved = client.request("GET", f"Lead/{lead_record['id']}")
        assert saved["accountName"] == lead_record["accountName"]
    finally:
        client.close()


@pytest.mark.smoke
def test_team_lead_can_read_team_record(ui, lead_record):
    ui.login("sales_lead", user_password())
    ui.expect_logged_in()
    ui.open(f"Lead/view/{lead_record['id']}")
    ui.expect_detail(lead_record["lastName"])
    expect(ui.field("assignedUser")).to_contain_text("QA Manager A")


@pytest.mark.regression
def test_find_lead_in_list(sales, lead_record):
    sales.open("Lead")
    search = sales.main.locator('input[type="search"]')
    search.fill(lead_record["lastName"])
    search.press("Enter")
    sales.main.get_by_role("link", name=lead_record["name"], exact=True).click()
    sales.expect_detail(lead_record["lastName"])
