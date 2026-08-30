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
		this.funds_request_id = 0;
		// Guards the Payment Account reset in refresh_funds() so that the default
		// payment account applied at page load is not immediately wiped by the
		// change handler that fires when the default Company is set.
		this.defaults_applied = false;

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
		]).then(async ([company, payment_account]) => {
			// Set the defaults sequentially: setting Company fires its change
			// handler (which calls refresh_funds), so Payment Account must only be
			// applied afterwards. refresh_funds() is not called explicitly here --
			// the Company change handler already triggers it.
			if (company) {
				await this.header_form.set_value("company", company);
			}
			if (payment_account) {
				await this.header_form.set_value("payment_account", payment_account);
			}
			this.defaults_applied = true;
		});
	}

	refresh_funds() {
		if (this.defaults_applied) {
			// The Company changed after page load: a Payment Account picked for the
			// previous company is no longer valid, so force a re-selection.
			this.header_form.set_value("payment_account", "");
		}

		let company = this.header_form.get_value("company");
		this.funds_wrapper.empty();
		this.funds_form = null;
		this.funds = [];

		// Discard responses that belong to a superseded request (e.g. the user
		// switched Company again before the previous fetch resolved).
		let request_id = ++this.funds_request_id;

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
				if (request_id !== this.funds_request_id) {
					return;
				}
				this.funds = r.message || [];
				this.render_funds();
			});
	}

	render_funds() {
		this.funds_wrapper.empty();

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
