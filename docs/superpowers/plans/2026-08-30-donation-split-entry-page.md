# Donation Split Entry Page — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Desk page (`Non Profit` module) where an operator enters one member's split donation (member + per-fund amounts) and the system builds a draft multi-row Journal Entry — one debit on the payment account, one credit per fund (Party set on Payable funds), every row tagged with the `Member` accounting dimension.

**Architecture:** Five sequential pieces, all confined to the `non_profit` app: (1) a new `Donation Split Fund` child doctype attached to `Non Profit Settings` so the admin configures the fund list once; (2) a migrate patch that creates the `Member` Accounting Dimension idempotently, which core automatically wires onto `Journal Entry Account`; (3) the Page scaffold plus a whitelisted method that returns the configured funds for a Company; (4) a whitelisted method that builds and inserts the draft Journal Entry with all validation; (5) the page's client script (`frappe.ui.FieldGroup`, pattern per erpnext's `bom-comparison-tool`) that renders the header fields, a dynamically-rendered fund field per configured account, and wires the primary action to the server method.

**Tech Stack:** Frappe framework (Python 3, Frappe ORM, `frappe.ui.FieldGroup` client JS), ERPNext (`Journal Entry`, `Accounting Dimension`).

**Spec:** `docs/superpowers/specs/2026-08-30-donation-split-entry-page-design.md`

## Global Constraints

- All edits happen inside `/Users/badaiaqrandista/Sources/frappe/non_profit`. Do not modify anything under the `erpnext/` or `frappe/` checkouts — they are read-only references for this plan (confirmed patterns: `erpnext/erpnext/manufacturing/page/bom_comparison_tool/`, `erpnext/erpnext/accounts/doctype/accounting_dimension/accounting_dimension.py`, `erpnext/erpnext/accounts/doctype/journal_entry/journal_entry.py`).
- No bench or site is configured in this environment (no `sites/` anywhere under `/Users/badaiaqrandista/Sources/frappe`, no `bench` binary). "Run test" steps in this plan use `python3 -m py_compile` / `python3 -m json.tool` for local syntax and JSON-validity verification only. Actually executing `bench --site <site> run-tests --app non_profit` and the manual browser walkthrough both require a real bench/site (e.g. per `docs/deploy-gcp-runbook.md`) and are out of reach for an agent in this environment — call this out explicitly rather than claiming the tests were run.
- Dotted Python paths in this app are `non_profit.<...>` for anything directly under the `non_profit/non_profit/` package (e.g. patches: `non_profit.patches.create_member_accounting_dimension`, matching the existing `non_profit.patches.rename_non_profit_fields`), and `non_profit.non_profit.<...>` for anything under the `Non Profit` module folder (e.g. doctypes: `non_profit.non_profit.doctype.donation.donation`, confirmed from `test_donation.py`'s import). The new page's whitelisted methods are therefore reached as `non_profit.non_profit.page.donation_split_entry.donation_split_entry.<method>`.
- Journal Entry rows are built with `debit_in_account_currency` / `credit_in_account_currency` (not `debit`/`credit` directly) — core's `validate()` derives `debit`/`credit` from those via the exchange rate (`journal_entry.py: set_amounts_in_company_currency`), and this is the pattern used everywhere in erpnext core (`accounts/deferred_revenue.py`, `assets/doctype/asset/depreciation.py`, etc).
- The `Member` dimension fieldname is resolved via `erpnext.accounts.doctype.accounting_dimension.accounting_dimension.get_dimension_fieldname("Member")`, never hardcoded to `"member"` in the JE-building code, per spec. The patch is what guarantees this dimension (and therefore the fieldname) exists by the time the page is used.
- Page/child-doctype/patch roles and permissions follow the existing `Non Profit Settings` convention (`non_profit_settings.json`): full access for `System Manager` and `Non Profit Manager`. The new page's `roles` list uses the same two roles, since only admins who can configure `Non Profit Settings` should be entering split donations.
- Test fixtures: this app's existing tests (`non_profit/non_profit/doctype/donation/test_donation.py`) already trust `_Test Company`, `Cash - _TC`, and similar standard erpnext global test fixtures without creating them first (they're loaded automatically when this app's tests run against a site with `erpnext` installed, since `required_apps = ["erpnext"]`). This plan's new tests follow the same convention and additionally trust `Sales - _TC` (non-Payable leaf account), `Creditors - _TC` (`account_type = "Payable"`, confirmed in `erpnext/erpnext/accounts/doctype/account/chart_of_accounts/verified/standard_chart_of_accounts.py:161`), `_Test Supplier`, and `_Test Company 1` — all standard, widely-referenced erpnext global fixtures.

---

## Task 1: `Donation Split Fund` child doctype + `Non Profit Settings` field

**Context:** The admin needs an arbitrary-length, admin-configurable list of fund accounts (Income or Payable) attached to the existing single doctype `Non Profit Settings`. This is pure schema — no custom validation lives on the child doctype itself; the "Payable rows need `default_party`" rule is enforced later, server-side, at Journal-Entry-creation time (Task 4), per the spec's Error Handling section.

**Files:**
- Create: `non_profit/non_profit/non_profit/doctype/donation_split_fund/__init__.py`
- Create: `non_profit/non_profit/non_profit/doctype/donation_split_fund/donation_split_fund.json`
- Create: `non_profit/non_profit/non_profit/doctype/donation_split_fund/donation_split_fund.py`
- Modify: `non_profit/non_profit/non_profit/doctype/non_profit_settings/non_profit_settings.json`
- Test: `non_profit/non_profit/non_profit/doctype/non_profit_settings/test_non_profit_settings.py`

**Interfaces:**
- Consumes: nothing from other tasks.
- Produces: doctype `Donation Split Fund` with fields `account` (Link → Account, reqd) and `default_party` (Link → Supplier). `Non Profit Settings.donation_split_funds` — a `Table` field of that doctype. Task 3 reads `settings.donation_split_funds` (rows have `.account` and `.default_party`); Task 4 reads the same for `default_party` lookups.

- [ ] **Step 1: Create the child doctype files**

`non_profit/non_profit/non_profit/doctype/donation_split_fund/__init__.py`:
```python
```
(empty file)

`non_profit/non_profit/non_profit/doctype/donation_split_fund/donation_split_fund.py`:
```python
# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class DonationSplitFund(Document):
	pass
```

`non_profit/non_profit/non_profit/doctype/donation_split_fund/donation_split_fund.json`:
```json
{
 "actions": [],
 "creation": "2026-08-30 00:00:00.000000",
 "doctype": "DocType",
 "editable_grid": 1,
 "engine": "InnoDB",
 "field_order": [
  "account",
  "default_party"
 ],
 "fields": [
  {
   "fieldname": "account",
   "fieldtype": "Link",
   "in_list_view": 1,
   "label": "Account",
   "options": "Account",
   "reqd": 1
  },
  {
   "description": "Required only when this Account's Account Type is Payable — the party the liability is owed to.",
   "fieldname": "default_party",
   "fieldtype": "Link",
   "in_list_view": 1,
   "label": "Default Party",
   "options": "Supplier"
  }
 ],
 "index_web_pages_for_search": 1,
 "istable": 1,
 "links": [],
 "modified": "2026-08-30 00:00:00.000000",
 "modified_by": "Administrator",
 "module": "Non Profit",
 "name": "Donation Split Fund",
 "owner": "Administrator",
 "permissions": [],
 "sort_field": "modified",
 "sort_order": "DESC",
 "track_changes": 1
}
```

- [ ] **Step 2: Verify the new files are syntactically valid**

Run:
```bash
python3 -m py_compile non_profit/non_profit/non_profit/doctype/donation_split_fund/donation_split_fund.py
python3 -m json.tool non_profit/non_profit/non_profit/doctype/donation_split_fund/donation_split_fund.json > /dev/null
```
Expected: both commands exit 0 with no output.

- [ ] **Step 3: Add the `donation_split_funds` Table field to `Non Profit Settings`**

Read the current `field_order` array and the `donation_payment_account` field block in `non_profit/non_profit/non_profit/doctype/non_profit_settings/non_profit_settings.json` first (they must match exactly for the edit to apply). Then:

1. In `field_order`, insert `"donation_split_section"` and `"donation_split_funds"` immediately after `"donation_payment_account"` and before `"section_break_27"`:

```json
  "donation_payment_account",
  "donation_split_section",
  "donation_split_funds",
  "section_break_27",
  "creation_user"
```

2. In `fields`, append these two field definitions right before the closing `]` of the `fields` array (after the `creation_user` field's block, i.e. as the new last two entries):

```json
  {
   "fieldname": "donation_split_section",
   "fieldtype": "Section Break",
   "label": "Donation Split Funds"
  },
  {
   "description": "Fund accounts (Income or Payable) available for splitting a member's donation on the Donation Split Entry page. Row order determines the order fields render on that page.",
   "fieldname": "donation_split_funds",
   "fieldtype": "Table",
   "label": "Donation Split Funds",
   "options": "Donation Split Fund"
  }
```

- [ ] **Step 4: Verify the edited JSON is still valid**

Run: `python3 -m json.tool non_profit/non_profit/non_profit/doctype/non_profit_settings/non_profit_settings.json > /dev/null`
Expected: exits 0, no output.

- [ ] **Step 5: Write the test**

Replace the contents of `non_profit/non_profit/non_profit/doctype/non_profit_settings/test_non_profit_settings.py`:

```python
# Copyright (c) 2020, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import unittest

import frappe


class TestNonProfitSettings(unittest.TestCase):
	def tearDown(self):
		settings = frappe.get_single("Non Profit Settings")
		settings.set("donation_split_funds", [])
		settings.flags.ignore_permissions = True
		settings.save()

	def test_donation_split_funds_child_table(self):
		settings = frappe.get_single("Non Profit Settings")
		settings.set("donation_split_funds", [])
		settings.append("donation_split_funds", {"account": "Sales - _TC"})
		settings.append(
			"donation_split_funds",
			{"account": "Creditors - _TC", "default_party": "_Test Supplier"},
		)
		settings.flags.ignore_permissions = True
		settings.save()
		settings.reload()

		rows = {row.account: row.default_party for row in settings.donation_split_funds}
		self.assertEqual(len(rows), 2)
		self.assertFalse(rows["Sales - _TC"])
		self.assertEqual(rows["Creditors - _TC"], "_Test Supplier")
```

- [ ] **Step 6: Verify the test file compiles**

Run: `python3 -m py_compile non_profit/non_profit/non_profit/doctype/non_profit_settings/test_non_profit_settings.py`
Expected: exits 0.

Note (cannot be run in this environment): `bench --site <site> run-tests --app non_profit --module non_profit.non_profit.doctype.non_profit_settings.test_non_profit_settings` should be run on a real site before merging, and is expected to pass (1 test, `test_donation_split_funds_child_table`).

- [ ] **Step 7: Commit**

```bash
git add non_profit/non_profit/non_profit/doctype/donation_split_fund non_profit/non_profit/non_profit/doctype/non_profit_settings/non_profit_settings.json non_profit/non_profit/non_profit/doctype/non_profit_settings/test_non_profit_settings.py
git commit -m "feat: add Donation Split Fund child doctype to Non Profit Settings"
```

---

## Task 2: Migrate patch — ensure the `Member` Accounting Dimension exists

**Context:** Per-row member tagging on the Journal Entry needs a `Member` Accounting Dimension. Creating an `Accounting Dimension` doc triggers core's `on_update` hook, which (synchronously in test mode, enqueued otherwise — see `erpnext/erpnext/accounts/doctype/accounting_dimension/accounting_dimension.py:115-121`) calls `make_dimension_in_accounting_doctypes`, adding a `member` Custom Field to every doctype in the `accounting_dimension_doctypes` hook list (already includes `Journal Entry Account` in core — no hook registration needed here). This patch just needs to create the dimension once, idempotently.

**Files:**
- Create: `non_profit/non_profit/patches/create_member_accounting_dimension.py`
- Create: `non_profit/non_profit/patches/test_create_member_accounting_dimension.py`
- Modify: `non_profit/non_profit/patches.txt`

**Interfaces:**
- Consumes: nothing from other tasks.
- Produces: `non_profit.patches.create_member_accounting_dimension.execute()` — no args, idempotent. Task 4's tests call this directly in `setUp` to guarantee the `Member` dimension (and therefore its `member` fieldname) exists before building Journal Entries.

- [ ] **Step 1: Write the patch**

`non_profit/non_profit/patches/create_member_accounting_dimension.py`:
```python
# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe


def execute():
	if frappe.db.exists("Accounting Dimension", {"document_type": "Member"}):
		return

	frappe.get_doc(
		{
			"doctype": "Accounting Dimension",
			"document_type": "Member",
			"label": "Member",
			"fieldname": "member",
		}
	).insert(ignore_permissions=True)
```

- [ ] **Step 2: Register the patch**

Append to `non_profit/non_profit/patches.txt`:
```
non_profit.patches.create_member_accounting_dimension
```

- [ ] **Step 3: Verify syntax**

Run: `python3 -m py_compile non_profit/non_profit/patches/create_member_accounting_dimension.py`
Expected: exits 0.

- [ ] **Step 4: Write the test**

`non_profit/non_profit/patches/test_create_member_accounting_dimension.py`:
```python
# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import unittest

import frappe

from non_profit.patches.create_member_accounting_dimension import execute


class TestCreateMemberAccountingDimension(unittest.TestCase):
	def test_creates_member_dimension_once(self):
		frappe.db.delete("Accounting Dimension", {"document_type": "Member"})

		execute()

		self.assertTrue(frappe.db.exists("Accounting Dimension", {"document_type": "Member"}))
		fieldname = frappe.db.get_value(
			"Accounting Dimension", {"document_type": "Member"}, "fieldname"
		)
		self.assertEqual(fieldname, "member")

		# idempotent: running again must not raise or create a duplicate
		execute()
		self.assertEqual(frappe.db.count("Accounting Dimension", {"document_type": "Member"}), 1)
```

- [ ] **Step 5: Verify test file syntax**

Run: `python3 -m py_compile non_profit/non_profit/patches/test_create_member_accounting_dimension.py`
Expected: exits 0.

Note (cannot be run in this environment): `bench --site <site> run-tests --app non_profit --module non_profit.patches.test_create_member_accounting_dimension` should be run on a real site before merging.

- [ ] **Step 6: Commit**

```bash
git add non_profit/non_profit/patches/create_member_accounting_dimension.py non_profit/non_profit/patches/test_create_member_accounting_dimension.py non_profit/non_profit/patches.txt
git commit -m "feat: add migrate patch to create the Member accounting dimension"
```

---

## Task 3: Page scaffold + `get_donation_split_funds`

**Context:** Set up the `Donation Split Entry` Page (module `Non Profit`) with a minimal client script placeholder (replaced fully in Task 5) and the whitelisted method the client uses to fetch the configured fund accounts for a Company, per spec section 3 ("Fund fields (dynamic)").

**Files:**
- Create: `non_profit/non_profit/non_profit/page/donation_split_entry/__init__.py`
- Create: `non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.json`
- Create: `non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.js`
- Create: `non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.py`
- Test: `non_profit/non_profit/non_profit/page/donation_split_entry/test_donation_split_entry.py`

**Interfaces:**
- Consumes: `Non Profit Settings.donation_split_funds` rows (Task 1: `.account`, `.default_party`).
- Produces: whitelisted `non_profit.non_profit.page.donation_split_entry.donation_split_entry.get_donation_split_funds(company: str) -> list[dict]`, each dict `{"account": str, "account_name": str, "account_type": str | None}`, filtered to rows whose account belongs to `company`. Task 5's client script calls this by its full dotted path.

- [ ] **Step 1: Create the page scaffold**

`non_profit/non_profit/non_profit/page/donation_split_entry/__init__.py`:
```python
```
(empty file)

`non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.json`:
```json
{
 "content": null,
 "creation": "2026-08-30 00:00:00.000000",
 "docstatus": 0,
 "doctype": "Page",
 "idx": 0,
 "modified": "2026-08-30 00:00:00.000000",
 "modified_by": "Administrator",
 "module": "Non Profit",
 "name": "donation-split-entry",
 "owner": "Administrator",
 "page_name": "Donation Split Entry",
 "roles": [
  {
   "role": "System Manager"
  },
  {
   "role": "Non Profit Manager"
  }
 ],
 "standard": "Yes",
 "system_page": 0,
 "title": "Donation Split Entry"
}
```

`non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.js` (placeholder — replaced in Task 5):
```javascript
frappe.pages["donation-split-entry"].on_page_load = function (wrapper) {
	frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Donation Split Entry"),
		single_column: true,
	});
};
```

`non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.py`:
```python
# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _


@frappe.whitelist()
def get_donation_split_funds(company):
	if not company:
		frappe.throw(_("Company is required"))

	settings = frappe.get_single("Non Profit Settings")
	funds = []
	for row in settings.donation_split_funds:
		account = frappe.get_cached_doc("Account", row.account)
		if account.company != company:
			continue
		funds.append(
			{
				"account": account.name,
				"account_name": account.account_name,
				"account_type": account.account_type,
			}
		)
	return funds
```

- [ ] **Step 2: Verify syntax**

Run:
```bash
python3 -m py_compile non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.py
python3 -m json.tool non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.json > /dev/null
```
Expected: both exit 0.

- [ ] **Step 3: Write the test**

`non_profit/non_profit/non_profit/page/donation_split_entry/test_donation_split_entry.py`:
```python
# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import unittest

import frappe

from non_profit.non_profit.page.donation_split_entry.donation_split_entry import (
	get_donation_split_funds,
)


class TestDonationSplitEntry(unittest.TestCase):
	def setUp(self):
		self.settings = frappe.get_single("Non Profit Settings")
		self.settings.set("donation_split_funds", [])
		self.settings.append("donation_split_funds", {"account": "Sales - _TC"})
		self.settings.append(
			"donation_split_funds",
			{"account": "Creditors - _TC", "default_party": "_Test Supplier"},
		)
		self.settings.flags.ignore_permissions = True
		self.settings.save()

	def tearDown(self):
		self.settings.set("donation_split_funds", [])
		self.settings.flags.ignore_permissions = True
		self.settings.save()

	def test_get_donation_split_funds_filters_by_company(self):
		funds = get_donation_split_funds("_Test Company")

		accounts = [f["account"] for f in funds]
		self.assertIn("Sales - _TC", accounts)
		self.assertIn("Creditors - _TC", accounts)

		payable_fund = next(f for f in funds if f["account"] == "Creditors - _TC")
		self.assertEqual(payable_fund["account_type"], "Payable")

	def test_get_donation_split_funds_excludes_other_companies(self):
		funds = get_donation_split_funds("_Test Company 1")
		self.assertEqual(funds, [])
```

- [ ] **Step 4: Verify test file syntax**

Run: `python3 -m py_compile non_profit/non_profit/non_profit/page/donation_split_entry/test_donation_split_entry.py`
Expected: exits 0.

Note (cannot be run in this environment): `bench --site <site> run-tests --app non_profit --module non_profit.non_profit.page.donation_split_entry.test_donation_split_entry` should be run on a real site before merging.

- [ ] **Step 5: Commit**

```bash
git add non_profit/non_profit/non_profit/page/donation_split_entry
git commit -m "feat: scaffold Donation Split Entry page with get_donation_split_funds"
```

---

## Task 4: `create_donation_split_journal_entry`

**Context:** The core business logic. Builds and inserts a draft Journal Entry: one debit row on `payment_account` for the sum of all splits, one credit row per non-zero split (Payable rows get `party_type`/`party` from that fund's `default_party`), every row (debit and credit) tagged with the `Member` dimension via `get_dimension_fieldname("Member")`. Matches spec section 3 "Submit flow" step 3, and the spec's "Testing" section verbatim (correct debit/credit rows, party only on Payable rows, member dimension on every row, validation errors for zero-total and missing-party).

**Files:**
- Modify: `non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.py`
- Modify: `non_profit/non_profit/non_profit/page/donation_split_entry/test_donation_split_entry.py`

**Interfaces:**
- Consumes: `get_dimension_fieldname` from `erpnext.accounts.doctype.accounting_dimension.accounting_dimension` (Task 2's patch guarantees a `Member` dimension exists, so this resolves to `"member"`); `Non Profit Settings.donation_split_funds` rows (Task 1).
- Produces: whitelisted `non_profit.non_profit.page.donation_split_entry.donation_split_entry.create_donation_split_journal_entry(member: str, company: str, posting_date: str, payment_account: str, splits: list[dict] | str) -> str` — `splits` is `[{"account": str, "amount": float}, ...]` (JSON-encoded when it arrives over HTTP from the client), returns the new Journal Entry's `name`. Task 5's client script calls this by its full dotted path with exactly these five kwargs.

- [ ] **Step 1: Add the method**

Append to `non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.py` (add the two new imports to the existing top-of-file import block):

```python
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
	get_dimension_fieldname,
)
from frappe.utils import flt
```

```python
@frappe.whitelist()
def create_donation_split_journal_entry(member, company, posting_date, payment_account, splits):
	splits = frappe.parse_json(splits)

	if not frappe.db.exists("Member", member):
		frappe.throw(_("Member {0} does not exist").format(member))

	if not payment_account or not frappe.db.exists("Account", payment_account):
		frappe.throw(_("A valid Payment Account is required"))

	payment_account_type = frappe.get_cached_value("Account", payment_account, "account_type")
	if payment_account_type not in ("Cash", "Bank"):
		frappe.throw(_("{0} is not a Cash or Bank account").format(payment_account))

	valid_splits = [s for s in splits if flt(s.get("amount")) > 0]
	if not valid_splits:
		frappe.throw(_("Enter an amount for at least one fund"))

	settings = frappe.get_single("Non Profit Settings")
	fund_by_account = {row.account: row for row in settings.donation_split_funds}
	member_dimension_fieldname = get_dimension_fieldname("Member")

	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Journal Entry"
	je.company = company
	je.posting_date = posting_date

	total = sum(flt(s["amount"]) for s in valid_splits)

	debit_row = {"account": payment_account, "debit_in_account_currency": total}
	debit_row[member_dimension_fieldname] = member
	je.append("accounts", debit_row)

	for split in valid_splits:
		account = split["account"]
		amount = flt(split["amount"])
		account_type = frappe.get_cached_value("Account", account, "account_type")

		credit_row = {"account": account, "credit_in_account_currency": amount}
		credit_row[member_dimension_fieldname] = member

		if account_type == "Payable":
			fund = fund_by_account.get(account)
			if not fund or not fund.default_party:
				frappe.throw(
					_(
						"Account {0} is a Payable account but has no Default Party configured in Non Profit Settings"
					).format(account)
				)
			credit_row["party_type"] = "Supplier"
			credit_row["party"] = fund.default_party

		je.append("accounts", credit_row)

	je.insert()
	return je.name
```

- [ ] **Step 2: Verify syntax**

Run: `python3 -m py_compile non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.py`
Expected: exits 0.

- [ ] **Step 3: Write the tests**

Add to the top of `non_profit/non_profit/non_profit/page/donation_split_entry/test_donation_split_entry.py`, alongside the existing import:

```python
from frappe.utils import flt

from non_profit.non_profit.page.donation_split_entry.donation_split_entry import (
	create_donation_split_journal_entry,
	get_donation_split_funds,
)
from non_profit.patches.create_member_accounting_dimension import (
	execute as ensure_member_dimension,
)
```

Add a helper function at the bottom of the file:

```python
def create_test_member():
	if frappe.db.exists("Member", {"member_name": "_Test Split Donation Member"}):
		return frappe.get_doc("Member", {"member_name": "_Test Split Donation Member"})
	return frappe.get_doc(
		{"doctype": "Member", "member_name": "_Test Split Donation Member"}
	).insert(ignore_permissions=True, ignore_mandatory=True)
```

Update `setUp` to also guarantee the `Member` dimension exists (needed for every test in the class from here on):

```python
	def setUp(self):
		ensure_member_dimension()
		self.settings = frappe.get_single("Non Profit Settings")
		self.settings.set("donation_split_funds", [])
		self.settings.append("donation_split_funds", {"account": "Sales - _TC"})
		self.settings.append(
			"donation_split_funds",
			{"account": "Creditors - _TC", "default_party": "_Test Supplier"},
		)
		self.settings.flags.ignore_permissions = True
		self.settings.save()
```

Add these test methods to `TestDonationSplitEntry`:

```python
	def test_create_donation_split_journal_entry_creates_draft_with_correct_rows(self):
		member = create_test_member()

		je_name = create_donation_split_journal_entry(
			member=member.name,
			company="_Test Company",
			posting_date="2026-08-30",
			payment_account="Cash - _TC",
			splits=[
				{"account": "Sales - _TC", "amount": 50},
				{"account": "Creditors - _TC", "amount": 30},
				{"account": "Sales - _TC", "amount": 0},
			],
		)

		je = frappe.get_doc("Journal Entry", je_name)
		self.assertEqual(je.docstatus, 0)

		rows_by_account = {row.account: row for row in je.accounts}

		cash_row = rows_by_account["Cash - _TC"]
		self.assertEqual(flt(cash_row.debit), 80)
		self.assertEqual(cash_row.member, member.name)

		income_row = rows_by_account["Sales - _TC"]
		self.assertEqual(flt(income_row.credit), 50)
		self.assertFalse(income_row.party)
		self.assertEqual(income_row.member, member.name)

		payable_row = rows_by_account["Creditors - _TC"]
		self.assertEqual(flt(payable_row.credit), 30)
		self.assertEqual(payable_row.party_type, "Supplier")
		self.assertEqual(payable_row.party, "_Test Supplier")
		self.assertEqual(payable_row.member, member.name)

	def test_create_donation_split_journal_entry_requires_positive_total(self):
		member = create_test_member()

		with self.assertRaises(frappe.ValidationError):
			create_donation_split_journal_entry(
				member=member.name,
				company="_Test Company",
				posting_date="2026-08-30",
				payment_account="Cash - _TC",
				splits=[{"account": "Sales - _TC", "amount": 0}],
			)

	def test_create_donation_split_journal_entry_requires_default_party_for_payable(self):
		self.settings.set("donation_split_funds", [])
		self.settings.append("donation_split_funds", {"account": "Creditors - _TC"})
		self.settings.flags.ignore_permissions = True
		self.settings.save()

		member = create_test_member()

		with self.assertRaises(frappe.ValidationError):
			create_donation_split_journal_entry(
				member=member.name,
				company="_Test Company",
				posting_date="2026-08-30",
				payment_account="Cash - _TC",
				splits=[{"account": "Creditors - _TC", "amount": 30}],
			)
```

- [ ] **Step 4: Verify test file syntax**

Run: `python3 -m py_compile non_profit/non_profit/non_profit/page/donation_split_entry/test_donation_split_entry.py`
Expected: exits 0.

Note (cannot be run in this environment): `bench --site <site> run-tests --app non_profit --module non_profit.non_profit.page.donation_split_entry.test_donation_split_entry` should be run on a real site before merging, and is expected to pass (5 tests total across Tasks 3 and 4).

- [ ] **Step 5: Commit**

```bash
git add non_profit/non_profit/non_profit/page/donation_split_entry
git commit -m "feat: build draft split-donation Journal Entry server-side"
```

---

## Task 5: Page client script (`frappe.ui.FieldGroup` UI)

**Context:** Replace the Task 3 placeholder with the full page: header fields (Member, Company, Posting Date, Payment Account with Non Profit Settings defaults), a dynamically-rendered Currency field per configured fund plus a read-only Total, and the "Create Journal Entry" primary action. Built with two separate `frappe.ui.FieldGroup` instances sharing `page.body`: a fixed header form (created once) and a fund-splits form (destroyed and rebuilt into its own wrapper `<div>` on load and on Company change), since `frappe.ui.FieldGroup` has no supported API for adding fields to an already-`make()`'d instance (confirmed against `frappe/frappe/public/js/frappe/ui/field_group.js` and `frappe/frappe/public/js/frappe/form/layout.js` — `Layout.make()` just does `this.wrapper = $('<div class="form-layout">').appendTo(this.parent)`, so a fresh `body` container per rebuild is the clean way to redo this).

**Files:**
- Modify: `non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.js`

**Interfaces:**
- Consumes: `non_profit.non_profit.page.donation_split_entry.donation_split_entry.get_donation_split_funds(company)` (Task 3, returns `[{account, account_name, account_type}, ...]`) and `create_donation_split_journal_entry(member, company, posting_date, payment_account, splits)` (Task 4, returns the new Journal Entry's name).
- Produces: nothing consumed by later tasks — this is the last task.

- [ ] **Step 1: Replace the placeholder client script**

Replace the full contents of `non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.js`:

```javascript
frappe.provide("non_profit");

frappe.pages["donation-split-entry"].on_page_load = function (wrapper) {
	let page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Donation Split Entry"),
		single_column: true,
	});

	new non_profit.DonationSplitEntry(page);
};

non_profit.DonationSplitEntry = class DonationSplitEntry {
	constructor(page) {
		this.page = page;
		this.funds = [];

		this.page.set_primary_action(__("Create Journal Entry"), () => this.submit());
		this.make_header_form();
	}

	make_header_form() {
		this.header_form = new frappe.ui.FieldGroup({
			fields: [
				{
					label: __("Member"),
					fieldname: "member",
					fieldtype: "Link",
					options: "Member",
					reqd: 1,
				},
				{ fieldtype: "Column Break" },
				{
					label: __("Company"),
					fieldname: "company",
					fieldtype: "Link",
					options: "Company",
					reqd: 1,
					change: () => this.refresh_funds(),
				},
				{ fieldtype: "Column Break" },
				{
					label: __("Posting Date"),
					fieldname: "posting_date",
					fieldtype: "Date",
					reqd: 1,
					default: "Today",
				},
				{ fieldtype: "Column Break" },
				{
					label: __("Payment Account"),
					fieldname: "payment_account",
					fieldtype: "Link",
					options: "Account",
					reqd: 1,
					get_query: () => ({
						filters: {
							account_type: ["in", ["Cash", "Bank"]],
							is_group: 0,
							company: this.header_form.get_value("company"),
						},
					}),
				},
			],
			body: this.page.body,
		});
		this.header_form.make();

		this.funds_wrapper = $("<div>").appendTo(this.page.body);

		Promise.all([
			frappe.db.get_single_value("Non Profit Settings", "donation_company"),
			frappe.db.get_single_value("Non Profit Settings", "donation_payment_account"),
		]).then(([company, payment_account]) => {
			let promises = [];
			if (company) {
				promises.push(this.header_form.set_value("company", company));
			}
			if (payment_account) {
				promises.push(this.header_form.set_value("payment_account", payment_account));
			}
			Promise.all(promises).then(() => this.refresh_funds());
		});
	}

	refresh_funds() {
		let company = this.header_form.get_value("company");
		this.funds_wrapper.empty();
		this.funds_form = null;
		this.funds = [];

		if (!company) {
			return;
		}

		frappe
			.call({
				method:
					"non_profit.non_profit.page.donation_split_entry.donation_split_entry.get_donation_split_funds",
				args: { company },
			})
			.then((r) => {
				this.funds = r.message || [];
				this.render_funds();
			});
	}

	render_funds() {
		if (!this.funds.length) {
			this.funds_wrapper.html(`
				<div class="text-muted margin-top">
					${__(
						"No fund accounts are configured for this Company. Set them up under Donation Split Funds in Non Profit Settings."
					)}
				</div>
			`);
			return;
		}

		let fields = [{ fieldtype: "Section Break", label: __("Fund Splits") }];
		this.funds.forEach((fund, i) => {
			fields.push({
				label: fund.account_name,
				fieldname: `fund_${i}`,
				fieldtype: "Currency",
				change: () => this.recompute_total(),
			});
			fields.push({ fieldtype: "Column Break" });
		});
		fields.push({ fieldtype: "Section Break" });
		fields.push({
			label: __("Total"),
			fieldname: "total",
			fieldtype: "Currency",
			read_only: 1,
		});
		fields.push({ fieldtype: "HTML", fieldname: "error" });

		this.funds_form = new frappe.ui.FieldGroup({
			fields: fields,
			body: this.funds_wrapper,
		});
		this.funds_form.make();
	}

	recompute_total() {
		let total = this.funds.reduce(
			(sum, fund, i) => sum + flt(this.funds_form.get_value(`fund_${i}`)),
			0
		);
		this.funds_form.set_value("total", total);
	}

	show_error(message) {
		this.funds_form
			.get_field("error")
			.html(message ? `<div class="text-danger margin-top">${message}</div>` : "");
	}

	get_splits() {
		return this.funds
			.map((fund, i) => ({
				account: fund.account,
				amount: flt(this.funds_form.get_value(`fund_${i}`)),
			}))
			.filter((split) => split.amount > 0);
	}

	submit() {
		let header_values = this.header_form.get_values();
		if (!header_values) return;

		if (!this.funds_form) {
			frappe.msgprint(__("No fund accounts are configured for this Company."));
			return;
		}

		let splits = this.get_splits();
		if (!splits.length) {
			this.show_error(__("Enter an amount for at least one fund."));
			return;
		}
		this.show_error("");

		frappe
			.call({
				method:
					"non_profit.non_profit.page.donation_split_entry.donation_split_entry.create_donation_split_journal_entry",
				args: {
					member: header_values.member,
					company: header_values.company,
					posting_date: header_values.posting_date,
					payment_account: header_values.payment_account,
					splits: splits,
				},
				freeze: true,
				freeze_message: __("Creating Journal Entry..."),
			})
			.then((r) => {
				frappe.set_route("Form", "Journal Entry", r.message);
			});
	}
};
```

- [ ] **Step 2: Sanity-check the JS for obvious syntax errors**

Run: `node --check non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.js`
Expected: exits 0, no output. (If `node` isn't available in this environment, skip — this is a best-effort syntax check only; Frappe's own JS bundler is the real check, and that requires a bench.)

- [ ] **Step 3: Manual browser verification (requires a real bench/site — cannot be done in this environment)**

On a real site with this branch installed:
1. In Non Profit Settings, set `Donation Company`, `Donation Payment To`, and add 2-3 `Donation Split Funds` rows (mix of Income and Payable accounts, Payable rows with a `Default Party` Supplier) for that company.
2. Navigate to `/app/donation-split-entry`.
3. Confirm Company and Payment Account are pre-filled from Non Profit Settings, and the configured fund fields render with correct labels.
4. Pick a Member, fill two or three fund amounts, confirm the Total updates live.
5. Click "Create Journal Entry" and confirm it navigates to a new Journal Entry in Draft state whose rows match what was entered (debit on the payment account for the sum, one credit per filled fund, Party set only on the Payable row, `Member` dimension set on every row).
6. Leave all fund amounts at zero and click "Create Journal Entry" — confirm an inline error appears and no Journal Entry is created.
7. Switch Company to one with no configured funds — confirm the inline "no fund accounts configured" message appears instead of an empty form.

Record the outcome of this walkthrough before considering the feature done; do not claim it passed without actually running it.

- [ ] **Step 4: Commit**

```bash
git add non_profit/non_profit/non_profit/page/donation_split_entry/donation_split_entry.js
git commit -m "feat: build Donation Split Entry page UI"
```
