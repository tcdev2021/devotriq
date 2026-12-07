# Devotriq

<img src="assets/logo.svg" alt="Devotriq Logo" width="100">

**Universal Voting & Election Management Platform**

*Your Vote. Your Voice. Your Choice.*

## About the Project

Devotriq is a web-based voting and election management platform
that I developed to simplify the process of conducting elections
within organizations, institutions, associations, and communities.

The idea behind this project is to provide a common platform
where different organizations can manage their elections without
having to develop a separate voting system for each election.

Since election requirements vary between organizations, the
platform allows administrators to configure voting methods,
candidate selection rules, election positions, gender requirements,
privacy settings, and result calculation methods.

The application has two separate interfaces: one for voters
and another for administrators.

## Motivation Behind the Project

The idea of developing Devotriq came from a personal experience. As an active executive member of an organization, I was given the responsibility of conducting an election.

Initially, I considered using an existing online voting platform or an available election template. However, while planning the election structure, voting rules, and candidate selection process, I thought about developing my own voting platform that could accommodate our specific requirements.

As I started working on it, I realized that elections have always been a part of our lives, whether in schools, universities, clubs, associations, workplaces, or community organizations. Many of us have participated in or been responsible for organizing such elections at some point.

This made me think, why not develop something that could be useful beyond my own organization? Something that I could share with my friends, colleagues, clubs, and other organizations, and make available to anyone who might need it.

That is how Devotriq started. What began as a solution for a single organizational election gradually developed into a more flexible voting and election management platform.

I intend to continue developing and improving Devotriq based on practical experience, user feedback, and the different election requirements that organizations may have. My goal is to make the platform increasingly reliable, accessible, and useful for everyone.

## Live Application

https://devotriq.streamlit.app/

## Main Features

### Organization and Election Management

- Create and manage multiple organizations.
- Assign administrators to individual organizations.
- Create multiple elections within an organization.
- Add, edit, remove, and rearrange candidates.
- Configure election rules, voting norms, and schedules.
- Create elections using predefined or reusable templates.
- Reset completed elections while maintaining historical records.

### Voting Methods

Different elections may require different ways of selecting
candidates or collecting responses. Devotriq supports the
following voting methods:

- Single-choice voting
- Multiple-choice voting
- Points-based voting
- Ranked-choice voting
- Rating-based voting
- Position-based elections
- Custom ballots

For position-based elections, administrators can define individual
positions, candidate eligibility, position priorities, and gender
requirements. Votes from selected positions can also be combined
when multiple seats are decided using a common vote count.

### Voting Privacy

The privacy mode is selected according to the requirements
of each election.

| Mode | Description |
|---|---|
| Anonymous | Ballots are stored without voter identity. |
| Identity-Verified Secret | Voter eligibility is verified, but ballot choices are not directly linked to voter identity. |
| Identifiable | Voter identity is associated with the submitted ballot. |

Voters are informed about the selected privacy mode before
submitting their votes.

### Voting IDs

Instead of requiring voters to create individual accounts,
Devotriq uses election-specific Voting IDs.

Each Voting ID is randomly generated and can be used only once.
Administrators can download the generated IDs and distribute
them to eligible voters.

The original IDs are not stored in the database. Hashed values
are used for credential verification.

### Election Results

Administrators can monitor election participation and view
aggregate results during voting.

After an election ends, the results can be reviewed, ties can
be resolved, and the official results can be finalized.

The platform also supports:

- Candidate rankings and vote statistics.
- Position-wise and combined vote counting.
- Configurable winner selection requirements.
- Manual result publication.
- CSV result downloads.
- Recent election records and archives.

## Administrator Roles

| Role | Responsibilities |
|---|---|
| Platform Owner | Manages the platform, organizations, and administrators. |
| Super Administrator | Manages organizations and administrators within assigned permissions. |
| Organization Administrator | Manages elections within assigned organizations. |

Administrative permissions are checked at both the application
and database levels.

## Technologies Used

| Technology | Usage |
|---|---|
| Python | Application development |
| Streamlit | User interface |
| PostgreSQL | Database and election processing |
| Supabase | Database, authentication, and API services |
| Pandas | Data processing and presentation |
| Git and GitHub | Version control |
| Streamlit Community Cloud | Application hosting |

## How the System Works

The Streamlit application handles user interaction, ballot
presentation, administrative operations, and result visualization.

Supabase provides authentication and database services.
PostgreSQL functions handle important election operations,
including ballot validation, vote submission, vote counting,
and result calculation.

Keeping these operations in the database reduces dependence
on frontend validation and allows election rules to be applied
consistently.

The application is hosted on Streamlit Community Cloud and
operates independently of the local development computer.

## Project Structure

```text
devotriq/
|
|-- .streamlit/
|   `-- config.toml
|
|-- assets/
|   `-- logo.svg
|
|-- modules/
|   |-- __init__.py
|   |-- admin.py
|   |-- administrators.py
|   |-- archives.py
|   |-- authentication.py
|   |-- database.py
|   |-- election.py
|   |-- election_ballot.py
|   |-- election_templates.py
|   |-- election_voters.py
|   |-- public_results.py
|   |-- result_controls.py
|   |-- result_publication.py
|   |-- results.py
|   |-- voter.py
|   `-- voter_ballot.py
|
|-- docs/
|-- .gitignore
|-- app.py
|-- requirements.txt
`-- README.md
```

The application is divided into modules so that election
management, voting, authentication, and result processing
can be maintained separately.

## Installation and Local Setup

The application was developed using Python 3.14.

### 1. Clone the repository

```bash
git clone https://github.com/tcdev2021/devotriq.git
cd devotriq
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate the environment on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

On Linux or macOS:

```bash
source .venv/bin/activate
```

### 3. Install the required packages

```bash
pip install -r requirements.txt
```

### 4. Configure the database connection

Create a file named `secrets.toml` inside the `.streamlit`
directory.

Add the following configuration using your own Supabase
credentials:

```toml
[supabase]
url = "YOUR_SUPABASE_URL"
publishable_key = "YOUR_PUBLISHABLE_KEY"
secret_key = "YOUR_SECRET_KEY"
```

A compatible Supabase database with the required tables,
functions, and access policies must be configured separately.

The complete database setup scripts are not currently
included in this repository.

The secrets file must not be uploaded to GitHub.

### 5. Run the application

```bash
python -m streamlit run app.py
```

Open the application in your browser:

http://localhost:8501

## Election Workflow

A typical election follows these steps:

1. Create an organization and assign administrators.
2. Create an election.
3. Configure the voting method and privacy mode.
4. Add candidates and prepare the ballot.
5. Define election rules and voting norms.
6. Set the voting schedule.
7. Generate and distribute Voting IDs.
8. Activate the election.
9. Monitor voting participation.
10. Close the election or allow the voting period to end.
11. Review results and resolve ties if necessary.
12. Finalize and publish the official results.
13. Save the election records.

## Security and Privacy

Several measures have been implemented to protect election
data and control access to the platform:

- Role-based administrative permissions.
- PostgreSQL Row Level Security.
- Hashed Voting ID storage.
- Single-use voting credentials.
- Server-side ballot validation.
- Voting access rate limiting.
- Election deadline enforcement.
- Restricted access to unpublished results.
- Administrative audit logging.

Database credentials and confidential election files are
maintained separately from the public source code.

These measures provide a foundation for election security.
However, the platform has not undergone an independent
security audit, and further testing is required before
using it for larger or high-risk elections.

## Documentation

Additional technical documentation and user guides are
maintained in the `docs` directory.

## Current Status

Devotriq is deployed online and its main election management
and voting features have been implemented.

Testing and development are ongoing, particularly for
different election configurations, concurrent voting,
security, and database recovery.

## Future Improvements

- Additional election templates and voting methods.
- Improved mobile accessibility.
- Extended security and performance testing.
- Improved database backup and recovery.
- Additional administrative reports.
- Further improvements based on practical election experience.

## Developer

**Tapas Dev Rahul**

Creator and Developer of Devotriq.

GitHub: https://github.com/tcdev2021

## Copyright

Copyright (c) 2026 Tapas Dev Rahul.

Licensing terms will be provided separately.