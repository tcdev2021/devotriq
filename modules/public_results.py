import streamlit as st

from datetime import datetime
from zoneinfo import ZoneInfo

from modules.database import get_supabase_client
from modules.results import (
    show_result_statistics,
    show_voting_outcome,
    show_committee_outcome,
)
from modules.result_publication import show_results_download


# Execute public result requests.
def public_result_rpc(function_name, parameters=None):
    allowed_functions = {
        "get_published_elections",
        "get_public_election_results",
    }
    if function_name not in allowed_functions:
        raise ValueError("Invalid public function.")
    client = get_supabase_client()
    return client.rpc(function_name, parameters or {}).execute().data


def get_published_elections():
    return public_result_rpc("get_published_elections") or []


def get_public_election_results(run_id):
    return public_result_rpc(
        "get_public_election_results", {"p_run_id": run_id}
    )


def format_public_date(value, timezone="UTC"):
    if not value:
        return "Not available"
    try:
        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return date.astimezone(ZoneInfo(timezone or "UTC")).strftime(
            "%d %B %Y, %H:%M %Z"
        )
    except (ValueError, TypeError, KeyError):
        return str(value)


# Select a published election.
def select_published_election(elections):
    organizations = sorted({e["organization_name"] for e in elections})
    organization = st.selectbox(
        "Select Organization", organizations, index=None,
        placeholder="Choose an organization", key="public_results_organization"
    )
    if not organization:
        return None
    election_map = {
        e["run_id"]: e for e in elections
        if e["organization_name"] == organization
    }

    def election_label(run_id):
        election = election_map[run_id]
        return f"{election['election_title']} | Run {election['run_number']}"

    run_id = st.selectbox(
        "Select Election", list(election_map), index=None,
        format_func=election_label, placeholder="Choose a published election",
        key=f"public_results_election_{organization}"
    )
    return election_map.get(run_id)


def show_public_result_information(results, election):
    st.divider()
    st.caption(election["organization_name"])
    st.header(election["election_title"])
    st.success("Official Results Published")
    st.caption(f"Election Run: {election['run_number']}")
    timezone = results.get("timezone") or "UTC"
    for label, field in (
        ("Voting Started", "starts_at"),
        ("Voting Ended", "ends_at"),
        ("Results Published", "published_at"),
    ):
        st.write(f"**{label}:**", format_public_date(results.get(field), timezone))
    st.caption(f"Timezone: {timezone}")


def show_public_participation(results):
    eligible = results.get("eligible_voters")
    votes = results.get("votes_cast")
    turnout = results.get("turnout_percentage")
    if turnout is None and eligible and votes is not None:
        turnout = votes / eligible * 100
    col1, col2, col3 = st.columns(3)
    col1.metric("Eligible Voters", eligible if eligible is not None else "N/A")
    col2.metric("Votes Cast", votes if votes is not None else "N/A")
    col3.metric("Turnout", f"{float(turnout):.1f}%" if turnout is not None else "N/A")
    if eligible and votes is not None:
        st.progress(max(0.0, min(votes / eligible, 1.0)))


# Adapt the published snapshot for the shared result displays.
def prepare_public_results(results, election):
    report = dict(results)
    report["organization"] = election["organization_name"]
    report["election_title"] = election["election_title"]
    report["run_number"] = election["run_number"]
    if report.get("position_based_election"):
        assignments = []
        for assignment in report.get("assigned_positions", []):
            item = dict(assignment)
            if item.get("tie_resolved"):
                item["official_decision"] = {"decision_type": "candidate"}
            assignments.append(item)
        report["position_outcome"] = {
            "status": report.get("position_assignment_status"),
            "assigned_positions": assignments,
            "gender_quotas": report.get("gender_quotas", {}),
            "gender_counts": report.get("gender_counts", {}),
        }
    return report


def show_public_election_results(election):
    run_id = election["run_id"]
    results = get_public_election_results(run_id)
    if not isinstance(results, dict):
        st.warning("Published results are unavailable.")
        return
    if (
        results.get("run_id") != run_id
        or results.get("published") is not True
        or results.get("calculation_status") != "finalized"
    ):
        st.warning("Official published results are unavailable.")
        return
    report = prepare_public_results(results, election)
    show_public_result_information(report, election)
    show_public_participation(report)
    st.divider()

    if report.get("position_based_election"):
        section = st.selectbox(
            "Select Results Section", ["Voting Outcome", "Committee Outcome"],
            key=f"public_result_section_{run_id}"
        )
        if section == "Voting Outcome":
            show_voting_outcome(report, report, key_prefix="public_voting")
        else:
            show_committee_outcome(report)
    else:
        show_result_statistics(report)

    st.divider()
    st.subheader("Download Official Results")
    show_results_download(report, f"public_results_{run_id}")
    st.caption(
        "These official results have been finalized and published "
        "by the election administration."
    )


# Main public results portal.
def show_public_results():
    st.header("Election Results")
    st.caption("View officially published election results from participating organizations.")
    st.button("Refresh Results", key="refresh_public_results")
    try:
        elections = get_published_elections()
        if not elections:
            st.info("No published election results are currently available.")
            return
        election = select_published_election(elections)
        if election:
            show_public_election_results(election)
    except Exception:
        st.warning(
            "Unable to retrieve published results. The results may have been "
            "unpublished or the service may be temporarily unavailable."
        )
