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
