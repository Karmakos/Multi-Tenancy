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

    users = {
        row.user
        for row in frappe.db.sql(
            "SELECT DISTINCT user FROM `tabUser Permission`",
            as_dict=True,
        )
    }

    removed = 0
    for user in users:
        if user in ("Administrator", "Guest"):
            continue
        try:
            if not is_platform_admin(user):
                continue
        except Exception:
            LOGGER.exception("is_platform_admin failed for %s", user)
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
                removed += 1
            except Exception:
                LOGGER.exception(
                    "Failed to remove User Permission %s for %s",
                    name,
                    user,
                )

    if removed:
        LOGGER.info(
            "Removed %s User Permission row(s) from platform administrators.",
            removed,
        )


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
