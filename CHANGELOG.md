# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Security
- The SMS and missed-call webhooks verify OpenPhone's `webhook-signature` (HMAC-SHA256, 5 minute replay window) before anything else runs. Before this, anyone who knew a webhook URL could fake opt-outs and start SMS flows.
- Every HTTP JSON body is built with `JSON.stringify`. Before this, a quote or line break in an SMS or contact name could add or change fields of the Airtable, CRM, OpenAI and OpenPhone requests.

### Added
- Workflow contract tests and behavior tests for the approval gate, the opt-out branch and the Code node logic.
- CI that runs the tests on every push to `main` and on pull requests.

### Changed
- README now lists what is implemented and what still needs adding, with a quick start that was run.

## [0.3.0] - 2025-11-15

### Added
- Contact sync workflow (OpenPhone <-> CRM bidirectional)
- Conflict resolution logic: CRM wins as source of truth
- Contact sync result sample payload
- CONTRIBUTING.md with workflow submission guidelines

### Changed
- Upgraded all HTTP Request nodes to typeVersion 4.1
- Improved phone number normalization to handle international formats
- Updated TCPA compliance guide with reassigned number guidance

### Fixed
- Business hours check now correctly handles Eastern Daylight Time (EDT) transitions
- SMS auto-responder switch node routes now match case-insensitively

---

## [0.2.0] - 2025-08-20

### Added
- SMS auto-responder workflow with AI intent classification
- Call log sync workflow (15-minute polling to Airtable)
- Repeat missed call detection with Slack alerting
- TCPA compliance documentation
- OpenPhone webhooks reference documentation
- Sample payloads for all webhook events

### Changed
- Missed call recovery now includes human approval gate before sending SMS
- Correction: the current missed-call example does not independently query opt-out status before its send step; the earlier all-workflows statement is withdrawn.

### Fixed
- Webhook node response mode set to `onReceived` to prevent OpenPhone timeouts

---

## [0.1.0] - 2025-05-10

### Added
- Initial release
- Missed call recovery workflow
  - OpenPhone webhook trigger
  - Business hours check (Mon-Sat 8AM-7PM ET)
  - CRM contact lookup
  - SMS response via OpenPhone API
  - Audit logging to Airtable
- Sample missed call event payload
- README with Mermaid flow diagrams
- MIT License
- .gitignore for n8n projects

## [0.4.0] - 2026-01-10

### Added
- Florida-specific TCPA documentation
- Rate limits documentation
- Improved error messages in all workflows
