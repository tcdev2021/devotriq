import streamlit as st
from pathlib import Path
import base64

from modules.admin import show_admin
from modules.voter import show_voter_portal, clear_voter_session
from modules.public_results import show_public_results

# Application configuration
st.set_page_config(
    page_title="Devotriq",
    page_icon="assets/logo.svg",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Page styling
st.markdown("""
<style>
    .block-container { max-width: 850px; padding-top: 4rem; padding-bottom: 2rem; }
    .brand-name { font-size: 48px; font-weight: 800; letter-spacing: 8px; color: #122B46; text-align: center; margin-top: 15px; }
    .brand-subtitle { font-size: 18px; font-weight: 500; color: #122B46; text-align: center; }
    .brand-tagline { font-size: 16px; font-style: italic; color: #526579; text-align: center; margin-top: 12px; margin-bottom: 45px; }
    .stButton > button { background-color: #122B46; color: white; border: 1px solid #122B46; border-radius: 12px; min-height: 75px; font-size: 18px; font-weight: 600; }
    .stButton > button:hover { background-color: #37D6B0; color: #122B46; border-color: #37D6B0; }
    .footer { text-align: center; color: #64748B; font-size: 13px; margin-top: 65px; }
    @media (max-width: 600px) { .brand-name { font-size: 30px; letter-spacing: 4px; } }
</style>
""", unsafe_allow_html=True)

if "page" not in st.session_state:
    st.session_state.page = "home"

# Clear private voting information when leaving voting
def leave_voter_portal(destination="home"):
    clear_voter_session()
    for key in list(st.session_state.keys()):
        if key == "voter_organization" or key.startswith("voter_election_") or key.startswith("public_results_"):
            del st.session_state[key]
    st.session_state.page = destination
    st.rerun()

# Landing page
def show_home():
    logo = Path("assets/logo.svg").read_bytes()
    logo_base64 = base64.b64encode(logo).decode()
    st.markdown(f"""
        <div style="text-align:center;">
            <img src="data:image/svg+xml;base64,{logo_base64}" width="110" alt="Devotriq logo">
        </div>
        <div class="brand-name">DEVOTRIQ</div>
        <div class="brand-subtitle">Universal Voting & Election Management Platform</div>
        <div class="brand-tagline">Your Vote. Your Voice. Your Choice.</div>
    """, unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Voter Portal", use_container_width=True):
            st.session_state.page = "voter"
            st.rerun()
    with col2:
        if st.button("Administration", use_container_width=True):
            st.session_state.page = "admin"
            st.rerun()
    st.markdown('<div class="footer">© 2026 Devotriq · Version 1.0.0</div>', unsafe_allow_html=True)
    with st.expander("About Devotriq"):
        st.write("Devotriq is a universal voting and election management platform designed for organizations and communities.")
        st.markdown("**Created by Tapas Dev Rahul**")
        st.caption("© 2026 Tapas Dev Rahul. All rights reserved.")

# Voter portal menu
def show_voter_page():
    if st.button("← Back to Home", key="voter_back_home"):
        leave_voter_portal()
    st.title("Voter Portal")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Cast Your Vote", use_container_width=True):
            st.session_state.page = "cast_vote"
            st.rerun()
        st.caption("Upcoming and active elections")
    with col2:
        if st.button("Election Results", use_container_width=True):
            st.session_state.page = "public_results"
            st.rerun()
        st.caption("View published official results")

# Voting and public results pages
def show_voter_section():
    if st.button("← Back to Voter Portal", key="voter_section_back"):
        leave_voter_portal("voter")
    if st.session_state.page == "cast_vote":
        show_voter_portal()
    else:
        show_public_results()

# Administration portal
def show_admin_page():
    if st.button("← Back to Home", key="admin_back_home"):
        st.session_state.page = "home"
        st.rerun()
    show_admin()

# Page navigation
if st.session_state.page == "home":
    show_home()
elif st.session_state.page == "voter":
    show_voter_page()
elif st.session_state.page in ("cast_vote", "public_results"):
    show_voter_section()
elif st.session_state.page == "admin":
    show_admin_page()
else:
    st.session_state.page = "home"
    st.rerun()
