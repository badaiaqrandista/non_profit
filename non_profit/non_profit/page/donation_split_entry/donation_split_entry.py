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
