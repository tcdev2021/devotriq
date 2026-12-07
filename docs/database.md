# Database Documentation

## 1. Overview

Devotriq uses PostgreSQL as its database, hosted through
Supabase.

I chose PostgreSQL because election management involves
related data, such as organizations, administrators,
elections, candidates, voters, ballots, and results.

A relational database makes it easier to maintain these
relationships and apply the necessary restrictions when
storing and processing election data.

Supabase also provides authentication, database APIs,
and access control features that are used throughout
the application.

## 2. Database Structure

The database is organized around several main areas:

- Organizations and administrators.
- Elections and election configurations.
- Candidates and ballot questions.
- Voters and voting credentials.
- Submitted ballots and answers.
- Election results and tie resolutions.
- Election templates.
- Historical records.
- Administrative audit logs.

Each area has its own tables and database functions.

## 3. Main Database Tables

### Organizations and Administrators

| Table | Description |
|---|---|
| organizations | Stores registered organizations and their information. |
| profiles | Stores administrator profiles and platform roles. |
| organization_admins | Associates administrators with organizations and their permissions. |

These tables determine which organizations an
administrator can access and manage.

### Elections

| Table | Description |
|---|---|
| elections | Stores the main election information. |
| election_runs | Stores individual election configurations, schedules, privacy settings, and status. |
| candidates | Stores candidates associated with an election run. |
| election_templates | Stores predefined and reusable election configurations. |

I separated elections from election runs so that an
election can be conducted again without overwriting
its previous configuration and historical results.

### Ballot Configuration

| Table | Description |
|---|---|
| ballot_questions | Stores ballot questions and their voting methods. |
| question_options | Stores the available options for each question. |
| question_positions | Stores position assignments for supported question configurations. |
| position_election_settings | Stores position-based election rules. |
| election_position_categories | Stores election positions and their priorities. |
| position_candidate_options | Associates candidates with eligible positions. |
| position_result_groups | Defines positions whose vote counts are combined. |
| position_result_group_members | Associates individual positions with a combined result group. |

These tables allow administrators to configure different
types of elections without modifying the application code.

### Voters and Voting Credentials

| Table | Description |
|---|---|
| voters | Stores registered voter information when required by the privacy mode. |
| voting_credentials | Stores hashed Voting IDs and their election associations. |
| voter_access_limits | Stores information used to limit repeated voting access attempts. |

Anonymous elections do not require the same voter
registration information as identity-based elections.

### Submitted Ballots

| Table | Description |
|---|---|
| ballots | Stores submitted ballots. |
| ballot_answers | Stores answers associated with individual ballot questions. |
| ballot_answer_options | Stores selected options, points, rankings, or ratings. |

The ballot structure supports different voting methods
within the same database.

### Results and Historical Records

| Table | Description |
|---|---|
| outcome_resolutions | Stores decisions made for unresolved question outcomes. |
| position_tie_resolutions | Stores tie resolution decisions for position-based elections. |
| finalized_election_results | Stores finalized election result snapshots. |
| election_records | Stores recent and archived election records. |
| audit_logs | Stores records of administrative activities. |

These tables help maintain election history and record
important administrative decisions.

## 4. Database Relationships

The following diagram shows the main relationships
between organizations, elections, and voting records.

```text
Organization
    |
    |-- Administrators
    |
    `-- Elections
         |
         `-- Election Runs
              |
              |-- Candidates
              |
              |-- Ballot Questions
              |    `-- Question Options
              |
              |-- Position Configuration
              |
              |-- Registered Voters
              |
              |-- Voting Credentials
              |
              |-- Submitted Ballots
              |    `-- Ballot Answers
              |         `-- Selected Options
              |
              `-- Finalized Results
```

This is a simplified representation of the database
structure rather than a complete relationship diagram.

Primary keys and foreign keys are used to maintain
relationships between records.

Most election-specific information is associated with
an election run. This helps separate the data of
different elections and repeated voting sessions.

## 5. Election Runs

An election represents the main election record, while
an election run represents a particular voting session.

For example, an organization may conduct a committee
election and later reset it for another voting session.

```text
Committee Election
    |
    |-- Run 1
    |    `-- Previous voting session
    |
    |-- Run 2
    |    `-- Previous voting session
    |
    `-- Run 3
         `-- New voting session
```

Each run maintains its own configuration, candidates,
voting credentials, submitted ballots, and results.

When an election is reset, a new run is created.
Previously saved election records are retained.

This approach allows organizations to reuse elections
without losing their historical results.

## 6. Database Functions

Many important operations in Devotriq are implemented
using PostgreSQL functions.

The Python application communicates with these functions
through the Supabase API.

I used database functions for critical election operations
because frontend validation alone is not sufficient to
protect the integrity of election data.

### Organization and Administrator Management

These functions handle organization access,
administrator permissions, and dashboard information.

Examples:

- get_my_admin_access()
- can_manage_organization()
- get_platform_summary()
- get_organization_summary()

### Election and Ballot Management

These functions handle election creation, configuration,
candidate ordering, and ballot validation.

Examples:

- create_election()
- configure_position_election()
- configure_position_result_group()
- reorder_election_candidates()
- validate_position_configuration()

### Voting Operations

These functions handle voting credential storage,
Voting ID verification, ballot validation, and submission.

Examples:

- save_voting_ids()
- open_voter_ballot()
- submit_voter_ballot()
- validate_custom_ballot()
- check_voter_access_limit()

### Result Calculation

These functions calculate election statistics and
determine outcomes according to the configured rules.

Examples:

- calculate_question_results()
- calculate_position_vote_counts()
- calculate_combined_position_votes()
- calculate_position_winners()
- resolve_position_tie()
- finalize_election_results()

### Publication and Historical Records

These functions manage official result publication,
historical records, and election reuse.

Examples:

- publish_election_results()
- unpublish_election_results()
- archive_election()
- move_record_to_archive()
- reset_election()

The functions listed above represent selected parts
of the database implementation. They are not a complete
list of all available functions or their parameters.

## 7. Voting ID Storage

Voting IDs are generated by the Python application.

Each ID belongs to a particular election run and is
intended for single use.

The original Voting ID is converted into a SHA-256
hash before being stored in the database.

```text
Generate Voting ID
        |
        |-- Original ID -> Administrator CSV
        |
        `-- SHA-256 Hash -> Database
```

The administrator receives the original IDs through
a downloadable CSV file for distribution to voters.

When a voter enters an ID, its hash is calculated
and compared with the stored credential.

The original Voting IDs cannot be directly retrieved
from the stored hashes.

Hashing reduces the exposure of original credentials,
but numeric Voting IDs still have a limited search
space. Protecting database access and limiting repeated
verification attempts are therefore important.

## 8. Ballot Submission

Ballot submission is one of the most important
database operations in the application.

Before accepting a ballot, the database checks:

- Whether the election is open.
- Whether the Voting ID is valid.
- Whether the ballot questions have been answered correctly.
- Whether the selected options belong to the election.
- Whether the configured selection limits are satisfied.
- Whether candidate uniqueness requirements are satisfied.
- Whether configured gender requirements are satisfied.

The applicable checks depend on the election
configuration.

After successful validation, the ballot and its answers
are stored, and the used voting credential is consumed.

These operations are handled within a database
transaction so that a failed submission does not
leave a partially recorded ballot.

The submission process is designed to prevent repeated
use of the same Voting ID.

Further concurrent submission testing is planned.

## 9. Privacy and Voter Information

The database handles voter information differently
depending on the selected election privacy mode.

### Anonymous Voting

The ballot is stored without a direct association
with voter identity.

```text
Voting Credential -> Verification

Submitted Ballot -> Ballot Answers
```

The voting credential is used to authorize the
submission rather than identify the voter.

### Identity-Verified Secret Voting

Registered voter information is used to verify
eligibility and track participation.

The submitted ballot does not maintain a direct
association with the registered voter's identity.

```text
Registered Voter -> Eligibility and Participation

Submitted Ballot -> Ballot Answers
```

### Identifiable Voting

When an election requires identifiable voting,
the submitted ballot is associated with the
registered voter.

```text
Registered Voter
       |
Submitted Ballot
       |
Ballot Answers
```

The selected privacy mode determines how voter
information is handled during submission.

These arrangements describe the direct relationships
between stored records. They do not guarantee protection
against indirect identification through timing,
external information, or privileged infrastructure access.

## 10. Result Calculation

Election results are calculated from submitted ballots
and their associated answers.

The calculation depends on the voting method and
the configured result rules.

Depending on the election, the database may calculate:

- Total votes received by each option.
- Total points received.
- Candidate rankings.
- Ranked-choice outcomes.
- Rating statistics.
- Position-wise vote counts.
- Combined position vote counts.
- Winner assignments.

For position-based elections, positions are processed
according to their configured priorities.

Where required, the database also considers candidate
eligibility, previous position assignments, and gender
requirements.

Positions can be grouped when their vote counts need
to be combined for winner selection.

For example, two executive member positions may use
a combined vote count to determine the candidates
who will occupy those seats.

## 11. Tie Resolution and Finalization

Some election outcomes cannot be finalized immediately
because two or more candidates receive equal results
or another election requirement remains unresolved.

The database provides functions for recording
administrative decisions in these situations.

Tie resolution records maintain information about
the original outcome and the recorded decision.

Once the required conditions are satisfied, the
administrator can finalize the election results.

The finalized results are stored as a snapshot in
the database.

This snapshot is used for official result publication
and historical reference.

## 12. Database Access Control

Since multiple organizations use the same database,
access control is an important part of the design.

PostgreSQL Row Level Security is used alongside
role-based permissions and database function checks.

The main access restrictions are:

- Organization administrators are restricted to their
  assigned organizations.
- Super administrators operate within their granted
  permissions.
- Platform-level operations are restricted to
  authorized administrators.
- Public users cannot directly access confidential
  election records.
- Voting operations use restricted database functions.
- Unpublished results are restricted to authorized
  administrators.

Some database functions use SECURITY DEFINER to
perform operations that require controlled elevated
permissions.

These functions must validate the caller's permissions
before performing protected operations.

Their access permissions and implementation require
continued review as the application develops.

## 13. Administrative Audit Logs

The database maintains audit records for selected
administrative activities.

These records help track important actions such as
election management, result publication, and
administrative decisions.

Audit logging is intended to improve accountability
and help investigate unexpected administrative activity.

It is not intended to reveal individual voting choices
in anonymous or secret elections.

## 14. Historical Records and Election Reset

Completed election information can be maintained in
Recent Votings or Archives.

When an authorized administrator resets an election,
the previous voting session is retained as a separate
run, and a new run is created.

Previously saved historical records are preserved.

The new run can reuse supported election configurations,
allowing administrators to prepare another voting
session without rebuilding everything from the beginning.

Old voting credentials are not intended to remain
valid for the new run.

## 15. Database Configuration and Backups

The database is hosted through Supabase.

Connection credentials are maintained separately from
the application source code.

The public GitHub repository does not contain:

- Database access credentials.
- Actual voter information.
- Original Voting IDs.
- Confidential election exports.
- Private database backups.

The complete database setup scripts are currently
maintained separately from the public repository.

A complete backup and recovery procedure is an area
that I intend to improve as the project develops.

## 16. Future Improvements

The database will continue to be improved based on
practical election requirements and testing.

Some planned improvements include:

- Additional concurrent voting tests.
- Database performance evaluation.
- Further access control and security reviews.
- Improved backup and recovery procedures.
- Better data retention controls.
- Additional election configurations.
- More comprehensive database documentation.

## Developer

Tapas Dev Rahul

Creator and Developer of Devotriq.

Copyright (c) 2026 Tapas Dev Rahul.