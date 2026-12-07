import json
import streamlit as st

from modules.election import election_rpc
from modules.authentication import get_auth_client


# Supported ballot methods
BALLOT_METHODS = {
    "single_choice": "Single Choice",
    "multiple_choice": "Multiple Choice",
    "approval": "Approval Voting",
    "weighted": "Weighted Voting",
    "ranked": "Ranked Choice",
    "cumulative": "Cumulative Voting",
    "yes_no": "Yes / No",
    "yes_no_abstain": "Yes / No / Abstain",
    "rating": "Rating",
    "custom": "Custom Voting"
}


# Execute database action and refresh
def save_action(function, parameters, message):

    try:

        election_rpc(function, parameters)

        st.session_state.ballot_message = message
        st.rerun()

    except Exception as error:

        st.error(
            getattr(error, "message", None)
            or "Unable to complete the requested action."
        )


# Retrieve authorized table records
def get_records(table, column, value):

    client = get_auth_client()

    return (
        client.table(table)
        .select("*")
        .eq(column, value)
        .execute()
    ).data or []


# Parse JSON configuration
def parse_json(value, expected_type):

    result = json.loads(value)

    if not isinstance(result, expected_type):
        raise ValueError("Invalid configuration format.")

    return result


# Format JSON configuration
def format_json(value):

    return json.dumps(
        value,
        indent=2,
        ensure_ascii=False
    )


def candidate_label(record):
    name = record.get("name") or record.get("candidate_name") or record.get("option_text") or "Unknown"
    gender = str(record.get("gender") or "").strip()
    return f"{name} - {gender.title()}" if gender else name


# Candidate creation and editing form
def candidate_form(run_id, candidate=None):

    candidate = candidate or {}

    candidate_id = candidate.get("id")

    with st.form(
        f"candidate_form_{run_id}_{candidate_id}"
    ):

        name = st.text_input(
            "Candidate Name *",
            value=candidate.get("name") or ""
        )

        gender = st.text_input(
            "Gender (Optional)",
            value=candidate.get("gender") or "",
            help="For example: male or female."
        )

        description = st.text_area(
            "Candidate Description",
            value=candidate.get("description") or ""
        )

        photo_url = st.text_input(
            "Candidate Photo URL (Optional)",
            value=candidate.get("photo_url") or ""
        )

        submitted = st.form_submit_button(
            "Save Candidate",
            use_container_width=True
        )

    if submitted:

        if not name.strip():
            st.warning("Candidate name is required.")
            return

        parameters = {
            "p_run_id": run_id,
            "p_name": name.strip(),
            "p_gender": gender.strip().lower() or None,
            "p_description": description.strip() or None,
            "p_photo_url": photo_url.strip() or None
        }

        function = "add_candidate"

        if candidate_id:

            function = "update_candidate"

            parameters["p_candidate_id"] = candidate_id

        save_action(
            function,
            parameters,
            "Candidate saved successfully."
        )


# Candidate management
def show_candidates(run_id):

    st.subheader("Candidate Management")

    with st.expander("Add New Candidate"):

        candidate_form(run_id)

    candidates = get_records(
        "candidates",
        "run_id",
        run_id
    )

    candidates.sort(key=lambda c: (c["display_order"], c["id"]))
    st.metric("Total Candidates", len(candidates))

    if not candidates:

        st.info("No candidates available.")
        return

    for candidate in candidates:

        with st.container(border=True):

            st.subheader(candidate_label(candidate))

            if candidate.get("description"):
                st.write(candidate["description"])

    candidate_map = {
        candidate["id"]: candidate
        for candidate in candidates
    }

    with st.expander("Rearrange Candidate Order"):
        st.caption("Remove and reselect candidates in the desired order. Include every candidate exactly once.")
        order = st.multiselect(
            "Candidate order", list(candidate_map),
            default=list(candidate_map),
            format_func=lambda value: candidate_label(candidate_map[value]),
            key=f"candidate_order_{run_id}_{'_'.join(candidate_map)}"
        )
        if st.button("Save Candidate Order", disabled=len(order) != len(candidate_map), key=f"save_candidate_order_{run_id}"):
            save_action("reorder_election_candidates", {"p_run_id": run_id, "p_candidate_ids": order}, "Candidate order saved.")

    selected_id = st.selectbox(
        "Manage Candidate",
        list(candidate_map.keys()),
        format_func=lambda value: (
            candidate_label(candidate_map[value])
        ),
        key=f"manage_candidate_{run_id}"
    )

    selected = candidate_map[selected_id]

    with st.expander("Edit Candidate"):

        candidate_form(run_id, selected)

    with st.expander("Remove Candidate"):

        confirmed = st.checkbox(
            "Confirm candidate removal",
            key=f"remove_candidate_confirm_{selected_id}"
        )

        if st.button(
            "Remove Candidate",
            disabled=not confirmed,
            key=f"remove_candidate_{selected_id}"
        ):

            save_action(
                "remove_candidate",
                {
                    "p_run_id": run_id,
                    "p_candidate_id": selected_id
                },
                "Candidate removed."
            )


# Default ballot rules
def default_rules(method):

    defaults = {
        "single_choice": {
            "min_choices": 1,
            "max_choices": 1
        },
        "multiple_choice": {
            "min_choices": 1,
            "max_choices": 2
        },
        "approval": {
            "min_choices": 1
        },
        "weighted": {
            "min_choices": 4,
            "max_choices": 4,
            "point_distribution": [5, 3, 2, 2]
        },
        "ranked": {},
        "cumulative": {
            "total_points": 10
        },
        "yes_no": {},
        "yes_no_abstain": {},
        "rating": {},
        "custom": {}
    }

    return defaults.get(method, {})


# Create or edit ballot questions
def question_form(run_id, question=None):

    question = question or {}

    question_id = question.get("id")

    methods = list(BALLOT_METHODS.keys())

    current_method = question.get(
        "voting_method",
        "single_choice"
    )

    method = st.selectbox(
        "Voting Method",
        methods,
        index=methods.index(current_method),
        format_func=lambda value: BALLOT_METHODS[value],
        key=f"question_method_{run_id}_{question_id}"
    )

    existing_rules = (
        question.get("rules", {})
        if method == current_method and question_id
        else default_rules(method)
    )

    with st.form(
        f"question_form_{run_id}_{question_id}_{method}"
    ):

        title = st.text_input(
            "Ballot Question *",
            value=question.get("question") or ""
        )

        description = st.text_area(
            "Question Description",
            value=question.get("description") or ""
        )

        required = st.checkbox(
            "Required Question",
            value=question.get("is_required", True)
        )

        order = st.number_input(
            "Display Order",
            min_value=1,
            value=max(
                1,
                question.get("display_order", 1)
            ),
            step=1
        )

        rules_text = st.text_area(
            "Voting Rules",
            value=format_json(existing_rules),
            height=180,
            help="Advanced voting rules in JSON format."
        )

        submitted = st.form_submit_button(
            "Save Question",
            use_container_width=True
        )

    if submitted:

        if not title.strip():

            st.warning("Ballot question is required.")
            return

        try:

            rules = parse_json(rules_text, dict)

        except ValueError:

            st.error("Invalid voting rules JSON.")
            return

        parameters = {
            "p_run_id": run_id,
            "p_question": title.strip(),
            "p_voting_method": method,
            "p_description": description.strip() or None,
            "p_rules": rules,
            "p_is_required": required,
            "p_display_order": int(order)
        }

        function = "add_ballot_question"

        if question_id:

            function = "update_ballot_question"

            parameters["p_question_id"] = question_id

        save_action(
            function,
            parameters,
            "Ballot question saved."
        )


# Create or edit question options
def option_form(run_id, question_id, option=None):

    option = option or {}

    option_id = option.get("id")

    with st.form(
        f"option_form_{question_id}_{option_id}"
    ):

        text = st.text_input(
            "Option Name *",
            value=option.get("option_text") or ""
        )

        description = st.text_area(
            "Option Description",
            value=option.get("description") or ""
        )

        gender = st.text_input(
            "Gender (Optional)",
            value=option.get("gender") or ""
        )

        photo_url = st.text_input(
            "Photo URL (Optional)",
            value=option.get("photo_url") or ""
        )

        order = st.number_input(
            "Display Order",
            min_value=1,
            value=max(
                1,
                option.get("display_order", 1)
            ),
            step=1
        )

        submitted = st.form_submit_button(
            "Save Option",
            use_container_width=True
        )

    if submitted:

        if not text.strip():

            st.warning("Option name is required.")
            return

        parameters = {
            "p_run_id": run_id,
            "p_question_id": question_id,
            "p_option_text": text.strip(),
            "p_description": description.strip() or None,
            "p_gender": gender.strip().lower() or None,
            "p_photo_url": photo_url.strip() or None,
            "p_attributes": option.get("attributes") or {},
            "p_display_order": int(order)
        }

        function = "add_question_option"

        if option_id:

            function = "update_question_option"

            parameters["p_option_id"] = option_id

        save_action(
            function,
            parameters,
            "Ballot option saved."
        )


# Manage question options
def show_question_options(run_id, question_id):

    st.subheader("Ballot Options")

    with st.expander("Add New Option"):

        option_form(run_id, question_id)

    options = get_records(
        "question_options",
        "question_id",
        question_id
    )

    options.sort(
        key=lambda option: option["display_order"]
    )

    if not options:

        st.info("No ballot options available.")
        return

    for option in options:

        st.write(
            f"{option['display_order']}. "
            f"{option['option_text']}"
        )

    option_map = {
        option["id"]: option
        for option in options
    }

    selected_id = st.selectbox(
        "Manage Option",
        list(option_map.keys()),
        format_func=lambda value: (
            option_map[value]["option_text"]
        ),
        key=f"manage_option_{question_id}"
    )

    with st.expander("Edit Option"):

        option_form(
            run_id,
            question_id,
            option_map[selected_id]
        )

    with st.expander("Remove Option"):

        confirmed = st.checkbox(
            "Confirm option removal",
            key=f"confirm_option_{selected_id}"
        )

        if st.button(
            "Remove Option",
            disabled=not confirmed,
            key=f"remove_option_{selected_id}"
        ):

            save_action(
                "remove_question_option",
                {
                    "p_run_id": run_id,
                    "p_question_id": question_id,
                    "p_option_id": selected_id
                },
                "Ballot option removed."
            )


# Configure result calculation
def show_result_rules(run_id, question):

    question_id = question["id"]

    existing = question.get("result_rules") or {}

    methods = {
        "statistics_only": "Statistics Only",
        "highest_score": "Highest Score",
        "gender_quota": "Gender-Based Winners",
        "approval_threshold": "Approval Threshold"
    }

    if question["voting_method"] == "ranked":

        methods = {
            "statistics_only": "Ranked Counting"
        }

    elif question["voting_method"] not in [
        "yes_no", "yes_no_abstain"
    ]:

        methods.pop("approval_threshold")

    current = existing.get(
        "result_method",
        "statistics_only"
    )

    if current not in methods:
        current = "statistics_only"

    method = st.selectbox(
        "Result Method",
        list(methods.keys()),
        index=list(methods.keys()).index(current),
        format_func=lambda value: methods[value],
        key=f"result_method_{question_id}"
    )

    with st.form(
        f"result_rules_{question_id}_{method}"
    ):

        winner_count = 1
        gender_text = "{}"
        threshold = 50.0

        if method in [
            "highest_score", "gender_quota"
        ]:

            winner_count = st.number_input(
                "Number of Winners",
                min_value=1,
                value=existing.get("winner_count", 1),
                step=1
            )

        if method == "gender_quota":

            gender_text = st.text_area(
                "Gender Winner Requirements",
                value=format_json(
                    existing.get(
                        "gender_winner_requirements",
                        {"male": 2, "female": 2}
                    )
                )
            )

        if method == "approval_threshold":

            threshold = st.number_input(
                "Approval Threshold (%)",
                min_value=0.0,
                max_value=99.99,
                value=float(
                    existing.get(
                        "approval_threshold",
                        50
                    )
                )
            )

        submitted = st.form_submit_button(
            "Save Result Rules",
            use_container_width=True
        )

    if submitted:

        rules = {"result_method": method}

        if method in [
            "highest_score", "gender_quota"
        ]:

            rules["winner_count"] = int(winner_count)

        if method == "gender_quota":

            try:

                rules["gender_winner_requirements"] = (
                    parse_json(gender_text, dict)
                )

            except ValueError:

                st.error("Invalid gender requirements.")
                return

        if method == "approval_threshold":

            rules["approval_threshold"] = threshold

        save_action(
            "configure_result_rules",
            {
                "p_run_id": run_id,
                "p_question_id": question_id,
                "p_result_rules": rules
            },
            "Result rules saved."
        )

    # Ranked counting configuration
    if question["voting_method"] == "ranked":

        counting_methods = {
            "first_preference": "First Preference",
            "borda": "Borda Count",
            "instant_runoff": "Instant Runoff"
        }

        current_counting = question.get(
            "ranked_counting_method",
            "first_preference"
        )

        if current_counting not in counting_methods:

            current_counting = "first_preference"

        counting = st.selectbox(
            "Ranked Counting Method",
            list(counting_methods.keys()),
            index=list(counting_methods.keys()).index(
                current_counting
            ),
            format_func=lambda value: (
                counting_methods[value]
            ),
            key=f"counting_{question_id}"
        )

        if st.button(
            "Save Counting Method",
            key=f"save_counting_{question_id}"
        ):

            save_action(
                "configure_ranked_counting",
                {
                    "p_run_id": run_id,
                    "p_question_id": question_id,
                    "p_counting_method": counting
                },
                "Counting method saved."
            )


# Assign positions to ordinary election winners
def show_winner_positions(run_id, question_id):

    positions = get_records(
        "question_positions",
        "question_id",
        question_id
    )

    positions.sort(
        key=lambda position: position["assignment_order"]
    )

    existing = [
        {
            "position_name": position["position_name"],
            "seat_count": position["seat_count"]
        }
        for position in positions
    ]

    st.caption(
        "Assign elected winners to positions "
        "in descending result order."
    )

    with st.form(f"winner_positions_{question_id}"):

        text = st.text_area(
            "Position Configuration",
            value=format_json(existing),
            height=180
        )

        st.caption(
            "Use position_name and seat_count. "
            "An empty list removes position assignments."
        )

        submitted = st.form_submit_button(
            "Save Positions",
            use_container_width=True
        )

    if submitted:

        try:

            configured = parse_json(text, list)

        except ValueError:

            st.error("Invalid position configuration.")
            return

        save_action(
            "configure_question_positions",
            {
                "p_run_id": run_id,
                "p_question_id": question_id,
                "p_positions": configured
            },
            "Winner positions saved."
        )


# Manage ordinary ballot questions
def show_questions(run_id):

    st.subheader("Ballot Questions")

    with st.expander("Add New Question"):

        question_form(run_id)

    questions = get_records(
        "ballot_questions",
        "run_id",
        run_id
    )

    settings = election_rpc(
        "get_position_election_settings",
        {"p_run_id": run_id}
    ) or {}

    position_ids = {
        position["question_id"]
        for position in settings.get("positions", [])
    }

    # Position questions use their own management interface
    questions = [
        question
        for question in questions
        if question["id"] not in position_ids
    ]

    questions.sort(
        key=lambda question: question["display_order"]
    )

    if not questions:

        st.info("No ordinary ballot questions available.")
        return

    question_map = {
        question["id"]: question
        for question in questions
    }

    selected_id = st.selectbox(
        "Select Ballot Question",
        list(question_map.keys()),
        format_func=lambda value: (
            question_map[value]["question"]
        ),
        key=f"select_question_{run_id}"
    )

    question = question_map[selected_id]

    st.write(
        "**Voting Method:**",
        BALLOT_METHODS.get(question["voting_method"])
    )

    with st.expander("Edit Question"):

        question_form(run_id, question)

    show_question_options(run_id, selected_id)

    with st.expander("Result Rules"):

        show_result_rules(run_id, question)

    with st.expander("Winner Position Allocation"):

        show_winner_positions(run_id, selected_id)

    with st.expander("Remove Question"):

        confirmed = st.checkbox(
            "Confirm question removal",
            key=f"confirm_question_{selected_id}"
        )

        if st.button(
            "Remove Question",
            disabled=not confirmed,
            key=f"remove_question_{selected_id}"
        ):

            save_action(
                "remove_ballot_question",
                {
                    "p_run_id": run_id,
                    "p_question_id": selected_id
                },
                "Ballot question removed."
            )


# Configure position-based elections
def show_position_settings(run_id, settings):

    with st.expander("Position Election Settings"):

        with st.form(f"position_settings_{run_id}"):

            unique = st.checkbox(
                "Require Different Candidates Across Positions",
                value=settings.get(
                    "unique_ballot_candidates",
                    True
                )
            )

            enforce = st.checkbox(
                "Enforce Ballot Gender Quotas",
                value=settings.get(
                    "enforce_ballot_gender_quota",
                    False
                )
            )

            quotas_text = st.text_area(
                "Gender Quotas",
                value=format_json(
                    settings.get("gender_quotas", {})
                ),
                help='Example: {"male": 2, "female": 2}'
            )

            submitted = st.form_submit_button(
                "Save Position Settings",
                use_container_width=True
            )

        if submitted:

            try:

                quotas = parse_json(quotas_text, dict)

            except ValueError:

                st.error("Invalid gender quota configuration.")
                return

            save_action(
                "configure_position_election",
                {
                    "p_run_id": run_id,
                    "p_gender_quotas": quotas,
                    "p_unique_ballot_candidates": unique,
                    "p_enforce_ballot_gender_quota": enforce
                },
                "Position election settings saved."
            )


# Add or edit independent election positions
def position_form(run_id, position=None):

    position = position or {}

    question_id = position.get("question_id")

    with st.form(
        f"position_form_{run_id}_{question_id}"
    ):

        name = st.text_input(
            "Position Name *",
            value=position.get("position_name") or ""
        )

        priority = st.number_input(
            "Position Priority",
            min_value=1,
            value=position.get("priority", 1),
            step=1
        )

        description = st.text_area(
            "Position Description",
            value=position.get("description") or ""
        )

        submitted = st.form_submit_button(
            "Save Position",
            use_container_width=True
        )

    if submitted:

        if not name.strip():

            st.warning("Position name is required.")
            return

        parameters = {
            "p_run_id": run_id,
            "p_position_name": name.strip(),
            "p_position_priority": int(priority),
            "p_description": description.strip() or None
        }

        function = "add_election_position"

        if question_id:

            function = "update_election_position"

            parameters["p_question_id"] = question_id

        save_action(
            function,
            parameters,
            "Election position saved."
        )


# Manage candidates assigned to a position
def show_position_candidates(run_id, question_id):

    candidates = get_records(
        "candidates",
        "run_id",
        run_id
    )

    candidates.sort(key=lambda c: (c["display_order"], c["id"]))
    assigned = election_rpc(
        "get_position_candidates",
        {
            "p_run_id": run_id,
            "p_question_id": question_id
        }
    ) or []

    order_map = {c["id"]: c["display_order"] for c in candidates}
    assigned.sort(key=lambda c: (order_map.get(c["candidate_id"], 999999), c["candidate_id"]))
    assigned_map = {
        candidate["candidate_id"]: candidate_label(candidate)
        for candidate in assigned
    }

    st.subheader("Assigned Candidates")

    if assigned:

        for candidate in assigned:

            st.text(candidate_label(candidate))

    else:

        st.info("No candidates assigned.")

    available = {
        candidate["id"]: candidate_label(candidate)
        for candidate in candidates
        if candidate["id"] not in assigned_map
    }

    if available:

        selected_id = st.selectbox(
            "Select Candidate",
            list(available.keys()),
            format_func=lambda value: available[value],
            key=f"assign_position_{question_id}"
        )

        if st.button(
            "Assign Candidate",
            key=f"assign_position_button_{question_id}"
        ):

            save_action(
                "assign_position_candidate",
                {
                    "p_run_id": run_id,
                    "p_question_id": question_id,
                    "p_candidate_id": selected_id
                },
                "Candidate assigned to position."
            )

    if assigned_map:

        with st.expander("Remove Candidate Assignment"):

            selected_remove = st.selectbox(
                "Select Assigned Candidate",
                list(assigned_map.keys()),
                format_func=lambda value: (
                    assigned_map[value]
                ),
                key=f"remove_position_candidate_{question_id}"
            )

            confirmed = st.checkbox(
                "Confirm assignment removal",
                key=f"confirm_assignment_{question_id}"
            )

            if st.button(
                "Remove Assignment",
                disabled=not confirmed,
                key=f"remove_assignment_{question_id}"
            ):

                save_action(
                    "remove_position_candidate",
                    {
                        "p_run_id": run_id,
                        "p_question_id": question_id,
                        "p_candidate_id": selected_remove
                    },
                    "Candidate assignment removed."
                )


# Manage position priority order
def show_position_order(run_id, positions):

    position_map = {
        position["question_id"]: position["position_name"]
        for position in positions
    }

    with st.expander("Reorder Positions"):

        ordered_ids = st.multiselect(
            "Select positions in priority order",
            options=list(position_map.keys()),
            default=list(position_map.keys()),
            format_func=lambda value: position_map[value],
            key=f"position_order_{run_id}"
        )

        if st.button(
            "Save Position Order",
            key=f"save_order_{run_id}"
        ):

            if len(ordered_ids) != len(position_map):

                st.warning("Include every position.")
                return

            save_action(
                "reorder_election_positions",
                {
                    "p_run_id": run_id,
                    "p_question_ids": ordered_ids
                },
                "Position order updated."
            )


# Configure combined result groups without changing ballot questions.
def show_position_result_groups(run_id, positions):

    st.subheader("Combined Position Groups")
    st.caption(
        "Combine votes across equivalent positions. Each position remains "
        "a separate ballot question and committee seat."
    )

    try:
        groups = election_rpc(
            "get_position_result_groups", {"p_run_id": run_id}
        ) or []
    except Exception as error:
        st.error(getattr(error, "message", None) or "Unable to load combined groups.")
        return

    position_map = {p["question_id"]: p for p in positions}
    group_map = {g["group_id"]: g for g in groups}

    for group in groups:
        with st.container(border=True):
            st.write(group["group_name"])
            st.caption(f"{group['seat_count']} seats · Combined vote totals")
            for member in group.get("positions", []):
                st.write(member["position_name"])

    if not groups:
        st.info("No combined groups. All positions are counted independently.")

    with st.expander("Create or Edit Combined Group"):
        selected = st.selectbox(
            "Group to configure", [None] + list(group_map),
            format_func=lambda value: group_map[value]["group_name"] if value else "Create new group",
            key=f"combined_group_select_{run_id}"
        )
        current = group_map.get(selected, {})
        occupied = {
            member["question_id"]
            for group in groups if group["group_id"] != selected
            for member in group.get("positions", [])
        }
        available = [qid for qid in position_map if qid not in occupied]
        defaults = [m["question_id"] for m in current.get("positions", []) if m["question_id"] in available]

        with st.form(f"combined_group_form_{run_id}_{selected}"):
            name = st.text_input(
                "Group Name", value=current.get("group_name", ""),
                disabled=selected is not None
            )
            members = st.multiselect(
                "Positions to combine", available, default=defaults,
                format_func=lambda qid: f"{position_map[qid]['priority']}. {position_map[qid]['position_name']}"
            )
            st.caption("Select at least two consecutive positions with identical candidate lists.")
            submitted = st.form_submit_button("Save Combined Group", use_container_width=True)

        if submitted:
            name = name.strip()
            priorities = sorted(position_map[qid]["priority"] for qid in members)
            if not name or len(members) < 2:
                st.warning("Enter a group name and select at least two positions.")
            elif not selected and any(g["group_name"] == name for g in groups):
                st.warning("This group name already exists. Select it to edit.")
            elif priorities != list(range(priorities[0], priorities[0] + len(priorities))):
                st.warning("Grouped positions must be consecutive.")
            else:
                save_action(
                    "configure_position_result_group",
                    {"p_run_id": run_id, "p_group_name": name, "p_question_ids": members},
                    "Combined group saved."
                )

    if groups:
        with st.expander("Remove Combined Group"):
            group_id = st.selectbox(
                "Select group to remove", list(group_map),
                format_func=lambda value: group_map[value]["group_name"],
                key=f"combined_remove_select_{run_id}"
            )
            confirmed = st.checkbox(
                "Confirm removal (positions will be counted independently)",
                key=f"combined_remove_confirm_{run_id}_{group_id}"
            )
            if st.button("Remove Combined Group", disabled=not confirmed,
                         key=f"combined_remove_{run_id}_{group_id}"):
                save_action(
                    "remove_position_result_group",
                    {"p_run_id": run_id, "p_group_id": group_id},
                    "Combined group removed."
                )


# Manage independent position elections
def show_position_election(run_id):

    st.subheader("Position-Based Election")

    st.caption(
        "Each position has its own ballot question "
        "and candidate assignments."
    )

    settings = election_rpc(
        "get_position_election_settings",
        {"p_run_id": run_id}
    ) or {}

    show_position_settings(run_id, settings)

    if not settings:

        st.info(
            "Save position election settings first."
        )

        return

    with st.expander("Add Election Position"):

        position_form(run_id)

    positions = settings.get("positions", [])

    positions.sort(
        key=lambda position: position["priority"]
    )

    if not positions:

        st.info("No election positions available.")
        return

    for position in positions:

        st.write(
            f"{position['priority']}. "
            f"{position['position_name']}"
        )

    show_position_order(run_id, positions)

    show_position_result_groups(run_id, positions)

    position_map = {
        position["question_id"]: position
        for position in positions
    }

    selected_id = st.selectbox(
        "Manage Position",
        list(position_map.keys()),
        format_func=lambda value: (
            position_map[value]["position_name"]
        ),
        key=f"manage_position_{run_id}"
    )

    selected = position_map[selected_id]

    with st.expander("Edit Position"):

        position_form(run_id, selected)

    show_position_candidates(run_id, selected_id)

    with st.expander("Remove Position"):

        confirmed = st.checkbox(
            "Confirm position removal",
            key=f"confirm_position_{selected_id}"
        )

        if st.button(
            "Remove Position",
            disabled=not confirmed,
            key=f"remove_position_{selected_id}"
        ):

            save_action(
                "remove_election_position",
                {
                    "p_run_id": run_id,
                    "p_question_id": selected_id,
                    "p_confirm": True
                },
                "Election position removed."
            )


# Main ballot management interface
def show_election_ballot(election):

    run_id = election["id"]

    if election["effective_status"] != "draft":

        st.info("Only draft elections can be edited.")
        return

    message = st.session_state.pop(
        "ballot_message",
        None
    )

    if message:
        st.success(message)

    sections = [
        "Candidates",
        "Ballot Questions",
        "Position-Based Election"
    ]

    section = st.radio(
        "Ballot Management",
        sections,
        horizontal=True,
        key=f"ballot_section_{run_id}"
    )

    st.divider()

    try:

        if section == "Candidates":

            show_candidates(run_id)

        elif section == "Ballot Questions":

            show_questions(run_id)

        elif section == "Position-Based Election":

            show_position_election(run_id)

    except Exception:

        st.error(
            "Unable to retrieve ballot configuration."
        )