import streamlit as st
from supabase import create_client, Client


# Standard client for authentication and RLS-controlled operations
def get_supabase_client() -> Client:
    return create_client(
        st.secrets["supabase"]["url"],
        st.secrets["supabase"]["publishable_key"]
    )


# Privileged client for server-side voting gateway operations
def get_service_client() -> Client:
    return create_client(
        st.secrets["supabase"]["url"],
        st.secrets["supabase"]["secret_key"]
    )