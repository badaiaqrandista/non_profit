frappe.pages["donation-split-entry"].on_page_load = function (wrapper) {
	frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Donation Split Entry"),
		single_column: true,
	});
};
