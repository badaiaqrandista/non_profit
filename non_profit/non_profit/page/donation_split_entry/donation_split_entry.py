# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
	get_dimension_fieldname,
)
from frappe import _
from frappe.utils import flt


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
