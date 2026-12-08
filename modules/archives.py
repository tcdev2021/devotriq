import streamlit as st

from modules.authentication import get_admin_access
from modules.election import election_rpc
from modules.results import (
    show_result_statistics,
    show_voting_outcome,
    show_committee_outcome
)
from modules.result_publication import show_results_download
from modules.result_controls import execute_result_action


# Format display labels
def format_label(value):

    return str(value or "").replace("_", " ").title()


# Retrieve historical election records
def get_election_records(organization_id, folder):

    return election_rpc(
        "get_election_records",
        {
            "p_organization_id": organization_id,
            "p_folder": folder
        }
    ) or []


# Retrieve an individual historical record
def get_election_record(record_id):

    return election_rpc(
        "get_election_record",
        {"p_record_id": record_id}
    )


# Select an authorized organization
def select_archive_organization(folder):

    access = get_admin_access()

    organizations = access.get("organizations", [])

    if not organizations:

        st.info("No organizations available.")
        return None

    organization_map = {
        organization["organization_id"]: organization
        for organization in organizations
    }

    organization_id = st.selectbox(
        "Select Organization",
        list(organization_map),
        format_func=lambda value: organization_map[
            value
        ]["organization_name"],
        key=f"{folder}_organization"
    )

    return organization_map[organization_id]


# Display historical record labels
def record_label(record):

    title = record.get("election_title", "Election")

    run_number = record.get("run_number", 1)

    votes = record.get("votes_cast", 0)

    return (
        f"{title} | Run {run_number} | "
        f"{votes} votes"
    )


# Select a historical record
def select_election_record(records, folder, organization_id):

    record_map = {
        record["record_id"]: record
        for record in records
    }

    record_id = st.selectbox(
        "Select Election Record",
        list(record_map),
        index=None,
        format_func=lambda value: record_label(
            record_map[value]
        ),
        key=f"{folder}_record_{organization_id}"
    )

    if not record_id:
        return None

    return record_id


# Display historical record information
def show_record_information(record):

    details = record.get("election_details") or {}

    results = record.get("results") or {}

    st.subheader(
        details.get("election_title", "Election")
    )

    st.caption(
        details.get("organization_name", "")
    )

    if details.get("election_description"):

        st.write(
            details["election_description"]
        )

    eligible = details.get("eligible_voters") or 0

    votes = results.get("votes_cast") or 0

    turnout = (
        votes / eligible * 100
        if eligible > 0 else 0
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Eligible Voters", eligible)

    col2.metric("Votes Cast", votes)

    col3.metric("Turnout", f"{turnout:.1f}%")

    st.write(
        "**Run Number:**",
        details.get("run_number")
    )

    st.write(
        "**Record Folder:**",
        format_label(record.get("folder"))
    )

    st.write(
        "**Privacy Mode:**",
        format_label(details.get("privacy_mode"))
    )

    st.write(
        "**Result Status:**",
        format_label(results.get("calculation_status"))
    )

    st.write(
        "**Voting Started:**",
        details.get("starts_at")
    )

    st.write(
        "**Voting Ended:**",
        details.get("ends_at")
    )

    st.write(
        "**Timezone:**",
        details.get("timezone")
    )

    st.write(
        "**Saved At:**",
        record.get("saved_at")
    )

    if record.get("archived_at"):

        st.write(
            "**Archived At:**",
            record["archived_at"]
        )

    st.caption(
        "This is a historical snapshot of the election."
    )

    if details.get("norms"):

        with st.expander("Election Norms and Rules"):

            st.text(details["norms"])

    if details.get("candidates"):
        with st.expander("Saved Candidates"):
            st.dataframe([
                {"Name": c.get("name"),
                 "Gender": c.get("gender")}
                for c in details["candidates"]
            ], hide_index=True, use_container_width=True)

    if details.get("election_rules") or details.get("position_settings"):
        with st.expander("Saved Election Configuration"):
            st.json({
                "rules": details.get("election_rules"),
                "position_settings": details.get("position_settings"),
                "positions": details.get("positions", [])
            })


# Display historical election results
def show_record_results(record):

    results = record.get("results") or {}

    if not results:

        st.info("No historical results available.")
        return

    st.divider()

    st.subheader("Historical Election Results")

    if results.get("calculation_status") != "finalized":

        st.warning(
            "This record contains unfinalized results. "
            "The recorded outcomes are not official."
        )

    if results.get("position_based_election"):

        voting, committee = st.tabs([
            "Voting Outcome", "Committee Outcome"
        ])

        with voting:
            show_voting_outcome(
                results, results,
                key_prefix=f"archive_{record['record_id']}"
            )

        with committee:
            show_committee_outcome(results)

    else:
        show_result_statistics(results)


# Download historical election results
def show_record_download(record):

    details = record.get("election_details") or {}

    results = record.get("results") or {}

    report = {
        **details,
        **results
    }

    report["organization"] = details.get(
        "organization_name"
    )

    eligible = details.get("eligible_voters") or 0

    votes = results.get("votes_cast") or 0

    report["turnout_percentage"] = (
        round(votes / eligible * 100, 2)
        if eligible > 0 else 0
    )

    st.divider()

    st.subheader("Download Results")

    show_results_download(
        report,
        f"historical_{record['record_id']}"
    )


# Move a Recent Voting record to Archives
def show_move_to_archive(record):

    if record.get("folder") != "recent":
        return

    record_id = record["record_id"]

    results = record.get("results") or {}

    st.divider()

    st.subheader("Move to Archives")

    if results.get("calculation_status") != "finalized":

        st.warning(
            "Only finalized election records can "
            "be moved to Archives."
        )

        return

    st.info(
        "This moves the existing record from "
        "Recent Votings to Archives without "
        "creating a duplicate."
    )

    confirmed = st.checkbox(
        "I confirm moving this record to Archives.",
        key=f"move_archive_confirm_{record_id}"
    )

    if st.button(
        "Move to Archives",
        disabled=not confirmed,
        key=f"move_archive_{record_id}",
        use_container_width=True
    ):

        execute_result_action(
            "move_record_to_archive",
            {"p_record_id": record_id},
            "Election record moved to Archives."
        )


# Permanently delete a historical record
def show_record_deletion(record, organization):

    if not organization.get(
        "can_delete_election_record"
    ):

        return

    record_id = record["record_id"]

    st.divider()

    with st.expander("Permanent Record Deletion"):

        st.warning(
            "This permanently deletes the selected "
            "historical snapshot. This action "
            "cannot be undone."
        )

        st.caption(
            "The original election run and submitted "
            "ballots are not deleted by this action."
        )

        reason = st.text_area(
            "Reason for Deletion",
            key=f"delete_record_reason_{record_id}"
        )

        confirmation = st.text_input(
            "Type DELETE to confirm",
            key=f"delete_record_text_{record_id}"
        )

        confirmed = st.checkbox(
            "I understand this action is permanent.",
            key=f"delete_record_confirm_{record_id}"
        )

        valid = (
            confirmed
            and confirmation.strip() == "DELETE"
            and bool(reason.strip())
        )

        if st.button(
            "Permanently Delete Record",
            disabled=not valid,
            key=f"delete_record_{record_id}",
            use_container_width=True
        ):

            execute_result_action(
                "delete_election_record",
                {
                    "p_record_id": record_id,
                    "p_confirm": True,
                    "p_reason": reason.strip()
                },
                "Historical election record deleted."
            )


# Save a finished election to Archives
def show_archive_election(election, results):

    if election.get("effective_status") != "finished":
        return

    run_id = election["id"]

    st.divider()

    st.subheader("Save Election to Archives")

    if results.get("calculation_status") != "finalized":

        st.info(
            "Finalize the election results "
            "before archiving."
        )

        return

    if not results.get("votes_cast"):

        st.info(
            "An election without submitted votes "
            "cannot be archived."
        )

        return

    organization_id = election["organization_id"]

    records = get_election_records(
        organization_id,
        "archive"
    )

    already_archived = any(
        record["run_id"] == run_id
        for record in records
    )

    if already_archived:

        st.success(
            "This election is already saved in Archives."
        )

        return

    st.info(
        "Save a historical copy of the election "
        "information and finalized results."
    )

    st.caption(
        "Archiving does not reset the election "
        "or change its publication status."
    )

    confirmed = st.checkbox(
        "I confirm saving this election to Archives.",
        key=f"archive_election_confirm_{run_id}"
    )

    if st.button(
        "Save to Archives",
        disabled=not confirmed,
        key=f"archive_election_{run_id}",
        use_container_width=True
    ):

        execute_result_action(
            "archive_election",
            {"p_run_id": run_id},
            "Election successfully saved to Archives."
        )


# Main historical records interface
def show_historical_records(folder):

    title = (
        "Recent Votings"
        if folder == "recent"
        else "Archives"
    )

    st.header(title)

    message = st.session_state.pop(
        "result_action_message", None
    )

    if message:
        st.success(message)

    if folder == "recent":

        st.caption(
            "Historical records preserved when "
            "completed elections are reset."
        )

    else:

        st.caption(
            "Long-term storage of historical "
            "election records."
        )

    try:

        organization = select_archive_organization(
            folder
        )

        if not organization:
            return

        organization_id = organization[
            "organization_id"
        ]

        records = get_election_records(
            organization_id,
            folder
        )

        st.metric("Total Records", len(records))

        if not records:

            st.info(
                f"No records available in {title}."
            )

            return

        search = st.text_input(
            "Search Elections",
            key=f"{folder}_search_{organization_id}"
        )

        if search.strip():

            records = [
                record for record in records
                if search.strip().lower()
                in record.get(
                    "election_title", ""
                ).lower()
            ]

        if not records:

            st.info("No matching election records.")
            return

        record_id = select_election_record(
            records,
            folder,
            organization_id
        )

        if not record_id:
            return

        record = get_election_record(record_id)

        if not isinstance(record, dict):

            st.error("Invalid historical record.")
            return

        if record.get("folder") != folder:

            st.warning(
                "This record has moved. "
                "Refresh the records list."
            )

            return

        st.divider()

        show_record_information(record)

        show_record_results(record)

        show_record_download(record)

        show_move_to_archive(record)

        show_record_deletion(
            record,
            organization
        )

    except Exception:

        st.error(
            "Unable to load historical election "
            "records. Please try again."
        )


# Recent Votings page
def show_recent_votings():

    show_historical_records("recent")


# Archives page
def show_archives():

    show_historical_records("archive")