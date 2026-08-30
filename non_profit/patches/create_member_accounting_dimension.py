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
