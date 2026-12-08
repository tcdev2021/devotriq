import streamlit as st
import pandas as pd

from modules.election import election_rpc


def candidate_label(record):
    name = record.get("name") or record.get("candidate_name") or record.get("option_text") or "Unknown"
    gender = str(record.get("gender") or "").strip()
    return f"{name} - {gender.title()}" if gender else name


# Format database labels
def format_label(value):

    return str(value or "").replace("_", " ").title()


# Retrieve election results
def get_election_results(run_id):

    return election_rpc(
        "get_official_election_results",
        {"p_run_id": run_id}
    )


# Display voting participation
def show_result_participation(run_id):

    response = election_rpc(
        "get_voting_progress",
        {"p_run_id": run_id}
    )

    progress = response[0]

    eligible = progress["eligible_voters"]
    votes = progress["votes_cast"]

    turnout = (
        votes / eligible * 100
        if eligible > 0 else 0
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Eligible Voters", eligible)
    col2.metric("Votes Cast", votes)
    col3.metric("Turnout", f"{turnout:.1f}%")

    st.progress(
        min(votes / eligible, 1.0)
        if eligible > 0 else 0.0
    )


# Display question statistics
def show_question_statistics(question):

    statistics = question.get("statistics", {})

    st.subheader(question.get("question", "Question"))

    if question.get("description"):
        st.write(question["description"])

    method = question.get("voting_method", "")

    st.caption(
        f"Voting method: {format_label(method)}"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Answered",
        statistics.get("answered_count", 0)
    )

    col2.metric(
        "Abstained",
        statistics.get("abstained_count", 0)
    )

    col3.metric(
        "Unanswered",
        statistics.get("unanswered_count", 0)
    )

    options = statistics.get("options", [])

    if not options:

        st.info("No option results available.")
        return

    rows = []

    for option in options:

        row = {
            "Option": candidate_label(option),
            "Votes": option.get("vote_count"),
            "Vote %": option.get("vote_percentage")
        }

        if method in (
            "weighted", "cumulative", "custom"
        ):

            row["Points"] = option.get("total_points")

        elif method == "ranked":

            row["First Preferences"] = option.get(
                "first_preference_votes"
            )

            row["Average Rank"] = option.get(
                "average_preference_rank"
            )

        elif method == "rating":

            row["Average Rating"] = option.get(
                "average_rating"
            )

            row["Ratings"] = option.get(
                "rating_count"
            )

        row["Rank"] = option.get("result_rank")

        rows.append(row)

    dataframe = pd.DataFrame(rows)

    st.dataframe(
        dataframe,
        hide_index=True,
        use_container_width=True
    )

    chart_columns = {
        "weighted": "Points",
        "cumulative": "Points",
        "custom": "Points",
        "ranked": "First Preferences",
        "rating": "Average Rating"
    }

    chart_column = chart_columns.get(method, "Votes")

    chart_data = dataframe.dropna(
        subset=[chart_column]
    )

    if not chart_data.empty:

        st.bar_chart(
            chart_data,
            x="Option",
            y=chart_column,
            color="#37D6B0"
        )

    if method == "ranked":

        st.caption(
            "First preferences are not necessarily "
            "the final ranked-choice outcome."
        )


# Display candidate or option records
def show_candidate_table(candidates):

    if not candidates:
        return

    rows = []

    for candidate in candidates:

        row = {
            "Name": candidate_label(candidate)
        }

        fields = {
            "gender": "Gender",
            "vote_count": "Votes",
            "vote_percentage": "Vote %",
            "total_points": "Points",
            "result_score": "Score",
            "reason": "Reason"
        }

        for key, label in fields.items():

            if key in candidate:

                row[label] = format_label(candidate[key]) if key == "gender" else candidate[key]

        rows.append(row)

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        use_container_width=True
    )


# Display ranked counting rounds
def show_ranked_rounds(outcome):

    rounds = outcome.get("rounds", [])

    if not rounds:
        return

    with st.expander("Ranked Counting Rounds"):

        for round_data in rounds:

            st.markdown(
                f"**Round {round_data.get('round')}**"
            )

            col1, col2 = st.columns(2)

            col1.metric(
                "Continuing Ballots",
                round_data.get("continuing_ballots", 0)
            )

            col2.metric(
                "Exhausted Ballots",
                round_data.get("exhausted_ballots", 0)
            )

            options = round_data.get("options", [])

            show_candidate_table(options)

            eliminated_id = round_data.get(
                "eliminated_option_id"
            )

            if eliminated_id:

                eliminated = next(
                    (
                        option.get("option_text")
                        for option in options
                        if option.get("option_id")
                        == eliminated_id
                    ),
                    None
                )

                st.caption(
                    f"Eliminated: "
                    f"{eliminated or eliminated_id}"
                )

            st.divider()


# Display ordinary question outcomes
def show_question_outcome(question):

    outcome = question.get("outcome", {})

    resolution = question.get(
        "official_resolution"
    ) or {}

    if resolution:

        outcome = resolution.get(
            "outcome", outcome
        )

        st.info("An official resolution was recorded.")

        if resolution.get("reason"):

            st.write(resolution["reason"])

    status = outcome.get("status", "")

    st.markdown("**Calculated Outcome**")

    if status == "statistics_only":

        st.info(
            "This question is configured "
            "for statistics only."
        )

    elif status in ("approved", "not_approved"):

        if status == "approved":

            st.success("Approved")

        else:

            st.info("Not Approved")

        percentage = outcome.get(
            "approval_percentage"
        )

        if percentage is not None:

            st.metric(
                "Approval Percentage",
                f"{percentage}%"
            )

        if outcome.get("approval_threshold") is not None:

            st.caption(
                f"Approval threshold: "
                f"{outcome['approval_threshold']}%"
            )

    elif status == "calculated":

        winners = outcome.get("winners", [])

        if winners:

            st.success("Winners calculated.")

            show_candidate_table(winners)

        else:

            st.info("No winners returned.")

    else:

        st.warning(
            f"Review required: {format_label(status)}"
        )

        provisional = outcome.get(
            "provisional_winners", []
        )

        if provisional:

            st.markdown("**Provisional Winners**")

            show_candidate_table(provisional)

        tied = outcome.get("tied_candidates", [])

        if tied:

            st.markdown("**Tied Candidates**")

            show_candidate_table(tied)

    if outcome.get("counting_method"):

        st.caption(
            "Counting method: "
            + format_label(outcome["counting_method"])
        )

    show_ranked_rounds(outcome)


# Display ordinary position assignments
def show_question_positions(question):

    positions = question.get("position_results", {})

    status = positions.get("status")

    if status in (None, "not_configured"):
        return

    st.markdown("**Position Assignments**")

    if status != "calculated":

        st.warning(
            f"Position review required: "
            f"{format_label(status)}"
        )

        return

    assignments = positions.get("assignments", [])

    for assignment in assignments:

        st.markdown(
            f"**{assignment['position_name']}**"
        )

        show_candidate_table(
            assignment.get("candidates", [])
        )


# Display position-wise vote counts
def show_position_vote_counts(results):

    records = results.get("position_vote_counts", [])

    if not records:

        st.info("No position results available.")
        return

    positions = {}

    for record in records:

        question_id = record["question_id"]

        positions.setdefault(
            question_id, []
        ).append(record)

    for records in positions.values():

        st.subheader(records[0]["position_name"])

        rows = []

        for record in records:

            rows.append({
                "Candidate": candidate_label(record),
                "Gender": format_label(record.get("gender")),
                "Votes": record["vote_count"],
                "Vote %": record["vote_percentage"],
                "Rank": record["candidate_rank"]
            })

        dataframe = pd.DataFrame(rows)

        st.dataframe(
            dataframe,
            hide_index=True,
            use_container_width=True
        )

        st.bar_chart(
            dataframe,
            x="Candidate",
            y="Votes",
            color="#37D6B0"
        )

        st.divider()


# Display combined group statistics
def show_combined_position_vote_counts(results):

    groups = {}
    for record in results.get("combined_position_vote_counts") or []:
        groups.setdefault(record["group_id"], []).append(record)

    if not groups:
        return

    st.subheader("Combined Position Results")
    st.caption("Combined votes determine group winners, subject to eligibility, position priority and gender quotas. Percentages are shares of all votes within the group.")

    for records in sorted(groups.values(), key=lambda rows: rows[0]["group_priority"]):
        st.markdown("**" + records[0]["group_name"] + "**")
        col1, col2 = st.columns(2)
        col1.metric("Seats", records[0]["seat_count"])
        col2.metric("Total Combined Votes", records[0]["total_group_votes"])
        rows = [{
            "Candidate": candidate_label(record),
            "Gender": format_label(record.get("gender")),
            "Combined Votes": record["vote_count"],
            "Group Vote %": record["vote_percentage"],
            "Rank": record["candidate_rank"]
        } for record in sorted(records, key=lambda r: (r["candidate_rank"], r["candidate_name"], r["candidate_id"]))]
        dataframe = pd.DataFrame(rows)
        st.dataframe(dataframe, hide_index=True, use_container_width=True)
        st.bar_chart(dataframe, x="Candidate", y="Combined Votes", color="#37D6B0")
        st.divider()


# Display position-based committee winners
def show_position_outcome(results):

    outcome = results.get("position_outcome", {})

    status = outcome.get("status")

    st.subheader("Committee Outcome")

    assignments = outcome.get(
        "assigned_positions", []
    )

    # Include every position, even when calculation stops early.
    unresolved = outcome.get("unresolved_position") or {}
    positions = {}
    records = results.get("position_vote_counts") or []
    for record in [*records, *assignments, unresolved]:
        if record.get("question_id"):
            positions.setdefault(record["question_id"], record)
    assigned = {item["question_id"]: item for item in assignments}
    # Match grouped positions by their consecutive priority range.
    group_by_priority = {}
    for group in results.get("combined_position_vote_counts") or []:
        start = group["group_priority"]
        for priority in range(start, start + group["seat_count"]):
            group_by_priority[priority] = group["group_name"]
    zero_votes = (
        bool(records)
        and all(record.get("vote_count") == 0 for record in records)
        and not assignments
    )
    if zero_votes:
        st.info("No votes were cast. No candidates have been elected.")

    if zero_votes:
        pass

    elif status == "completed":

        st.success(
            "All committee positions have been assigned."
        )

    elif status == "tie_detected":

        st.warning(
            "A tie must be resolved before "
            "the remaining positions can be assigned."
        )

    else:

        st.warning(
            "The committee outcome requires review."
        )

    for position in sorted(
        positions.values(),
        key=lambda item: item.get("position_priority") or 999999
    ):
        question_id = position["question_id"]
        assignment = assigned.get(question_id)
        group_name = group_by_priority.get(position.get("position_priority"))
        if not assignment:
            with st.container(border=True):
                st.caption(position.get("position_name", "Position"))
                if group_name:
                    st.caption(f"Combined group: {group_name}")
                if zero_votes:
                    st.write("No winner")
                elif question_id == unresolved.get("question_id"):
                    st.warning("Unresolved — review required")
                else:
                    st.info("Pending assignment")
            continue

        winner = assignment.get("winner", {})

        with st.container(border=True):

            st.caption(
                assignment.get("position_name")
            )

            st.markdown(
                f"### {candidate_label(winner)}"
            )

            col1, col2 = st.columns(2)

            if group_name:
                st.caption(f"Combined group: {group_name}")

            col1.metric(
                "Combined Votes" if group_name else "Votes",
                winner.get("vote_count", 0)
            )

            percentage = winner.get(
                "vote_percentage"
            )

            col2.metric(
                "Group Vote Percentage" if group_name else "Vote Percentage",
                f"{percentage}%"
                if percentage is not None else "N/A"
            )

            if winner.get("gender"):

                st.caption(
                    format_label(winner["gender"])
                )

            decision = assignment.get(
                "official_decision"
            )

            if decision:

                st.info(
                    "Assigned through an official "
                    "tie-resolution decision."
                )

                if decision.get("reason"):

                    st.write(decision["reason"])

            excluded = assignment.get(
                "excluded_candidates", []
            )

            if excluded:

                with st.expander(
                    "Excluded Candidates"
                ):

                    show_candidate_table(excluded)

    if not positions:

        st.info("No position information available.")

    show_committee_composition(outcome)

    unresolved = outcome.get(
        "unresolved_position"
    ) or {}

    if unresolved and not zero_votes:

        st.markdown("**Unresolved Position**")

        st.write(
            unresolved.get("position_name", "")
        )

        if unresolved.get("reason"):

            st.warning(unresolved["reason"])

        tied = unresolved.get(
            "tied_candidates", []
        )

        if tied:

            st.markdown("**Tied Candidates**")

            show_candidate_table(tied)

        excluded = unresolved.get(
            "excluded_candidates", []
        )

        if excluded:

            with st.expander(
                "Excluded Candidates"
            ):

                show_candidate_table(excluded)


# Display committee gender composition
def show_committee_composition(outcome):

    quotas = outcome.get("gender_quotas", {})
    counts = outcome.get("gender_counts", {})

    if not quotas and not counts:
        return

    st.markdown("**Committee Composition**")

    genders = sorted(
        set(quotas) | set(counts)
    )

    rows = []

    for gender in genders:

        rows.append({
            "Gender": format_label(gender),
            "Assigned": counts.get(gender, 0),
            "Required": quotas.get(gender)
        })

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        use_container_width=True
    )


# Display detailed statistics and outcomes
def show_result_statistics(results):

    if results.get("position_based_election"):

        show_position_outcome(results)

        st.divider()

        show_combined_position_vote_counts(results)

        st.subheader("Detailed Voting Results — Individual Positions")

        show_position_vote_counts(results)

    else:

        questions = results.get("questions", [])

        if not questions:

            st.info("No question results available.")

        for question in questions:

            show_question_statistics(question)

            show_question_outcome(question)

            show_question_positions(question)

            st.divider()


# Main election results dashboard
def show_election_results(election):

    st.subheader("Election Results")

    if election.get("effective_status") != "finished":

        st.info(
            "Detailed election results will become "
            "available after voting ends."
        )

        return

    run_id = election["id"]

    try:

        results = get_election_results(run_id)

        if not isinstance(results, dict):

            st.error(
                "Invalid election results response."
            )

            return

        show_result_participation(run_id)

        st.divider()

        st.caption(
            "Calculated outcomes are not necessarily "
            "finalized or published results."
        )

        show_result_statistics(results)

    except Exception:

        st.error(
            "Unable to retrieve election results. "
            "Please try again."
        )

# Independent statistics for finished position elections.
def get_position_voting_statistics(run_id):
    return election_rpc(
        "get_position_voting_statistics", {"p_run_id": run_id}
    )


def position_result_rows(results):
    positions = {}
    groups = {}
    for row in results.get("position_vote_counts") or []:
        positions.setdefault(row["question_id"], []).append(row)
    for row in results.get("combined_position_vote_counts") or []:
        groups.setdefault(row["group_id"], []).append(row)
    ordered = sorted(positions.values(), key=lambda r: r[0]["position_priority"])
    for rows in ordered:
        position = rows[0]
        priority = position["position_priority"]
        group = next((g for g in groups.values()
                      if g[0]["group_priority"] <= priority <
                      g[0]["group_priority"] + g[0]["seat_count"]), None)
        ranked = group if group is not None else rows
        display = []
        for row in sorted(ranked, key=lambda r: (r["candidate_rank"], r["candidate_name"], r["candidate_id"])):
            votes = str(row["vote_count"])
            if group is not None:
                members = [p for p in ordered if group[0]["group_priority"] <= p[0]["position_priority"] < group[0]["group_priority"] + group[0]["seat_count"]]
                counts = [next((r["vote_count"] for r in p if r["candidate_id"] == row["candidate_id"]), 0) for p in members]
                votes += " (" + "+".join(map(str, counts)) + ")"
            display.append({"Candidate ID": row["candidate_id"], "Candidate": candidate_label(row), "Votes": votes, "Vote %": row["vote_percentage"], "Rank": row["candidate_rank"]})
        yield position, display


def show_voting_outcome(results, official=None, key_prefix="voting"):
    from modules.result_publication import safe_csv_value
    import csv
    import io

    official = official or {}
    outcome = official.get("position_outcome") or {}
    assignments = {a["question_id"]: a for a in outcome.get("assigned_positions", [])}
    for position, rows in position_result_rows(results):
        assignment = assignments.get(position["question_id"], {})
        review = assignment or (outcome.get("unresolved_position") or {})
        if review.get("question_id") != position["question_id"]:
            review = {}
        excluded = {r["candidate_id"]: r.get("reason", "Excluded") for r in review.get("excluded_candidates", [])}
        with st.container(border=True):
            st.subheader(position["position_name"])
            top = [{**{k: v for k, v in r.items() if k != "Candidate ID"}, "Review": excluded.get(r["Candidate ID"], "")} for r in rows if r["Rank"] <= 3]
            st.dataframe(pd.DataFrame(top), hide_index=True, use_container_width=True)
            winner = assignment.get("winner")
            if winner:
                label = "Official winner" if official.get("calculation_status") == "finalized" else "Probable winner"
                winner_row = next((r for r in rows if r["Candidate ID"] == winner.get("candidate_id")), None)
                st.write(f"**{label}:** {candidate_label(winner)}")
                if winner_row:
                    st.write(f"Votes: {winner_row['Votes']} | {winner_row['Vote %']}%")
                st.caption("Based on the recorded authority decision." if assignment.get("official_decision") else "Based on configured position priority and eligibility rules.")
            else:
                st.caption("Committee assignment pending review.")
    with st.container(border=True):
        st.subheader("Complete Voting Statistics")
        raw = results.get("position_vote_counts") or []
        combined = results.get("combined_position_vote_counts") or []
        candidates = {}
        for row in raw:
            item = candidates.setdefault(row["candidate_id"], {"Candidate": candidate_label(row)})
            item[row["position_name"] + " votes"] = row["vote_count"]
            item[row["position_name"] + " %"] = row["vote_percentage"]
        for row in combined:
            item = candidates.setdefault(row["candidate_id"], {"Candidate": candidate_label(row)})
            item[row["group_name"] + " combined votes"] = row["vote_count"]
            item[row["group_name"] + " combined %"] = row["vote_percentage"]
        frame = pd.DataFrame(candidates.values()).fillna("")
        st.dataframe(frame, hide_index=True, use_container_width=True)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([safe_csv_value(c) for c in frame.columns])
        for row in frame.itertuples(index=False, name=None):
            writer.writerow([safe_csv_value(v) for v in row])
        st.download_button("Download Voting Statistics (CSV)", output.getvalue().encode("utf-8-sig"), file_name=f"voting_statistics_{results.get('run_id', 'election')}.csv", mime="text/csv", key=f"{key_prefix}_raw_statistics_{results.get('run_id')}")
        st.caption("Raw voting statistics are independent of committee decisions.")


# Show official committee members only after finalization.
def show_committee_outcome(results):
    if results.get("calculation_status") != "finalized":
        st.info("Committee Outcome is available after finalization.")
        return
    if not results.get("position_based_election"):
        for question in results.get("questions", []):
            show_question_outcome(question)
            show_question_positions(question)
        return
    outcome = results.get("position_outcome") or {}
    assignments = {a["question_id"]: a for a in outcome.get("assigned_positions", [])}
    if outcome.get("status") != "completed" or not assignments:
        st.warning("Official committee assignments are unavailable.")
        return
    for position, rows in position_result_rows(results):
        assignment = assignments.get(position["question_id"], {})
        winner = assignment.get("winner") or {}
        with st.container(border=True):
            st.caption(position["position_name"])
            st.subheader(candidate_label(winner))
            row = next((r for r in rows if r["Candidate ID"] == winner.get("candidate_id")), None)
            if row:
                left, right = st.columns(2)
                left.metric("Votes", row["Votes"])
                right.metric("Vote Percentage", f"{row['Vote %']}%")
            else:
                st.warning("Vote statistics unavailable for this assignment.")
            if assignment.get("official_decision"):
                st.caption("Assigned through a recorded authority decision.")
    show_committee_composition(outcome)
