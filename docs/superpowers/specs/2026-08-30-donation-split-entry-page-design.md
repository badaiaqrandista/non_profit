# Donation Split Entry Page — Design

## Problem

`docs/nonprofit-donation-split-accounting.md` (erpnext core repo) documents
how to record a single member donation that must be split across several
funds — some retained as Income, some owed to a parent organisation as a
Payable — using one multi-row Journal Entry per member, with every row
tagged by a `Member` accounting dimension.

Building that Journal Entry by hand (picking accounts, remembering which
ones need a Party, computing the Cash/Bank debit total) is repetitive and
error-prone for a volunteer entering donations weekly. This adds a
dedicated Desk page where the operator enters only the member and the
per-fund amounts; the page computes the total and builds the Journal Entry.

## Scope

In scope:
- A new Desk page for entering one member's split donation.
- Admin-configurable list of fund accounts (arbitrary length, any mix of
  Income/Payable), so the set of funds is not hardcoded to any fixed count.
- Automatic creation of the `Member` Accounting Dimension on migrate, so
  per-row member tagging works with zero manual setup.
- Creating the resulting Journal Entry as a **draft** for review.

Out of scope:
- Per-transaction ad-hoc account picking (the fund list is configured once
  in Settings, not chosen freely on each entry).
- Auto-submitting the Journal Entry.
- Multi-currency / foreign-currency accounts.
- Building the remittance-to-parent-org flow (already covered by core
  Payment Entry, per the existing doc).

## Components

### 1. `Donation Split Fund` (new child doctype)

Child table attached to the existing single doctype **Non Profit
Settings**, fieldname `donation_split_funds`.

| Field | Type | Notes |
|---|---|---|
| `account` | Link → Account, reqd | The fund account (Income or Payable type). |
| `default_party` | Link → Supplier | Required only when `account`'s `account_type == "Payable"`; the party the liability is owed to. |

No fixed row count — admin adds/removes rows freely. Row order determines
the order fields render on the page.

### 2. Patch: ensure `Member` Accounting Dimension exists

New patch in `non_profit/patches`, run on migrate:

- If no `Accounting Dimension` exists with `document_type == "Member"`,
  create one (`label="Member"`, `fieldname="member"`).
- Creating it triggers core's `make_dimension_in_accounting_doctypes`,
  which adds a `member` Link custom field to every doctype in erpnext's
  `accounting_dimension_doctypes` hook list — this already includes
  `Journal Entry Account`, so no additional hook registration is needed.
- Idempotent: safe to run on every migrate; no-ops if the dimension
  already exists.

### 3. Desk Page: Donation Split Entry

Module: Non Profit. Built with `frappe.ui.FieldGroup` (pattern per
erpnext's `bom-comparison-tool` page) inside a `frappe.ui.make_app_page`.

**Header fields:**
- `Member` — Link → Member, reqd.
- `Company` — Link → Company, defaults from `Non Profit Settings.donation_company`.
- `Posting Date` — Date, defaults to today.
- `Payment Account` — Link → Account, defaults from
  `Non Profit Settings.donation_payment_account`, filtered to
  Cash/Bank-type accounts under the selected Company.

**Fund fields (dynamic):**
On page load (and on Company change), call a whitelisted method that reads
`Non Profit Settings.donation_split_funds` filtered to accounts under the
selected Company, and returns `{account, account_name, account_type}` per
row. The page renders one Currency field per fund (label = account name).
Each field's `change` handler recomputes and displays a read-only **Total**
Currency field — display-only, nothing to reconcile it against since it's
derived from the split amounts, not independently entered.

**Primary action:** "Create Journal Entry" button.

**Submit flow:**
1. Client collects `{member, company, posting_date, payment_account,
   splits: [{account, amount}, ...]}`, dropping blank/zero amounts. If no
   split has an amount > 0, block submission with an inline error.
2. Calls whitelisted server method `create_donation_split_journal_entry`.
3. Server:
   - Validates the member exists and at least one split amount is > 0.
   - Builds a new `Journal Entry`:
     - One debit row on `payment_account` for the sum of all splits.
     - One credit row per non-zero split, `account` = the fund account,
       `credit` = the entered amount.
     - For any row whose account has `account_type == "Payable"`, sets
       `party_type = "Supplier"` and `party` = that fund's
       `default_party` (matches core Journal Entry validation in
       `journal_entry.py: validate_party`, which requires a party on
       Receivable/Payable rows).
     - Every row (debit and credit) gets the `Member` dimension field set
       to the selected Member. The fieldname is looked up via
       `erpnext.accounts.doctype.accounting_dimension.accounting_dimension.get_dimension_fieldname("Member")`
       rather than hardcoded, so it stays correct if the dimension's
       fieldname ever changes.
   - Inserts the Journal Entry as a **draft** (`insert()`, not
     `submit()`) and returns its name.
4. Client redirects to the new Journal Entry form (`frappe.set_route`) for
   the operator/accountant to review and submit.

## Error handling

- Missing/misconfigured `Payment Account`, or a `Payable` fund row missing
  `default_party`: caught server-side before insert, surfaced as a
  `frappe.throw` with the offending account named.
- No `Donation Split Fund` rows configured for the selected Company: page
  shows an inline message directing the admin to configure Non Profit
  Settings, instead of rendering an empty form.

## Testing

- Python: unit test for `create_donation_split_journal_entry` — asserts
  the created Journal Entry has correct debit/credit rows, party set only
  on Payable rows, and the `member` dimension set on every row; asserts
  validation errors for zero-total and missing-party cases.
- Manual: exercise the page in the browser against a test site — enter a
  member, fill two or three fund amounts, submit, and confirm the Journal
  Entry that opens matches the entered splits and is in Draft state.
