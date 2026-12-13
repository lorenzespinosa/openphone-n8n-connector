"""Behavior tests for the safety logic inside the workflow files.

test_workflows.py checks structure. This file checks what the workflows do:

- an SMS can only be sent after the approval IF node's "true" output
- the opt-out branch can never reach the SMS send node
- the Code nodes that detect opt-out words, business hours and repeat
  missed calls give the expected answers (run with Node.js, skipped when
  node is not installed)

Nothing here talks to n8n or to any API.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

WORKFLOWS = Path(__file__).resolve().parents[1] / "workflows"
SEND_NODE = "HTTP: Send SMS via OpenPhone"
APPROVED_IF = "IF: Approved"
SMS_WORKFLOWS = ["missed-call-recovery.json", "sms-auto-responder.json"]

# Runs an n8n Code node body with a minimal $input stand-in.
NODE_RUNNER = r"""
const vm = require('vm');
let s = '';
process.stdin.on('data', d => s += d).on('end', () => {
  const { code, items } = JSON.parse(s);
  const $input = { first: () => items[0], all: () => items };
  const out = vm.runInNewContext('(() => {' + code + '\n})()', { $input, $json: items[0] && items[0].json });
  process.stdout.write(JSON.stringify(out));
});
"""


def load(name: str) -> dict:
    return json.loads((WORKFLOWS / name).read_text(encoding="utf-8"))


def node(data: dict, name: str) -> dict:
    matches = [n for n in data["nodes"] if n["name"] == name]
    assert len(matches) == 1, f"expected one node named {name!r}"
    return matches[0]


def reachable(data: dict, start: str, skip_edge: tuple[str, int] | None = None) -> set[str]:
    """Node names reachable from start, optionally ignoring one output."""
    seen, todo = {start}, [start]
    while todo:
        current = todo.pop()
        outputs = data["connections"].get(current, {}).get("main", [])
        for index, targets in enumerate(outputs):
            if skip_edge == (current, index):
                continue
            for target in targets or []:
                if target["node"] not in seen:
                    seen.add(target["node"])
                    todo.append(target["node"])
    return seen


def trigger(data: dict) -> str:
    names = [n["name"] for n in data["nodes"] if n["type"].endswith(("webhook", "Trigger"))]
    assert len(names) == 1, f"expected one trigger, found {names}"
    return names[0]


def run_code(data: dict, node_name: str, items: list[dict]) -> list[dict]:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    payload = json.dumps({"code": node(data, node_name)["parameters"]["jsCode"], "items": items})
    result = subprocess.run(
        ["node", "-e", NODE_RUNNER], input=payload, capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


# ---------------------------------------------------------------------------
# Graph: approval and opt-out
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", SMS_WORKFLOWS)
def test_send_is_reachable_through_approval(name):
    data = load(name)
    assert SEND_NODE in reachable(data, trigger(data))


@pytest.mark.parametrize("name", SMS_WORKFLOWS)
def test_send_needs_the_approved_true_output(name):
    data = load(name)
    without_approval = reachable(data, trigger(data), skip_edge=(APPROVED_IF, 0))
    assert SEND_NODE not in without_approval, "an SMS can be sent without approval"


@pytest.mark.parametrize("name", SMS_WORKFLOWS)
def test_approval_if_checks_for_an_explicit_yes(name):
    conditions = node(load(name), APPROVED_IF)["parameters"]["conditions"]
    assert conditions == {"string": [{"value1": "={{ $json.Approve }}", "value2": "Yes"}]}


def test_opt_out_branch_never_reaches_send():
    data = load("sms-auto-responder.json")
    opt_out_targets = data["connections"]["IF: STOP/Opt-Out"]["main"][0]
    assert [t["node"] for t in opt_out_targets] == ["Update Opt-Out List"]
    downstream = reachable(data, "Update Opt-Out List")
    assert SEND_NODE not in downstream
    assert node(data, "IF: STOP/Opt-Out")["parameters"]["conditions"] == {
        "boolean": [{"value1": "={{ $json.isOptOut }}", "value2": True}]
    }


# ---------------------------------------------------------------------------
# Code nodes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "body,expected",
    [
        ("STOP", True),
        ("stop", True),
        ("Please unsubscribe me", True),
        ("cancel", True),
        ("opt out", True),
        ("quit", True),
        ("END", True),
        ("  Please, eNd!  ", True),
        ("Weekend?\n(END)", True),
        ("ENDALL", True),
        ("ENDNOTIFICATIONS", True),
        ("Please refrain from sending texts.", True),
        ("Discontinue sending messages", True),
        ("Please suspend all texts.", True),
        ("Please suspend all SMS reminders.", True),
        ("Please cease all messages.", True),
        ("I no longer wish to receive texts.", True),
        ("Can you suspend my membership?", False),
        ("I no longer wish to receive paper bills.", False),
        ("Please do not cease all messages.", False),
        ("Please don’t suspend all SMS reminders.", False),
        ("Never suspend alerts.", False),
        ("Please do not cease all messages. STOP", True),
        ("Don't suspend alerts. END", True),
        ("Do not cease all messages. Please suspend all texts.", True),
        ("Please opt-out", True),
        ("Please opt  out", True),
        ("Remove me from the list", True),
        ("Please take me off your sending list.", True),
        ("Take me off", True),
        ("TAKE  MY NUMBER OFF the list", True),
        ("Can you take a message for me?", False),
        ("Do not text me again", True),
        ("No more messages", True),
        ("Will you send the agenda on Monday?", False),
        ("Please STOP sending reminders.", True),
        ("Do not send me any more texts.", True),
        ("Don’t send messages again", True),
        ("Don't send me anything", True),
        ("Never send these again", True),
        ("No more weekend texts, thanks", True),
        ("Are you open this weekend?", False),
        ("Can you send the agenda to my friend?", False),
        ("Is the meeting ending soon?", False),
        ("Please send a reminder", False),
        ("Can I book a time on Tuesday?", False),
        ("", False),
    ],
)
def test_opt_out_keywords(body, expected):
    data = load("sms-auto-responder.json")
    event = {"data": {"body": body, "createdAt": "2026-12-07T15:00:00Z"}}
    out = run_code(data, "Check STOP Keywords & Hours", [{"json": event}])
    assert out[0]["json"]["isOptOut"] is expected


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_webhook_wrapped_opt_out():
    event = json.loads((WORKFLOWS.parent / "payloads/incoming-sms-event.json").read_text())
    event["data"]["body"] = "Please take me off your sending list."
    item = {"json": {"headers": {}, "params": {}, "query": {}, "body": event}}
    out = run_code(load("sms-auto-responder.json"), "Check STOP Keywords & Hours", [item])
    assert out[0]["json"]["isOptOut"] is True
    assert out[0]["json"]["messageId"] == event["data"]["id"]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_offline_opt_out_preview():
    result = subprocess.run(
        ["node", "examples/opt-out-preview.mjs"], cwd=WORKFLOWS.parent,
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "Offline preview: no SMS sent.",
        '"STOP" -> Opt-out: do not reply.',
        '"END" -> Opt-out: do not reply.',
        '"Please take me off your sending list." -> Opt-out: do not reply.',
        '"Are you open this weekend?" -> No match: not permission to reply.',
    ]


# Times in UTC; New York is UTC-5 in December.
HOURS_CASES = [
    ("2026-12-07T15:00:00Z", True),   # Mon 10:00
    ("2026-12-07T13:00:00Z", True),   # Mon 08:00, first open hour
    ("2026-12-07T12:59:00Z", False),  # Mon 07:59
    ("2026-12-07T23:59:00Z", True),   # Mon 18:59
    ("2026-12-08T00:00:00Z", False),  # Mon 19:00, closed
    ("2026-12-06T15:00:00Z", False),  # Sun 10:00
    ("2026-12-05T15:00:00Z", True),   # Sat 10:00
]


@pytest.mark.parametrize("timestamp,expected", HOURS_CASES)
def test_missed_call_business_hours(timestamp, expected):
    data = load("missed-call-recovery.json")
    out = run_code(data, "Extract Caller Info & Check Hours", [{"json": {"data": {"createdAt": timestamp}}}])
    assert out[0]["json"]["withinBusinessHours"] is expected


@pytest.mark.parametrize("timestamp,expected", HOURS_CASES)
def test_sms_business_hours(timestamp, expected):
    data = load("sms-auto-responder.json")
    out = run_code(data, "Check STOP Keywords & Hours", [{"json": {"data": {"body": "hi", "createdAt": timestamp}}}])
    assert out[0]["json"]["withinBusinessHours"] is expected


def test_format_call_records_marks_missed_calls():
    data = load("call-log-sync.json")
    response = {"data": [
        {"id": "c1", "status": "missed", "direction": "inbound", "from": "+15555550101", "to": "+15555550200"},
        {"id": "c2", "status": "no-answer", "direction": "inbound", "from": "+15555550102", "to": "+15555550200"},
        {"id": "c3", "status": "completed", "direction": "outbound", "from": "+15555550200", "to": "+15555550103"},
    ]}
    out = [item["json"] for item in run_code(data, "Format Call Records", [{"json": response}])]
    assert [c["isMissed"] for c in out] == [True, True, False]
    assert [c["callerNumber"] for c in out] == ["+15555550101", "+15555550102", "+15555550103"]


def test_repeat_missed_calls_need_two_from_one_number():
    data = load("call-log-sync.json")

    def call(number, missed):
        return {"json": {"callerNumber": number, "isMissed": missed, "createdAt": "2026-12-07T15:00:00Z"}}

    alert = run_code(data, "Flag Repeat Missed Calls", [call("+15555550101", True), call("+15555550101", True)])
    assert alert[0]["json"]["requiresAlert"] is True
    assert alert[0]["json"]["missedCallCount"] == 2

    quiet = run_code(data, "Flag Repeat Missed Calls", [
        call("+15555550101", True), call("+15555550101", False), call("+15555550102", True),
    ])
    assert quiet == [{"json": {"requiresAlert": False, "message": "No repeat missed calls detected"}}]
