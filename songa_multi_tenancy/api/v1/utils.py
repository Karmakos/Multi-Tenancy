import frappe
import secrets
import string

from frappe.utils.password import update_password


def validate_required_params(**params):
    """Validate that required params are present and non-empty.

    Returns a dict of validated params. Throws a structured
    ValidationError listing every missing parameter.
    """

    missing = [name for name, value in params.items() if value in (None, "", [], {})]
    if missing:
        frappe.throw(
            {
                "error": "missing_required_parameters",
                "missing": missing,
                "message": "Missing required parameter(s): "
                + ", ".join(f'"{m}"' for m in missing),
            },
            frappe.ValidationError,
        )

    return params


def reset_administrator_password(administrator_email):
    if not administrator_email:
        frappe.throw("Administrator Email is required.")

    if not frappe.db.exists("User", administrator_email):
        frappe.throw("Administrator User does not exist.")

    alphabet = string.ascii_letters + string.digits + "!@#$%&*"
    password = "".join(secrets.choice(alphabet) for _ in range(20))

    update_password(
        user=administrator_email,
        pwd=password,
        logout_all_sessions=True,
    )

    return password