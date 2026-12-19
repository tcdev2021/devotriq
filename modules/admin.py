from modules.election import show_elections
from modules.administrators import show_administrators
from modules.authentication import get_auth_client
import streamlit as st

from modules.authentication import (
    login_admin,
    get_admin_access,
    logout_admin,
    is_session_valid,
    update_activity
)


# Administrator login page
def show_admin_login():

    with st.container(key="admin_login_heading"):
        st.title("Administration")
        st.caption("Sign in to manage organizations and elections.")

    with st.form("admin_login", clear_on_submit=True):

        email = st.text_input("Email address")

        password = st.text_input(
            "Password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Sign In",
            use_container_width=True
        )

    if submitted:

        if not email.strip() or not password:
            st.warning("Please enter your email and password.")
            return

        try:
            login_admin(email, password)

            access = get_admin_access()

            if not isinstance(access, dict) or access.get("role") not in [
                "owner", "super_admin", "admin"
            ]:
                logout_admin()
                st.error("Administrator access denied.")
                return

            st.session_state.admin_access = access
            st.session_state.admin_authenticated = True

            st.rerun()

        except Exception:
            try:
                logout_admin()
            except Exception:
                pass

            st.session_state.page = "admin"
            st.error("Sign-in failed or administrator access denied.")
            
            

# Manage administrator sessions
def show_admin():

    if not st.session_state.get("admin_authenticated", False):
        show_admin_login()
        return

    # Check session expiration
    if not is_session_valid():

        try:
            logout_admin()
        except Exception:
            pass

        st.session_state.page = "admin"

        st.warning("Session expired. Please sign in again.")

        show_admin_login()
        return

    # Update administrator activity
    update_activity()

    

    # Recheck administrator access
    try:
        access = get_admin_access()

        if not isinstance(access, dict) or access.get("role") not in [
            "owner", "super_admin", "admin"
        ]:
            raise PermissionError("Access denied")

        st.session_state.admin_access = access

    except Exception:
        try:
            logout_admin()
        except Exception:
            pass

        st.session_state.page = "admin"
        st.rerun()

    # Administrator information
    role_names = {
        "owner": "Platform Owner",
        "super_admin": "Super Administrator",
        "admin": "Organization Administrator"
    }

    col1, col2, col3 = st.columns([3, 1, 1])

    with col1:
        st.title("Administration")

    with col2:
        if st.button("Refresh", key="admin_refresh", use_container_width=True):
            st.rerun()

    with col3:
        if st.button("Logout", use_container_width=True):
            try:
                logout_admin()
            finally:
                st.rerun()

    st.write(f"Welcome, {access.get('full_name', 'Administrator')}")
    st.caption(role_names.get(access["role"]))

    st.divider()

        # Administration dashboard
    st.subheader("Management Dashboard")

    menu = [
        "Overview",
        "Organizations",
        "Elections",
        "Recent Votings",
        "Archives"
    ]

    # Administrator management
    if access["role"] in ["owner", "super_admin"]:
        menu.append("Administrators")

    # Owner-only settings
    if access["role"] == "owner":
        menu.append("Platform Settings")

    selected = st.selectbox(
        "Management Section",
        menu
    )

    st.divider()

    st.subheader(selected)

    if selected == "Overview":
        show_overview(access)

    elif selected == "Organizations":
        show_organizations(access)

    elif selected == "Administrators":
        show_administrators(access)

    elif selected == "Elections":
        show_elections(access)

    elif selected == "Recent Votings":
        from modules.archives import show_recent_votings
        show_recent_votings()

    elif selected == "Archives":
        from modules.archives import show_archives
        show_archives()

    else:
        st.info(f"{selected} is currently under development.")
    
    
    
# Retrieve platform summary
def get_platform_summary():
    client = get_auth_client()

    response = client.rpc(
        "get_platform_summary"
    ).execute()

    return response.data


# Retrieve organization summary
def get_organization_summary(organization_id):
    client = get_auth_client()

    response = client.rpc(
        "get_organization_summary",
        {
            "p_organization_id": organization_id
        }
    ).execute()

    return response.data


# Create a new organization
def create_organization(name, description=None, logo_url=None):
    client = get_auth_client()

    response = client.rpc(
        "create_organization",
        {
            "p_name": name.strip(),
            "p_description": description,
            "p_logo_url": logo_url
        }
    ).execute()

    return response.data


# Update an existing organization
def update_organization(
    organization_id, name, description=None, logo_url=None
):
    client = get_auth_client()

    client.rpc(
        "update_organization",
        {
            "p_organization_id": organization_id,
            "p_name": name.strip(),
            "p_description": description,
            "p_logo_url": logo_url
        }
    ).execute()
    
    
# Display platform overview
def show_overview(access):

    try:
        summary = get_platform_summary()

        st.caption("Organization and election statistics")

        # Organization and election statistics
        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Organizations",
            summary["total_organizations"]
        )

        col2.metric(
            "Total Elections",
            summary["total_elections"]
        )

        col3.metric(
            "Active Elections",
            summary["active_elections"]
        )

        col4, col5 = st.columns(2)

        col4.metric(
            "Upcoming Elections",
            summary["upcoming_elections"]
        )

        col5.metric(
            "Finished Elections",
            summary["finished_elections"]
        )

        st.divider()

        # Election records
        st.subheader("Election Records")

        col6, col7 = st.columns(2)

        col6.metric(
            "Recent Votings",
            summary["recent_records"]
        )

        col7.metric(
            "Archived Elections",
            summary["archived_records"]
        )

        # Administrator statistics
        if access["role"] == "owner":

            st.divider()
            st.subheader("Administrators")

            col8, col9 = st.columns(2)

            col8.metric(
                "Super Admins",
                summary["super_admins"]
            )

            col9.metric(
                "Organization Admins",
                summary["organization_admins"]
            )

    except Exception:
        st.error("Unable to retrieve dashboard statistics.")
        
        
# Organization management
# Validate optional logo URL
def validate_logo_url(url):

    from urllib.parse import urlsplit

    if not url:
        return True

    try:
        parsed = urlsplit(url)

        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and not parsed.username
            and not parsed.password
            and not any(char.isspace() for char in url)
        )

    except ValueError:
        return False


# Retrieve organization details
def get_organization_details(organization_id):

    client = get_auth_client()

    response = (
        client.table("organizations")
        .select("id,name,description,logo_url")
        .eq("id", organization_id)
        .limit(1)
        .execute()
    )

    if not response.data:
        raise PermissionError("Organization unavailable.")

    return response.data[0]


# Complete organization management
def show_organizations(access):

    st.caption("Create and manage organizations.")

    # Display confirmation messages
    message = st.session_state.pop(
        "organization_message", None
    )

    if message:
        st.success(message)

    # Create organization
    if access["role"] in ["owner", "super_admin"]:

        with st.expander("Create New Organization"):

            with st.form("create_organization_form"):

                name = st.text_input(
                    "Organization Name *"
                )

                description = st.text_area(
                    "Organization Description"
                )

                logo_url = st.text_input(
                    "Organization Logo URL (Optional)"
                )

                submitted = st.form_submit_button(
                    "Create Organization",
                    use_container_width=True
                )

            if submitted:

                if not name.strip():
                    st.warning(
                        "Organization name is required."
                    )

                elif not validate_logo_url(logo_url.strip()):
                    st.warning(
                        "Please enter a valid HTTPS logo URL."
                    )

                else:
                    try:
                        create_organization(
                            name=name,
                            description=description.strip() or None,
                            logo_url=logo_url.strip() or None
                        )

                        st.session_state.organization_message = (
                            "Organization created successfully."
                        )

                        st.rerun()

                    except Exception:
                        st.error(
                            "Unable to create organization."
                        )

    st.divider()
    st.subheader("Existing Organizations")

    # Retrieve authorized organizations
    try:
        summary = get_platform_summary()
        organizations = summary.get("organizations", [])

    except Exception:
        st.error("Unable to retrieve organizations.")
        return

    if not organizations:
        st.info("No organizations available.")
        return

    # Display organization cards
    for org in organizations:

        with st.container(border=True):

            st.subheader(org["organization_name"])

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Total Elections",
                org["total_elections"]
            )

            col2.metric(
                "Active Elections",
                org["active_elections"]
            )

            col3.metric(
                "Administrators",
                org["organization_admins"]
            )

    st.divider()
    st.subheader("Manage Organization")

    # Select organization
    organization_map = {
        org["organization_id"]: org["organization_name"]
        for org in organizations
    }

    organization_id = st.selectbox(
        "Select Organization",
        options=list(organization_map.keys()),
        format_func=lambda org_id: organization_map[org_id]
    )

    # Retrieve organization details and statistics
    try:
        details = get_organization_details(organization_id)
        stats = get_organization_summary(organization_id)

    except Exception:
        st.error("Unable to retrieve organization details.")
        return

    # Organization information
    with st.container(border=True):

        st.subheader(details["name"])

        st.write(
            details.get("description")
            or "No description provided."
        )

        if details.get("logo_url"):
            st.caption("Organization logo URL")
            st.text(details["logo_url"])

    # Organization statistics
    st.subheader("Organization Statistics")

    metrics = [
        ("Total Elections", "total_elections"),
        ("Draft Elections", "draft_elections"),
        ("Upcoming Elections", "upcoming_elections"),
        ("Active Elections", "active_elections"),
        ("Finished Elections", "finished_elections"),
        ("Published Elections", "published_elections"),
        ("Recent Votings", "recent_records"),
        ("Archived Elections", "archived_records"),
        ("Election Templates", "templates"),
        ("Administrators", "organization_admins")
    ]

    for index in range(0, len(metrics), 2):

        columns = st.columns(2)

        for column, (label, key) in zip(
            columns, metrics[index:index + 2]
        ):
            column.metric(
                label,
                stats.get(key, "Unavailable")
            )

    # Edit organization
    if access["role"] in ["owner", "super_admin"]:

        st.divider()

        with st.expander("Edit Organization"):

            with st.form(
                f"edit_organization_{organization_id}"
            ):

                updated_name = st.text_input(
                    "Organization Name *",
                    value=details["name"]
                )

                updated_description = st.text_area(
                    "Organization Description",
                    value=details.get("description") or ""
                )

                updated_logo = st.text_input(
                    "Organization Logo URL (Optional)",
                    value=details.get("logo_url") or ""
                )

                save_changes = st.form_submit_button(
                    "Save Changes",
                    use_container_width=True
                )

            if save_changes:

                if not updated_name.strip():
                    st.warning(
                        "Organization name is required."
                    )

                elif not validate_logo_url(updated_logo.strip()):
                    st.warning(
                        "Please enter a valid HTTPS logo URL."
                    )

                else:
                    try:
                        update_organization(
                            organization_id=organization_id,
                            name=updated_name,
                            description=updated_description.strip() or None,
                            logo_url=updated_logo.strip() or None
                        )

                        st.session_state.organization_message = (
                            "Organization updated successfully."
                        )

                        st.rerun()

                    except Exception:
                        st.error(
                            "Unable to update organization."
                        )
