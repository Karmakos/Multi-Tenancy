import frappe


def remove_platform_admin_user_permissions():
    """Delete User Permission rows belonging to platform administrators.

    User Permissions restrict users to specific Companies; platform
    administrators (System Manager / Multi Tenancy Administrator) must
    have unrestricted cross-tenant access, so any rows they hold are
    removed. Idempotent and safe to run on every sync.
    """

    from songa_multi_tenancy.permissions import is_platform_admin

    LOGGER = frappe.logger("songa_multi_tenancy")

    try:
        users = {
            row.user
            for row in frappe.db.sql(
                "SELECT DISTINCT user FROM `tabUser Permission`",
                as_dict=True,
            )
        }
    except Exception:
        frappe.log_error(
            title="songa_multi_tenancy: failed to list User Permission users",
            message=frappe.get_traceback(),
        )
        return {"deleted": [], "failed": ["<failed to list User Permission users>"]}

    deleted = []
    failed = []

    for user in users:
        if user in ("Administrator", "Guest"):
            continue
        try:
            if not is_platform_admin(user):
                continue
        except Exception:
            frappe.log_error(
                title="songa_multi_tenancy: is_platform_admin check failed",
                message=frappe.get_traceback() + f"\nUser: {user}",
            )
            failed.append(f"{user} (is_platform_admin check failed)")
            continue

        for name in frappe.get_all(
            "User Permission",
            filters={"user": user},
            pluck="name",
        ):
            try:
                frappe.delete_doc(
                    "User Permission",
                    name,
                    ignore_permissions=True,
                )
                deleted.append(f"{name} ({user})")
            except Exception:
                frappe.log_error(
                    title="songa_multi_tenancy: failed to remove User Permission",
                    message=(
                        frappe.get_traceback()
                        + f"\nUser Permission: {name}\nUser: {user}"
                    ),
                )
                failed.append(f"{name} ({user})")

    if deleted:
        LOGGER.info(
            "Removed %s User Permission row(s) from platform administrators:\n%s",
            len(deleted),
            "\n".join(deleted),
        )

    if failed:
        LOGGER.warning(
            "Failed to remove %s User Permission row(s) from platform administrators:\n%s",
            len(failed),
            "\n".join(failed),
        )

    return {"deleted": deleted, "failed": failed}


def after_migrate():
    """Runs at the end of every `bench migrate`.

    `after_sync` only fires on install-app; migrate uses
    `after_migrate` instead, so the User Permission cleanup for
    platform administrators must be hooked here to run per-migrate.
    """

    remove_platform_admin_user_permissions()


def after_sync():
    """
    Runs at the end of `bench install-app`, after DocTypes and
    fixtures have been synced.

    Adopt existing Companies/Users into tenants and add the
    tenant/company fields to shared doctypes. Both steps are
    idempotent, so re-running install or migrate is safe.
    """

    from songa_multi_tenancy.patches.v1.adoption.adopt_existing_companies import (
        execute as adopt_existing_companies,
    )
    from songa_multi_tenancy.patches.v1.custom_fields.add_custom_fields import (
        execute as add_custom_fields,
    )

    adopt_existing_companies()
    add_custom_fields()
    remove_platform_admin_user_permissions()
