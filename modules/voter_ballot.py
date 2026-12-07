
from collections import Counter
import streamlit as st


# Normalize gender values
def normalize_gender(value):
    return str(value or "").strip().lower()


# Format option labels
def option_label(option):
    name = option["option_text"]
    gender = option.get("gender")

    if gender:
        return f"{name} - {gender.title()}"

    return name


# Build an option answer
def build_option_answer(
    option_id,
    points=1,
    preference_rank=None,
    rating=None
):
    return {
        "option_id": option_id,
        "points": points,
        "preference_rank": preference_rank,
        "rating": rating
    }


# Determine selection limits
def get_selection_limits(question):
    method = question["voting_method"]
    rules = question.get("rules") or {}
    count = len(question["options"])

    if method in (
        "single_choice",
        "yes_no",
        "yes_no_abstain"
    ):
        return 1, 1

    default_minimum = 0 if method == "approval" else 1

    return (
        int(rules.get("min_selections", default_minimum)),
        int(rules.get("max_selections", count))
    )


# Display question instructions
def show_question_rules(question):
    rules = question.get("rules") or {}
    minimum, maximum = get_selection_limits(question)

    if minimum == maximum:
        st.caption(f"Select exactly {minimum} option(s).")
    else:
        st.caption(
            f"Select between {minimum} and {maximum} options."
        )

    if "point_distribution" in rules:
        points = ", ".join(
            str(value)
            for value in rules["point_distribution"]
        )
        st.caption(f"Required point distribution: {points}")

    if "total_points" in rules:
        st.caption(
            f"Total points available: {rules['total_points']}"
        )

    for gender, count in rules.get(
        "gender_requirements", {}
    ).items():
        st.caption(
            f"Select exactly {count} {gender} candidate(s)."
        )


def ordered_options(question):
    return sorted(question.get("options", []), key=lambda o: (o.get("display_order") or 0, o["option_id"]))


def ordered_questions(ballot):
    priorities = {p["question_id"]: p["position_priority"] for p in (ballot.get("position_settings") or {}).get("positions", [])}
    return sorted(ballot.get("questions", []), key=lambda q: (priorities.get(q["question_id"], q["display_order"]), q["question_id"]))


# Render an individual ballot question
def render_question(question, run_id, excluded_options=()):
    question_id = question["question_id"]
    method = question["voting_method"]
    rules = question.get("rules") or {}

    key = f"voter_private_answer_{run_id}_{question_id}"

    options = {
        option["option_id"]: option
        for option in ordered_options(question)
    }

    st.subheader(question["question"])

    if question.get("description"):
        st.text(question["description"])

    st.caption(
        "Required" if question["is_required"] else "Optional"
    )

    show_question_rules(question)

    if not question["is_required"]:
        skip = st.checkbox(
            "Skip this question",
            key=f"{key}_skip"
        )

        if skip:
            return None

    if rules.get("allow_abstention"):
        abstained = st.checkbox(
            "Abstain from this question",
            key=f"{key}_abstain"
        )

        if abstained:
            return {
                "question_id": question_id,
                "is_abstained": True,
                "options": []
            }

    answers = []

    # Single-choice methods
    if method in (
        "single_choice",
        "yes_no",
        "yes_no_abstain"
    ):
        selected = st.selectbox(
            "Select one option",
            options=[value for value in options if value not in excluded_options],
            placeholder="Select a candidate",
            format_func=lambda value: option_label(
                options[value]
            ),
            index=None,
            key=f"{key}_single"
        )

        if selected:
            answers.append(
                build_option_answer(selected)
            )

    # Multiple-choice and approval methods
    elif method in ("multiple_choice", "approval"):
        selected = st.multiselect(
            "Select your options",
            options=list(options),
            format_func=lambda value: option_label(
                options[value]
            ),
            key=f"{key}_multiple"
        )

        answers = [
            build_option_answer(value)
            for value in selected
        ]

    # Ranked voting
    elif method == "ranked":
        selected = st.multiselect(
            "Select candidates in preference order",
            options=list(options),
            format_func=lambda value: option_label(
                options[value]
            ),
            key=f"{key}_ranked"
        )

        for rank, option_id in enumerate(
            selected, start=1
        ):
            st.write(
                f"{rank}. {option_label(options[option_id])}"
            )

            answers.append(
                build_option_answer(
                    option_id,
                    preference_rank=rank
                )
            )

    # Point allocation methods
    elif method in ("weighted", "cumulative", "custom"):
        selected = st.multiselect(
            "Select candidates",
            options=list(options),
            format_func=lambda value: option_label(
                options[value]
            ),
            key=f"{key}_points_selection"
        )

        distribution = rules.get("point_distribution")
        total_budget = rules.get("total_points")

        minimum_points = int(
            rules.get("min_points_per_option", 0)
        )

        maximum_points = rules.get("max_points_per_option")

        if maximum_points is None:
            if distribution:
                maximum_points = max(distribution)
            elif total_budget is not None:
                maximum_points = total_budget
            else:
                maximum_points = 100

        for option_id in selected:
            name = option_label(options[option_id])

            if distribution:
                points = st.selectbox(
                    f"Points for {name}",
                    options=sorted(set(distribution)),
                    index=None,
                    key=f"{key}_points_{option_id}"
                )
            else:
                points = st.number_input(
                    f"Points for {name}",
                    min_value=minimum_points,
                    max_value=int(maximum_points),
                    value=minimum_points,
                    step=1,
                    key=f"{key}_points_{option_id}"
                )

            answers.append(
                build_option_answer(
                    option_id,
                    points=points
                )
            )

        allocated = sum(
            answer["points"] or 0
            for answer in answers
        )

        st.caption(f"Allocated points: {allocated}")

        if total_budget is not None:
            st.caption(
                f"Remaining points: {total_budget - allocated}"
            )

    # Rating method
    elif method == "rating":
        minimum_rating = int(
            rules.get("min_rating", 1)
        )

        maximum_rating = int(
            rules.get("max_rating", 5)
        )

        if rules.get("rate_all_options"):
            selected = list(options)
        else:
            selected = st.multiselect(
                "Select options to rate",
                options=list(options),
                format_func=lambda value: option_label(
                    options[value]
                ),
                key=f"{key}_rating_selection"
            )

        for option_id in selected:
            rating = st.selectbox(
                f"Rating for {option_label(options[option_id])}",
                options=list(
                    range(minimum_rating, maximum_rating + 1)
                ),
                index=None,
                key=f"{key}_rating_{option_id}"
            )

            answers.append(
                build_option_answer(
                    option_id,
                    rating=rating
                )
            )

    else:
        st.error("Unsupported voting method.")
        return None

    return {
        "question_id": question_id,
        "is_abstained": False,
        "options": answers
    }


# Validate an individual answer
def validate_question_answer(question, answer):
    errors = []

    name = question["question"]
    rules = question.get("rules") or {}
    method = question["voting_method"]

    if answer is None:
        if question["is_required"]:
            errors.append(f"{name}: an answer is required.")

        return errors

    selected = answer["options"]

    if answer["is_abstained"]:
        if not rules.get("allow_abstention") or selected:
            errors.append(f"{name}: invalid abstention.")

        return errors

    minimum, maximum = get_selection_limits(question)

    if not minimum <= len(selected) <= maximum:
        errors.append(
            f"{name}: select between "
            f"{minimum} and {maximum} options."
        )

    option_map = {
        option["option_id"]: option
        for option in question["options"]
    }

    selected_ids = [
        option["option_id"]
        for option in selected
    ]

    if len(selected_ids) != len(set(selected_ids)):
        errors.append(f"{name}: duplicate selections.")

    if any(value not in option_map for value in selected_ids):
        errors.append(f"{name}: invalid option selected.")
        return errors

    # Validate gender requirements
    gender_counts = Counter(
        normalize_gender(option_map[value].get("gender"))
        for value in selected_ids
    )

    for gender, count in rules.get(
        "gender_requirements", {}
    ).items():
        if gender_counts[normalize_gender(gender)] != int(count):
            errors.append(
                f"{name}: select exactly {count} "
                f"{gender} candidate(s)."
            )

    # Validate point allocation
    if method in ("weighted", "cumulative", "custom"):
        points = [
            option["points"]
            for option in selected
        ]

        if any(value is None for value in points):
            errors.append(
                f"{name}: allocate points to every selection."
            )
            return errors

        distribution = rules.get("point_distribution")

        if distribution is not None:
            if sorted(points) != sorted(distribution):
                errors.append(
                    f"{name}: incorrect point distribution."
                )

        if "total_points" in rules:
            if sum(points) != int(rules["total_points"]):
                errors.append(
                    f"{name}: incorrect total points."
                )

        minimum_points = int(
            rules.get("min_points_per_option", 0)
        )

        maximum_points = rules.get("max_points_per_option")

        if any(value < minimum_points for value in points):
            errors.append(
                f"{name}: minimum points not satisfied."
            )

        if maximum_points is not None:
            if any(value > maximum_points for value in points):
                errors.append(
                    f"{name}: maximum points exceeded."
                )

        if distribution is None and "total_points" not in rules:
            errors.append(
                f"{name}: missing point allocation rules."
            )

    # Validate ratings
    if method == "rating":
        minimum_rating = int(
            rules.get("min_rating", 1)
        )

        maximum_rating = int(
            rules.get("max_rating", 5)
        )

        for option in selected:
            rating = option["rating"]

            if rating is None or not (
                minimum_rating <= rating <= maximum_rating
            ):
                errors.append(
                    f"{name}: provide a valid rating "
                    "for every selection."
                )
                break

        if rules.get("rate_all_options"):
            if len(selected) != len(option_map):
                errors.append(
                    f"{name}: rate every available option."
                )

    return errors


# Validate position-based voting
def validate_position_answers(ballot, answers):
    errors = []

    if not ballot.get("position_based_election"):
        return errors

    settings = ballot["position_settings"]
    positions = settings["positions"]

    answer_map = {
        answer["question_id"]: answer
        for answer in answers
    }

    selected_candidates = []
    gender_counts = Counter()

    for position in positions:
        question_id = position["question_id"]
        answer = answer_map.get(question_id)

        if (
            not answer
            or answer["is_abstained"]
            or len(answer["options"]) != 1
        ):
            errors.append(
                f"Select one candidate for "
                f"{position['position_name']}."
            )
            continue

        option_id = answer["options"][0]["option_id"]

        candidate_map = {
            candidate["option_id"]: candidate
            for candidate in position["candidates"]
        }

        candidate = candidate_map.get(option_id)

        if not candidate:
            errors.append(
                f"Invalid candidate for "
                f"{position['position_name']}."
            )
            continue

        selected_candidates.append(
            candidate["candidate_id"]
        )

        gender_counts[
            normalize_gender(candidate.get("gender"))
        ] += 1

    if settings.get("unique_ballot_candidates"):
        if len(selected_candidates) != len(
            set(selected_candidates)
        ):
            errors.append(
                "The same candidate cannot be selected "
                "for multiple positions."
            )

    if settings.get("enforce_ballot_gender_quota"):
        for gender, required in settings.get(
            "gender_quotas", {}
        ).items():
            actual = gender_counts[normalize_gender(gender)]

            if actual != int(required):
                errors.append(
                    f"Select exactly {required} "
                    f"{gender} candidates. "
                    f"Currently selected: {actual}."
                )

    return errors


# Display position-based voting instructions
def show_position_instructions(ballot):
    if not ballot.get("position_based_election"):
        return

    settings = ballot["position_settings"]

    st.subheader("Committee Voting Rules")

    st.write(
        f"Total positions: {len(settings['positions'])}"
    )

    if settings.get("unique_ballot_candidates"):
        st.info(
            "Select a different candidate for each position."
        )

    if settings.get("enforce_ballot_gender_quota"):
        for gender, count in settings.get(
            "gender_quotas", {}
        ).items():
            st.write(
                f"Required {gender} candidates: {count}"
            )


# Display current gender selections
def show_position_selection_summary(ballot, answers, errors):
    settings = ballot.get("position_settings") or {}
    positions = settings.get("positions", [])
    answer_map = {a["question_id"]: a for a in answers}
    counts = Counter()
    selected = 0
    for position in positions:
        answer = answer_map.get(position["question_id"], {})
        choices = answer.get("options", [])
        if len(choices) != 1:
            continue
        for candidate in position["candidates"]:
            if candidate["option_id"] == choices[0]["option_id"]:
                selected += 1
                counts[normalize_gender(candidate.get("gender"))] += 1
                break
    quotas = settings.get("gender_quotas", {}) if settings.get("enforce_ballot_gender_quota") else {}
    with st.container(border=True):
        st.markdown("**Selection summary**")
        columns = st.columns(1 + len(quotas))
        columns[0].metric("Selected", f"{selected}/{len(positions)}")
        for column, (gender, required) in zip(columns[1:], sorted(quotas.items(), key=lambda item: (item[0] != "male", item[0]))):
            column.metric(gender.title(), f"{counts[normalize_gender(gender)]}/{required}")
        if errors:
            st.error("Selection requirements not satisfied.")
            for error in dict.fromkeys(errors):
                st.text(error)
        else:
            st.success("All selection requirements satisfied.")


# Render the complete ballot
def show_dynamic_ballot(ballot):
    run_id = ballot["run_id"]

    questions = ordered_questions(ballot)

    answers = []
    errors = []

    if not questions:
        st.error("This election has no ballot questions.")
        return [], ["No ballot questions available."]

    st.header("Cast Your Vote")

    show_position_instructions(ballot)

    # Keep stable widget choices; reject duplicate candidates before review.
    for question in questions:
        with st.container(border=True):
            answer = render_question(question, run_id)

        if answer is not None:
            answers.append(answer)

        errors.extend(
            validate_question_answer(question, answer)
        )

    errors.extend(
        validate_position_answers(ballot, answers)
    )

    st.divider()

    if ballot.get("position_based_election"):
        show_position_selection_summary(ballot, answers, errors)
        return answers, errors

    if errors:
        st.warning(
            "Complete your ballot according to the voting rules."
        )

        for error in dict.fromkeys(errors):
            st.text(error)

    else:
        st.success(
            "Your ballot satisfies the voting requirements."
        )

    return answers, errors
