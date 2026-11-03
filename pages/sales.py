import re

from playwright.sync_api import expect


class SalesUI:
    def __init__(self, page, base_url):
        self.page = page
        self.base_url = base_url
        self.main = page.locator("#main")

    def open(self, fragment=""):
        self.page.goto(f"{self.base_url}/#{fragment}")

    def login(self, username, password):
        self.open()
        self.page.get_by_label("Username", exact=True).fill(username)
        self.page.get_by_label("Password", exact=True).fill(password)
        self.page.get_by_role("button", name="Log in", exact=True).click()

    def expect_logged_in(self):
        expect(self.page.locator("#nav-menu-dropdown")).to_be_visible()

    def logout(self):
        self.page.locator("#nav-menu-dropdown").click()
        self.page.get_by_text("Log Out", exact=True).click()
        expect(self.page.get_by_label("Username", exact=True)).to_be_visible()

    def new_lead(self):
        self.open("Lead")
        self.page.get_by_role("link", name="Create Lead").click()
        expect(self.main.get_by_role("button", name="Save", exact=True)).to_be_visible()

    def lead_fields(self, last_name, account="QA Industrial Supplies", email=None):
        self.main.locator('input[data-name="firstName"]').fill("QA")
        self.main.locator('input[data-name="lastName"]').fill(last_name)
        self.main.locator('input[data-name="accountName"]').fill(account)
        if email is not None:
            self.main.locator('input[type="email"]').fill(email)

    def field(self, name):
        return self.main.locator(f'.field[data-name="{name}"]')

    def save(self):
        self.main.get_by_role("button", name="Save", exact=True).click()

    def expect_detail(self, last_name):
        expect(self.page).to_have_url(re.compile(r"/#Lead/view/[a-z0-9]+$"))
        expect(self.main.get_by_role("button", name="Edit", exact=True)).to_be_visible()
        expect(self.field("name")).to_contain_text(last_name)

    def edit(self):
        self.main.get_by_role("button", name="Edit", exact=True).click()
        expect(self.main.get_by_role("button", name="Save", exact=True)).to_be_visible()

    def cancel(self):
        self.main.get_by_role("button", name="Cancel", exact=True).click()

    def convert(self, opportunity_name):
        self.main.get_by_role("button", name="Convert", exact=True).click()
        for entity in ("Account", "Contact", "Opportunity"):
            self.main.get_by_role("checkbox", name=entity, exact=True).check()
        form = self.main.locator('[id^="opportunity-edit-"]')
        form.locator('input[data-name="name"]').fill(opportunity_name)
        # Currency and date controls process keyboard events through input masks.
        form.locator('input[data-name="amount"]').press_sequentially("25000")
        form.locator('input[data-name="amount"]').press("Tab")
        form.locator('input[data-name="closeDate"]').press_sequentially("30.11.2026")
        form.locator('input[data-name="closeDate"]').press("Tab")
        expect(form.locator('input[data-name="amount"]')).to_have_value("25,000.00")
        expect(form.locator('input[data-name="closeDate"]')).to_have_value("30.11.2026")
        self.main.get_by_role("button", name="Convert", exact=True).click()

    def choose_enum(self, name, value):
        self.field(name).locator(".selectize-input").click()
        self.field(name).locator(f'.option[data-value="{value}"]').click()
