import time
import streamlit as st
from modules.database import get_supabase_client


# Session security settings
INACTIVITY_TIMEOUT = 30 * 60
MAX_SESSION_DURATION = 8 * 60 * 60


# Initialize session-specific authentication client
def get_auth_client():

    if "auth_client" not in st.session_state:
        st.session_state.auth_client = get_supabase_client()

    return st.session_state.auth_client


# Authenticate an administrator
def login_admin(email, password):

    client = get_auth_client()

    response = client.auth.sign_in_with_password({
        "email": email.strip(),
        "password": password
    })

    # Record session timestamps
    now = time.monotonic()

    st.session_state.login_time = now
    st.session_state.last_activity = now

    return response


# Validate session duration and inactivity
def is_session_valid():

    if not st.session_state.get("admin_authenticated", False):
        return False

    now = time.monotonic()

    login_time = st.session_state.get("login_time")
    last_activity = st.session_state.get("last_activity")

    if login_time is None or last_activity is None:
        return False

    if now - login_time >= MAX_SESSION_DURATION:
        return False

    if now - last_activity >= INACTIVITY_TIMEOUT:
        return False

    return True


# Update session activity
def update_activity():
    st.session_state.last_activity = time.monotonic()


# Retrieve administrator roles and permissions
def get_admin_access():

    client = get_auth_client()

    response = client.rpc(
        "get_my_admin_access"
    ).execute()

    return response.data


# Sign out and clear session data
def logout_admin():

    try:
        if "auth_client" in st.session_state:
            st.session_state.auth_client.auth.sign_out()

    finally:
        st.session_state.clear()
        st.session_state.page = "home"