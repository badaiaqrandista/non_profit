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
