# System Architecture

## 1. Overview

Devotriq is built using Python, Streamlit, and Supabase.

I divided the application into separate modules to make
the code easier to understand, maintain, and extend.

Streamlit handles the user interface and application
workflows, while Supabase provides authentication,
database access, and backend services.

Important election operations are handled by PostgreSQL
functions so that voting rules do not depend entirely
on the frontend.

## 2. Architecture Diagram

```text
         Voters and Administrators
                    |
                    v
          Streamlit Application
                    |
         +----------+----------+
         |                     |
     Voter Portal       Admin Portal
         |                     |
         +----------+----------+
                    |
               Supabase API
                    |
         +----------+----------+
         |                     |
   Supabase Auth       PostgreSQL Database
                               |
                       Database Functions
```

Both voters and administrators access the same application,
but their interfaces and permissions are different.

Administrators authenticate through Supabase Auth, while
voters use election-specific Voting IDs.

## 3. Application Components

### User Interface

The user interface is developed using Streamlit.

The voter interface allows users to find an election,
read its voting norms, verify their Voting ID, complete
the ballot, and submit their vote.

The administrator interface provides organization
management, election configuration, candidate management,
Voting ID generation, result monitoring, and historical
election records.

### Application Logic

The Python modules connect the user interface with
the database.

Their main responsibilities include:

- Managing user sessions.
- Preparing election configurations.
- Generating Voting IDs.
- Displaying dynamic ballots.
- Validating user inputs.
- Calling database functions.
- Presenting election results.
- Generating downloadable CSV files.

Frontend validation helps users identify incorrect
inputs before submitting a request.

However, the final validation of critical election
operations is performed in the database.

### Database

PostgreSQL is used to store and process election data.

The database maintains organizations, administrators,
elections, candidates, ballot questions, voting credentials,
submitted ballots, results, templates, and historical records.

Database functions are used for operations that require
consistent validation and controlled access.

These include ballot submission, Voting ID verification,
election activation, vote counting, winner selection,
result finalization, and election reset.

## 4. Python Modules

The following table describes the responsibilities of
each application module.

| File | Responsibility |
|---|---|
| app.py | Application entry point and main navigation. |
| admin.py | Administrator dashboard and navigation. |
| administrators.py | Administrator account and permission management. |
| authentication.py | Administrator login, logout, and session handling. |
| database.py | Supabase client connections. |
| election.py | Election creation, configuration, scheduling, and controls. |
| election_ballot.py | Candidate management, ballot configuration, and election positions. |
| election_templates.py | Predefined templates and reusable election configurations. |
| election_voters.py | Voter registration, Voting ID generation, and distribution files. |
| voter.py | Election selection, Voting ID verification, and vote submission. |
| voter_ballot.py | Dynamic ballot presentation and input validation. |
| results.py | Vote statistics, candidate rankings, and result presentation. |
| result_controls.py | Tie resolution and official result finalization. |
| result_publication.py | Result publication and CSV exports. |
| public_results.py | Presentation of publicly available election results. |
| archives.py | Recent election records and archives. |

Separating these responsibilities makes it possible to
modify individual parts of the application without
rewriting the entire system.

## 5. Organization and Election Structure

Devotriq is designed to support multiple organizations
within the same application.

Each organization can have its own administrators,
elections, candidates, voting rules, and election records.

```text
Devotriq
|
|-- Organization A
|   |-- Administrators
|   |-- Election 1
|   `-- Election 2
|
|-- Organization B
|   |-- Administrators
|   |-- Election 1
|   `-- Election 2
|
`-- Organization C
    |-- Administrators
    `-- Election 1
```

Organizations share the same application and database,
but administrative access is restricted according to
organization assignments and permissions.

Each election has its own configuration. This allows
different organizations to conduct elections using
different voting methods without changing the
application source code.

## 6. Authentication and Permissions

Administrator authentication is handled by Supabase Auth.

After a successful login, the application retrieves
the administrator's role and organization permissions.

There are three administrator roles:

- Platform Owner
- Super Administrator
- Organization Administrator

The application uses these permissions to determine
which administrative features are available.

Database functions and Row Level Security policies
provide additional access restrictions.

Voters do not need administrator accounts. They use
Voting IDs generated specifically for their election.

## 7. Voting Process

The voting process follows the workflow below:

```text
Select Organization and Election
                |
                v
       Read Voting Norms
                |
                v
        Verify Voting ID
                |
                v
         Complete Ballot
                |
                v
        Review Selections
                |
                v
          Submit Vote
                |
                v
     Database-Side Validation
                |
                v
       Store Submitted Ballot
                |
                v
       Consume Used Voting ID
```

When a voter enters a Voting ID, the application sends
a verification request to the database.

If the credential is valid and the election is open,
the voter can access the ballot.

The ballot is generated according to the configured
voting method, candidates, questions, and election rules.

Before accepting a submitted ballot, the database checks
the voting credential, election schedule, and ballot
requirements again.

Ballot storage and credential consumption are handled
within a database transaction. This is intended to
prevent the same Voting ID from being used to submit
multiple ballots.

## 8. Voting Privacy

Different organizations may have different privacy
requirements. For this reason, the platform supports
three privacy modes.

### Anonymous

The submitted ballot is stored without a direct
association with voter identity.

### Identity-Verified Secret

Registered voter information is used to verify
eligibility and participation. Ballot choices are
stored without a direct link to voter identity.

### Identifiable

The submitted ballot is associated with voter identity
when identifiable voting is required.

The privacy mode is configured before voting begins
and is communicated to voters.

These modes control how identity information is
associated with ballots. They do not guarantee
protection against every possible form of indirect
identification or privileged infrastructure access.

## 9. Result Calculation

The result calculation process depends on the voting
method and rules configured for each election.

For a standard election, results may be calculated
using vote counts, points, rankings, or ratings.

For position-based elections, candidates are evaluated
according to position priorities and eligibility
requirements.

The platform also supports combining vote counts from
multiple positions when those positions represent
a common group of seats.

Where configured, candidate uniqueness and gender
requirements are considered during winner selection.

If an election produces a tie that affects the final
outcome, the administrator can record a resolution
according to the election rules.

Results are finalized before official publication.
Finalized results are stored as snapshots so they
can be retrieved for publication and historical records.

## 10. Election Records

Completed elections can be maintained as historical
records.

The platform provides two areas for these records:

- Recent Votings
- Archives

Recent Votings is used to retain previous election
records, while Archives is used for records selected
for archival storage.

Administrators with the required permissions can
reset an election for future use without overwriting
its previously saved historical records.

## 11. Cloud Deployment

The application uses GitHub, Streamlit Community Cloud,
and Supabase.

```text
Local Development
        |
        | Git Push
        v
GitHub Repository
        |
        v
Streamlit Community Cloud
        |
        v
Supabase
```

GitHub stores the application source code.

Streamlit Community Cloud retrieves the source code,
installs the required Python packages, and runs
the application.

Supabase stores the election data and handles
authentication and database operations.

The deployed application does not depend on the
developer's computer remaining switched on.

## 12. Configuration and Credentials

The Streamlit configuration file contains application
appearance and general settings.

Database credentials are maintained separately using
Streamlit secrets.

During local development, credentials are stored in
a local secrets file. For cloud deployment, they are
configured through Streamlit Community Cloud.

Credentials, Voting ID distribution files, confidential
election exports, and database backups are excluded
from the public GitHub repository.

## 13. Current Limitations

The current architecture provides the main functionality
required for organizational elections.

Further work is needed in the following areas:

- Concurrent voting and performance testing.
- Independent security assessment.
- Database backup and recovery.
- Complete testing of different election configurations.
- Hosting reliability for larger elections.

The application currently uses shared cloud infrastructure.
Larger or more sensitive elections may require dedicated
infrastructure and additional security controls.

## Developer

Tapas Dev Rahul

Creator and Developer of Devotriq.

Copyright (c) 2026 Tapas Dev Rahul.