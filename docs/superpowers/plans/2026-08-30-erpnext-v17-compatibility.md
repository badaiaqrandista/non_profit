# non_profit / ERPNext develop (v17.0.0-dev) Compatibility Fixes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring the `non_profit` app back into working order against the current `erpnext`/`frappe` `develop` checkouts (`17.0.0-dev`), fixing an install-time crash, an import error, a silent data bug, and a large block of duplicated core logic that has drifted from upstream.

**Architecture:** Four independent, sequential fixes confined entirely to the `non_profit` app (nothing in `erpnext/` or `frappe/` is touched): (1) remove the app's dependency on ERPNext's long-removed Domain/Domain Settings setup flow, (2) collapse `NonProfitPaymentEntry` from a full copy-paste fork of `PaymentEntry` down to a thin subclass that delegates to current core via the `get_valid_reference_doctypes()` extension point, fixing the broken import and a tuple-unpacking bug along the way, (3) resolve a dead `hooks.py` asset reference, (4) verify with the existing `test_donation.py` suite, which already exercises the full payment-entry code path end-to-end.

**Tech Stack:** Frappe framework (Python 3, Frappe ORM), ERPNext `develop` branch (`17.0.0-dev`).

**Spec:** No separate spec document — this plan is derived directly from a compatibility audit performed in conversation against these two local checkouts:
- `erpnext` at `/Users/badaiaqrandista/Sources/frappe/erpnext` (branch `develop`, `__version__ = "17.0.0-dev"`, HEAD `8b43394533` / 2026-08-29)
- `frappe` at `/Users/badaiaqrandista/Sources/frappe/frappe` (branch `develop`, `__version__ = "17.0.0-dev"`, HEAD `89d29842ca` / 2026-08-29)
- `non_profit` at `/Users/badaiaqrandista/Sources/frappe/non_profit` (branch `develop`, HEAD `ea2c88ddb0` / 2024-06-12 — the app has not been touched since)

## Global Constraints

- All edits happen inside `/Users/badaiaqrandista/Sources/frappe/non_profit`. Do not modify anything under the `erpnext/` or `frappe/` checkouts.
- No bench or site is configured in this environment (no `sites/`, no `Procfile` anywhere under `/Users/badaiaqrandista/Sources/frappe`). "Run test" steps in this plan therefore use `python -m py_compile` for syntax verification during implementation. Actually executing `bench --site <site> run-tests --app non_profit` requires a real bench pointed at these three checkouts and is called out as a manual follow-up in Task 4 — it is not something an agent in this environment can run.
- Preserve existing public behavior for `Customer`/`Supplier`/`Shareholder`/`Employee` party types on `Payment Entry` — delegate to core `PaymentEntry` for those rather than re-implementing them, so this app automatically tracks future core improvements instead of re-forking them.
- `Student`/`Fees` party-type support depends on the separate `education` app (not present in this environment) — this is a pre-existing dependency of `non_profit`, unchanged by this plan.

---

## Task 1: Remove the install-time dependency on ERPNext's removed Domain/Domain Settings flow

**Context:** `non_profit/non_profit/setup.py`'s `setup_non_profit()` (run via the `on_setup` hook during `bench install-app non_profit`) calls `frappe.get_doc('Domain', 'Non Profit')` and appends to `Domain Settings`. ERPNext removed domain-based setup in commits `429361ce87` (2022-04-27, "chore: Remove domains from Setup") and `a6ce20a0fc` (2023-07-15, "chore: Remove domain related files"). No `Domain` record named "Non Profit" exists anywhere in `frappe` or `erpnext` any more (confirmed via repo-wide grep for `"domain": "Non Profit"` across both checkouts — zero hits), so this call raises `frappe.DoesNotExistError` and install-time app setup crashes. The `Domain`/`Domain Settings`/`Has Domain` doctypes themselves still exist in `frappe` core (`frappe/frappe/core/doctype/domain/`), they're just unused by ERPNext, so there is nothing to hook into any more — the concept is dead, not renamed.

**Files:**
- Modify: `/Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/setup.py`

**Interfaces:**
- Consumes: nothing from other tasks.
- Produces: `setup_non_profit()` — still the function named by the `on_setup` hook in the same file (`data = {'on_setup': 'non_profit.setup.setup_non_profit'}`), signature unchanged (no args). Later tasks don't depend on this file.

- [ ] **Step 1: Read the current file to confirm line numbers before editing**

Run: `cat -n /Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/setup.py`

Expected: the `setup_non_profit()` function currently reads (lines 14-32):
```python
def setup_non_profit():
	make_custom_records()
	make_custom_fields()

	has_domain = frappe.get_doc({
		'doctype': 'Has Domain',
		'parent': 'Domain Settings',
		'parentfield': 'active_domains',
		'parenttype': 'Domain Settings',
		'domain': 'Non Profit',
	})
	has_domain.save()

	domain = frappe.get_doc('Domain', 'Non Profit')
	domain.setup_domain()

	domain_settings = frappe.get_single('Domain Settings')
	domain_settings.append('active_domains', dict(domain=domain))
	frappe.clear_cache()
```

- [ ] **Step 2: Replace the function body, dropping the Domain/Domain Settings block**

Replace the whole `setup_non_profit()` function with:

```python
def setup_non_profit():
	make_custom_records()
	make_custom_fields()
```

The full file after this edit should read:

```python
import frappe
from frappe.desk.page.setup_wizard.setup_wizard import make_records
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def make_custom_records():
	records = [
		{'doctype': "Party Type", "party_type": "Member", "account_type": "Receivable"},
		{'doctype': "Party Type", "party_type": "Donor", "account_type": "Receivable"},
	]
	make_records(records)


def setup_non_profit():
	make_custom_records()
	make_custom_fields()


data = {
	'on_setup': 'non_profit.setup.setup_non_profit'
}


def make_custom_fields(update=True):
	custom_fields = get_custom_fields()
	create_custom_fields(custom_fields, update=update)


def get_custom_fields():
	custom_fields = {
		'Company': [
			dict(fieldname='non_profit_section', label='Non Profit Settings',
				 fieldtype='Section Break', insert_after='asset_received_but_not_billed', collapsible=1),
			dict(fieldname='company_80g_number', label='80G Number',
				 fieldtype='Data', insert_after='non_profit_section'),
			dict(fieldname='with_effect_from', label='80G With Effect From',
				 fieldtype='Date', insert_after='company_80g_number'),
			dict(fieldname='non_profit_column_break', fieldtype='Column Break',
				 insert_after='with_effect_from'),
			dict(fieldname='pan_details', label='PAN Number',
				 fieldtype='Data', insert_after='with_effect_from')
		],
		'Member': [
			{
				'fieldname': 'pan_number',
				'label': 'PAN Details',
				'fieldtype': 'Data',
				'insert_after': 'email_id'
			}
		],
		'Donor': [
			{
				'fieldname': 'pan_number',
				'label': 'PAN Details',
				'fieldtype': 'Data',
				'insert_after': 'email'
			}
		],
	}
	return custom_fields
```

Note `asset_received_but_not_billed` (the `insert_after` anchor for the Company custom fields) still exists on the `Company` doctype in the current `erpnext` checkout (confirmed via `erpnext/erpnext/setup/doctype/company/company.json`), so that part needs no change.

- [ ] **Step 3: Verify the file is syntactically valid**

Run: `python3 -m py_compile /Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/setup.py`

Expected: no output, exit code 0.

- [ ] **Step 4: Verify no Domain references remain**

Run: `grep -n "Domain\|clear_cache" /Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/setup.py`

Expected: no matches (empty output).

- [ ] **Step 5: Commit**

```bash
cd /Users/badaiaqrandista/Sources/frappe/non_profit
git add non_profit/setup.py
git commit -m "fix: remove dependency on ERPNext's removed Domain/Domain Settings setup flow"
```

---

## Task 2: Collapse NonProfitPaymentEntry into a thin subclass that delegates to core

**Context:** `non_profit/non_profit/custom_doctype/payment_entry.py` fully re-implements three pieces of `erpnext.accounts.doctype.payment_entry.payment_entry.PaymentEntry` as it existed before mid-2024. Three concrete problems, verified against the current `erpnext` checkout:

1. `from erpnext.accounts.utils import get_account_currency` — this function no longer lives in `accounts/utils.py`; it moved to `erpnext.accounts.doctype.account.account.get_account_currency` (confirmed via `grep -rn "def get_account_currency"` across the whole `erpnext` checkout). This import fails at app-load time.
2. `erpnext...payment_entry.get_outstanding_on_journal_entry(voucher_no, party_type, party)` used to return a single scalar; in the current checkout it returns a tuple `(outstanding_amount, total_amount)` (`erpnext/erpnext/accounts/doctype/payment_entry/payment_entry.py:2491-2520`). The `non_profit` copy of `get_payment_reference_details` still does `outstanding_amount = get_outstanding_on_journal_entry(...)` as if it were a scalar, then `flt(outstanding_amount)` — this now runs `flt()` on a tuple.
3. `NonProfitPaymentEntry` overrides `validate_reference_documents()` and `set_missing_ref_details()` wholesale, and duplicates the module-level `get_payment_reference_details()` function under a different name. Current core (`erpnext/erpnext/accounts/doctype/payment_entry/payment_entry.py:667-741`) has since grown a `get_valid_reference_doctypes()` extension point specifically meant for subclasses like this one, plus `"Payment Entry"` as a valid reference (reverse/advance payments), `book_advance_payments_in_separate_party_account` handling, a Purchase-Invoice-on-hold check, `frappe.has_permission`/`frappe.get_lazy_doc` usage, and the `invoice_doctypes` hook (`erpnext/hooks.py:566`) instead of a hardcoded doctype check. The full-override approach means `non_profit` silently loses all of this and has to keep re-forking core by hand forever.

The fix: override only `get_valid_reference_doctypes()` to add the two non-core reference lists (`Student` → `Fees`/`Journal Entry`, `Donor` → `Donation`) and delegate everything else — including `validate_reference_documents()` entirely — to `super()`. This is safe because core's generic association check (`self.party != ref_doc.get(scrub(self.party_type))` at `payment_entry.py:690`) already does exactly what the old override did by hand for `Fees`/`donor` — hand-verified: `Fees` has a `student` field (`scrub("Student") == "student"`), and `Donation` has a `donor` field (`scrub("Donor") == "donor"`, confirmed in `non_profit/non_profit/doctype/donation/donation.json:26`). `Donation` is also submittable (`donation.json:118: "is_submittable": 1`), so the core `docstatus != 1` check behaves the same as the old hand-written one.

`set_missing_ref_details()` still needs a small override, because `Fees` and `Donation` aren't reference doctypes core's `get_reference_details()` knows about. Instead of duplicating the whole function, delegate to core's `get_reference_details` for every doctype core already understands, and use a new small `get_non_profit_reference_details()` (only `Fees`/`Donation`, no duplicated Sales/Purchase Invoice/Expense Claim/Dunning/Journal Entry logic) for the two doctypes it doesn't.

**Files:**
- Modify: `/Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/non_profit/custom_doctype/payment_entry.py`

**Interfaces:**
- Consumes: `erpnext.accounts.doctype.payment_entry.payment_entry.PaymentEntry`, `.get_reference_details` (module-level, `@frappe.whitelist()`, signature `(reference_doctype: str, reference_name: str, party_account_currency: str, party_type: str | None = None, party: str | None = None)` → `frappe._dict`); `erpnext.accounts.doctype.account.account.get_account_currency(account) -> str`; `erpnext.accounts.doctype.journal_entry.journal_entry.get_default_bank_cash_account`; `erpnext.accounts.party.get_party_account`; `erpnext.setup.utils.get_exchange_rate`.
- Produces: `NonProfitPaymentEntry` class (unchanged export name, still referenced by `override_doctype_class` in `hooks.py` — not touched in this task), `get_donation_payment_entry(dt, dn, party_amount=None, bank_account=None, bank_amount=None)` (unchanged signature — still called from `non_profit/non_profit/doctype/donation/donation.py:56`), new helper `get_non_profit_reference_details(reference_doctype, reference_name, party_account_currency, party_type=None, party=None)`.

- [ ] **Step 1: Read the current file**

Run: `cat -n /Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/non_profit/custom_doctype/payment_entry.py`

(266 lines — the full previous content is on record from the audit; no need to reproduce it here, just confirm it hasn't changed since the audit.)

- [ ] **Step 2: Replace the whole file**

Write the complete new file:

```python
import frappe
import erpnext

from frappe import _
from frappe.utils.data import flt, getdate

from erpnext.accounts.doctype.journal_entry.journal_entry import get_default_bank_cash_account
from erpnext.accounts.doctype.payment_entry.payment_entry import (
	PaymentEntry,
	get_reference_details as core_get_reference_details,
)

from erpnext.accounts.party import get_party_account
from erpnext.accounts.doctype.account.account import get_account_currency
from erpnext.setup.utils import get_exchange_rate


NON_PROFIT_REFERENCE_DOCTYPES = {
	"Student": ("Fees", "Journal Entry"),
	"Donor": ("Donation",),
}


class NonProfitPaymentEntry(PaymentEntry):
	def get_valid_reference_doctypes(self):
		if self.party_type in NON_PROFIT_REFERENCE_DOCTYPES:
			return NON_PROFIT_REFERENCE_DOCTYPES[self.party_type]
		return super().get_valid_reference_doctypes()

	def set_missing_ref_details(
		self,
		force: bool = False,
		update_ref_details_only_for: list | None = None,
		reference_exchange_details: dict | None = None,
	) -> None:
		for d in self.get("references"):
			if not d.allocated_amount:
				continue
			if (
				update_ref_details_only_for
				and (d.reference_doctype, d.reference_name) not in update_ref_details_only_for
			):
				continue

			if d.reference_doctype in ("Fees", "Donation"):
				ref_details = get_non_profit_reference_details(
					d.reference_doctype, d.reference_name, self.party_account_currency,
					self.party_type, self.party,
				)
			else:
				ref_details = core_get_reference_details(
					d.reference_doctype, d.reference_name, self.party_account_currency,
					self.party_type, self.party,
				)

			# Only update exchange rate when the reference is Journal Entry
			if (
				reference_exchange_details
				and d.reference_doctype == reference_exchange_details.reference_doctype
				and d.reference_name == reference_exchange_details.reference_name
			):
				ref_details.update({"exchange_rate": reference_exchange_details.exchange_rate})

			for field, value in ref_details.items():
				if d.exchange_gain_loss:
					# for cases where gain/loss is booked into invoice
					# exchange_gain_loss is calculated from invoice & populated
					# and row.exchange_rate is already set to payment entry's exchange rate
					# refer -> `update_reference_in_payment_entry()` in utils.py
					continue

				if field == "exchange_rate" or not d.get(field) or force:
					if self.get("_action") in ("submit", "cancel"):
						d.db_set(field, value)
					else:
						d.set(field, value)


@frappe.whitelist()
def get_donation_payment_entry(dt, dn, party_amount=None, bank_account=None, bank_amount=None):
	reference_doc = None
	doc = frappe.get_doc(dt, dn)

	party_account = get_party_account("Donor", doc.get("donor"), doc.company)
	party_account_currency = doc.get("party_account_currency") or get_account_currency(party_account)
	grand_total, outstanding_amount = set_grand_total_and_outstanding_amount(party_amount, doc)

	# bank or cash
	bank = get_bank_cash_account(doc, bank_account)

	paid_amount, received_amount = set_paid_amount_and_received_amount(
		party_account_currency, bank, outstanding_amount, bank_amount, doc)

	pe = frappe.new_doc("Payment Entry")
	pe.payment_type = "Receive"
	pe.company = doc.company
	pe.cost_center = doc.get("cost_center")
	pe.posting_date = getdate()
	pe.mode_of_payment = doc.get("mode_of_payment")
	pe.party_type = "Donor"
	pe.party = doc.get("donor")
	pe.contact_person = doc.get("contact_person")
	pe.contact_email = doc.get("contact_email")

	pe.paid_from = party_account
	pe.paid_to = bank.account
	pe.paid_from_account_currency = party_account_currency
	pe.paid_to_account_currency = bank.account_currency
	pe.paid_amount = paid_amount
	pe.received_amount = received_amount
	pe.letter_head = doc.get("letter_head")

	pe.append("references", {
		'reference_doctype': dt,
		'reference_name': dn,
		"bill_no": doc.get("bill_no"),
		"due_date": doc.get("due_date"),
		'total_amount': grand_total,
		'outstanding_amount': outstanding_amount,
		'allocated_amount': outstanding_amount
	})

	pe.setup_party_account_field()
	pe.set_missing_values()

	if party_account and bank:
		pe.set_exchange_rate(ref_doc=reference_doc)
		pe.set_amounts()

	return pe


def set_grand_total_and_outstanding_amount(party_amount, doc):
	grand_total = outstanding_amount = 0
	if party_amount:
		grand_total = outstanding_amount = party_amount
	else:
		grand_total = doc.amount
		outstanding_amount = doc.amount

	return grand_total, outstanding_amount


def get_bank_cash_account(doc, bank_account):
	bank = get_default_bank_cash_account(doc.company, "Bank", mode_of_payment=doc.get("mode_of_payment"),
		account=bank_account)

	if not bank:
		bank = get_default_bank_cash_account(doc.company, "Cash", mode_of_payment=doc.get("mode_of_payment"),
			account=bank_account)

	return bank


def set_paid_amount_and_received_amount(party_account_currency, bank, outstanding_amount, bank_amount, doc):
	paid_amount = received_amount = 0
	if party_account_currency == bank.account_currency:
		paid_amount = received_amount = abs(outstanding_amount)
	else:
		paid_amount = abs(outstanding_amount)
		if bank_amount:
			received_amount = bank_amount
		else:
			received_amount = paid_amount * doc.get('conversion_rate', 1)

	return paid_amount, received_amount


def get_non_profit_reference_details(reference_doctype, reference_name, party_account_currency, party_type=None, party=None):
	ref_doc = frappe.get_doc(reference_doctype, reference_name)

	if reference_doctype == "Fees":
		total_amount = ref_doc.get("grand_total")
		outstanding_amount = ref_doc.get("outstanding_amount")
	elif reference_doctype == "Donation":
		total_amount = outstanding_amount = ref_doc.get("amount")
	else:
		frappe.throw(_("{0} is not a supported Non Profit reference doctype").format(reference_doctype))

	return frappe._dict({
		"due_date": ref_doc.get("due_date"),
		"total_amount": flt(total_amount),
		"outstanding_amount": flt(outstanding_amount),
		"exchange_rate": 1,
		"bill_no": None,
	})
```

Notable removals vs. the old file, and why each is safe:
- `from erpnext.accounts.doctype.invoice_discounting.invoice_discounting import get_party_account_based_on_invoice_discounting` — was only used inside the now-deleted `validate_reference_documents` override; core's own `validate_reference_documents` already imports and uses it for `Customer`/invoice-doctype references.
- `from erpnext.accounts.doctype.payment_entry.payment_entry import get_outstanding_on_journal_entry` — no longer called directly; `Journal Entry` references now go through `core_get_reference_details`, which handles the tuple return internally. This is what removes bug #2 above.
- `scrub`, `comma_or` imports — were only used by the deleted `validate_reference_documents` override.
- The whole `validate_reference_documents` method — deleted; `super().get_valid_reference_doctypes()`-driven core implementation now runs unchanged for every party type, with `Student`/`Donor` added via the new `get_valid_reference_doctypes` override.

- [ ] **Step 3: Verify the file is syntactically valid**

Run: `python3 -m py_compile /Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/non_profit/custom_doctype/payment_entry.py`

Expected: no output, exit code 0.

- [ ] **Step 4: Verify no stale imports or references remain**

Run: `grep -n "accounts.utils import get_account_currency\|get_outstanding_on_journal_entry\|invoice_discounting\|validate_reference_documents" /Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/non_profit/custom_doctype/payment_entry.py`

Expected: no matches (empty output) — confirms the broken import, the tuple-unpack bug, and the fully-duplicated `validate_reference_documents` are all gone.

- [ ] **Step 5: Commit**

```bash
cd /Users/badaiaqrandista/Sources/frappe/non_profit
git add non_profit/non_profit/custom_doctype/payment_entry.py
git commit -m "fix: delegate NonProfitPaymentEntry to core PaymentEntry instead of forking it

Fixes a broken erpnext.accounts.utils.get_account_currency import (the
function moved to erpnext.accounts.doctype.account.account) and a tuple-
unpacking bug against get_outstanding_on_journal_entry, whose return type
changed from a scalar to (outstanding_amount, total_amount) upstream.
Overriding get_valid_reference_doctypes() instead of the whole
validate_reference_documents()/set_missing_ref_details() pair means this
app now inherits core PaymentEntry improvements (Payment Entry as a
reference doctype, book_advance_payments_in_separate_party_account, the
Purchase Invoice on-hold check) instead of re-forking them by hand."
```

---

## Task 3: Resolve the dead `hooks.py` JS asset reference

**Context:** `non_profit/non_profit/hooks.py` declares:

```python
doctype_js = {
	"Sales Invoice": "public/js/payment_entry.js"
}
```

but there is no `public/` directory anywhere in the `non_profit` repo, and `git log --all -- "**/payment_entry.js"` returns nothing — the file has never existed in this repo's history. This predates the version-compatibility work (it isn't something ERPNext changed) and there's no way to recover the intended behavior from the repo alone. Frappe silently no-ops a missing `doctype_js` asset at build time rather than crashing, so this isn't blocking installation — but it's dead configuration that should not ship as-is.

**Files:**
- Modify: `/Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/hooks.py`

**Interfaces:**
- Consumes: nothing from other tasks.
- Produces: nothing consumed by other tasks.

- [ ] **Step 1: Confirm the file is still missing**

Run: `find /Users/badaiaqrandista/Sources/frappe/non_profit -iname "payment_entry.js"`

Expected: no output.

- [ ] **Step 2: Remove the dead `doctype_js` entry**

In `/Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/hooks.py`, change:

```python
# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
doctype_js = {
	"Sales Invoice": "public/js/payment_entry.js"
}
```

to:

```python
# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
```

- [ ] **Step 3: Verify the file is syntactically valid**

Run: `python3 -m py_compile /Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/hooks.py`

Expected: no output, exit code 0.

- [ ] **Step 4: Verify the reference is gone**

Run: `grep -n "doctype_js\|payment_entry.js" /Users/badaiaqrandista/Sources/frappe/non_profit/non_profit/hooks.py`

Expected: no matches (empty output).

- [ ] **Step 5: Commit**

```bash
cd /Users/badaiaqrandista/Sources/frappe/non_profit
git add non_profit/hooks.py
git commit -m "chore: remove hooks.py reference to a public/js/payment_entry.js file that has never existed in this repo"
```

**If the original intent behind this hook is later recovered** (e.g. from someone who worked on this app, or from a fork that does have the file), re-add both the file and the `doctype_js` entry together rather than restoring the entry alone.

---

## Task 4: Verify with the existing Donation → Payment Entry test, and document the bench-dependent follow-up

**Context:** `non_profit/non_profit/doctype/donation/test_donation.py::TestDonation::test_payment_entry_for_donations` already exercises the exact code path touched by Tasks 1-2 end to end: it creates a `Donation`, calls `donation.on_payment_authorized(...)`, which calls `Donation.create_payment_entry()` (`non_profit/non_profit/doctype/donation/donation.py:47-68`), which calls `get_donation_payment_entry()` (uses the fixed `get_account_currency` import) and then `pe.insert()` / `pe.submit()` on a `Payment Entry` — since `hooks.py`'s `override_doctype_class` makes every `Payment Entry` a `NonProfitPaymentEntry`, `insert()`/`submit()` drive `get_valid_reference_doctypes()` and `set_missing_ref_details()` exactly as reworked in Task 2. No new test file is needed — writing one would just duplicate this existing coverage.

This task cannot run to completion inside this environment: there is no bench (no `sites/` directory, no configured site) anywhere under `/Users/badaiaqrandista/Sources/frappe`, so `bench run-tests` has nothing to run against. The steps below are what to run once a bench exists; record the outcome and stop there if it doesn't.

**Files:**
- None modified — verification only.

**Interfaces:**
- Consumes: Task 1 and Task 2's changes.
- Produces: nothing consumed by other tasks — this is the last task in the plan.

- [ ] **Step 1: Check whether a usable bench exists**

Run: `find / -maxdepth 4 -iname "sites" -type d 2>/dev/null; find / -maxdepth 4 -iname "Procfile" 2>/dev/null`

- [ ] **Step 2a: If no bench was found**

Record in the commit message / PR description that functional verification is outstanding and requires a bench built from these three checkouts, e.g.:

```bash
bench init --frappe-path /Users/badaiaqrandista/Sources/frappe/frappe frappe-bench
cd frappe-bench
bench get-app erpnext /Users/badaiaqrandista/Sources/frappe/erpnext
bench get-app non_profit /Users/badaiaqrandista/Sources/frappe/non_profit
bench new-site test.localhost --install-app erpnext --install-app non_profit
```

Do not run `bench init`/`bench get-app`/`bench new-site` from this task automatically — these are destructive/long-running scaffolding operations outside this plan's file-level scope and belong to whoever sets up the actual test environment.

- [ ] **Step 2b: If a bench was found, run the regression test**

Run: `bench --site <site-name> run-tests --app non_profit --module non_profit.non_profit.doctype.donation.test_donation`

Expected: `test_payment_entry_for_donations` passes, confirming:
- `non_profit` installs cleanly (Task 1)
- `NonProfitPaymentEntry` loads without the `get_account_currency` `ImportError` (Task 2)
- A `Donation`-referencing `Payment Entry` submits successfully through `get_valid_reference_doctypes()`/`set_missing_ref_details()` (Task 2)

- [ ] **Step 3: If Step 2b fails, do not proceed to sign-off**

Capture the failure, re-open Task 2, and fix forward — do not weaken or skip the test to force a pass.

- [ ] **Step 4: Record the outcome**

No commit needed for this task (nothing was modified). If Step 2b ran and passed, note that in the PR/handoff message. If it could not run (no bench), say so explicitly rather than claiming verification that didn't happen.
