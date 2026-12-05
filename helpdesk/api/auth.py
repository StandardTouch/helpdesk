from urllib.parse import urlparse

import frappe

from helpdesk.utils import (
    agent_only,
    get_agent_name,
    get_agents_team,
    get_post_login_path,
    is_desk_user,
)
from helpdesk.utils import is_agent as _is_agent


@frappe.whitelist(allow_guest=True)
def get_user():
    current_user = frappe.session.user
    if current_user == "Guest":
        return {"is_guest": True, "is_employee": False, "has_desk_access": False}

    filters = {"name": current_user}
    fields = [
        "first_name",
        "full_name",
        "name",
        "user_image",
        "username",
        "time_zone",
        "language",
    ]
    user = frappe.get_value(
        doctype="User",
        filters=filters,
        fieldname=fields,
        as_dict=True,
    )

    roles = frappe.get_roles(current_user)
    is_admin = "System Manager" in roles or "Administrator" in roles

    is_agent = _is_agent()
    agent_name = get_agent_name()
    has_agent_record = bool(agent_name)
    has_desk_access = is_agent or is_admin
    availability = (
        frappe.db.get_value(
            "HD Agent",
            agent_name,
            ["availability", "availability_changed_on", "availability_changed_by"],
            as_dict=True,
        )
        if agent_name
        else None
    ) or {}
    user_image = user.user_image
    user_first_name = user.first_name
    user_name = user.full_name
    user_id = user.name
    username = user.username
    is_manager = ("Agent Manager") in frappe.get_roles(current_user)
    language = user.language or frappe.db.get_single_value(
        "System Settings", "language"
    )
    user_team = get_agents_team()
    user_team_names = [team["team_name"] for team in user_team]

    return {
        "is_employee": is_desk_user(current_user),
        "has_desk_access": has_desk_access,
        "is_admin": is_admin,
        "is_agent": is_agent,
        "has_agent_record": has_agent_record,
        "user_id": user_id,
        "is_manager": is_manager,
        "user_image": user_image,
        "user_first_name": user_first_name,
        "user_name": user_name,
        "username": username,
        "time_zone": user.time_zone,
        "language": language,
        "user_teams": user_team_names,
        "availability": availability.get("availability"),
        "availability_changed_on": availability.get("availability_changed_on"),
        "availability_changed_by": availability.get("availability_changed_by"),
    }


@frappe.whitelist(allow_guest=True)
def get_post_login_redirect():
    return get_post_login_path()


@frappe.whitelist()
@agent_only
def get_current_user_email_info():
    user = frappe.session.user

    email_signature, email = frappe.db.get_value(
        "User", user, ["email_signature", "email"]
    )
    user_emails = frappe.db.get_all(
        "User Email",
        filters={"parent": user},
        fields=["email_account", "email_id"],
    )
    available_emails = frappe.db.get_all(
        "Email Account",
        filters={"enable_outgoing": 1},
        fields=["name", "email_id"],
    )

    outgoing_account_names = {account.name for account in available_emails}
    outgoing_emails = [
        row for row in user_emails if row.email_account in outgoing_account_names
    ]

    return {
        "email_signature": email_signature,
        "email": email,
        "outgoing_emails": outgoing_emails,
        "available_emails": available_emails,
    }


@frappe.whitelist(methods=["POST"])
@agent_only
def set_user_email_accounts(email_accounts: list[str]):
    """Link the given outgoing email accounts to the current user.

    User Emails is a System Manager-only table, so an agent can neither read
    nor save it through their User document. Links to accounts without
    outgoing email are kept.
    """
    outgoing_accounts = dict(
        frappe.get_all(
            "Email Account",
            filters={"enable_outgoing": 1},
            fields=["name", "email_id"],
            as_list=True,
        )
    )
    user = frappe.get_doc("User", frappe.session.user)
    rows = {row.email_account: row for row in user.user_emails}
    kept_links = [
        row for row in user.user_emails if row.email_account not in outgoing_accounts
    ]
    agent_links = [
        rows.get(account)
        or {"email_account": account, "email_id": outgoing_accounts[account]}
        for account in dict.fromkeys(email_accounts)
        if account in outgoing_accounts
    ]
    user.set("user_emails", kept_links + agent_links)
    user.flags.ignore_permlevel_for_fields = ["user_emails"]
    user.save()


@frappe.whitelist(allow_guest=True)
def oauth_providers(redirect_to: str | None = None):
    from frappe.utils.html_utils import get_icon_html
    from frappe.utils.oauth import get_oauth2_authorize_url, get_oauth_keys
    from frappe.utils.password import get_decrypted_password

    # only this site's Frappe OAuth endpoints (the Raven app's authorize URL, sent as an
    # absolute URL); anything else keeps role-based routing
    parsed = urlparse(redirect_to or "")
    if parsed.netloc not in ("", frappe.local.request.host) or not parsed.path.startswith(
        "/api/method/frappe.integrations.oauth2."
    ):
        redirect_to = "/helpdesk"

    out = []
    providers = frappe.get_all(
        "Social Login Key",
        filters={"enable_social_login": 1},
        fields=["name", "client_id", "base_url", "provider_name", "icon"],
        order_by="name",
    )

    for provider in providers:
        try:
            client_secret = get_decrypted_password(
                "Social Login Key", provider.name, "client_secret"
            )
        except Exception:
            client_secret = None
        if not client_secret:
            continue

        icon = None
        if provider.icon:
            if provider.provider_name == "Custom":
                icon = get_icon_html(provider.icon, small=True)
            else:
                icon = f"<img src='{provider.icon}' alt={provider.provider_name}>"

        if provider.client_id and provider.base_url and get_oauth_keys(provider.name):
            out.append(
                {
                    "name": provider.name,
                    "provider_name": provider.provider_name,
                    "auth_url": get_oauth2_authorize_url(provider.name, redirect_to),
                    "icon": icon,
                }
            )

    return out
