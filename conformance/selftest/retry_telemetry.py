# SPDX-License-Identifier: Apache-2.0
"""Offline negative twins for the bounded retry lane and its independent cleanup."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from botocore.exceptions import ClientError
from harness.constants import REPO
from harness.observation import retry_observation
from harness.results import Results
from lanes.retry_telemetry import (
    POLICIES,
    bounded_plane,
    cleanup,
    drive_retry_telemetry,
    inventory,
    rejected_detail,
    run_driver,
    verdicts,
)

# The service filters a listing by an image's ARN and answers a name with no VMs, so the
# fakes' images are ARN-shaped and their listings honor that filter the same way.
IMAGE = "arn:aws:lambda:us-east-1:000000000000:microvm-image:image"
OTHER_IMAGE = "arn:aws:lambda:us-east-1:000000000000:microvm-image:other"
# Stands in for an error's message, which no driver reports and no check line may print.
UNTYPED = "selftest-untyped-canary"
# The client's wording for a refused call, then a message that only quotes that wording.
# The stub bindings raise the first under maxAttempts=1 and the second under maxAttempts=3.
REFUSED = f'RunMicrovm failed with HTTP 429: the service said "{UNTYPED}".'
MESSAGES = {1: REFUSED, 3: f"could not read the RunMicrovm response ({REFUSED})"}
PYTHON_BINDING = """
import time
class MicrovmError(Exception):
    code = 'ERR_RETRYABLE'
    retryable = True
    throttled = True
    def __init__(self, attempts):
        super().__init__(MESSAGES[attempts])
        self.attempt_count = attempts
        self.backoff_seconds = 0 if attempts == 1 else 0.3
class Region:
    @staticmethod
    def parse(value):
        return value
class Session:
    def __init__(self, attempts, ready=False):
        self.launch_metrics = dict(attempt_count=attempts, backoff_seconds=0,
                                   running_at=time.time() if ready else None,
                                   ready_at=time.time() if ready else None)
class Sandbox:
    microvm_id = 'fake-one'
    created = 0
    @staticmethod
    async def create_async(region, *, retry=None):
        assert region == 'us-east-1' and retry in ((1, 10), (3, 10))
        obj = Sandbox()
        obj.attempts = retry[0]
        obj.denied = Sandbox.created % 2 == 1
        Sandbox.created += 1
        return obj
    async def run_async(self, **kwargs):
        assert kwargs == dict(image_identifier='image', execution_role_arn='role',
            agent_token='canary-agent', client_token='canary-client', identity=False,
            wait=False, max_idle_sec=900, suspended_sec=900, max_duration_sec=900)
        if self.denied:
            raise MicrovmError(self.attempts)
        return Session(self.attempts)
    async def wait_until_running_async(self, *, timeout):
        assert timeout == 180
        return Session(self.attempts, True)
"""

NODE_BINDING = """
const assert = require('node:assert/strict');
// The driver samples before launch and after readiness, in that order per phase.
let clockReads = 0;
Date.now = () => ++clockReads % 2 === 1 ? 99000 : 101000;
class Session {
  constructor(attempts, ready = false) { this.attempts = attempts; this.ready = ready; }
  async launchMetrics() { return {attemptCount: this.attempts, backoffSeconds: 0,
    ...(this.ready ? {runningAt: 100, readyAt: 101.0005} : {})}; }
}
class Sandbox {
  static created = 0;
  static async create(region, retry) {
    assert.equal(region, 'us-east-1');
    assert.ok([1, 3].includes(retry.maxAttempts));
    assert.equal(retry.maxElapsedSeconds, 10);
    const obj = new Sandbox(); obj.attempts = retry.maxAttempts;
    obj.denied = Sandbox.created++ % 2 === 1; return obj;
  }
  async microvmId() { return 'fake-one'; }
  async run(opts) {
    assert.deepEqual(opts, {imageIdentifier: 'image', executionRoleArn: 'role',
      agentToken: 'canary-agent', clientToken: 'canary-client', identity: false,
      wait: false, maxIdleSec: 900, suspendedSec: 900, maxDurationSec: 900});
    if (this.denied) {
      const error = new Error(MESSAGES[this.attempts], {cause: new Error('ERR_RETRYABLE')});
      error.details = {attemptCount: this.attempts,
        backoffSeconds: this.attempts === 1 ? 0 : 0.3, throttled: true};
      throw error;
    }
    return new Session(this.attempts);
  }
  async waitUntilRunning(timeout) {
    assert.equal(timeout, 180); return new Session(this.attempts, true);
  }
}
module.exports = {Sandbox, Region: {parse: (value) => value},
  retryDetails: (error) => error.details, isRetryable: () => true};
"""


def check_drivers(results: Results) -> None:
    request = {
        "region": "us-east-1",
        "image": "image",
        "role": "role",
        "agentToken": "canary-agent",
        "clientToken": "canary-client",
        "policies": POLICIES,
        "budgetSeconds": 10,
        "lifetimeSeconds": 900,
        "runningTimeoutSeconds": 180,
    }
    driver = REPO / "conformance" / "drivers"
    python = (
        "import sys, types, runpy; stub=types.ModuleType('microvms'); "
        f"stub.MESSAGES={MESSAGES!r}; "
        f"exec({PYTHON_BINDING!r}, stub.__dict__); sys.modules['microvms']=stub; "
        f"runpy.run_path({str(driver / 'retry.py')!r}, run_name='__main__')"
    )
    with tempfile.TemporaryDirectory() as tmp:
        stub = Path(tmp) / "binding.cjs"
        stub.write_text(f"const MESSAGES = {json.dumps(MESSAGES)};" + NODE_BINDING)
        commands = {
            "python": [sys.executable, "-I", "-c", python],
            "node": ["node", str(driver / "retry.mjs"), str(stub)],
        }
        for binding, command in commands.items():
            data, known, failure = run_driver(command, request)
            results.check(
                f"retry {binding} driver forwards policy and stable launch fields",
                not failure
                and known == {"fake-one"}
                and all(ok for _, ok in verdicts(data, binding)),
            )
            # Every other launch is refused, so four of the first phase and two of the
            # second. The status is a number where the message opens with it, and absent
            # where a message only quotes one; the rest of either message stays behind.
            statuses = json.dumps(
                [
                    [
                        row.get("httpStatus")
                        for row in phase.get("outcomes", [])
                        if row.get("accepted") is False
                    ]
                    for phase in data.get("phases", [])
                ]
            )
            status_only = (
                statuses == "[[429, 429, 429, 429], [null, null]]"
                and UNTYPED not in json.dumps(data)
            )
            results.check(
                f"retry {binding} driver reports a rejection's HTTP status "
                "and no other part of its message",
                status_only,
                "" if status_only else statuses[:200],
            )
            if binding == "node":
                results.check(
                    "retry node driver reports raw millisecond observations",
                    bool(data.get("phases"))
                    and all(
                        type(phase.get("observedAtMilliseconds")) is int
                        and phase["observedAtMilliseconds"] == 101000
                        for phase in data["phases"]
                    ),
                )


def report(*, throttled: bool = True) -> dict:
    phases = []
    for policy in POLICIES:
        metrics = {
            "attemptCount": 1,
            "backoffSeconds": 0,
            "runningAt": None,
            "readyAt": None,
        }
        success = {"accepted": True, "metrics": metrics}
        error = {
            "accepted": False,
            "code": "ERR_RETRYABLE",
            "retryable": True,
            "details": {
                "attemptCount": policy["maxAttempts"],
                "backoffSeconds": 0 if policy["maxAttempts"] == 1 else 0.3,
                "throttled": True,
            },
        }
        phases.append(
            {
                "outcomes": [success]
                + [
                    copy.deepcopy(error if throttled else success)
                    for _ in range(policy["count"] - 1)
                ],
                "ready": {**metrics, "runningAt": 100, "readyAt": 101},
                "startedAt": 99,
                "observedAt": 102,
            }
        )
    return {"phases": phases}


class Plane:
    def __init__(self, *, stuck: bool = False) -> None:
        self.states = {
            "baseline": "RUNNING",
            "hidden": "RUNNING",
            "delayed": "RUNNING",
            "other-image": "RUNNING",
        }
        self.listings = 0
        self.params: list[dict[str, Any]] = []
        self.terminated: set[str] = set()
        self.stuck = stuck

    def get_paginator(self, operation: str) -> SimpleNamespace:
        assert operation == "list_microvms"

        def paginate(**params: Any) -> list[dict]:
            self.params.append(params)
            self.listings += 1
            ids = ["baseline", "other-image"] + (
                ["delayed"] if self.listings > 1 else []
            )
            rows = [
                {
                    "microvmId": key,
                    "state": self.states[key],
                    "imageArn": OTHER_IMAGE if key == "other-image" else IMAGE,
                }
                for key in ids
            ]
            if "imageIdentifier" in params:
                wanted = params["imageIdentifier"]
                rows = [
                    row
                    for row in rows
                    if wanted.startswith("arn:") and row["imageArn"] == wanted
                ]
            return [{"items": rows[:1]}, {"items": rows[1:]}]

        return SimpleNamespace(paginate=paginate)

    def get_microvm(self, *, microvmIdentifier: str) -> dict:
        return {"state": self.states[microvmIdentifier]}

    def terminate_microvm(self, *, microvmIdentifier: str) -> None:
        self.terminated.add(microvmIdentifier)
        if not self.stuck:
            self.states[microvmIdentifier] = "TERMINATED"


def clean(plane: Plane) -> bool:
    now = [0.0]

    def sleep(seconds: float) -> None:
        now[0] += seconds

    return cleanup(
        plane, IMAGE, {"baseline"}, {"hidden"}, clock=lambda: now[0], sleep=sleep
    )


PLATFORM_FIELDS = (
    "{'code': 'ERR_PLATFORM', 'retryable': False, 'throttled': False, "
    "'attemptCount': 1, 'backoffSeconds': 0.0, 'httpStatus': "
)
PLATFORM_ROW = PLATFORM_FIELDS + "'unknown'}"
ABSENT_ROW = (
    "{'code': None, 'retryable': None, 'throttled': None, "
    "'attemptCount': None, 'backoffSeconds': None, 'httpStatus': 'unknown'}"
)
THROTTLE_CHECK = (
    "retry maxAttempts=1 exposes typed retryable throttles for rejected launches"
)
REPLAY_THROTTLE_CHECK = (
    "retry maxAttempts=3 exposes typed retryable throttles for rejected launches"
)
CONFLICT_CHECK = (
    "retry maxAttempts=1 reports a lost same-token create race as a conflict "
    "it does not retry"
)
# A launch that lost the same-token create race, as both drivers reported each of the
# seven in CI's live run of 2026-12-25 (us-east-1).
CONFLICT = {
    "accepted": False,
    "code": "ERR_PLATFORM",
    "retryable": False,
    "httpStatus": 409,
    "details": {"attemptCount": 1, "backoffSeconds": 0.0, "throttled": False},
}


def rejecting_report(row: dict) -> dict:
    """`report()` with `row` as one of its first phase's rejected launches."""
    data = report()
    for phase in data["phases"]:
        phase["observedAtMilliseconds"] = 102000
    data["phases"][0]["outcomes"][1] = row
    return data


def raced_report() -> dict:
    """The live run's shape: one launch accepted, the burst's others lost the create race."""
    data = report(throttled=False)
    for phase in data["phases"]:
        phase["observedAtMilliseconds"] = 102000
    outcomes = data["phases"][0]["outcomes"]
    outcomes[1:] = [copy.deepcopy(CONFLICT) for _ in outcomes[1:]]
    return data


def driven_lines(data: dict, marker: str = "BIND-") -> list[str]:
    """The lines with `marker` that the lane prints when both drivers report `data`.

    By default those are its check lines; `throttleObserved=` selects each binding's report.
    """
    output = io.StringIO()
    built = SimpleNamespace(
        commands={"python": ["python", "-I", "old"], "node": ["node", "old", "addon"]}
    )
    with (
        patch("lanes.retry_telemetry.bounded_plane", return_value=Plane()),
        patch("lanes.retry_telemetry.run_driver", return_value=(data, {"new"}, "")),
        patch("lanes.retry_telemetry.cleanup", return_value=True),
        patch.dict("os.environ", {"MICROVM_EXECUTION_ROLE_ARN": "role"}),
        contextlib.redirect_stdout(output),
    ):
        drive_retry_telemetry(
            SimpleNamespace(region="us-east-1"),
            SimpleNamespace(data={"imageIdentifier": IMAGE}),
            SimpleNamespace(wait=lambda _timeout: built),
            None,
            Results(probe=True),
        )
    return [line for line in output.getvalue().splitlines() if marker in line]


def check_failure_detail(results: Results) -> None:
    """A failing check names its phase's rejected launches, by typed fields alone."""
    lines = driven_lines(
        rejecting_report(
            {
                "accepted": False,
                "code": "ERR_PLATFORM",
                "retryable": False,
                "details": {
                    "attemptCount": 1,
                    "backoffSeconds": 0.0,
                    "throttled": False,
                },
                "message": UNTYPED,
                "vmId": UNTYPED,
            }
        )
    )
    probes = [line for line in lines if line.startswith("  PROBE ")]
    # `Results.check` prints a detail on a pass too, so each is given only on a failure.
    named = [line.split(" — ")[0] for line in probes] == [
        f"  PROBE BIND-3 python {THROTTLE_CHECK}",
        f"  PROBE BIND-4 node {THROTTLE_CHECK}",
    ] and all(
        " — outcomes=8 accepted=1 rejectedCount=7 rejected=[" in line
        and line.count(PLATFORM_ROW) == 1
        and line.count("'code': 'ERR_RETRYABLE'") == 6
        for line in probes
    )
    results.check(
        "retry telemetry names a failing check's rejected launches by typed fields",
        named,
        "" if named else repr(probes),
    )
    passes = [line for line in lines if line.startswith("  PASS  ")]
    detailed = [line for line in passes if " — " in line]
    results.check(
        "retry telemetry leaves a passing check's line without a detail",
        len(passes) + len(probes) == len(lines) and bool(passes) and not detailed,
        repr(detailed) if detailed else "",
    )

    # Each field at the wrong type, and prose where the code belongs.
    hostile = {
        "accepted": False,
        "code": f"ERR_PLATFORM: {UNTYPED}",
        "retryable": UNTYPED,
        "details": {
            "attemptCount": True,
            "backoffSeconds": [UNTYPED],
            "throttled": {UNTYPED: UNTYPED},
        },
        "message": UNTYPED,
    }
    detail = rejected_detail(rejecting_report(hostile), 0)
    wrong_types = (
        "{'code': '<str>', 'retryable': '<str>', 'throttled': '<dict>', "
        "'attemptCount': '<bool>', 'backoffSeconds': '<list>', 'httpStatus': 'unknown'}"
    )
    typed_only = (
        not any(UNTYPED in line for line in lines)
        and UNTYPED not in detail
        and wrong_types in detail
    )
    results.check(
        "retry telemetry keeps untyped report fields out of a failing check's detail",
        typed_only,
        "" if typed_only else detail,
    )

    empty = "outcomes=0 accepted=0 rejectedCount=0 rejected=[]"
    absent = (
        f"outcomes=4 accepted=0 rejectedCount=2 rejected=[{ABSENT_ROW}, {ABSENT_ROW}]"
    )
    malformed = [
        (None, empty),
        ([], empty),
        ({}, empty),
        ({"phases": None}, empty),
        ({"phases": UNTYPED}, empty),
        ({"phases": [None]}, empty),
        ({"phases": [{"outcomes": UNTYPED}]}, empty),
        (
            {
                "phases": [
                    {
                        "outcomes": [
                            None,
                            UNTYPED,
                            {"accepted": False},
                            {"accepted": False, "details": UNTYPED},
                        ]
                    }
                ]
            },
            absent,
        ),
    ]
    built = []
    for data, _ in malformed:
        try:
            built.append(rejected_detail(data, 0))
        except Exception as error:  # noqa: BLE001 - the raise is the finding
            built.append(f"raised {type(error).__name__}")
    probes = [
        line
        for line in driven_lines(rejecting_report({"accepted": False}))
        if line.startswith("  PROBE ")
    ]
    tolerated = (
        built == [expected for _, expected in malformed]
        and len(probes) == 2
        and all(line.count(ABSENT_ROW) == 1 for line in probes)
    )
    results.check(
        "retry telemetry builds a failing check's detail from a malformed report",
        tolerated,
        "" if tolerated else repr(built + probes),
    )


def check_status_detail(results: Results) -> None:
    """A rejected launch's row names its reply's HTTP status, as a status and nothing else."""
    platform = {
        "accepted": False,
        "code": "ERR_PLATFORM",
        "retryable": False,
        "details": {"attemptCount": 1, "backoffSeconds": 0.0, "throttled": False},
    }
    probes = [
        line
        for line in driven_lines(rejecting_report({**platform, "httpStatus": 402}))
        if line.startswith("  PROBE ")
    ]
    # The six rejections `report()` supplies carry no status, so theirs reads `unknown`.
    named = len(probes) == 2 and all(
        line.count(PLATFORM_FIELDS + "402}") == 1
        and line.count("'httpStatus': 'unknown'}") == 6
        for line in probes
    )
    results.check(
        "retry telemetry names a failing check's rejected launches by HTTP status",
        named,
        "" if named else repr(probes),
    )

    def row(status: Any) -> str:
        detail = rejected_detail(
            rejecting_report({**platform, "httpStatus": status}), 0
        )
        return detail.split("'httpStatus': ")[1].split("}")[0]

    malformed = [
        UNTYPED,
        "409",
        f"409 {UNTYPED}",
        True,
        409.0,
        99,
        600,
        -409,
        [409],
        {UNTYPED: 409},
        None,
    ]
    printed = [row(status) for status in malformed] + [row(100), row(599)]
    shaped = printed == ["'unknown'"] * len(malformed) + ["100", "599"]
    results.check(
        "retry telemetry keeps a malformed HTTP status out of a failing check's detail",
        shaped,
        "" if shaped else repr(printed),
    )


def check_create_conflict(results: Results) -> None:
    """A lost same-token create race is a named outcome; nothing else is excused by it."""
    for binding in ("python", "node"):
        results.check(
            f"retry telemetry accepts a {binding} burst whose rejections "
            "all lost the create race",
            all(ok for _, ok in verdicts(raced_report(), binding)),
        )
    names = [name for name, _ in verdicts(raced_report())]
    results.check(
        "retry telemetry checks a create conflict in the phase that races the create alone",
        names.count(CONFLICT_CHECK) == 1
        and [name for name in names if "create race" in name] == [CONFLICT_CHECK],
    )

    def verdict(row: dict, name: str, phase: int = 0) -> bool | None:
        data = raced_report()
        data["phases"][phase]["outcomes"][1] = row
        return dict(verdicts(data)).get(name)

    def conflict(**fields: Any) -> dict:
        row = copy.deepcopy(CONFLICT)
        details = fields.pop("details", {})
        row.update(fields)
        row["details"].update(details)
        return row

    throttle = conflict(
        code="ERR_RETRYABLE", retryable=True, details={"throttled": True}
    )
    # A reply's `ThrottlingException` outranks its status in the client, so a 409 it typed
    # as throttled is a throttle: held to a throttle's typing and not to a conflict's.
    results.check(
        "retry telemetry holds a throttled 409 to a throttle's typing",
        verdict(throttle, THROTTLE_CHECK) is True
        and verdict(throttle, CONFLICT_CHECK) is True
        and verdict(conflict(details={"throttled": True}), THROTTLE_CHECK) is False,
    )
    results.check(
        "retry telemetry rejects a create conflict in a phase that replays the token",
        verdict(conflict(), REPLAY_THROTTLE_CHECK, 1) is False,
    )
    # Typed exactly as a conflict is, under every status but the conflict's.
    others = {
        "400": 400,
        "402": 402,
        "404": 404,
        "410": 410,
        "a string": "409",
        "a float": 409.0,
        "a boolean": True,
        "nothing": None,
    }
    for name, status in others.items():
        results.check(
            f"retry telemetry rejects a rejection whose status is {name} "
            "as neither a throttle nor a create conflict",
            verdict(conflict(httpStatus=status), THROTTLE_CHECK) is False,
        )
    mistyped = {
        "with a retryable code": conflict(code="ERR_RETRYABLE"),
        "marked retryable": conflict(retryable=True),
        "with no throttle bit": conflict(details={"throttled": None}),
        "that was retried": conflict(
            details={"attemptCount": 2, "backoffSeconds": 0.3}
        ),
        "that reports backoff": conflict(details={"backoffSeconds": 0.3}),
        "with no telemetry": {**conflict(), "details": None},
    }
    for name, row in mistyped.items():
        results.check(
            f"retry telemetry rejects a create conflict {name}",
            verdict(row, CONFLICT_CHECK) is False,
        )

    # What the lane prints: a rejection it refuses keeps its status in the failing line,
    # and each binding's report says what the run did and did not observe.
    probes = [
        line
        for line in driven_lines(
            rejecting_report({**conflict(httpStatus=400), "message": UNTYPED})
        )
        if line.startswith("  PROBE ")
    ]
    named = [line.split(" — ")[0] for line in probes] == [
        f"  PROBE BIND-3 python {THROTTLE_CHECK}",
        f"  PROBE BIND-4 node {THROTTLE_CHECK}",
    ] and all(
        line.count(PLATFORM_FIELDS + "400}") == 1 and UNTYPED not in line
        for line in probes
    )
    results.check(
        "retry telemetry fails a rejection that is neither a throttle nor a create "
        "conflict, with its HTTP status",
        named,
        "" if named else repr(probes),
    )
    quiet = driven_lines(raced_report(), "throttleObserved=")
    said = (
        not [line for line in driven_lines(raced_report()) if "  PASS  " not in line]
        and len(quiet) == 2
        and all(
            "throttleObserved=false " in line and line.endswith(" createConflicts=7")
            for line in quiet
        )
    )
    results.check(
        "retry telemetry passes a run that lost create races, saying it observed "
        "no throttle and counting the conflicts",
        said,
        "" if said else repr(quiet),
    )
    throttled = report()
    for phase in throttled["phases"]:
        phase["observedAtMilliseconds"] = 102000
    throttled["phases"][0]["outcomes"][1] = conflict()
    loud = driven_lines(throttled, "throttleObserved=")
    said = len(loud) == 2 and all(
        "throttleObserved=true " in line and line.endswith(" createConflicts=1")
        for line in loud
    )
    results.check(
        "retry telemetry says a throttled run observed a throttle beside its "
        "create conflicts",
        said,
        "" if said else repr(loud),
    )
    silent = report(throttled=False)
    for phase in silent["phases"]:
        phase["observedAtMilliseconds"] = 102000
    none = driven_lines(silent, "throttleObserved=")
    said = len(none) == 2 and all(
        "throttleObserved=false " in line and line.endswith(" createConflicts=0")
        for line in none
    )
    results.check(
        "retry telemetry says a run with every launch accepted observed no throttle "
        "and no create conflict",
        said,
        "" if said else repr(none),
    )


def check_retry_telemetry(results: Results) -> None:
    check_baseline_retries(results)
    check_drivers(results)
    check_observation_resolution(results)
    check_failure_detail(results)
    check_status_detail(results)
    check_create_conflict(results)
    calls = []
    bounded_plane(
        SimpleNamespace(client=lambda *args, **kwargs: calls.append((args, kwargs)))
    )
    config = calls[0][1]["config"]
    results.eq(
        "retry cleanup bounds each SDK call without automatic retries",
        (config.connect_timeout, config.read_timeout, config.retries),
        (5, 5, {"max_attempts": 0}),
    )
    for throttled in (False, True):
        results.check(
            f"retry telemetry accepts valid observations with throttle={throttled}",
            all(ok for _, ok in verdicts(report(throttled=throttled))),
        )

    bad = report()
    bad["phases"] = []
    results.check(
        "retry telemetry rejects an empty report",
        verdicts(bad)[0][1] is False,
    )
    mutations = {
        "missing launch outcome": lambda p: p["outcomes"].pop(),
        "unknown outcome": lambda p: p["outcomes"][0].pop("accepted"),
        "missing launch metrics": lambda p: p["outcomes"][0].pop("metrics"),
        "excess attempts": lambda p: p["outcomes"][0]["metrics"].update(
            attemptCount=99
        ),
        "negative backoff": lambda p: p["outcomes"][0]["metrics"].update(
            attemptCount=2, backoffSeconds=-1
        ),
        "nonfinite backoff": lambda p: p["outcomes"][0]["metrics"].update(
            backoffSeconds=float("nan")
        ),
        "invented single-attempt backoff": lambda p: p["outcomes"][0]["metrics"].update(
            backoffSeconds=1
        ),
        "missing pre-wait timestamp": lambda p: p["outcomes"][0]["metrics"].pop(
            "runningAt"
        ),
        "premature readiness": lambda p: p["outcomes"][0]["metrics"].update(
            readyAt=100
        ),
        "untyped throttle": lambda p: p["outcomes"][1]["details"].update(
            throttled=False
        ),
        "wrong throttle code": lambda p: p["outcomes"][1].update(code="ERR_PLATFORM"),
        "nonretryable throttle": lambda p: p["outcomes"][1].update(retryable=False),
        "missing throttle telemetry": lambda p: p["outcomes"][1].pop("details"),
        "missing ready timestamp": lambda p: p["ready"].pop("readyAt"),
        "reversed phase timestamps": lambda p: p["ready"].update(readyAt=99),
        "stale RUNNING timestamp": lambda p: p["ready"].update(runningAt=98),
        "future readiness timestamp": lambda p: p["ready"].update(readyAt=103),
        "changed launch attempts": lambda p: p["ready"].update(attemptCount=2),
        "changed launch backoff": lambda p: p["ready"].update(backoffSeconds=1),
        "missing successful launch": lambda p: p["outcomes"].__setitem__(
            0, p["outcomes"][1]
        ),
    }
    targets = {
        "missing launch outcome": "returns every bounded launch outcome",
        "unknown outcome": "returns every bounded launch outcome",
        "missing launch metrics": "reports finite attempt and backoff telemetry",
        "excess attempts": "reports finite attempt and backoff telemetry",
        "negative backoff": "reports finite attempt and backoff telemetry",
        "nonfinite backoff": "reports finite attempt and backoff telemetry",
        "invented single-attempt backoff": "reports finite attempt and backoff telemetry",
        "missing pre-wait timestamp": "leaves readiness timestamps absent before waiting",
        "premature readiness": "leaves readiness timestamps absent before waiting",
        "untyped throttle": "exposes typed retryable throttles for rejected launches",
        "wrong throttle code": "exposes typed retryable throttles for rejected launches",
        "nonretryable throttle": "exposes typed retryable throttles for rejected launches",
        "missing throttle telemetry": "exposes typed retryable throttles for rejected launches",
        "missing ready timestamp": "observes RUNNING before daemon readiness",
        "reversed phase timestamps": "observes RUNNING before daemon readiness",
        "stale RUNNING timestamp": "observes RUNNING before daemon readiness",
        "future readiness timestamp": "observes RUNNING before daemon readiness",
        "changed launch attempts": "preserves launch attempts across readiness",
        "changed launch backoff": "preserves launch attempts across readiness",
        "missing successful launch": "accepts a launch",
    }
    for name, mutate in mutations.items():
        bad = report()
        mutate(bad["phases"][0])
        results.check(
            f"retry telemetry rejects {name}",
            dict(verdicts(bad)).get(f"retry maxAttempts=1 {targets[name]}") is False,
        )

    plane = Plane()
    results.check(
        "retry inventory uses the exact image and every page",
        inventory(plane, IMAGE) == {"baseline": "RUNNING"},
    )
    results.check(
        "retry cleanup finds delayed and hidden VMs without touching the baseline",
        clean(plane)
        and plane.terminated == {"hidden", "delayed"}
        and plane.states["baseline"] == plane.states["other-image"] == "RUNNING",
    )
    results.check(
        "retry cleanup rejects a VM that never terminates", not clean(Plane(stuck=True))
    )

    # Real subprocess protocol: keep accepted IDs even when the final report is lost.
    source = (
        "import sys; sys.stdin.readline(); print("
        + repr(json.dumps({"event": "accepted", "vmId": "partial"}))
        + ", flush=True); sys.exit(3)"
    )
    data, known, failure = run_driver(
        [sys.executable, "-I", "-c", source], {"agentToken": "selftest-canary"}
    )
    results.check(
        "retry driver preserves accepted IDs after a failed process",
        data == {}
        and known == {"partial"}
        and bool(failure)
        and "selftest-canary" not in failure,
    )
    source = "import sys; sys.stdin.readline(); print('not-json')"
    _, _, failure = run_driver([sys.executable, "-I", "-c", source], {})
    results.eq(
        "retry driver rejects malformed protocol without logging raw output",
        failure,
        "driver returned invalid protocol",
    )
    source = (
        "import sys,time; sys.stdin.readline(); print("
        + repr(json.dumps({"event": "accepted", "vmId": "partial"}))
        + ", flush=True); time.sleep(5)"
    )
    with patch("lanes.retry_telemetry.DRIVER_SECONDS", 0.2):
        data, known, failure = run_driver([sys.executable, "-I", "-c", source], {})
    results.check(
        "retry driver preserves accepted IDs after its deadline",
        data == {}
        and known == {"partial"}
        and failure == "driver exceeded bounded runtime",
    )


def check_baseline_retries(results: Results) -> None:
    """A partial or failed baseline never becomes permission to clean existing VMs."""
    target = "ThrottlingException"
    for code in (target, "AccessDeniedException", "persistent throttle"):
        calls: list[str] = []
        elapsed = [0.0]

        def snapshot() -> dict[str, str]:
            calls.append("snapshot")
            if len(calls) == 1 or code != target:
                raise ClientError(
                    {
                        "Error": {
                            "Code": target if code == "persistent throttle" else code
                        }
                    },
                    "ListMicrovms",
                )
            return {"existing": "RUNNING"}

        failure = None
        value = None
        try:
            value = retry_observation(
                snapshot,
                deadline=3,
                clock=lambda: elapsed[0],
                sleep=lambda seconds: elapsed.__setitem__(0, elapsed[0] + seconds),
            )
        except ClientError as error:
            failure = error.response["Error"]["Code"]
        results.check(
            f"observer read handles {code} without inventing a snapshot",
            (value == {"existing": "RUNNING"} and failure is None and len(calls) == 2)
            if code == target
            else value is None
            and failure == (target if code == "persistent throttle" else code)
            and len(calls) == (2 if code == "persistent throttle" else 1)
            and elapsed[0] <= 3,
        )

    for failure_code in (None, target, "AccessDeniedException"):
        calls = []
        listed: list[dict] = []
        elapsed = [0.0]

        class SnapshotPlane:
            def get_paginator(self, operation: str) -> SimpleNamespace:
                assert operation == "list_microvms"

                def pages(**params):
                    calls.append("listing")
                    listed.append(params)
                    if not params.get("imageIdentifier", "").startswith("arn:"):
                        return
                    yield {
                        "items": [
                            {
                                "microvmId": "existing",
                                "imageArn": IMAGE,
                                "state": "RUNNING",
                            }
                        ]
                    }
                    if failure_code or calls.count("listing") == 1:
                        raise ClientError(
                            {"Error": {"Code": failure_code or target}}, "ListMicrovms"
                        )
                    yield {
                        "items": [
                            {
                                "microvmId": "second",
                                "imageArn": IMAGE,
                                "state": "RUNNING",
                            }
                        ]
                    }

                return SimpleNamespace(paginate=pages)

        def wait(_timeout):
            calls.append("build")
            return SimpleNamespace(
                commands={
                    "python": ["python", "-I", "old"],
                    "node": ["node", "old", "addon"],
                }
            )

        def driver(_command, _request):
            calls.append("driver")
            data = report()
            for phase in data["phases"]:
                phase["observedAtMilliseconds"] = 102000
            return data, {"new"}, ""

        def clean(_plane, _image, baseline, known):
            calls.append("cleanup")
            return baseline == {"existing", "second"} and known == {"new"}

        probe = Results(probe=True)
        caught = False
        with (
            patch("lanes.retry_telemetry.BASELINE_SECONDS", 3),
            patch("lanes.retry_telemetry.bounded_plane", return_value=SnapshotPlane()),
            patch("lanes.retry_telemetry.run_driver", side_effect=driver),
            patch("lanes.retry_telemetry.cleanup", side_effect=clean),
            patch.dict("os.environ", {"MICROVM_EXECUTION_ROLE_ARN": "role"}),
        ):
            try:
                drive_retry_telemetry(
                    SimpleNamespace(region="us-east-1"),
                    SimpleNamespace(data={"imageIdentifier": IMAGE}),
                    SimpleNamespace(wait=wait),
                    None,
                    probe,
                    clock=lambda: elapsed[0],
                    sleep=lambda seconds: elapsed.__setitem__(0, elapsed[0] + seconds),
                )
            except ClientError:
                caught = True
        results.check(
            "retry probe stops before drivers on an exhausted baseline"
            if failure_code == target
            else "retry probe stops before drivers on a nonretryable baseline"
            if failure_code
            else "retry probe rebuilds a throttled baseline before drivers and cleanup",
            caught
            and calls == ["listing"] * (2 if failure_code == target else 1)
            and not probe.passed
            if failure_code
            else not caught
            and calls == ["listing", "listing", "build", "driver", "driver", "cleanup"]
            and not probe.failed,
        )
        if failure_code is None:
            results.check(
                "retry probe lists only its image's VMs, 50 to a page",
                listed
                == [{"imageIdentifier": IMAGE, "PaginationConfig": {"PageSize": 50}}]
                * 2,
                repr(listed),
            )


def check_observation_resolution(results: Results) -> None:
    data = report()
    for phase in data["phases"]:
        phase["ready"]["readyAt"] = 101.0005
        phase["observedAt"] = 101.0
        phase["observedAtMilliseconds"] = 101000
    target = "retry maxAttempts=1 observes RUNNING before daemon readiness"
    results.check(
        "retry telemetry accepts readiness within the Node observation millisecond",
        all(ok for _, ok in verdicts(data, "node")),
    )
    results.check(
        "retry telemetry keeps Python observation timestamps strict",
        dict(verdicts(data, "python"))[target] is False,
    )
    data["phases"][0]["ready"]["readyAt"] = 101.001
    results.check(
        "retry telemetry rejects readiness at the next Node millisecond",
        dict(verdicts(data, "node"))[target] is False,
    )
    data["phases"][0]["ready"]["readyAt"] = 101.0005
    for observed in (None, True, -1, 0, 101000.0, float("nan"), float("inf")):
        data["phases"][0]["observedAtMilliseconds"] = observed
        results.check(
            f"retry telemetry rejects malformed Node observation {observed!r}",
            dict(verdicts(data, "node"))[target] is False,
        )
    data["phases"][0].pop("observedAtMilliseconds")
    results.check(
        "retry telemetry rejects a missing Node observation",
        dict(verdicts(data, "node"))[target] is False,
    )
