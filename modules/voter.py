
import re
import secrets
import streamlit as st

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from modules.database import get_supabase_client, get_service_client
from modules.voter_ballot import show_dynamic_ballot, option_label, ordered_questions, ordered_options


# Public election functions
def voter_public_rpc(function_name, parameters=None):
    client = get_supabase_client()

    return client.rpc(
        function_name,
        parameters or {}
    ).execute().data


# Protected voting gateway
def voter_gateway(function_name, parameters):
    allowed_functions = {
        "open_voter_ballot",
        "submit_voter_ballot"
    }

    if function_name not in allowed_functions:
        raise ValueError("Invalid voting operation.")

    client = get_service_client()

    return client.rpc(
        function_name,
        parameters
    ).execute().data


# Session-based rate limit identifier
def get_voter_client_key():
    if "voter_client_key" not in st.session_state:
        st.session_state.voter_client_key = secrets.token_hex(32)

    return st.session_state.voter_client_key


# Clear confidential voting information
def clear_voter_session():
    for key in list(st.session_state.keys()):
        if key.startswith("voter_private_"):
            del st.session_state[key]


# Retrieve available public elections
def get_available_elections():
    return voter_public_rpc("get_public_elections") or []


# Retrieve public ballot
def get_public_ballot(run_id):
    return voter_public_rpc(
        "get_public_ballot",
        {"p_run_id": run_id}
    )


# Format election time
def format_voter_time(value, timezone_name):
    if not value:
        return "Not scheduled"

    return datetime.fromisoformat(
        value.replace("Z", "+00:00")
    ).astimezone(
        ZoneInfo(timezone_name)
    ).strftime("%d %B %Y, %H:%M %Z")


# Determine current election status
def get_current_voter_status(ballot):
    if ballot.get("status") not in ("upcoming", "active"):
        return "unavailable"

    if not ballot.get("starts_at") or not ballot.get("ends_at"):
        return "unavailable"

    now = datetime.now(timezone.utc)

    starts_at = datetime.fromisoformat(
        ballot["starts_at"].replace("Z", "+00:00")
    )

    ends_at = datetime.fromisoformat(
        ballot["ends_at"].replace("Z", "+00:00")
    )

    if now >= ends_at:
        return "finished"

    if now < starts_at:
        return "upcoming"

    return "active"


# Select organization and election
def select_voter_election(elections):
    organizations = {
        item["organization_id"]: item["organization_name"]
        for item in elections
    }

    organization_id = st.selectbox(
        "Select Organization",
        options=list(organizations),
        format_func=lambda value: organizations[value],
        index=None,
        placeholder="Choose your organization",
        key="voter_organization"
    )

    if not organization_id:
        return None

    available = {
        item["run_id"]: item
        for item in elections
        if item["organization_id"] == organization_id
    }

    run_id = st.selectbox(
        "Select Election",
        options=list(available),
        format_func=lambda value: available[value]["election_title"],
        index=None,
        placeholder="Choose your election",
        key=f"voter_election_{organization_id}"
    )

    return run_id


# Display election information
def show_voter_election_information(ballot):
    st.subheader(ballot["title"])
    st.caption(ballot["organization"])

    if ballot.get("description"):
        st.text(ballot["description"])

    status = get_current_voter_status(ballot)

    if status == "active":
        st.success("Voting is open.")

    elif status == "upcoming":
        st.info("Voting has not started yet.")

    elif status == "finished":
        st.warning("Voting has ended.")

    else:
        st.warning("Voting is currently unavailable.")

    timezone_name = ballot.get("timezone") or "Europe/Oslo"

    col1, col2 = st.columns(2)

    with col1:
        st.caption("Voting Starts")

        st.write(
            format_voter_time(
                ballot.get("starts_at"),
                timezone_name
            )
        )

    with col2:
        st.caption("Voting Ends")

        st.write(
            format_voter_time(
                ballot.get("ends_at"),
                timezone_name
            )
        )

    privacy_messages = {
        "anonymous": (
            "Your ballot is not linked to a registered "
            "voter identity."
        ),

        "identity_verified": (
            "Your participation is recorded, but your "
            "ballot is not directly linked to your identity."
        ),

        "identifiable": (
            "Your ballot is linked to your registered "
            "voter identity."
        )
    }

    st.caption("Voting Privacy")

    st.info(
        privacy_messages.get(
            ballot.get("privacy_mode"),
            "Privacy information unavailable."
        )
    )


# Display candidates and ballot information
def show_voter_candidates(ballot):
    with st.expander("Candidates and Ballot Information"):
        questions = ordered_questions(ballot)

        for question in questions:
            st.write(question["question"])

            if question.get("description"):
                st.text(question["description"])

            for option in ordered_options(question):
                st.text(option_label(option))

                if option.get("description"):
                    st.text(option["description"])

            st.divider()


# Display election norms
def show_voter_norms(ballot):
    with st.expander(
        "Election Norms and Instructions",
        expanded=True
    ):
        st.text(
            ballot.get("norms")
            or "No additional election instructions."
        )


# Verify voting ID
def show_voting_id_verification(run_id):
    st.subheader("Verify Your Voting ID")

    with st.form(
        f"voter_verification_{run_id}",
        clear_on_submit=True
    ):
        voting_id = st.text_input(
            "Voting ID",
            placeholder="XXXX-XXXX-XXXX",
            type="password",
            max_chars=14
        )

        submitted = st.form_submit_button(
            "Verify Voting ID",
            use_container_width=True
        )

    if not submitted:
        return

    clean_id = voting_id.strip().replace("-", "")

    if not re.fullmatch(r"[0-9]{12}", clean_id):
        st.error(
            "Please enter a valid 12-digit Voting ID."
        )
        return

    try:
        with st.spinner("Verifying your Voting ID..."):
            response = voter_gateway(
                "open_voter_ballot",
                {
                    "p_run_id": run_id,
                    "p_voting_id": clean_id,
                    "p_client_key": get_voter_client_key()
                }
            )

    except Exception as error:
        st.error(
            "Unable to verify your Voting ID. "
            "Please try again."
        )
        # Temporary local diagnostics: never print credentials or request data.
        code = getattr(error, "code", None)
        status = getattr(error, "status_code", None)
        safe_code = str(code) if re.fullmatch(r"[A-Za-z0-9_]{1,20}", str(code)) else "unknown"
        safe_status = str(status) if str(status).isdigit() else "unknown"
        print(f"[Voting verification] {type(error).__name__}; code={safe_code}; HTTP={safe_status}", flush=True)
        return

    if not isinstance(response, dict):
        st.error("Invalid verification response.")
        return

    if not response.get("success"):
        st.error(
            response.get(
                "message",
                "Voting ID verification failed."
            )
        )
        return

    authorized_ballot = response.get("ballot")

    if not isinstance(authorized_ballot, dict):
        st.error("Unable to retrieve your ballot.")
        return

    if authorized_ballot.get("run_id") != run_id:
        st.error("Invalid election ballot.")
        return

    if get_current_voter_status(authorized_ballot) != "active":
        st.warning("Voting is not currently open.")
        return

    clear_voter_session()

    st.session_state.voter_private_run_id = run_id
    st.session_state.voter_private_id = clean_id
    st.session_state.voter_private_ballot = authorized_ballot

    st.rerun()


# Display completed ballot for review
def show_vote_review(ballot, answers):
    questions = {
        question["question_id"]: question
        for question in ballot["questions"]
    }

    st.divider()
    st.subheader("Review Your Vote")

    for answer in answers:
        question = questions[answer["question_id"]]

        st.text(question["question"])

        if answer["is_abstained"]:
            st.caption("Abstained")
            continue

        options = {
            option["option_id"]: option
            for option in question["options"]
        }

        for selection in answer["options"]:
            option = options[selection["option_id"]]

            label = option_label(option)

            if question["voting_method"] in (
                "weighted",
                "cumulative",
                "custom"
            ):
                label += f" — {selection['points']} points"

            if selection.get("preference_rank") is not None:
                label += (
                    f" — Rank {selection['preference_rank']}"
                )

            if selection.get("rating") is not None:
                label += (
                    f" — Rating {selection['rating']}"
                )

            st.text(label)


# Submit vote securely
def submit_voter_vote(run_id, answers, agreed):
    voting_id = st.session_state.get("voter_private_id")

    if not voting_id:
        clear_voter_session()

        st.error(
            "Please verify your Voting ID again."
        )
        return

    try:
        with st.spinner("Submitting your vote..."):
            response = voter_gateway(
                "submit_voter_ballot",
                {
                    "p_run_id": run_id,
                    "p_voting_id": voting_id,
                    "p_choices": answers,
                    "p_agreed_to_norms": agreed,
                    "p_client_key": get_voter_client_key()
                }
            )

    except Exception:
        clear_voter_session()

        st.session_state.voter_submission_unknown = True

        st.rerun()
        return

    if (
        not isinstance(response, dict)
        or response.get("success") not in (True, False)
    ):
        clear_voter_session()

        st.session_state.voter_submission_unknown = True

        st.rerun()
        return

    if not response["success"]:
        st.error(
            response.get(
                "message",
                "Your vote could not be submitted."
            )
        )
        return

    clear_voter_session()

    st.session_state.voter_submission_success = True

    st.rerun()


# Authorized ballot and confirmation
def show_authorized_voter_ballot(ballot):
    st.success("Voting ID verified successfully.")

    run_id = ballot["run_id"]

    if st.button(
        "Cancel Voting",
        key=f"voter_cancel_{run_id}"
    ):
        clear_voter_session()
        st.rerun()

    if get_current_voter_status(ballot) != "active":
        clear_voter_session()

        st.warning("Voting is no longer available.")
        return

    # Render and validate ballot
    answers, errors = show_dynamic_ballot(ballot)

    if errors:
        st.session_state.pop(f"voter_private_review_{run_id}", None)
        st.session_state.pop(
            f"voter_private_confirm_{run_id}",
            None
        )

        st.session_state.pop(
            "voter_private_reviewed_answers",
            None
        )

        return

    # Reset confirmation when selections change
    if (
        st.session_state.get("voter_private_reviewed_answers")
        != answers
    ):
        st.session_state.pop(
            f"voter_private_confirm_{run_id}",
            None
        )

        st.session_state.pop(f"voter_private_review_{run_id}", None)
        st.session_state.voter_private_reviewed_answers = answers

    # Require an explicit review of the current selections.
    review_key = f"voter_private_review_{run_id}"
    if st.session_state.get(review_key) != answers:
        if not st.button("Review Vote", type="primary", use_container_width=True, key=f"voter_review_{run_id}"):
            return
        st.session_state[review_key] = answers
    show_vote_review(ballot, answers)

    st.divider()
    st.subheader("Confirm Your Vote")

    agreed = st.checkbox(
        "I have read and agree to the election norms.",
        key=f"voter_private_norms_{run_id}"
    )

    confirmed = st.checkbox(
        "I confirm my selections and understand that "
        "my vote cannot be changed after submission.",
        key=f"voter_private_confirm_{run_id}"
    )

    st.warning(
        "Your Voting ID can only be used once."
    )

    submit = st.button(
        "Submit Vote",
        type="primary",
        use_container_width=True,
        disabled=not (agreed and confirmed),
        key=f"voter_submit_{run_id}"
    )

    if not submit:
        return

    # Recheck voting period
    if get_current_voter_status(ballot) != "active":
        clear_voter_session()

        st.error("The voting period has ended.")
        return

    submit_voter_vote(
        run_id,
        answers,
        agreed
    )


# Successful voting screen
def show_vote_confirmation():
    st.success(
        "Your vote has been submitted successfully."
    )

    st.subheader("Thank You for Voting")

    st.write(
        "Your participation has been recorded."
    )

    st.info(
        "Your Voting ID has been used and cannot "
        "be used again."
    )

    st.caption("Your Vote. Your Voice. Your Choice.")

    if st.button(
        "Return to Voter Portal",
        use_container_width=True
    ):
        st.session_state.pop(
            "voter_submission_success",
            None
        )

        clear_voter_session()

        st.rerun()


# Uncertain submission screen
def show_unknown_submission():
    st.warning(
        "We could not confirm whether your vote "
        "was received. Do not assume that it failed."
    )

    st.info(
        "Contact your Election Committee for assistance."
    )

    if st.button(
        "Return to Voter Portal",
        use_container_width=True
    ):
        st.session_state.pop(
            "voter_submission_unknown",
            None
        )

        clear_voter_session()

        st.rerun()


# Main voter portal
def show_voter_portal():
    st.title("Voter Portal")
    st.caption("Your Vote. Your Voice. Your Choice.")

    # Display previous submission status
    if st.session_state.get("voter_submission_success"):
        show_vote_confirmation()
        return

    if st.session_state.get("voter_submission_unknown"):
        show_unknown_submission()
        return

    # Retrieve available elections
    try:
        elections = get_available_elections()

    except Exception:
        clear_voter_session()

        st.error(
            "Unable to retrieve available elections."
        )
        return

    if not elections:
        clear_voter_session()

        st.info(
            "There are no available public elections "
            "at the moment."
        )

        if st.button("Refresh Elections"):
            st.rerun()

        return

    # Select organization and election
    run_id = select_voter_election(elections)

    if not run_id:
        clear_voter_session()
        return

    # Clear session when changing elections
    if st.session_state.get("voter_private_run_id") != run_id:
        clear_voter_session()

    # Retrieve election information
    try:
        ballot = get_public_ballot(run_id)

    except Exception:
        clear_voter_session()

        st.error(
            "This election is currently unavailable."
        )
        return

    if not isinstance(ballot, dict):
        clear_voter_session()

        st.error(
            "Unable to retrieve election information."
        )
        return

    st.divider()

    show_voter_election_information(ballot)
    show_voter_candidates(ballot)
    show_voter_norms(ballot)

    st.divider()

    # Check election status
    status = get_current_voter_status(ballot)

    if status != "active":
        clear_voter_session()

        if status == "upcoming":
            st.info(
                "You can vote once the scheduled "
                "voting time begins."
            )

        else:
            st.warning("Voting is closed.")

        if st.button("Refresh Election Status"):
            st.rerun()

        return

    # Display authorized ballot or ID verification
    authorized_ballot = st.session_state.get(
        "voter_private_ballot"
    )

    if authorized_ballot:
        show_authorized_voter_ballot(
            authorized_ballot
        )

    else:
        show_voting_id_verification(run_id)
