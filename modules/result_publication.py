import csv
import io
import json
import streamlit as st

from modules.result_controls import execute_result_action


# Protect CSV cells against spreadsheet formulas
def safe_csv_value(value):

    if value is None:
        return ""

    if isinstance(value, (dict, list)):

        value = json.dumps(
            value,
            ensure_ascii=False
        )

    if isinstance(value, str):

        if value.lstrip().startswith(
            ("=", "+", "-", "@")
        ) or value.startswith(("\t", "\r", "\n")):

            return "'" + value

    return value


# Display combined votes using the same position breakdown as the results page.
def combined_vote_breakdown(results, record):
    start = record.get("group_priority")
    seats = record.get("seat_count")
    if start is None or not seats:
        return ""
    rows = sorted(
        (r for r in results.get("position_vote_counts", [])
         if r.get("candidate_id") == record.get("candidate_id")
         and r.get("position_priority") is not None
         and start <= r["position_priority"] < start + seats),
        key=lambda r: r["position_priority"]
    )
    if len(rows) != seats:
        return ""
    return "+".join(str(r["vote_count"]) for r in rows)


def assignment_vote_display(results, assignment):
    winner = assignment.get("winner") or {}
    priority = assignment.get("position_priority")
    for record in results.get("combined_position_vote_counts") or []:
        start = record.get("group_priority")
        if (priority is not None and start is not None
            and start <= priority < start + record.get("seat_count", 0)
            and record.get("candidate_id") == winner.get("candidate_id")):
            breakdown = combined_vote_breakdown(results, record)
            if breakdown:
                return f"{record['vote_count']} ({breakdown})"
            return record.get("vote_count")
    return winner.get("vote_count")


# Create downloadable result report
def create_results_csv(results):

    output = io.StringIO()

    writer = csv.writer(output)

    def write_row(values):

        writer.writerow([
            safe_csv_value(value)
            for value in values
        ])

    # Election information
    write_row(["DEVOTRIQ - Election Results"])

    write_row([])

    write_row([
        "Organization",
        results.get("organization")
    ])

    write_row([
        "Election",
        results.get("election_title")
    ])

    write_row([
        "Run Number",
        results.get("run_number")
    ])

    write_row([
        "Result Status",
        results.get("calculation_status")
    ])

    write_row([
        "Eligible Voters",
        results.get("eligible_voters")
    ])

    write_row([
        "Votes Cast",
        results.get("votes_cast")
    ])

    write_row([
        "Turnout (%)",
        results.get("turnout_percentage")
    ])

    write_row([
        "Voting Started",
        results.get("starts_at")
    ])

    write_row([
        "Voting Ended",
        results.get("ends_at")
    ])

    write_row([
        "Timezone",
        results.get("timezone")
    ])

    if results.get("finalized_at"):

        write_row([
            "Finalized At",
            results["finalized_at"]
        ])

    if results.get("published_at"):

        write_row([
            "Published At",
            results["published_at"]
        ])

    write_row([])

    # Position-based election results
    if results.get("position_based_election"):

        outcome = results.get(
            "position_outcome"
        ) or {}

        assignments = outcome.get(
            "assigned_positions",
            results.get("assigned_positions", [])
        )

        combined = results.get("combined_position_vote_counts") or []

        write_row(["COMMITTEE ASSIGNMENTS"])

        write_row([
            "Position",
            "Elected Candidate",
            "Gender",
            "Votes",
            "Vote Percentage",
            "Counting Basis"
        ])

        for assignment in assignments if results.get("calculation_status") == "finalized" else []:

            winner = assignment.get("winner") or {}

            write_row([
                assignment.get("position_name"),
                winner.get("candidate_name"),
                winner.get("gender"),
                assignment_vote_display(results, assignment),
                winner.get("vote_percentage"),
                "Combined group" if combined and any(
                    record.get("candidate_id") == winner.get("candidate_id")
                    and record.get("group_priority") is not None
                    and assignment.get("position_priority") is not None
                    and record["group_priority"] <= assignment["position_priority"]
                    < record["group_priority"] + record.get("seat_count", 0)
                    for record in combined
                ) else "Individual position"
            ])

        write_row([])

        write_row(["POSITION-WISE VOTE COUNTS"])

        write_row([
            "Position",
            "Candidate",
            "Gender",
            "Votes",
            "Vote Percentage",
            "Rank"
        ])

        for record in results.get(
            "position_vote_counts", []
        ):

            write_row([
                record.get("position_name"),
                record.get("candidate_name"),
                record.get("gender"),
                record.get("vote_count"),
                record.get("vote_percentage"),
                record.get("candidate_rank")
            ])

        write_row([])

        # Combined statistics are taken from the official snapshot.
        if combined:
            write_row(["COMBINED POSITION VOTE COUNTS"])
            write_row([
                "Group", "Seats", "Candidate", "Gender",
                "Combined Votes", "Position Vote Breakdown", "Total Group Votes",
                "Share of Combined Votes (%)", "Rank"
            ])
            for record in combined:
                write_row([
                    record.get("group_name"),
                    record.get("seat_count"),
                    record.get("candidate_name"),
                    record.get("gender"),
                    record.get("vote_count"),
                    combined_vote_breakdown(results, record),
                    record.get("total_group_votes"),
                    record.get("vote_percentage"),
                    record.get("candidate_rank")
                ])
            write_row([])

        quotas = outcome.get(
            "gender_quotas",
            results.get("gender_quotas", {})
        )

        counts = outcome.get(
            "gender_counts",
            results.get("gender_counts", {})
        )

        write_row(["COMMITTEE COMPOSITION"])

        write_row([
            "Gender",
            "Required",
            "Assigned"
        ])

        for gender in sorted(
            set(quotas) | set(counts)
        ):

            write_row([
                gender,
                quotas.get(gender),
                counts.get(gender, 0)
            ])

    # Ordinary election results
    else:

        for question in results.get("questions", []):

            write_row([
                "Question",
                question.get("question")
            ])

            write_row([
                "Voting Method",
                question.get("voting_method")
            ])

            statistics = question.get(
                "statistics"
            ) or {}

            write_row([
                "Answered",
                statistics.get("answered_count")
            ])

            write_row([
                "Abstained",
                statistics.get("abstained_count")
            ])

            write_row([
                "Unanswered",
                statistics.get("unanswered_count")
            ])

            write_row([])

            write_row([
                "Option",
                "Gender",
                "Votes",
                "Vote Percentage",
                "Points",
                "First Preferences",
                "Average Rank",
                "Average Rating",
                "Score",
                "Rank"
            ])

            for option in statistics.get(
                "options", []
            ):

                write_row([
                    option.get("option_text"),
                    option.get("gender"),
                    option.get("vote_count"),
                    option.get("vote_percentage"),
                    option.get("total_points"),
                    option.get("first_preference_votes"),
                    option.get("average_preference_rank"),
                    option.get("average_rating"),
                    option.get("result_score"),
                    option.get("result_rank")
                ])

            write_row([])

            outcome = question.get("outcome") or {}

            resolution = question.get(
                "official_resolution"
            ) or {}

            outcome = resolution.get(
                "outcome", outcome
            )

            write_row([
                "Outcome Status",
                outcome.get("status")
            ])

            if outcome.get("approval_percentage") is not None:

                write_row([
                    "Approval Percentage",
                    outcome["approval_percentage"]
                ])

            winners = outcome.get("winners", [])

            if winners:

                write_row(["OFFICIAL WINNERS"])

                write_row([
                    "Winner",
                    "Gender",
                    "Votes",
                    "Score"
                ])

                for winner in winners:

                    write_row([
                        winner.get("option_text"),
                        winner.get("gender"),
                        winner.get("vote_count"),
                        winner.get("result_score")
                    ])

            positions = question.get(
                "position_results"
            ) or {}

            assignments = positions.get(
                "assignments", []
            )

            if assignments:

                write_row([])

                write_row([
                    "POSITION ASSIGNMENTS"
                ])

                write_row([
                    "Position",
                    "Candidate"
                ])

                for assignment in assignments:

                    for candidate in assignment.get(
                        "candidates", []
                    ):

                        write_row([
                            assignment.get("position_name"),
                            candidate.get("option_text")
                        ])

            write_row([])

    return output.getvalue().encode("utf-8-sig")


# Generate a safe report filename
def get_results_filename(results):

    title = results.get(
        "election_title"
    ) or "Election"

    title = "".join(
        character
        if character.isalnum() else "_"
        for character in title
    )

    title = title.strip("_")[:100]

    run_number = results.get("run_number", 1)

    return f"{title}_Run_{run_number}_Results.csv"


# Display result download button
def show_results_download(results, key_prefix):

    if results.get("calculation_status") != "finalized":

        st.info(
            "The official results report will be "
            "available after finalization."
        )

        return

    st.download_button(
        label="Download Official Results (CSV)",
        data=create_results_csv(results),
        file_name=get_results_filename(results),
        mime="text/csv",
        key=f"{key_prefix}_download",
        on_click="ignore",
        use_container_width=True
    )


# Publish finalized results
def show_publish_controls(election):

    run_id = election["id"]

    if election.get("is_public"):

        st.info(
            "Published results will become available "
            "to everyone through the Voter Portal."
        )

    else:

        st.info(
            "This is a private election. Published "
            "results remain restricted to authorized "
            "administrators."
        )

    confirmed = st.checkbox(
        "I approve the publication of official results.",
        key=f"publish_confirm_{run_id}"
    )

    if st.button(
        "Publish Election Results",
        disabled=not confirmed,
        key=f"publish_results_{run_id}",
        use_container_width=True
    ):

        execute_result_action(
            "publish_election_results",
            {"p_run_id": run_id},
            "Official election results published."
        )


# Withdraw published results
def show_unpublish_controls(election):

    run_id = election["id"]

    st.warning(
        "Unpublishing removes public access but "
        "preserves the finalized official results. "
        "Previously downloaded copies cannot be recalled."
    )

    reason = st.text_area(
        "Reason for Unpublishing",
        key=f"unpublish_reason_{run_id}"
    )

    confirmed = st.checkbox(
        "I confirm the withdrawal of published results.",
        key=f"unpublish_confirm_{run_id}"
    )

    if st.button(
        "Unpublish Election Results",
        disabled=not (
            confirmed and reason.strip()
        ),
        key=f"unpublish_results_{run_id}",
        use_container_width=True
    ):

        execute_result_action(
            "unpublish_election_results",
            {
                "p_run_id": run_id,
                "p_reason": reason.strip()
            },
            "Election results unpublished."
        )


# Main publication interface
def show_result_publication(election, results):

    if election.get("effective_status") != "finished":
        return

    run_id = election["id"]

    st.divider()

    st.subheader("Result Publication")

    if not results or results.get("calculation_status") != "finalized":

        st.info(
            "Finalize the official results "
            "before publication."
        )

        return

    if election.get("published"):

        st.success("Official Results Published")

        if election.get("published_at"):

            from datetime import datetime
            from zoneinfo import ZoneInfo

            value = election["published_at"]
            try:
                value = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(ZoneInfo(results.get("timezone") or "UTC")).strftime("%d %B %Y, %H:%M %Z")
            except (ValueError, TypeError, KeyError, AttributeError):
                pass
            st.caption(f"Published at: {value}")

        if election.get("is_public"):

            st.caption(
                "Visibility: Public"
            )

        else:

            st.caption(
                "Visibility: Private"
            )

        show_unpublish_controls(election)

    else:

        st.info("Official Results Not Published")

        show_publish_controls(election)

    st.divider()

    st.subheader("Download Results")

    show_results_download(
        results,
        f"admin_results_{run_id}"
    )