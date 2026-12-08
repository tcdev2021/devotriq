import streamlit as st

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from modules.authentication import (
    get_auth_client,
    get_admin_access,
    is_session_valid
)


# Election settings
VOTING_METHODS = {
    "custom": "Custom Election",
    "single_choice": "Single Choice",
    "multiple_choice": "Multiple Choice",
    "weighted": "Weighted Voting",
    "ranked": "Ranked Choice",
    "yes_no": "Yes / No"
}

PRIVACY_MODES = {
    "anonymous": "Anonymous Voting",
    "identity_verified": "Identity-Verified Secret Voting",
    "identifiable": "Identifiable Voting"
}

PRIVACY_DESCRIPTIONS = {
    "anonymous": "No voter identity is collected.",
    "identity_verified": (
        "Voter participation is recorded, "
        "but individual voting choices remain secret."
    ),
    "identifiable": (
        "Authorized administrators may associate "
        "voters with their submitted ballots."
    )
}


# Execute authorized database functions
def election_rpc(function_name, parameters=None):

    if not is_session_valid():
        raise PermissionError("Session expired.")

    access = get_admin_access()

    if access.get("role") not in [
        "owner", "super_admin", "admin"
    ]:
        raise PermissionError("Access denied.")

    client = get_auth_client()

    response = client.rpc(
        function_name,
        parameters or {}
    ).execute()

    return response.data


# Display confirmation and refresh
def election_success(message):

    st.session_state.election_message = message
    st.rerun()


# Retrieve organization elections
def get_organization_elections(organization_id):

    client = get_auth_client()

    elections = (
        client.table("elections")
        .select("*")
        .eq("organization_id", organization_id)
        .order("created_at", desc=True)
        .execute()
    ).data

    if not elections:
        return []

    election_map = {
        election["id"]: election
        for election in elections
    }

    runs = (
        client.table("election_runs")
        .select("*")
        .in_("election_id", list(election_map.keys()))
        .order("run_number", desc=True)
        .execute()
    ).data

    result = []

    for run in runs:

        if run["status"] == "reset":
            continue

        election = election_map[run["election_id"]]

        status = election_rpc(
            "get_admin_election_status",
            {"p_run_id": run["id"]}
        )

        result.append({
            **run,
            "title": election["title"],
            "description": election.get("description"),
            "effective_status": status
        })

    return result


# Create election from scratch
def show_create_election(organization_id):

    with st.expander("Create New Election"):

        with st.form(
            "create_election_form",
            clear_on_submit=True
        ):

            title = st.text_input("Election Title *")

            description = st.text_area(
                "Election Description"
            )

            submitted = st.form_submit_button(
                "Create Election",
                use_container_width=True
            )

        if submitted:

            if not title.strip():

                st.warning("Election title is required.")
                return

            try:

                run_id = election_rpc(
                    "create_election",
                    {
                        "p_organization_id": organization_id,
                        "p_title": title.strip(),
                        "p_description": (
                            description.strip() or None
                        )
                    }
                )

                st.session_state.selected_election = run_id

                election_success(
                    "Election created successfully."
                )

            except Exception:

                st.error("Unable to create election.")


# Display election folders
def show_election_folders(elections):

    folders = {
        "Draft": "draft",
        "Upcoming": "upcoming",
        "Active": "active",
        "Finished": "finished"
    }

    columns = st.columns(4)

    for column, (label, status) in zip(
        columns, folders.items()
    ):

        count = sum(
            election["effective_status"] == status
            for election in elections
        )

        column.metric(label, count)

    folder = st.selectbox(
        "Election Folder",
        list(folders.keys())
    )

    filtered = [
        election
        for election in elections
        if election["effective_status"] == folders[folder]
    ]

    if not filtered:

        st.info(f"No {folder.lower()} elections.")
        return None

    election_map = {
        election["id"]: election
        for election in filtered
    }

    selected_id = st.selectbox(
        "Select Election",
        list(election_map.keys()),
        format_func=lambda value: (
            election_map[value]["title"]
            + f" — Run {election_map[value]['run_number']}"
        )
    )

    return election_map[selected_id]


# Display election overview
def show_election_overview(election):

    st.subheader(election["title"])

    st.caption(
        f"Run {election['run_number']} | "
        f"{election['effective_status'].title()}"
    )

    if election.get("description"):
        st.write(election["description"])

    col1, col2 = st.columns(2)

    col1.metric(
        "Eligible Voters",
        election["eligible_voters"]
    )

    col2.metric(
        "Visibility",
        "Public" if election["is_public"] else "Private"
    )

    st.write(
        "**Voting Method:**",
        VOTING_METHODS.get(
            election["voting_method"],
            election["voting_method"]
        )
    )

    st.write(
        "**Privacy Mode:**",
        PRIVACY_MODES.get(
            election["privacy_mode"],
            election["privacy_mode"]
        )
    )

    st.write(
        "**Time Zone:**",
        election["timezone"]
    )

    if election.get("starts_at"):

        st.write(
            "**Starts:**",
            format_election_time(
                election["starts_at"],
                election["timezone"]
            )
        )

    if election.get("ends_at"):

        st.write(
            "**Ends:**",
            format_election_time(
                election["ends_at"],
                election["timezone"]
            )
        )


# Format election time
def format_election_time(value, timezone):

    date_time = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    return date_time.astimezone(
        ZoneInfo(timezone)
    ).strftime("%d %B %Y, %H:%M %Z")


# Edit election title and description
def show_election_details(election):

    run_id = election["id"]

    with st.expander("Edit Election Details"):

        with st.form(f"election_details_{run_id}"):

            title = st.text_input(
                "Election Title *",
                value=election["title"]
            )

            description = st.text_area(
                "Election Description",
                value=election.get("description") or ""
            )

            submitted = st.form_submit_button(
                "Save Details",
                use_container_width=True
            )

        if submitted:

            if not title.strip():

                st.warning("Election title is required.")
                return

            try:

                election_rpc(
                    "update_election",
                    {
                        "p_run_id": run_id,
                        "p_title": title.strip(),
                        "p_description": (
                            description.strip() or None
                        )
                    }
                )

                election_success(
                    "Election details updated."
                )

            except Exception:

                st.error("Unable to update election details.")


# Configure election settings
def show_election_configuration(election):

    run_id = election["id"]

    st.subheader("Election Configuration")

    methods = list(VOTING_METHODS.keys())
    privacy_options = list(PRIVACY_MODES.keys())

    method = st.selectbox(
        "Voting Method",
        methods,
        index=methods.index(election["voting_method"]),
        format_func=lambda value: VOTING_METHODS[value],
        key=f"method_{run_id}"
    )

    privacy = st.selectbox(
        "Privacy Mode",
        privacy_options,
        index=privacy_options.index(
            election["privacy_mode"]
        ),
        format_func=lambda value: PRIVACY_MODES[value],
        key=f"privacy_{run_id}"
    )

    st.info(PRIVACY_DESCRIPTIONS[privacy])

    if privacy == "identifiable":

        st.warning(
            "Individual voting choices may be associated "
            "with voter identities."
        )

    with st.form(f"configuration_{run_id}"):

        eligible_voters = st.number_input(
            "Number of Eligible Voters",
            min_value=1,
            value=max(1, election["eligible_voters"]),
            step=1
        )

        norms = st.text_area(
            "Election Norms and Instructions",
            value=election.get("norms") or "",
            height=180
        )

        identity_fields = []

        if privacy != "anonymous":

            existing_fields = (
                election.get("identity_fields") or []
            )

            fields = st.text_area(
                "Voter Identity Fields",
                value="\n".join(existing_fields),
                help="Enter one field per line."
            )

            identity_fields = list(dict.fromkeys(
                field.strip()
                for field in fields.splitlines()
                if field.strip()
            ))

        timezone = st.text_input(
            "Time Zone",
            value=election["timezone"],
            help="Example: Europe/Oslo or Asia/Dhaka"
        )

        public = st.checkbox(
            "Public Election",
            value=election["is_public"]
        )

        submitted = st.form_submit_button(
            "Save Configuration",
            use_container_width=True
        )

    if submitted:

        try:

            ZoneInfo(timezone.strip())

        except Exception:

            st.error("Enter a valid time zone.")
            return

        if privacy != "anonymous" and not identity_fields:

            st.warning(
                "Enter at least one voter identity field."
            )

            return

        # Preserve existing voting rules
        rules = dict(election.get("rules") or {})
        rules.setdefault("allow_self_voting", True)

        try:

            election_rpc(
                "configure_election",
                {
                    "p_run_id": run_id,
                    "p_voting_method": method,
                    "p_privacy_mode": privacy,
                    "p_eligible_voters": int(eligible_voters),
                    "p_norms": norms.strip() or None,
                    "p_rules": rules,
                    "p_identity_fields": identity_fields,
                    "p_timezone": timezone.strip(),
                    "p_is_public": public
                }
            )

            election_success(
                "Election configuration saved."
            )

        except Exception:

            st.error(
                "Unable to save configuration. "
                "Settings may be locked after voter setup."
            )


# Convert local time safely
def convert_local_time(date, time, timezone):

    naive = datetime.combine(date, time)

    first = naive.replace(
        tzinfo=timezone,
        fold=0
    )

    second = naive.replace(
        tzinfo=timezone,
        fold=1
    )

    if first.utcoffset() != second.utcoffset():

        raise ValueError(
            "Ambiguous or invalid daylight-saving time."
        )

    return first


# Configure election schedule
def show_election_schedule(election):

    run_id = election["id"]

    st.subheader("Election Schedule")

    timezone = ZoneInfo(election["timezone"])

    now = datetime.now(timezone)

    start = now + timedelta(hours=1)
    end = start + timedelta(hours=2)

    if election.get("starts_at"):

        start = datetime.fromisoformat(
            election["starts_at"].replace("Z", "+00:00")
        ).astimezone(timezone)

    if election.get("ends_at"):

        end = datetime.fromisoformat(
            election["ends_at"].replace("Z", "+00:00")
        ).astimezone(timezone)

    st.caption(f"Time zone: {election['timezone']}")

    with st.form(f"schedule_{run_id}"):

        col1, col2 = st.columns(2)

        with col1:

            start_date = st.date_input(
                "Start Date",
                value=start.date()
            )

            start_time = st.time_input(
                "Start Time",
                value=start.time()
            )

        with col2:

            end_date = st.date_input(
                "End Date",
                value=end.date()
            )

            end_time = st.time_input(
                "End Time",
                value=end.time()
            )

        submitted = st.form_submit_button(
            "Save Schedule",
            use_container_width=True
        )

    if submitted:

        try:

            starts_at = convert_local_time(
                start_date,
                start_time,
                timezone
            )

            ends_at = convert_local_time(
                end_date,
                end_time,
                timezone
            )

            if starts_at <= datetime.now(timezone):

                st.warning(
                    "Start time must be in the future."
                )

                return

            if ends_at <= starts_at:

                st.warning(
                    "End time must be after start time."
                )

                return

            election_rpc(
                "set_election_schedule",
                {
                    "p_run_id": run_id,
                    "p_starts_at": starts_at.isoformat(),
                    "p_ends_at": ends_at.isoformat()
                }
            )

            election_success(
                "Election schedule saved."
            )

        except ValueError:

            st.error(
                "Select a valid and unambiguous local time."
            )

        except Exception:

            st.error("Unable to save election schedule.")


# Display voting progress
def show_voting_progress(election):

    st.subheader("Voting Progress")

    try:

        response = election_rpc(
            "get_voting_progress",
            {"p_run_id": election["id"]}
        )

        if not response:

            st.info("No voting information available.")
            return

        progress = response[0]

        eligible = progress["eligible_voters"]
        votes = progress["votes_cast"]

        col1, col2 = st.columns(2)

        col1.metric("Eligible Voters", eligible)
        col2.metric("Votes Cast", votes)

        col3, col4 = st.columns(2)

        col3.metric(
            "Registered Voters",
            progress["registered_voters"]
        )

        col4.metric(
            "Unused Voting IDs",
            progress["unused_voting_ids"]
        )

        participation = (
            votes / eligible if eligible else 0
        )

        st.progress(
            min(1.0, participation),
            text=f"Participation: {participation:.1%}"
        )

    except Exception:

        st.error("Unable to retrieve voting progress.")


# Confirm and execute election controls
def election_action(
    label,
    function_name,
    parameters,
    message,
    warning
):

    st.warning(warning)

    confirmed = st.checkbox(
        "Confirm this action",
        key=f"confirm_{function_name}_{parameters['p_run_id']}"
    )

    if st.button(
        label,
        key=f"action_{function_name}_{parameters['p_run_id']}",
        disabled=not confirmed,
        use_container_width=True
    ):

        try:

            election_rpc(
                function_name,
                parameters
            )

            election_success(message)

        except Exception:

            st.error(
                "Unable to complete action. "
                "Check election requirements and permissions."
            )


# Manage election controls
def show_election_controls(election, access):

    run_id = election["id"]
    status = election["effective_status"]

    st.subheader("Election Controls")

    if status == "draft":

        if st.button(
            "Validate Election Configuration",
            key=f"validate_{run_id}",
            use_container_width=True
        ):

            try:

                election_rpc(
                    "validate_election_configuration",
                    {"p_run_id": run_id}
                )

                st.success(
                    "Election configuration is valid."
                )

            except Exception:

                st.error(
                    "Election configuration is incomplete "
                    "or invalid."
                )

        with st.expander("Activate Election"):

            election_action(
                "Activate Election",
                "activate_election",
                {"p_run_id": run_id},
                "Election activated successfully.",
                "Ensure the ballot, voting IDs and schedule "
                "are ready before activation."
            )

        with st.expander("Delete Draft Election"):

            election_action(
                "Delete Draft Election",
                "delete_draft_election",
                {
                    "p_run_id": run_id,
                    "p_confirm": True
                },
                "Draft election deleted.",
                "This permanently deletes the draft election."
            )

    elif status == "upcoming":

        election_action(
            "Cancel Upcoming Election",
            "cancel_upcoming_election",
            {"p_run_id": run_id},
            "Upcoming election cancelled.",
            "Cancel the scheduled election."
        )

    elif status == "active":

        election_action(
            "Close Election",
            "close_election",
            {"p_run_id": run_id},
            "Election closed.",
            "Closing the election stops further voting."
        )

    elif status == "finished":

        organization_access = next(
            (
                org for org in access["organizations"]
                if org["organization_id"]
                == election["organization_id"]
            ),
            {}
        )

        can_reset = (
            access["role"] == "owner"
            or organization_access.get(
                "can_reset_election", False
            )
        )

        if can_reset:

            with st.expander("Reset Election"):

                keep_configuration = st.checkbox(
                    "Keep Existing Configuration",
                    value=True,
                    key=f"keep_configuration_{run_id}"
                )

                election_action(
                    "Reset Election",
                    "reset_election",
                    {
                        "p_run_id": run_id,
                        "p_keep_configuration": (
                            keep_configuration
                        )
                    },
                    "Election reset successfully.",
                    "Existing voting IDs will be invalidated. "
                    "A new draft election run will be created."
                )

        else:

            st.info(
                "You do not have permission to reset "
                "this election."
            )


# Main election management interface
def show_elections(access):

    st.caption(
        "Create, configure and manage elections."
    )

    message = st.session_state.pop(
        "election_message",
        None
    )

    if message:
        st.success(message)

    organizations = {
        org["organization_id"]: org["organization_name"]
        for org in access["organizations"]
    }

    if not organizations:

        st.info("No authorized organizations available.")
        return

    organization_id = st.selectbox(
        "Select Organization",
        list(organizations.keys()),
        format_func=lambda value: organizations[value],
        key="election_organization"
    )

    # Election creation options
    creation_mode = st.radio(
        "Election Setup",
        [
            "Create from Scratch",
            "Election Templates"
        ],
        horizontal=True,
        key=f"creation_mode_{organization_id}"
    )

    if creation_mode == "Create from Scratch":

        show_create_election(organization_id)

    else:

        from modules.election_templates import (
            show_organization_templates
        )

        show_organization_templates(organization_id)

    st.divider()

    try:

        elections = get_organization_elections(
            organization_id
        )

    except Exception:

        st.error("Unable to retrieve elections.")
        return

    election = show_election_folders(elections)

    if not election:
        return

    election["organization_id"] = organization_id

    st.divider()

    show_election_overview(election)

    sections = ["Overview"]

    if election["effective_status"] == "draft":

        sections.extend([
            "Configuration",
            "Candidates and Ballot",
            "Voters and Voting IDs",
            "Schedule",
            "Templates"
        ])

    sections.extend([
        "Voting Progress",
        "Election Controls"
    ])

    if election["effective_status"] == "finished":
        sections.append("Election Results")

    section = st.selectbox(
        "Election Management Section",
        sections,
        key=f"section_{election['id']}"
    )

    st.divider()

    if section == "Overview":

        if election["effective_status"] == "draft":

            show_election_details(election)

    elif section == "Configuration":

        show_election_configuration(election)

    elif section == "Candidates and Ballot":

        from modules.election_ballot import show_election_ballot

        show_election_ballot(election)

    elif section == "Voters and Voting IDs":

        from modules.election_voters import show_election_voters

        show_election_voters(election)

    elif section == "Schedule":

        show_election_schedule(election)

    elif section == "Templates":

        from modules.election_templates import show_election_templates

        show_election_templates(election)

    elif section == "Voting Progress":

        show_voting_progress(election)

    elif section == "Election Results":

        from modules.results import (
            get_election_results,
            get_position_voting_statistics,
            show_result_participation,
            show_result_statistics,
            show_voting_outcome,
            show_committee_outcome
        )
        from modules.result_controls import show_result_controls
        from modules.result_publication import show_result_publication
        from modules.archives import show_archive_election

        run_id = election["id"]
        st.success("Voting is completed. The election results are ready.")

        result_section = st.selectbox(
            "Select Results Section",
            ["Voting Outcome", "Committee Outcome", "Publish", "Archives"],
            key=f"result_section_{run_id}"
        )

        results = {}
        try:
            response = get_election_results(run_id)
            if isinstance(response, dict):
                results = response
        except Exception:
            pass

        if result_section == "Voting Outcome":
            statistics = None
            # Retrieve raw counts independently of committee calculation.
            if not results or results.get("position_based_election"):
                try:
                    response = get_position_voting_statistics(run_id)
                    if isinstance(response, dict):
                        statistics = response
                except Exception:
                    pass

            try:
                show_result_participation(run_id)
            except Exception:
                st.warning("Unable to retrieve voting participation.")

            if statistics is not None:
                show_voting_outcome(statistics, results, f"admin_{run_id}")
            elif results.get("position_based_election"):
                st.warning("Independent statistics unavailable. Showing saved result statistics.")
                show_voting_outcome(results, results, f"admin_{run_id}")
            elif results:
                show_result_statistics(results)
            else:
                st.error("Unable to retrieve voting statistics.")

            if results or statistics:
                if not results:
                    st.warning("Committee calculation unavailable. Raw voting statistics remain available.")
                try:
                    show_result_controls(election, results, statistics)
                except Exception:
                    st.error("Unable to load committee decision or finalization controls.")

        elif not results:
            st.error("Unable to retrieve official election results. Please try again.")

        elif result_section == "Committee Outcome":
            show_committee_outcome(results)

        elif result_section == "Publish":
            show_result_publication(election, results)

        elif result_section == "Archives":
            show_archive_election(election, results)

    elif section == "Election Controls":

        show_election_controls(election, access)

    else:

        st.info(
            f"{section} will be connected "
            "in the next implementation section."
        )