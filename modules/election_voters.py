import csv
import io
import hashlib
import secrets
import streamlit as st

from modules.election import election_rpc
from modules.authentication import get_admin_access


# Retrieve voting progress
def get_progress(run_id):

    response = election_rpc(
        "get_voting_progress",
        {"p_run_id": run_id}
    )

    return response[0]


# Retrieve registered voters
def get_voters(run_id):

    return election_rpc(
        "get_registered_voters",
        {"p_run_id": run_id}
    ) or []


# Generate a secure 12-digit voting ID
def generate_voting_id():

    return f"{secrets.randbelow(10**12):012d}"


# Format voting ID for distribution
def format_voting_id(code):

    return f"{code[:4]}-{code[4:8]}-{code[8:]}"


# Hash voting ID before database storage
def hash_voting_id(code):

    return hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()


# Protect CSV against spreadsheet formula injection
def safe_csv_value(value):

    value = str(value)

    if value.lstrip().startswith(
        ("=", "+", "-", "@")
    ) or value.startswith(("\t", "\r", "\n")):

        return "'" + value

    return value


# Create CSV in memory
def create_csv(headers, rows):

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow(headers)

    for row in rows:

        writer.writerow([
            safe_csv_value(value)
            for value in row
        ])

    return output.getvalue().encode("utf-8-sig")


# Register an individual voter
def show_voter_registration(election):

    run_id = election["id"]

    fields = election.get("identity_fields") or []

    if not fields:

        st.warning(
            "Configure voter identity fields first."
        )

        return

    with st.expander("Register New Voter"):

        with st.form(
            f"register_voter_{run_id}",
            clear_on_submit=True
        ):

            details = {}

            for index, field in enumerate(fields):

                details[field] = st.text_input(
                    field.replace("_", " ").title() + " *",
                    key=f"identity_{run_id}_{index}"
                ).strip()

            submitted = st.form_submit_button(
                "Register Voter",
                use_container_width=True
            )

        if submitted:

            if not all(details.values()):

                st.warning(
                    "Complete all required identity fields."
                )

                return

            try:

                election_rpc(
                    "register_voter",
                    {
                        "p_run_id": run_id,
                        "p_identity_details": details
                    }
                )

                st.session_state.voter_message = (
                    "Voter registered successfully."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    getattr(error, "message", None)
                    or "Unable to register voter."
                )


# Display and manage registered voters
def show_registered_voters(election, voters):

    run_id = election["id"]

    st.subheader("Registered Voters")

    if not voters:

        st.info("No registered voters.")
        return

    rows = []

    for index, voter in enumerate(voters, start=1):

        row = {"Serial": index}

        for field in election["identity_fields"]:

            row[field] = voter["identity_details"].get(
                field, ""
            )

        row["Voting ID Issued"] = (
            "Yes" if voter["has_voting_id"] else "No"
        )

        row["Participation"] = (
            "Voted" if voter["has_voted"] else "Pending"
        )

        rows.append(row)

    st.dataframe(
        rows,
        hide_index=True,
        use_container_width=True
    )

    # Only unissued voters can be removed
    removable = {
        voter["voter_id"]: voter
        for voter in voters
        if not voter["has_voting_id"]
        and not voter["has_voted"]
    }

    if not removable:
        return

    with st.expander("Remove Registered Voter"):

        selected_id = st.selectbox(
            "Select Voter",
            list(removable.keys()),
            format_func=lambda value: " | ".join(
                str(item)
                for item in removable[value][
                    "identity_details"
                ].values()
            ),
            key=f"remove_voter_{run_id}"
        )

        confirmed = st.checkbox(
            "Confirm voter removal",
            key=f"confirm_voter_removal_{run_id}"
        )

        if st.button(
            "Remove Voter",
            disabled=not confirmed,
            key=f"remove_voter_button_{run_id}"
        ):

            try:

                election_rpc(
                    "remove_voter",
                    {
                        "p_run_id": run_id,
                        "p_voter_id": selected_id
                    }
                )

                st.session_state.voter_message = (
                    "Voter removed successfully."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    getattr(error, "message", None)
                    or "Unable to remove voter."
                )


# Generate credentials and distribution CSV
def prepare_voting_ids(election, voters):

    privacy = election["privacy_mode"]
    eligible = election["eligible_voters"]

    credentials = []
    rows = []
    used_codes = set()

    if privacy == "anonymous":

        recipients = [None] * eligible

        headers = [
            "Serial",
            "Voting ID"
        ]

    else:

        recipients = voters

        headers = [
            "Serial",
            *election["identity_fields"],
            "Voting ID"
        ]

    for index, voter in enumerate(
        recipients, start=1
    ):

        code = generate_voting_id()

        while code in used_codes:

            code = generate_voting_id()

        used_codes.add(code)

        credentials.append({
            "code_hash": hash_voting_id(code),
            "voter_id": (
                voter["voter_id"]
                if voter else None
            )
        })

        row = [index]

        if voter:

            row.extend([
                voter["identity_details"].get(field, "")
                for field in election["identity_fields"]
            ])

        row.append(format_voting_id(code))

        rows.append(row)

    return credentials, create_csv(headers, rows)


# Display voting ID download
def show_voting_id_download(election):

    run_id = election["id"]

    batch = st.session_state.get(
        "voting_id_download"
    )

    if not batch:
        return False

    if batch["run_id"] != run_id:
        return False

    # Revalidate administrator access
    access = get_admin_access()

    authorized_ids = {
        org["organization_id"]
        for org in access["organizations"]
    }

    if (
        batch["admin_id"] != access["admin_id"]
        or election["organization_id"] not in authorized_ids
    ):

        st.session_state.pop(
            "voting_id_download", None
        )

        return False

    st.success(
        f"{batch['count']} voting IDs generated successfully."
    )

    st.warning(
        "Download and securely retain this file now. "
        "Plaintext voting IDs cannot be recovered "
        "from the database."
    )

    st.download_button(
        "Download Voting IDs CSV",
        data=batch["csv"],
        file_name=f"Devotriq_Voting_IDs_{run_id[:8]}.csv",
        mime="text/csv",
        use_container_width=True,
        on_click="ignore"
    )

    confirmed = st.checkbox(
        "I have downloaded and securely saved the CSV.",
        key=f"confirm_download_{run_id}"
    )

    if st.button(
        "Finish and Clear Download",
        disabled=not confirmed,
        key=f"clear_download_{run_id}",
        use_container_width=True
    ):

        st.session_state.pop(
            "voting_id_download", None
        )

        st.rerun()

    return True


# Generate voting IDs
def show_voting_id_generation(
    election,
    voters,
    progress
):

    run_id = election["id"]
    eligible = election["eligible_voters"]
    privacy = election["privacy_mode"]

    st.subheader("Voting ID Generation")

    if show_voting_id_download(election):
        return

    if progress["unused_voting_ids"] > 0:

        st.info(
            "Voting IDs have already been generated. "
            "Existing IDs cannot be downloaded again."
        )

        return

    if progress["votes_cast"] > 0:

        st.warning(
            "Voting has already taken place."
        )

        return

    if eligible < 1:

        st.warning(
            "Configure the number of eligible voters first."
        )

        return

    if privacy != "anonymous":

        if len(voters) != eligible:

            st.warning(
                f"Register all {eligible} eligible voters "
                "before generating voting IDs."
            )

            return

        if any(
            voter["has_voting_id"]
            for voter in voters
        ):

            st.warning(
                "Some voters already have voting IDs."
            )

            return

    if st.session_state.get("voting_id_download"):

        st.warning(
            "Finish the pending voting ID download "
            "before generating another batch."
        )

        return

    st.write(f"Voting IDs to generate: **{eligible}**")

    st.caption(
        "Each ID contains 12 digits, displayed as "
        "XXXX-XXXX-XXXX."
    )

    st.warning(
        "Complete the ballot configuration before generating "
        "IDs. Candidate and ballot changes may be locked "
        "after IDs are issued."
    )

    confirmed = st.checkbox(
        "I confirm the election configuration is complete.",
        key=f"confirm_generation_{run_id}"
    )

    if st.button(
        "Generate Secure Voting IDs",
        disabled=not confirmed,
        key=f"generate_ids_{run_id}",
        use_container_width=True
    ):

        try:

            # Validate election before generating IDs
            election_rpc(
                "validate_election_configuration",
                {"p_run_id": run_id}
            )

            access = get_admin_access()

            credentials, csv_data = prepare_voting_ids(
                election,
                voters
            )

            # Store hashes only
            saved_count = election_rpc(
                "save_voting_ids",
                {
                    "p_run_id": run_id,
                    "p_credentials": credentials
                }
            )

            if saved_count != eligible:

                st.error(
                    "Voting ID generation could not "
                    "be confirmed. Contact the owner."
                )

                return

            # Temporarily retain CSV in server session
            st.session_state.voting_id_download = {
                "run_id": run_id,
                "admin_id": access["admin_id"],
                "count": saved_count,
                "csv": csv_data
            }

            st.rerun()

        except Exception as error:

            st.error(
                getattr(error, "message", None)
                or "Unable to confirm voting ID generation. "
                   "Check the voting progress before retrying."
            )


# Main voter management interface
def show_election_voters(election):

    run_id = election["id"]

    if election["effective_status"] != "draft":

        st.info(
            "Voter setup is available for draft elections."
        )

        return

    message = st.session_state.pop(
        "voter_message", None
    )

    if message:
        st.success(message)

    try:

        progress = get_progress(run_id)

        privacy = election["privacy_mode"]

        st.subheader("Voter Management")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Eligible Voters",
            progress["eligible_voters"]
        )

        col2.metric(
            "Registered Voters",
            progress["registered_voters"]
        )

        col3.metric(
            "Voting IDs Issued",
            progress["unused_voting_ids"]
            + progress["votes_cast"]
        )

        voters = []

        if privacy == "anonymous":

            st.info(
                "Anonymous voting is enabled. "
                "No voter identities are collected."
            )

        else:

            voters = get_voters(run_id)

            if (
                progress["registered_voters"]
                < progress["eligible_voters"]
                and progress["unused_voting_ids"] == 0
            ):

                show_voter_registration(election)

            show_registered_voters(
                election,
                voters
            )

        st.divider()

        show_voting_id_generation(
            election,
            voters,
            progress
        )

    except Exception:

        st.error(
            "Unable to retrieve voter management information."
        )