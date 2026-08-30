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
