# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import unittest

import frappe
from frappe.utils import flt

from non_profit.non_profit.page.donation_split_entry.donation_split_entry import (
	create_donation_split_journal_entry,
	get_donation_split_funds,
)
from non_profit.patches.create_member_accounting_dimension import (
	execute as ensure_member_dimension,
)


class TestDonationSplitEntry(unittest.TestCase):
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

	def test_create_donation_split_journal_entry_requires_member_dimension(self):
		member = create_test_member()

		frappe.db.delete("Accounting Dimension", {"document_type": "Member"})
		try:
			with self.assertRaises(frappe.ValidationError):
				create_donation_split_journal_entry(
					member=member.name,
					company="_Test Company",
					posting_date="2026-08-30",
					payment_account="Cash - _TC",
					splits=[{"account": "Sales - _TC", "amount": 50}],
				)
		finally:
			# Restore the dimension so the rest of the suite is unaffected.
			ensure_member_dimension()

	def test_create_donation_split_journal_entry_rejects_account_of_other_company(self):
		other_company_account = frappe.db.get_value(
			"Account", {"company": "_Test Company 1", "is_group": 0}, "name"
		)
		if not other_company_account:
			self.skipTest("No leaf account available for _Test Company 1")

		member = create_test_member()

		with self.assertRaises(frappe.ValidationError):
			create_donation_split_journal_entry(
				member=member.name,
				company="_Test Company",
				posting_date="2026-08-30",
				payment_account="Cash - _TC",
				splits=[{"account": other_company_account, "amount": 50}],
			)

	def test_create_donation_split_journal_entry_rejects_group_account(self):
		member = create_test_member()

		with self.assertRaises(frappe.ValidationError):
			create_donation_split_journal_entry(
				member=member.name,
				company="_Test Company",
				posting_date="2026-08-30",
				payment_account="Cash - _TC",
				splits=[{"account": "Application of Funds (Assets) - _TC", "amount": 50}],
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


def create_test_member():
	if frappe.db.exists("Member", {"member_name": "_Test Split Donation Member"}):
		return frappe.get_doc("Member", {"member_name": "_Test Split Donation Member"})
	return frappe.get_doc(
		{"doctype": "Member", "member_name": "_Test Split Donation Member"}
	).insert(ignore_permissions=True, ignore_mandatory=True)
