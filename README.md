# openphone-n8n-connector

A caller hangs up before anyone answers. Follow the [sample missed call](payloads/missed-call-event.json) through the [n8n workflow](workflows/missed-call-recovery.json) to see how business hours and a contact lookup shape the draft reply.

**These examples are inactive and not ready to send messages.** The missed-call flow lacks consent and opt-out checks. Add those checks, fix the approval and message field connections, and test that delivery waits for a reviewer. The offline tests do not verify live delivery or legal compliance.

## Try the SMS opt-out check offline

From the repository root, run this with Node.js 18 or newer. No accounts, n8n or package installation required.

```bash
node examples/opt-out-preview.mjs
```

The preview runs only the [inactive SMS workflow's keyword rule](workflows/sms-auto-responder.json) on fictional messages. `STOP`, `END` and “Please take me off your sending list” mean **do not reply**. “Are you open this weekend?” contains `end` but is not a match. **A non-match is not permission to reply.** The rule can miss opt-outs. The preview sends no SMS and updates no lists.

## Who it is for

Teams exploring how OpenPhone events could trigger follow-up in n8n. The examples cover business hours, draft replies and a proposed review step.

## Workflows

| File | Trigger | Intended behavior (not verified live) |
|---|---|---|
| `workflows/missed-call-recovery.json` | OpenPhone webhook | Checks business hours (Mon to Sat, 8:00 to 19:00 New York time), looks up the caller in a CRM, drafts a text for review. Sending and logging to Airtable after approval need further work |
| `workflows/sms-auto-responder.json` | OpenPhone webhook | Checks for opt-out words first and logs them without replying. Otherwise classifies the message with an external text classification API, drafts a reply for review. Sending and logging after approval need further work |
| `workflows/call-log-sync.json` | Every 15 minutes | Reads recent calls, writes them to Airtable, alerts Slack when one number has 2 or more missed calls in the batch |
| `workflows/contact-sync.json` | Daily | Compares OpenPhone and CRM contacts. Creates missing CRM contacts and updates OpenPhone names. The CRM wins on conflicts |

All workflows ship inactive. Sample webhook payloads are in `payloads/`.

## What is implemented and what is not

Implemented in the workflow files, and checked by the tests in `test/`:

- An SMS send node is reachable only through the `IF: Approved` node's true output, and that node checks for an exact `Yes`.
- In the auto-responder, messages flagged as opt-outs go to the opt-out list. That branch has no path to the send node.
- The opt-out word check, the business-hours check and the repeat missed-call check give the expected answers for sample inputs.

Not implemented, add before any real message is sent:

- **Approval form wiring.** The approval step is an n8n Form node inside a webhook workflow. Confirm in your n8n version that it really pauses for a reviewer. The send nodes read `from`, `to` and the message from the current item, but after the form the item holds the form fields (`Recipient`, `Message`, `Approve`). Map those fields into the send body yourself.
- **Consent check before outbound texts.** The missed-call workflow does not check an opt-out or consent list before it drafts a text.
- **Opt-out coverage.** The sample flags `END`, “please opt-out” and “do not text me” but not “are you open this weekend?” It can still miss requests or flag unrelated messages. A non-match is not consent. Have a person review ambiguous messages before any reply.
- **Repeat missed calls.** The check only looks at calls in the current 15 minute batch, not a true 24 hour window.
- **Error handling.** There is no error workflow or retry. Add one before use (see the n8n error workflow setting).
- **Live tests.** Nothing here has been run against a live OpenPhone, CRM, Airtable or Slack account.

## Prerequisites

- To run the checks: Python 3.10 or newer with pytest, and Node.js 18 or newer (for the Code node tests)
- To use the workflows: an n8n instance, an OpenPhone account with API access, an Airtable base, a Slack incoming webhook, a CRM with an HTTP API, and an account with a text classification API if you use the auto-responder

## Quick start

Run the checks. These steps were run and need no accounts:

```bash
git clone https://github.com/lorenzespinosa/openphone-n8n-connector.git
cd openphone-n8n-connector
python3 -m pip install pytest
python3 -m pytest test/
```

Check that all tests pass with none skipped. The workflow logic tests need Node.js.

Then, in your own n8n (these steps were not run here):

1. Import a file from `workflows/` (Workflows, Import from File).
2. Set `OPENPHONE_API_KEY` and the other keys as n8n credentials or environment variables. Never paste keys into the workflow JSON.
3. Replace `YOUR_BASE_ID`, the CRM URL and the Slack webhook URL with your own.
4. Fix the approval form wiring described above.
5. Point OpenPhone webhooks at your n8n webhook URLs (see `docs/openphone-webhooks.md`).
   Copy each webhook's signing key (`whsec_...`) into the `OPENPHONE_WEBHOOK_SECRET` environment variable, and set `NODE_FUNCTION_ALLOW_BUILTIN=crypto`. On n8n 2.x also set `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`, or the node cannot read the key.
   The `Verify OpenPhone Signature` node stops any request without a valid signature or older than 5 minutes. Without the key, every request is refused.
6. Test with the files in `payloads/` while the workflow is still inactive.

## Safe use

- Only text people who have agreed to receive messages, and honor opt-outs straight away. `docs/tcpa-compliance.md` lists open questions, not legal advice. Have a qualified person review your messaging rules.
- Keep a person in the approval step. Do not remove it to save time.
- Keep the audit log, and check who can read it: it holds phone numbers and message text.
- Message text is sent to an external classification API in the auto-responder. Check that this is allowed for your data.

## Running tests

```bash
python3 -m pytest test/
```

- `test/test_workflows.py`: structure checks for every workflow file (valid JSON, unique node names and ids, connections point at real nodes, placeholder URLs and keys, workflows ship inactive).
- `test/test_workflow_behavior.py`: the approval and opt-out paths, and the Code node logic run with Node.js. These tests are skipped if `node` is not installed.

CI runs both on every push to `main` and on pull requests.

## License

MIT, see [LICENSE](LICENSE).

## Implementation and support

[Discuss a similar workflow](https://lorenzespinosa.com/#contact). Please leave out client names, matter details and confidential information.
