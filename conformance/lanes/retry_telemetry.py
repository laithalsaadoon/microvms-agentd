# SPDX-License-Identifier: Apache-2.0
"""Actual-AWS retry/launch observations (#674, #677), with a bounded request burst.

AWS need not throttle at any assumed quota. The report explicitly says whether a typed
throttle was observed; a quiet run proves launch telemetry but cannot prove live throttling.
One stable token and identical payload per binding limit this section to two intended VMs.
The shared image's baseline is excluded from independent, eventually consistent cleanup.

The first policy's burst is the token's first use, so its launches race one create. The
service accepts the winner and can answer a loser with HTTP 409, which the client types as
a platform error it doesn't retry: a conflict, not a throttle. Observed in CI's live run of
2026-12-25 in us-east-1, API 2025-09-09: seven of eight same-token concurrent `RunMicrovm`
calls answered HTTP 409 for each binding, and each token resolved to one VM. So a lost
create race is an outcome with its own check and its own count in the report, and every
other rejected launch still has to be a typed, retryable throttle. A later policy replays a
token that already has its VM, where no create is left to lose and a 409 is a failure.
"""

from __future__ import annotations

import json
import math
import os
import re
import secrets
import subprocess
import time
from collections.abc import Callable
from typing import Any

from harness.cli import Cli
from harness.constants import REPO
from harness.envelope import Envelope
from harness.observation import bounded_plane, listing_pages, retry_observation
from harness.results import Results

from lanes.bindings import BINDINGS, BUILD_TIMEOUT_SEC, BindingBuild

POLICIES = ({"maxAttempts": 1, "count": 8}, {"maxAttempts": 3, "count": 4})
BUDGET_SECONDS = 10
DRIVER_SECONDS = 15 * 60
CLEANUP_SECONDS = 180
VISIBILITY_SECONDS = 60
POLL_SECONDS = 2
BASELINE_SECONDS = 60
# The Node driver reads a rejection's code from `error.cause.message`, so the key alone
# doesn't make the value a code. Only this shape reaches the log.
CODE_SHAPE = re.compile(r"ERR_[A-Z0-9_]{1,60}")
# This log is public. The drivers read a rejection's HTTP status from the client's message,
# whose next words quote the service and can name an account, an ARN or a request. So the
# status travels as a number, and only a number in this range reaches the log.
HTTP_STATUSES = range(100, 600)
# The service model's `ConflictException`. The client never reads a reply's error type
# (only `ThrottlingException`, from the header), so the status is what names a conflict.
CONFLICT_STATUS = 409


def finite(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def metric_valid(value: Any, cap: int) -> bool:
    if not isinstance(value, dict):
        return False
    attempts, backoff = value.get("attemptCount"), value.get("backoffSeconds")
    return (
        type(attempts) is int
        and 1 <= attempts <= cap
        and finite(backoff)
        and backoff >= 0
        and (attempts != 1 or backoff == 0)
    )


def observed_after_ready(phase: dict, ready_at: float, binding: str) -> bool:
    if binding == "node":
        observed_ms = phase.get("observedAtMilliseconds")
        # Date.now() identifies [sample, sample + 1 ms), not an exact instant.
        # The caller selects the known driver; a report cannot widen this bound.
        return (
            type(observed_ms) is int
            and observed_ms > 0
            and finite(observed_ms)
            and ready_at < (observed_ms + 1) / 1000
        )
    observed = phase.get("observedAt")
    return binding == "python" and finite(observed) and ready_at <= observed


def phase_prefix(policy: dict) -> str:
    return f"retry maxAttempts={policy['maxAttempts']}"


def races_create(policy_index: int) -> bool:
    """Whether a phase's launches can race the token's first create: only the first's."""
    return policy_index == 0


def lost_create_race(row: Any, policy_index: int) -> bool:
    """Whether a rejected launch is one the service answered as a conflict over the create.

    The client lets a reply's `ThrottlingException` outrank its status, so a row it typed
    as throttled is a throttle whatever its status, and is held to a throttle's typing.
    """
    if not isinstance(row, dict) or row.get("accepted") is not False:
        return False
    details = row.get("details")
    throttled = isinstance(details, dict) and details.get("throttled") is True
    status = row.get("httpStatus")
    return (
        races_create(policy_index)
        and type(status) is int
        and status == CONFLICT_STATUS
        and not throttled
    )


def conflict_typed(row: dict) -> bool:
    """A conflict as the client types it: a platform error, refused once and not retried."""
    details = row.get("details")
    return (
        row.get("code") == "ERR_PLATFORM"
        and row.get("retryable") is False
        and isinstance(details, dict)
        and details.get("throttled") is False
        and metric_valid(details, 1)
    )


def verdicts(report: dict, binding: str = "python") -> list[tuple[str, bool]]:
    phases = report.get("phases") or []
    checks = [("reports both configured retry policies", len(phases) == len(POLICIES))]
    for index, policy in enumerate(POLICIES):
        phase = phases[index] if index < len(phases) else {}
        rows = phase.get("outcomes") or []
        accepted = [row for row in rows if row.get("accepted") is True]
        errors = [row for row in rows if row.get("accepted") is False]
        conflicts = [row for row in errors if lost_create_race(row, index)]
        prefix = phase_prefix(policy)
        # Ordinary transport/5xx failures retain five retries. The final throttle bit
        # cannot reveal those earlier failures, so do not infer an all-throttle sequence.
        cap = policy["maxAttempts"] + 5
        checks += [
            (
                f"{prefix} returns every bounded launch outcome",
                len(rows) == policy["count"]
                and len(accepted) + len(errors) == len(rows),
            ),
            (f"{prefix} accepts a launch", bool(accepted)),
            (
                f"{prefix} reports finite attempt and backoff telemetry",
                bool(accepted)
                and all(metric_valid(row.get("metrics"), cap) for row in accepted),
            ),
            (
                f"{prefix} leaves readiness timestamps absent before waiting",
                bool(accepted)
                and all(
                    isinstance(row.get("metrics"), dict)
                    and {"runningAt", "readyAt"} <= row["metrics"].keys()
                    and row["metrics"].get("runningAt") is None
                    and row["metrics"].get("readyAt") is None
                    for row in accepted
                ),
            ),
            (
                f"{prefix} exposes typed retryable throttles for rejected launches",
                all(
                    row.get("code") == "ERR_RETRYABLE"
                    and row.get("retryable") is True
                    and isinstance(row.get("details"), dict)
                    and row["details"].get("throttled") is True
                    and metric_valid(row["details"], cap)
                    for row in errors
                    if not lost_create_race(row, index)
                ),
            ),
        ]
        if races_create(index):
            checks.append(
                (
                    f"{prefix} reports a lost same-token create race as a conflict "
                    "it does not retry",
                    all(conflict_typed(row) for row in conflicts),
                )
            )
        ready = phase.get("ready") or {}
        running_at, ready_at = ready.get("runningAt"), ready.get("readyAt")
        started = phase.get("startedAt")
        checks.append(
            (
                f"{prefix} observes RUNNING before daemon readiness",
                metric_valid(ready, cap)
                and finite(running_at)
                and finite(ready_at)
                and finite(started)
                and 0 < started <= running_at <= ready_at
                and observed_after_ready(phase, ready_at, binding),
            )
        )
        checks.append(
            (
                f"{prefix} preserves launch attempts across readiness",
                bool(accepted)
                and all(
                    accepted[0].get("metrics", {}).get(key) == ready.get(key)
                    for key in ("attemptCount", "backoffSeconds")
                ),
            )
        )
    return checks


def typed(value: Any, *kinds: type) -> Any:
    """`value` when it's absent or exactly one of `kinds`, else only its type's name."""
    if value is None or type(value) in kinds:
        return value
    return f"<{type(value).__name__}>"


def http_status(value: Any) -> Any:
    """`value` when it's an HTTP status, else the word `unknown`."""
    known = type(value) is int and value in HTTP_STATUSES
    return value if known else "unknown"


def rejected_detail(report: Any, policy_index: int) -> str:
    """One phase's rejected launches, for the detail of a check that failed.

    Typed fields only, and each only at its own type: the drivers keep an error's
    message out of their report and `run_driver` keeps their raw output out of the log,
    so a string passes through here only when it has a code's shape. An absent field
    prints as None, and nothing raises: a malformed report still gets its verdicts.
    `httpStatus` is the failure reply's status, which the drivers read from the opening
    words of the client's message: `unknown` when the message doesn't open with one (a
    reply the client couldn't decode, a failure before any reply) and for any other value.
    """
    phases = report.get("phases") if isinstance(report, dict) else None
    in_range = isinstance(phases, list) and 0 <= policy_index < len(phases)
    phase = phases[policy_index] if in_range else None
    outcomes = phase.get("outcomes") if isinstance(phase, dict) else None
    outcomes = outcomes if isinstance(outcomes, list) else []
    rows = [row for row in outcomes if isinstance(row, dict)]
    rejected = []
    for row in rows:
        if row.get("accepted") is not False:
            continue
        code = row.get("code")
        coded = type(code) is str and CODE_SHAPE.fullmatch(code)
        details = row.get("details")
        details = details if isinstance(details, dict) else {}
        rejected.append(
            {
                "code": code if coded else typed(code),
                "retryable": typed(row.get("retryable"), bool),
                "throttled": typed(details.get("throttled"), bool),
                "attemptCount": typed(details.get("attemptCount"), int),
                "backoffSeconds": typed(details.get("backoffSeconds"), int, float),
                "httpStatus": http_status(row.get("httpStatus")),
            }
        )
    accepted = sum(row.get("accepted") is True for row in rows)
    return (
        f"outcomes={len(outcomes)} accepted={accepted} "
        f"rejectedCount={len(rejected)} rejected={rejected!r}"
    )


def failure_detail(report: Any, name: str) -> str:
    """The detail of the failing verdict `name`: its phase's launches, if it has one."""
    for index, policy in enumerate(POLICIES):
        if name.startswith(f"{phase_prefix(policy)} "):
            return rejected_detail(report, index)
    return ""


def run_driver(command: list[str], request: dict) -> tuple[dict, set[str], str]:
    """Retain partial accepted events on timeout; never log raw stdout/stderr."""
    failure = ""
    try:
        done = subprocess.run(
            command,
            input=json.dumps(request) + "\n",
            text=True,
            capture_output=True,
            timeout=DRIVER_SECONDS,
            cwd=REPO,
            check=False,
        )
        output = done.stdout
        if done.returncode:
            failure = "driver exited unsuccessfully"
    except subprocess.TimeoutExpired as error:
        output = error.stdout or ""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        failure = "driver exceeded bounded runtime"
    except OSError:
        return {}, set(), "driver could not start"
    report: dict = {}
    known: set[str] = set()
    for line in output.splitlines():
        try:
            event = json.loads(line)
            if event.get("event") == "accepted" and isinstance(event.get("vmId"), str):
                known.add(event["vmId"])
            elif event.get("event") == "report":
                report = event
            else:
                failure = failure or "driver reported failure"
        except (ValueError, AttributeError):
            failure = "driver returned invalid protocol"
    return report, known, failure


def inventory(plane: Any, image: str) -> dict[str, str]:
    found = {}
    # The service filters by the image's ARN, which is one page here instead of the
    # account's whole history. Given a name, the same filter answers with no VMs rather
    # than an error (measured 2026-10-18, us-east-1), so each item's ARN is still checked.
    for page in listing_pages(plane, "list_microvms", imageIdentifier=image):
        for item in page["items"]:
            if item.get("imageArn") == image:
                found[item["microvmId"]] = item["state"]
    return found


def cleanup(
    plane: Any,
    image: str,
    baseline: set[str],
    known: set[str],
    *,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    started = clock()
    owned = known - baseline
    while True:
        read_ok = True
        try:
            owned.update(set(inventory(plane, image)) - baseline)
        except Exception:  # noqa: BLE001 - continue cleaning known IDs after a listing error
            read_ok = False
        terminal = set()
        for vm in owned:
            try:
                state = plane.get_microvm(microvmIdentifier=vm).get("state")
                if state == "TERMINATED":
                    terminal.add(vm)
                elif state != "TERMINATING":
                    plane.terminate_microvm(microvmIdentifier=vm)
            except Exception:  # noqa: BLE001 - bounded retries also cover transient failures
                read_ok = False
        elapsed = clock() - started
        if read_ok and terminal == owned and elapsed >= VISIBILITY_SECONDS:
            return len(owned) <= len(BINDINGS)
        if elapsed >= CLEANUP_SECONDS:
            return False
        sleep(POLL_SECONDS)


def drive_retry_telemetry(
    cli: Cli,
    launched: Envelope,
    build: BindingBuild,
    aws: Any,
    results: Results,
    *,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    print("\n-- retry telemetry (#674, #677: bounded AWS launch probes) --")
    image = str(launched.data["imageIdentifier"])
    plane = bounded_plane(aws)
    # A failed baseline must stop before any driver launches: cleanup may only remove
    # VMs absent from a complete pre-launch snapshot of this shared image.
    baseline = retry_observation(
        lambda: set(inventory(plane, image)),
        deadline=clock() + BASELINE_SECONDS,
        clock=clock,
        sleep=sleep,
    )
    known: set[str] = set()
    built = build.wait(BUILD_TIMEOUT_SEC)
    try:
        for binding in BINDINGS:
            report: dict = {}
            command = built.commands.get(binding)
            failure = "binding was not built"
            if command:
                command = list(command)
                script_index = 2 if binding == "python" else 1
                command[script_index] = str(
                    REPO
                    / "conformance"
                    / "drivers"
                    / ("retry.py" if binding == "python" else "retry.mjs")
                )
                report, accepted, failure = run_driver(
                    command,
                    {
                        "region": cli.region,
                        "image": image,
                        "role": os.environ["MICROVM_EXECUTION_ROLE_ARN"],
                        "agentToken": secrets.token_hex(32),
                        "clientToken": secrets.token_hex(32),
                        "policies": POLICIES,
                        "budgetSeconds": BUDGET_SECONDS,
                        "lifetimeSeconds": DRIVER_SECONDS,
                        "runningTimeoutSeconds": 180,
                    },
                )
                known.update(accepted)
                results.check(
                    f"{binding} stable launch token resolves one VM", len(accepted) == 1
                )
            results.check(f"{binding} retry driver completes", not failure, failure)
            prefix = "BIND-3" if binding == "python" else "BIND-4"
            for name, ok in verdicts(report, binding):
                # A passing check prints as it always has; only a failure says what the
                # phase's launches were, which the summary line below can't.
                detail = "" if ok else failure_detail(report, name)
                results.check(f"{prefix} {binding} {name}", ok, detail)
            rows = [
                row
                for phase in report.get("phases", [])
                for row in phase.get("outcomes", [])
            ]
            details = [row.get("metrics") or row.get("details") or {} for row in rows]
            observed = any(detail.get("throttled") is True for detail in details)
            # A quiet run says so here, and so does one whose only rejections lost the
            # create race: neither proves throttle typing against AWS.
            conflicts = sum(
                lost_create_race(row, index)
                for index, phase in enumerate(report.get("phases", []))
                for row in phase.get("outcomes", [])
            )
            print(
                f"  {binding}: throttleObserved={str(observed).lower()} "
                f"attemptCounts={[detail.get('attemptCount') for detail in details]} "
                f"backoffSeconds={[detail.get('backoffSeconds') for detail in details]} "
                f"createConflicts={conflicts}"
            )
    finally:
        results.check(
            "retry probe independently terminates only new exact-image VMs",
            cleanup(plane, image, baseline, known),
        )
