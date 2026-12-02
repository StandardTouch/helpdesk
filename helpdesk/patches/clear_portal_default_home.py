import frappe


def execute():
    # A global /helpdesk portal home sends employees to the helpdesk; customers get it from their role.
    if frappe.db.get_single_value("Portal Settings", "default_portal_home") == "/helpdesk":
        frappe.db.set_single_value("Portal Settings", "default_portal_home", "")
