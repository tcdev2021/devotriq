import streamlit as st

from modules.election import election_rpc


# Execute result management actions
def execute_result_action(function_name, parameters, message):

    try:

        election_rpc(function_name, parameters)

    except Exception:

        st.error(
            "The action could not be confirmed. "
            "Refresh the results before trying again."
        )

        return

    st.session_state["result_action_message"] = message

    st.rerun()


# Display candidate labels
def candidate_label(candidate):

    name = candidate.get(
        "candidate_name",
        candidate.get("option_text", "Unknown")
    )

    score = candidate.get(
        "result_score",
        candidate.get("vote_count")
    )

    gender = candidate.get("gender")

    label = name

    if gender:
        label += f" | {gender.title()}"

    if score is not None:
        label += f" | Score: {score}"

    return label


# Resolve ordinary election ties
def show_ordinary_tie_resolution(run_id, question):

    outcome = question.get("outcome") or {}

    positions = question.get("position_results") or {}

    question_id = question["question_id"]

    key = f"ordinary_tie_{run_id}_{question_id}"

    if question.get("official_resolution"):
        return

    if outcome.get("status") == "tie_requires_resolution":

        if question.get("voting_method") == "ranked":

            candidates = outcome.get(
                "tied_candidates", []
            )

            winner_count = 1

        else:

            candidates = outcome.get(
                "provisional_candidates", []
            )

            winner_count = outcome.get(
                "winner_count", 0
            )

    elif positions.get("status") == (
        "position_tie_requires_resolution"
    ):

        candidates = outcome.get("winners", [])

        winner_count = len(candidates)

    else:
        return

    st.markdown(
        f"### Resolve: {question.get('question')}"
    )

    if not candidates or not winner_count:

        st.warning(
            "This outcome requires further review."
        )

        return

    candidate_map = {
        candidate["option_id"]: candidate
        for candidate in candidates
    }

    st.info(
        f"Select exactly {winner_count} winner(s). "
        "Preserve descending score order and "
        "configured gender requirements."
    )

    selected = []

    for index in range(winner_count):

        available = [
            option_id
            for option_id in candidate_map
            if option_id not in selected
        ]

        option_id = st.selectbox(
            f"Winner {index + 1}",
            available,
            index=None,
            format_func=lambda value: candidate_label(
                candidate_map[value]
            ),
            key=f"{key}_winner_{index}"
        )

        if option_id:
            selected.append(option_id)

    methods = {
        "committee_decision": "Committee Decision",
        "physical_toss": "Physical Toss",
        "re_voting": "External Re-voting",
        "other": "Other Procedure"
    }

    method = st.selectbox(
        "Resolution Method",
        list(methods),
        format_func=lambda value: methods[value],
        key=f"{key}_method"
    )

    details = st.text_area(
        "Procedure Details",
        key=f"{key}_details"
    )

    reason = st.text_area(
        "Reason for Decision",
        key=f"{key}_reason"
    )

    confirmed = st.checkbox(
        "I confirm this official decision.",
        key=f"{key}_confirm"
    )

    valid = (
        len(selected) == winner_count
        and bool(reason.strip())
        and confirmed
        and (
            method != "other"
            or bool(details.strip())
        )
    )

    if st.button(
        "Save Tie Resolution",
        disabled=not valid,
        key=f"{key}_save"
    ):

        execute_result_action(
            "resolve_election_tie",
            {
                "p_run_id": run_id,
                "p_question_id": question_id,
                "p_selected_options": selected,
                "p_reason": reason.strip(),
                "p_resolution_method": method,
                "p_method_details": (
                    details.strip() or None
                )
            },
            "Tie resolution saved successfully."
        )


# Resolve position-based election ties
def show_position_tie_resolution(run_id, results):

    outcome = results.get("position_outcome") or {}

    if outcome.get("status") != "tie_detected":
        return

    unresolved = outcome.get(
        "unresolved_position"
    ) or {}

    question_id = unresolved.get("question_id")

    candidates = unresolved.get(
        "tied_candidates", []
    )

    if not question_id or not candidates:

        st.warning(
            "No eligible tied candidates were returned."
        )

        return

    key = f"position_tie_{run_id}_{question_id}"

    st.markdown(
        f"### Resolve: "
        f"{unresolved.get('position_name')}"
    )

    candidate_map = {
        candidate["candidate_id"]: candidate
        for candidate in candidates
    }

    decision_type = st.radio(
        "Resolution Procedure",
        ["candidate", "other"],
        format_func=lambda value: {
            "candidate": "Select Tied Candidate",
            "other": "Alternative Procedure"
        }[value],
        key=f"{key}_type"
    )

    candidate_id = None
    other_decision = None

    if decision_type == "candidate":

        candidate_id = st.selectbox(
            "Select Winner",
            list(candidate_map),
            index=None,
            format_func=lambda value: candidate_label(
                candidate_map[value]
            ),
            key=f"{key}_candidate"
        )

    else:

        other_decision = st.text_area(
            "Describe Alternative Procedure",
            placeholder=(
                "For example: physical toss "
                "or external re-voting."
            ),
            key=f"{key}_other"
        )

        st.info(
            "The remaining position assignments "
            "will wait until this procedure is completed."
        )

    reason = st.text_area(
        "Reason for Decision",
        key=f"{key}_reason"
    )

    confirmed = st.checkbox(
        "I confirm this official decision.",
        key=f"{key}_confirm"
    )

    valid = (
        confirmed
        and bool(reason.strip())
        and (
            (
                decision_type == "candidate"
                and candidate_id is not None
            )
            or (
                decision_type == "other"
                and bool(
                    (other_decision or "").strip()
                )
            )
        )
    )

    if st.button(
        "Save Position Tie Resolution",
        disabled=not valid,
        key=f"{key}_save"
    ):

        execute_result_action(
            "resolve_position_tie",
            {
                "p_run_id": run_id,
                "p_question_id": question_id,
                "p_decision_type": decision_type,
                "p_reason": reason.strip(),
                "p_candidate_id": candidate_id,
                "p_other_decision": (
                    other_decision.strip()
                    if other_decision else None
                )
            },
            "Position tie decision saved."
        )


# Complete an alternative tie procedure
def show_alternative_tie_completion(run_id, results):

    outcome = results.get("position_outcome") or {}

    if outcome.get("status") != "review_required":
        return

    unresolved = outcome.get(
        "unresolved_position"
    ) or {}

    question_id = unresolved.get("question_id")

    decision = unresolved.get(
        "recorded_decision"
    ) or {}

    if decision.get("decision_type") != "other":
        return

    if not question_id:
        return

    candidates = unresolved.get(
        "tied_candidates", []
    )

    if not candidates:

        st.warning(
            "The original tied candidates must be "
            "retrieved before completing this decision."
        )

        return

    candidate_map = {
        candidate["candidate_id"]: candidate
        for candidate in candidates
    }

    key = f"alternative_tie_{run_id}_{question_id}"

    st.markdown("### Complete Alternative Procedure")

    st.write(
        unresolved.get("position_name", "")
    )

    if decision.get("other_decision"):

        st.info(decision["other_decision"])

    candidate_id = st.selectbox(
        "Winner of the Alternative Procedure",
        list(candidate_map),
        index=None,
        format_func=lambda value: candidate_label(
            candidate_map[value]
        ),
        key=f"{key}_candidate"
    )

    reason = st.text_area(
        "Procedure Outcome and Justification",
        key=f"{key}_reason"
    )

    confirmed = st.checkbox(
        "I confirm the procedure has been completed.",
        key=f"{key}_confirm"
    )

    if st.button(
        "Complete Tie Resolution",
        disabled=not (
            candidate_id
            and reason.strip()
            and confirmed
        ),
        key=f"{key}_save"
    ):

        execute_result_action(
            "complete_alternative_tie_decision",
            {
                "p_run_id": run_id,
                "p_question_id": question_id,
                "p_candidate_id": candidate_id,
                "p_reason": reason.strip()
            },
            "Alternative tie procedure completed."
        )


# Display all unresolved election outcomes
def show_tie_controls(run_id, results):

    if results.get("position_based_election"):

        show_position_tie_resolution(
            run_id, results
        )

        show_alternative_tie_completion(
            run_id, results
        )

    else:

        for question in results.get("questions", []):

            show_ordinary_tie_resolution(
                run_id, question
            )


# Finalize official election results
def show_finalization_controls(run_id, results):

    st.subheader("Official Result Finalization")

    status = results.get("calculation_status")

    if status == "finalized":

        st.success(
            "Election results have been finalized."
        )

        if results.get("finalized_at"):

            st.caption(
                f"Finalized at: "
                f"{results['finalized_at']}"
            )

        return

    unresolved = results.get(
        "unresolved_questions"
    )

    position_ready = (
        not results.get("position_based_election")
        or results.get(
            "position_finalization_ready"
        ) is True
    )

    ready = (
        status == "ready_for_finalization"
        and unresolved == 0
        and position_ready
    )

    if not ready:

        st.warning(
            "All unresolved outcomes must be "
            "reviewed before finalization."
        )

        return

    st.success(
        "Election results are ready for finalization."
    )

    st.warning(
        "Finalization preserves the official results "
        "and prevents further tie-resolution changes."
    )

    confirmed = st.checkbox(
        "I have reviewed and approved all results.",
        key=f"finalize_confirm_{run_id}"
    )

    if st.button(
        "Finalize Official Results",
        disabled=not confirmed,
        key=f"finalize_results_{run_id}"
    ):

        execute_result_action(
            "finalize_election_results",
            {"p_run_id": run_id},
            "Official election results finalized."
        )


# Main result management controls
def show_result_controls(election, results):

    if election.get("effective_status") != "finished":
        return

    run_id = election["id"]

    message = st.session_state.pop(
        "result_action_message", None
    )

    if message:
        st.success(message)

    st.divider()

    if results.get("calculation_status") != "finalized":

        show_tie_controls(run_id, results)

    show_finalization_controls(run_id, results)