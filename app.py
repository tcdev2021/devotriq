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


# Homepage styling is applied only while the landing page is displayed.
HOME_STYLE = """
<style>
    .stApp {
        background-color: #0C192B;
        background-image:
            radial-gradient(circle at 94% 5%, transparent 0 145px,
                rgba(117, 211, 181, 0.08) 146px 147px, transparent 148px 210px,
                rgba(117, 211, 181, 0.05) 211px 212px, transparent 213px),
            radial-gradient(circle at 0% 100%, transparent 0 165px,
                rgba(147, 184, 212, 0.08) 166px 167px, transparent 168px 235px,
                rgba(147, 184, 212, 0.05) 236px 237px, transparent 238px),
            radial-gradient(circle, rgba(181, 211, 223, 0.11) 0.7px, transparent 1px),
            radial-gradient(ellipse at 100% 90%, #20564F 0%, transparent 60%),
            linear-gradient(135deg, #0C192B 5%, #24384D 65%, #173A3E 100%);
        background-size: auto, auto, 26px 26px, auto, auto;
        min-height: 100vh;
    }

    [data-testid="stHeader"] {
        background: transparent;
        color: #E2EAF0;
    }

    [data-testid="stHeader"] button {
        color: #E2EAF0;
    }

    .block-container {
        max-width: 810px;
        padding-top: clamp(4.5rem, 12vh, 8rem);
        padding-bottom: 2.5rem;
    }

    .st-key-home_panel {
        background: linear-gradient(145deg, rgba(28, 45, 64, 0.94),
            rgba(13, 29, 44, 0.94));
        border: 1px solid rgba(155, 190, 212, 0.23);
        border-radius: 26px;
        padding: 2.8rem 2.5rem 2rem;
        box-shadow: 0 24px 65px rgba(4, 13, 26, 0.33);
        backdrop-filter: blur(16px);
    }

    .st-key-home_panel .home-logo {
        display: block;
        width: 100px;
        height: auto;
        margin: 0 auto 1.4rem;
        filter: drop-shadow(0 8px 16px rgba(0, 0, 0, 0.18));
    }

    .st-key-home_panel .brand-name {
        color: #F0F6FA;
        font-size: clamp(30px, 6vw, 48px);
        letter-spacing: 0.17em;
        line-height: 1.2;
        margin: 0 0 0.65rem;
    }

    .st-key-home_panel .brand-subtitle {
        color: #C4D3E0;
        font-size: 17px;
        line-height: 1.5;
    }

    .st-key-home_panel .brand-tagline {
        color: #75D3B5;
        margin: 0.8rem 0 1.8rem;
    }

    .st-key-home_panel .stButton > button {
        min-height: 64px;
        border-radius: 12px;
        transition: background-color 180ms ease, border-color 180ms ease,
            box-shadow 180ms ease;
    }

    .st-key-home_voter .stButton > button,
    .st-key-home_voter button {
        background-color: #75D3B5;
        color: #102D35;
        border: 1px solid #75D3B5;
    }

    .st-key-home_voter button:hover {
        background-color: #9BE6D0;
        color: #102D35;
        border-color: #9BE6D0;
    }

    .st-key-home_admin .stButton > button,
    .st-key-home_admin button {
        background-color: #22374A;
        color: #E8F0F6;
        border: 1px solid #71899C;
    }

    .st-key-home_admin button:hover {
        background-color: #2C4658;
        color: #F0F6FA;
        border-color: #75D3B5;
    }

    .st-key-home_panel .stButton > button:focus-visible,
    .st-key-home_panel summary:focus-visible {
        outline: 2px solid #75D3B5;
        outline-offset: 3px;
    }

    .st-key-home_panel [data-testid="stExpander"] details {
        background-color: rgba(12, 25, 43, 0.28);
        border-color: rgba(155, 190, 212, 0.25);
        border-radius: 12px;
        margin-top: 0.7rem;
    }

    .st-key-home_panel [data-testid="stExpander"] summary,
    .st-key-home_panel [data-testid="stExpander"] summary:hover,
    .st-key-home_panel [data-testid="stExpander"] p {
        color: #C4D3E0;
    }

    .footer {
        color: #B1C5D4;
        margin-top: 1rem;
    }

    @media (max-width: 600px) {
        .block-container { padding-top: 4.5rem; }
        .st-key-home_panel { padding: 2rem 1.2rem 1.3rem; border-radius: 20px; }
        .st-key-home_panel .home-logo { width: 84px; }
        .st-key-home_panel .brand-subtitle { font-size: 15px; }
        .st-key-home_panel .brand-tagline { font-size: 14px; }
    }

    @media (prefers-reduced-motion: reduce) {
        .st-key-home_panel .stButton > button { transition: none; }
    }
</style>
"""

# Shared visual styling for the voter and administration pages.
INTERNAL_STYLE = """
<style>
    .stApp {
        background: #E9EFF4;
    }

    [data-testid="stHeader"] {
        background: #E9EFF4;
        color: #122B46;
    }

    .block-container {
        max-width: 980px;
        padding-top: 3.5rem;
        padding-bottom: 2.5rem;
    }

    h1, h2, h3 {
        color: #122B46;
        letter-spacing: -0.025em;
    }

    h1 { font-size: 2rem; }
    h2 { font-size: 1.5rem; }
    h3 { font-size: 1.2rem; }

    [data-testid="stCaptionContainer"] p {
        color: #526579;
    }

    hr {
        border-color: #CBD8E2;
    }

    /* Keep routine actions understated; emphasize primary and form actions. */
    .stButton > button,
    .stDownloadButton > button,
    .stFormSubmitButton > button {
        background-color: #F5F8FB;
        color: #122B46;
        border: 1px solid #AEBFCD;
        border-radius: 8px;
        min-height: 42px;
        padding: 0.5rem 0.85rem;
        font-size: 14px;
        font-weight: 600;
    }

    .stButton > button:not(:disabled):hover,
    .stDownloadButton > button:not(:disabled):hover {
        background-color: #DDE8EF;
        color: #122B46;
        border-color: #57788C;
    }

    .stButton > button[kind="primary"],
    .stDownloadButton > button[kind="primary"],
    .stFormSubmitButton > button {
        background-color: #122B46;
        color: #F5F8FB;
        border-color: #122B46;
    }

    .stButton > button[kind="primary"]:not(:disabled):hover,
    .stDownloadButton > button[kind="primary"]:not(:disabled):hover,
    .stFormSubmitButton > button:not(:disabled):hover {
        background-color: #244661;
        color: #F5F8FB;
        border-color: #244661;
    }

    .stButton > button:disabled,
    .stDownloadButton > button:disabled,
    .stFormSubmitButton > button:disabled {
        background-color: #DCE5EC;
        color: #64778A;
        border-color: #C7D3DD;
        cursor: not-allowed;
    }

    .stButton > button:focus-visible,
    .stDownloadButton > button:focus-visible,
    .stFormSubmitButton > button:focus-visible,
    summary:focus-visible {
        outline: 2px solid #217760;
        outline-offset: 3px;
    }

    /* Native Streamlit surfaces retain their standard widget behavior. */
    [data-testid="stForm"],
    [data-testid="stMetric"],
    [data-testid="stExpander"] details {
        background-color: #F5F8FB;
        border: 1px solid #CBD8E2;
        border-radius: 10px;
    }

    [data-testid="stForm"] {
        padding: 1.15rem;
    }

    [data-testid="stMetric"] {
        padding: 1rem;
        min-height: 106px;
    }

    [data-testid="stMetricLabel"] {
        color: #526579;
    }

    [data-testid="stMetricValue"] {
        color: #122B46;
        font-weight: 650;
        font-size: clamp(1.4rem, 3.2vw, 2rem);
    }

    [data-testid="stDataFrame"],
    [data-testid="stTable"] {
        background: #F5F8FB;
        border-radius: 8px;
    }

    /* The login heading container exists only when the admin login is shown,
       including after a session expires. */
    .stApp:has(.st-key-admin_login_heading) {
        background: linear-gradient(145deg, #0C192B, #24384D 70%, #173A3E);
    }

    .stApp:has(.st-key-admin_login_heading) [data-testid="stHeader"] {
        background: transparent;
        color: #E2EAF0;
    }

    .stApp:has(.st-key-admin_login_heading) [data-testid="stHeader"] button {
        color: #E2EAF0;
    }

    .stApp:has(.st-key-admin_login_heading) .block-container {
        max-width: 540px;
        padding-top: clamp(4rem, 10vh, 6.5rem);
    }

    .st-key-admin_login_heading h1 {
        color: #F0F6FA;
        margin-top: 0.8rem;
        font-size: 2rem;
    }

    .st-key-admin_login_heading [data-testid="stCaptionContainer"] p {
        color: #C4D3E0;
    }

    .stApp:has(.st-key-admin_login_heading) .st-key-admin_back_home button {
        color: #E8F0F6;
        background: transparent;
        border-color: #71899C;
    }

    .stApp:has(.st-key-admin_login_heading) .st-key-admin_back_home button:hover {
        color: #F0F6FA;
        background: #2C4658;
        border-color: #75D3B5;
    }

    .stApp:has(.st-key-admin_login_heading) [data-testid="stForm"] {
        padding: 1.6rem;
        border-radius: 12px;
        border-color: #CBD8E2;
        box-shadow: 0 8px 24px rgba(4, 13, 26, 0.2);
    }

    @media (max-width: 600px) {
        .block-container { padding-top: 3rem; }
        h1 { font-size: 1.7rem; }
        [data-testid="stForm"], [data-testid="stMetric"] { padding: 0.85rem; }
        .stApp:has(.st-key-admin_login_heading) .block-container { padding-top: 4rem; }
        .stApp:has(.st-key-admin_login_heading) [data-testid="stForm"] { padding: 1.1rem; }
    }
</style>
"""

# Landing page
def show_home():
    st.markdown(HOME_STYLE, unsafe_allow_html=True)
    logo = Path("assets/logo.svg").read_bytes()
    logo_base64 = base64.b64encode(logo).decode()

    with st.container(key="home_panel"):
        st.markdown(f"""
            <img class="home-logo" src="data:image/svg+xml;base64,{logo_base64}" alt="Devotriq logo">
            <div class="brand-name">DEVOTRIQ</div>
            <div class="brand-subtitle">Universal Voting & Election Management Platform</div>
            <div class="brand-tagline">Your Vote. Your Voice. Your Choice.</div>
        """, unsafe_allow_html=True)

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Voter Portal", key="home_voter", use_container_width=True):
                st.session_state.page = "voter"
                st.rerun()
        with col2:
            if st.button("Administration", key="home_admin", use_container_width=True):
                st.session_state.page = "admin"
                st.rerun()

        with st.expander("About Devotriq"):
            st.write("Devotriq is a universal voting and election management platform designed for organizations and communities.")
            st.markdown("**Created by Tapas Dev Rahul**")
            st.caption("© 2026 Tapas Dev Rahul. All rights reserved.")

    st.markdown('<div class="footer">© 2026 Devotriq · Version 1.0.0</div>', unsafe_allow_html=True)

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
if st.session_state.page != "home":
    st.markdown(INTERNAL_STYLE, unsafe_allow_html=True)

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


