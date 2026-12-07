import streamlit as st

from modules.election import election_rpc


# Retrieve organization templates
def get_organization_templates(organization_id):

    return election_rpc(
        "get_election_templates",
        {
            "p_organization_id": organization_id
        }
    ) or []


# Retrieve platform templates
def get_platform_templates(organization_id):

    return election_rpc(
        "get_platform_election_templates",
        {
            "p_organization_id": organization_id
        }
    ) or []


# Display database errors
def show_template_error(error):

    st.error(
        getattr(error, "message", None)
        or "Unable to complete the template operation."
    )


# Save success message and refresh
def template_success(message):

    st.session_state.template_message = message

    st.rerun()


# Display success message
def show_template_message():

    message = st.session_state.pop(
        "template_message",
        None
    )

    if message:
        st.success(message)


# Display platform template information
def show_platform_template_details(template):

    settings = template.get("settings") or {}

    if template.get("description"):

        st.write(template["description"])

    col1, col2 = st.columns(2)

    col1.metric(
        "Ballot Questions",
        len(settings.get("questions") or [])
    )

    col2.metric(
        "Voting Method",
        settings.get(
            "voting_method", "custom"
        ).replace("_", " ").title()
    )

    if settings.get("position_based_election"):

        st.caption("Position-based election")

        position_settings = (
            settings.get("position_settings") or {}
        )

        quotas = position_settings.get(
            "gender_quotas", {}
        )

        if quotas:

            st.write("Gender Requirements")

            for gender, count in quotas.items():

                st.write(
                    f"{gender.title()}: {count}"
                )

    with st.expander("Template Configuration"):

        for question in settings.get("questions", []):

            st.markdown(
                f"**{question['question']}**"
            )

            st.caption(
                question["voting_method"]
                .replace("_", " ")
                .title()
            )

            if question.get("position_priority"):

                st.write(
                    "Position Priority:",
                    question["position_priority"]
                )


# Create election from a selected template
def show_create_from_template(
    organization_id,
    templates,
    platform=False
):

    if not templates:

        st.info("No templates available.")
        return

    source = "platform" if platform else "organization"

    name_key = (
        "template_name" if platform else "name"
    )

    template_map = {
        template["template_id"]: template
        for template in templates
    }

    selected_id = st.selectbox(
        "Select Template",
        list(template_map.keys()),
        format_func=lambda value: (
            template_map[value][name_key]
        ),
        key=f"select_template_{organization_id}_{source}"
    )

    selected = template_map[selected_id]

    if platform:

        show_platform_template_details(selected)

    else:

        if selected.get("description"):

            st.write(selected["description"])

        st.metric(
            "Ballot Questions",
            selected.get("question_count", 0)
        )

    with st.form(
        f"create_template_election_{organization_id}_{source}_{selected_id}"
    ):

        title = st.text_input(
            "Election Title *",
            value=selected[name_key]
        )

        description = st.text_area(
            "Election Description"
        )

        submitted = st.form_submit_button(
            "Create Election from Template",
            use_container_width=True
        )

    if submitted:

        if not title.strip():

            st.warning("Election title is required.")
            return

        parameters = {
            "p_template_id": selected_id,
            "p_title": title.strip(),
            "p_description": description.strip() or None
        }

        function = "create_election_from_template"

        if platform:

            function = (
                "create_election_from_platform_template"
            )

            parameters["p_organization_id"] = (
                organization_id
            )

        try:

            new_run_id = election_rpc(
                function,
                parameters
            )

            st.session_state.selected_election = (
                new_run_id
            )

            template_success(
                "Election created from template. "
                "The new election is available in Draft."
            )

        except Exception as error:

            show_template_error(error)


# Edit saved template information
def show_edit_template(template):

    template_id = template["template_id"]

    with st.expander("Edit Template Information"):

        with st.form(
            f"edit_template_{template_id}"
        ):

            name = st.text_input(
                "Template Name *",
                value=template["name"]
            )

            description = st.text_area(
                "Template Description",
                value=template.get("description") or ""
            )

            submitted = st.form_submit_button(
                "Update Template",
                use_container_width=True
            )

        if submitted:

            if not name.strip():

                st.warning("Template name is required.")
                return

            try:

                election_rpc(
                    "update_election_template",
                    {
                        "p_template_id": template_id,
                        "p_name": name.strip(),
                        "p_description": (
                            description.strip() or None
                        )
                    }
                )

                template_success(
                    "Template information updated."
                )

            except Exception as error:

                show_template_error(error)


# Delete a saved template
def show_delete_template(template):

    template_id = template["template_id"]

    with st.expander("Delete Template"):

        st.warning(
            "Deleting this template will not delete "
            "elections previously created from it."
        )

        confirmed = st.checkbox(
            "Confirm permanent template deletion",
            key=f"confirm_template_delete_{template_id}"
        )

        if st.button(
            "Delete Template",
            disabled=not confirmed,
            key=f"delete_template_{template_id}"
        ):

            try:

                election_rpc(
                    "delete_election_template",
                    {
                        "p_template_id": template_id,
                        "p_confirm": True
                    }
                )

                template_success(
                    "Template deleted successfully."
                )

            except Exception as error:

                show_template_error(error)


# Manage organization templates
def show_manage_templates(organization_id):

    templates = get_organization_templates(
        organization_id
    )

    st.metric(
        "Saved Organization Templates",
        len(templates)
    )

    if not templates:

        st.info(
            "No saved templates. Save an existing "
            "election as a template to reuse it."
        )

        return

    for template in templates:

        with st.container(border=True):

            st.markdown(
                f"**{template['name']}**"
            )

            if template.get("description"):

                st.write(template["description"])

            st.caption(
                f"Ballot Questions: "
                f"{template['question_count']}"
            )

    template_map = {
        template["template_id"]: template
        for template in templates
    }

    selected_id = st.selectbox(
        "Manage Template",
        list(template_map.keys()),
        format_func=lambda value: (
            template_map[value]["name"]
        ),
        key=f"manage_template_{organization_id}"
    )

    selected = template_map[selected_id]

    show_edit_template(selected)

    show_delete_template(selected)


# Save current election as a reusable template
def show_save_election_template(election):

    run_id = election["id"]

    st.subheader("Save Election as Template")

    st.write(
        "Save this election configuration for future use."
    )

    with st.form(
        f"save_election_template_{run_id}"
    ):

        name = st.text_input(
            "Template Name *",
            value=f"{election['title']} Template"
        )

        description = st.text_area(
            "Template Description",
            value=election.get("description") or ""
        )

        include_options = st.checkbox(
            "Include ballot options and position candidates",
            value=False
        )

        st.caption(
            "Leave this unchecked if future elections "
            "will use different candidates or options."
        )

        submitted = st.form_submit_button(
            "Save Election Template",
            use_container_width=True
        )

    if submitted:

        if not name.strip():

            st.warning("Template name is required.")
            return

        try:

            election_rpc(
                "save_election_template",
                {
                    "p_run_id": run_id,
                    "p_name": name.strip(),
                    "p_description": (
                        description.strip() or None
                    ),
                    "p_include_options": include_options
                }
            )

            template_success(
                "Election template saved successfully."
            )

        except Exception as error:

            show_template_error(error)


# Organization-level template interface
def show_organization_templates(organization_id):

    show_template_message()

    st.subheader("Election Templates")

    section = st.radio(
        "Template Management",
        [
            "Platform Templates",
            "Saved Templates",
            "Manage Templates"
        ],
        horizontal=True,
        key=f"template_section_{organization_id}"
    )

    try:

        if section == "Platform Templates":

            templates = get_platform_templates(
                organization_id
            )

            show_create_from_template(
                organization_id,
                templates,
                platform=True
            )

        elif section == "Saved Templates":

            templates = get_organization_templates(
                organization_id
            )

            show_create_from_template(
                organization_id,
                templates
            )

        elif section == "Manage Templates":

            show_manage_templates(
                organization_id
            )

    except Exception as error:

        show_template_error(error)


# Election-level template interface
def show_election_templates(election):

    show_template_message()

    show_save_election_template(election)