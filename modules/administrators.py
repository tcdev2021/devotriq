import streamlit as st

from modules.database import get_service_client

from modules.authentication import (
    get_auth_client,
    get_admin_access,
    is_session_valid
)


# Administrator role names
ROLE_NAMES = {
    "owner": "Platform Owner",
    "super_admin": "Super Administrator",
    "admin": "Organization Administrator"
}


# Verify current administrator access
def verify_access(owner_only=False):

    if not is_session_valid():
        raise PermissionError("Session expired.")

    access = get_admin_access()

    allowed_roles = (
        ["owner"] if owner_only
        else ["owner", "super_admin"]
    )

    if access.get("role") not in allowed_roles:
        raise PermissionError("Access denied.")

    return access


# Execute authorized database functions
def admin_rpc(function_name, parameters=None):

    verify_access()

    client = get_auth_client()

    response = client.rpc(
        function_name,
        parameters or {}
    ).execute()

    return response.data


# Retrieve administrator directory
def get_administrators():

    return admin_rpc("get_administrators")


# Create administrator account
def create_administrator(
    full_name,
    email,
    password,
    role,
    organization_ids,
    all_organizations=False
):

    access = verify_access()

    if role not in ["admin", "super_admin"]:
        raise PermissionError("Invalid role.")

    if role == "super_admin":
        verify_access(owner_only=True)

    allowed_ids = {
        org["organization_id"]
        for org in access["organizations"]
    }

    if not set(organization_ids).issubset(allowed_ids):
        raise PermissionError("Invalid organization access.")

    if role == "admin" and not organization_ids:
        raise ValueError("Organization selection required.")

    if not full_name.strip():
        raise ValueError("Full name is required.")

    if len(password) < 12:
        raise ValueError("Password is too short.")

    # Create authentication account server-side
    service = get_service_client()

    response = service.auth.admin.create_user({
        "email": email.strip().lower(),
        "password": password,
        "email_confirm": True
    })

    if not response.user:
        raise RuntimeError("Account creation failed.")

    user_id = str(response.user.id)

    # Register profile and organization assignments
    try:

        admin_rpc(
            "register_administrator",
            {
                "p_user_id": user_id,
                "p_full_name": full_name.strip(),
                "p_role": role,
                "p_organization_ids": organization_ids,
                "p_all_organizations": all_organizations
            }
        )

    except Exception:

        # Do not automatically delete an account
        # when the registration outcome is uncertain.
        raise RuntimeError(
            "Authentication account created, but profile "
            f"registration could not be confirmed. "
            f"Account ID: {user_id}"
        ) from None

    return user_id


# Display confirmation and refresh
def refresh_with_message(message):

    st.session_state.administrator_message = message
    st.rerun()


# Create administrator interface
def show_create_administrator(access, organizations):

    with st.expander("Create New Administrator"):

        available_roles = ["admin"]

        if access["role"] == "owner":
            available_roles.append("super_admin")

        role = st.selectbox(
            "Administrator Role",
            available_roles,
            format_func=lambda value: ROLE_NAMES[value],
            key="new_administrator_role"
        )

        all_organizations = False

        if role == "super_admin":

            all_organizations = st.checkbox(
                "Access All Organizations",
                value=True,
                key="new_admin_all_organizations"
            )

        with st.form(
            f"create_administrator_{role}",
            clear_on_submit=True
        ):

            full_name = st.text_input("Full Name *")

            email = st.text_input("Email Address *")

            password = st.text_input(
                "Initial Password *",
                type="password"
            )

            confirm_password = st.text_input(
                "Confirm Password *",
                type="password"
            )

            st.caption(
                "Use a strong password with at least "
                "12 characters."
            )

            organization_ids = []

            if not all_organizations:

                organization_ids = st.multiselect(
                    "Assign Organizations",
                    options=list(organizations.keys()),
                    format_func=lambda value: organizations[value]
                )

            submitted = st.form_submit_button(
                "Create Administrator",
                use_container_width=True
            )

        if submitted:

            if not full_name.strip() or not email.strip():

                st.warning(
                    "Full name and email are required."
                )

            elif "@" not in email or "." not in email.split("@")[-1]:

                st.warning("Enter a valid email address.")

            elif len(password) < 12:

                st.warning(
                    "Password must contain at least "
                    "12 characters."
                )

            elif password != confirm_password:

                st.warning("Passwords do not match.")

            elif not all_organizations and not organization_ids:

                st.warning(
                    "Select at least one organization."
                )

            else:

                try:

                    create_administrator(
                        full_name,
                        email,
                        password,
                        role,
                        organization_ids,
                        all_organizations
                    )

                    refresh_with_message(
                        "Administrator created successfully."
                    )

                except RuntimeError as error:

                    st.error(str(error))

                except Exception:

                    st.error(
                        "Unable to create administrator. "
                        "Check account details and permissions."
                    )


# Display administrator directory
def show_administrator_directory(administrators):

    st.subheader("Existing Administrators")

    if not administrators:

        st.info("No administrators available.")
        return

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Administrators",
        len(administrators)
    )

    col2.metric(
        "Active",
        sum(
            admin["active"]
            for admin in administrators
        )
    )

    col3.metric(
        "Inactive",
        sum(
            not admin["active"]
            for admin in administrators
        )
    )

    for admin in administrators:

        with st.container(border=True):

            col1, col2 = st.columns([3, 1])

            with col1:

                st.subheader(admin["full_name"])

                st.write(admin["email"])

                st.caption(
                    ROLE_NAMES.get(admin["role"])
                )

            with col2:

                if admin["active"]:
                    st.success("Active")
                else:
                    st.error("Inactive")

            if (
                admin["role"] == "super_admin"
                and admin["all_organizations"]
            ):

                st.write("Access: All Organizations")

            else:

                names = [
                    org["organization_name"]
                    for org in admin["organizations"]
                ]

                st.write(
                    "Organizations: "
                    + (
                        ", ".join(names)
                        if names else "None"
                    )
                )


# Manage account status
def show_account_status(admin):

    admin_id = admin["admin_id"]

    with st.expander("Account Status"):

        current_status = (
            "Active" if admin["active"]
            else "Inactive"
        )

        st.write(f"Current status: {current_status}")

        if admin["active"]:

            st.warning(
                "Deactivation removes delegated permissions "
                "and blocks administrator access."
            )

        confirmed = st.checkbox(
            "Confirm account status change",
            key=f"confirm_status_{admin_id}"
        )

        button_label = (
            "Deactivate Administrator"
            if admin["active"]
            else "Activate Administrator"
        )

        if st.button(
            button_label,
            key=f"status_{admin_id}",
            disabled=not confirmed,
            use_container_width=True
        ):

            try:

                verify_access(owner_only=True)

                admin_rpc(
                    "set_admin_status",
                    {
                        "p_admin_id": admin_id,
                        "p_active": not admin["active"]
                    }
                )

                refresh_with_message(
                    "Administrator status updated."
                )

            except Exception:

                st.error(
                    "Unable to update administrator status."
                )


# Manage organization administrator assignments
def show_organization_assignments(admin, organizations):

    admin_id = admin["admin_id"]

    assigned_ids = {
        org["organization_id"]
        for org in admin["organizations"]
    }

    available_ids = [
        org_id
        for org_id in organizations
        if org_id not in assigned_ids
    ]

    with st.expander("Organization Assignments"):

        if available_ids and admin["active"]:

            selected_org = st.selectbox(
                "Assign Organization",
                available_ids,
                format_func=lambda value: organizations[value],
                key=f"assign_org_{admin_id}"
            )

            if st.button(
                "Assign Organization",
                key=f"assign_button_{admin_id}",
                use_container_width=True
            ):

                try:

                    admin_rpc(
                        "assign_organization_admin",
                        {
                            "p_organization_id": selected_org,
                            "p_admin_id": admin_id
                        }
                    )

                    refresh_with_message(
                        "Organization assigned successfully."
                    )

                except Exception:

                    st.error(
                        "Unable to assign organization."
                    )

        removable_ids = [
            org_id
            for org_id in assigned_ids
            if org_id in organizations
        ]

        if removable_ids:

            st.divider()

            selected_remove = st.selectbox(
                "Remove Organization",
                removable_ids,
                format_func=lambda value: organizations[value],
                key=f"remove_org_{admin_id}"
            )

            confirmed = st.checkbox(
                "Confirm organization removal",
                key=f"confirm_remove_{admin_id}"
            )

            if st.button(
                "Remove Organization",
                key=f"remove_button_{admin_id}",
                disabled=not confirmed,
                use_container_width=True
            ):

                try:

                    admin_rpc(
                        "remove_organization_admin",
                        {
                            "p_organization_id": selected_remove,
                            "p_admin_id": admin_id
                        }
                    )

                    refresh_with_message(
                        "Organization assignment removed."
                    )

                except Exception:

                    st.error(
                        "Unable to remove organization."
                    )

        if not assigned_ids:

            st.info(
                "No organization assignments."
            )


# Configure super administrator access
def show_super_admin_access(admin, organizations):

    admin_id = admin["admin_id"]

    with st.expander("Super Administrator Access"):

        if not admin["active"]:

            st.info(
                "Activate this administrator before "
                "changing access."
            )

            return

        all_organizations = st.checkbox(
            "Access All Organizations",
            value=admin["all_organizations"],
            key=f"global_access_{admin_id}"
        )

        selected_ids = []

        if not all_organizations:

            current_ids = [
                org["organization_id"]
                for org in admin["organizations"]
                if org["organization_id"] in organizations
            ]

            selected_ids = st.multiselect(
                "Authorized Organizations",
                options=list(organizations.keys()),
                default=current_ids,
                format_func=lambda value: organizations[value],
                key=f"restricted_orgs_{admin_id}"
            )

        if st.button(
            "Save Access Settings",
            key=f"save_access_{admin_id}",
            use_container_width=True
        ):

            try:

                verify_access(owner_only=True)

                admin_rpc(
                    "set_super_admin_access",
                    {
                        "p_admin_id": admin_id,
                        "p_all_organizations": all_organizations,
                        "p_organization_ids": selected_ids
                    }
                )

                refresh_with_message(
                    "Super administrator access updated."
                )

            except Exception:

                st.error(
                    "Unable to update access settings."
                )


# Manage delegated permissions
def show_delegated_permissions(admin, organizations):

    admin_id = admin["admin_id"]

    with st.expander("Special Permissions"):

        if not admin["active"]:

            st.info("Administrator account is inactive.")
            return

        allowed_ids = [
            org["organization_id"]
            for org in admin["organizations"]
            if org["organization_id"] in organizations
        ]

        if not allowed_ids:

            st.info("No authorized organizations.")
            return

        organization_id = st.selectbox(
            "Select Organization",
            allowed_ids,
            format_func=lambda value: organizations[value],
            key=f"permission_org_{admin_id}"
        )

        try:

            verify_access(owner_only=True)

            permissions = admin_rpc(
                "get_admin_permissions",
                {
                    "p_admin_id": admin_id,
                    "p_organization_id": organization_id
                }
            )

        except Exception:

            st.error("Unable to retrieve permissions.")
            return

        st.warning(
            "Grant these permissions only to trusted "
            "administrators."
        )

        permission_names = {
            "reset_election": "Reset Completed Elections",
            "delete_election_record": "Delete Election Records"
        }

        for permission in permissions:

            permission_key = permission["permission_key"]

            with st.container(border=True):

                st.write(
                    permission_names.get(
                        permission_key,
                        permission_key
                    )
                )

                st.caption(
                    permission.get("description", "")
                )

                allowed = st.checkbox(
                    "Permission Granted",
                    value=permission["allowed"],
                    key=(
                        f"permission_{admin_id}_"
                        f"{organization_id}_{permission_key}"
                    )
                )

                if st.button(
                    "Save Permission",
                    key=(
                        f"save_permission_{admin_id}_"
                        f"{organization_id}_{permission_key}"
                    ),
                    use_container_width=True
                ):

                    try:

                        verify_access(owner_only=True)

                        admin_rpc(
                            "set_admin_permission",
                            {
                                "p_admin_id": admin_id,
                                "p_organization_id": organization_id,
                                "p_permission_key": permission_key,
                                "p_allowed": allowed
                            }
                        )

                        refresh_with_message(
                            "Permission updated successfully."
                        )

                    except Exception:

                        st.error(
                            "Unable to update permission."
                        )


# Main administrator management interface
def show_administrators(access):

    try:

        access = verify_access()

    except Exception:

        st.error("Administrator access denied.")
        return

    st.caption(
        "Manage administrator accounts, "
        "organization access and permissions."
    )

    message = st.session_state.pop(
        "administrator_message",
        None
    )

    if message:
        st.success(message)

    organizations = {
        org["organization_id"]: org["organization_name"]
        for org in access["organizations"]
    }

    show_create_administrator(
        access,
        organizations
    )

    st.divider()

    try:

        administrators = get_administrators()

    except Exception:

        st.error("Unable to retrieve administrators.")
        return

    show_administrator_directory(administrators)

    if not administrators:
        return

    st.divider()

    st.subheader("Manage Administrator")

    administrator_map = {
        admin["admin_id"]: admin
        for admin in administrators
    }

    selected_id = st.selectbox(
        "Select Administrator",
        options=list(administrator_map.keys()),
        format_func=lambda value: (
            administrator_map[value]["full_name"]
            + " — "
            + administrator_map[value]["email"]
        )
    )

    admin = administrator_map[selected_id]

    st.write(
        f"Role: {ROLE_NAMES.get(admin['role'])}"
    )

    if access["role"] == "owner":

        show_account_status(admin)

    if admin["role"] == "admin":

        show_organization_assignments(
            admin,
            organizations
        )

    elif (
        admin["role"] == "super_admin"
        and access["role"] == "owner"
    ):

        show_super_admin_access(
            admin,
            organizations
        )

    if access["role"] == "owner":

        show_delegated_permissions(
            admin,
            organizations
        )