#!/usr/bin/env python3
"""Require every applicable job from both consolidated blocking-CI contracts."""

import json
import os

from check_ci_results import validate
from hepta_blocking_ci_fanin import EXPECTED_JOBS as CURRENT_JOBS
from hepta_blocking_ci_fanin import allowed_skipped as current_allowed_skipped
from hepta_blocking_ci_fanin import check as current_check

SOURCE_JOBS = frozenset(
    {
        "scope",
        "hepta-contract-gate",
        "bazel",
        "blob-size-policy",
        "cargo-deny",
        "codespell",
        "ndu-v6",
        "repo-checks",
        "rust-ci",
        "sdk",
        "learning-operator-qualification",
        "hepta-scoped",
        "authbus-owner-replay",
        "recovery-owner-replay",
        "ledgerwriter-owner-replay",
        "taskflow-owner-replay",
        "taskflow-owner-current",
        "lightweight",
    }
)
EXPECTED_JOBS = CURRENT_JOBS | SOURCE_JOBS
BOOLEAN_INPUTS = (
    "NATIVE",
    "FULL_REPO",
    "WINDOWS_WAL",
    "MEMORY_FEDERATION",
    "LEARNING",
    "NDU_V6",
    "LEDGERWRITER_REPLAY_REQUESTED",
    "TASKFLOW_REPLAY_REQUESTED",
)


def source_allowed_skipped(environment):
    def scope_flag(name):
        value = environment.get(name)
        if value not in {"true", "false"}:
            raise ValueError(f"Blocking CI scope {name} must be true or false")
        return value == "true"

    learning = scope_flag("LEARNING")
    native = scope_flag("NATIVE")
    full = scope_flag("FULL_REPO")
    ndu_v6 = scope_flag("NDU_V6")
    if full and not native:
        raise ValueError("Blocking CI full repository scope requires native scope")

    replay_requested = environment["LEDGERWRITER_REPLAY_REQUESTED"] == "true"
    allowed = []
    if not ndu_v6:
        allowed.append("ndu-v6")
    if not replay_requested:
        allowed.append("ledgerwriter-owner-replay")
    if environment["EVENT_NAME"] != "pull_request":
        allowed.append("taskflow-owner-current")
    if environment["TASKFLOW_REPLAY_REQUESTED"] != "true":
        allowed.append("taskflow-owner-replay")
    if not (native or full):
        allowed.append("hepta-contract-gate")
    if not full:
        allowed += ["bazel", "cargo-deny", "repo-checks", "rust-ci", "sdk"]
    if not full or environment["EVENT_NAME"] != "pull_request":
        allowed += ["authbus-owner-replay", "recovery-owner-replay"]
    if not (learning or full):
        allowed.append("learning-operator-qualification")
    if not (native and not full):
        allowed.append("hepta-scoped")
    if not (not native and not full):
        allowed.append("lightweight")
    return set(allowed)


def check(needs, environment):
    for name in BOOLEAN_INPUTS:
        if environment.get(name) not in ("true", "false"):
            raise ValueError(
                f"Blocking CI {name} must be an explicit lowercase boolean"
            )
    if environment.get("EVENT_NAME") not in ("pull_request", "push"):
        raise ValueError(
            "Blocking CI EVENT_NAME must identify its actual PR or push trigger"
        )
    if environment["NDU_V6"] == "true" and environment["NATIVE"] != "true":
        raise ValueError("ndu_v6=true requires native=true")
    current_scope = tuple(
        environment[name]
        for name in ("NATIVE", "FULL_REPO", "WINDOWS_WAL", "MEMORY_FEDERATION")
    )
    current_allowed = current_allowed_skipped(*current_scope)
    source_allowed = source_allowed_skipped(environment)
    # A shared dependency may skip only if both original policies allow it.
    allowed = {
        job
        for job in EXPECTED_JOBS
        if (job not in CURRENT_JOBS or job in current_allowed)
        and (job not in SOURCE_JOBS or job in source_allowed)
    }
    # Validate the complete set before projecting either original policy.
    # Missing and unknown jobs therefore cannot disappear into a subset.
    validate(needs, allowed, set(EXPECTED_JOBS))
    current_check({job: needs[job] for job in CURRENT_JOBS}, *current_scope)
    validate({job: needs[job] for job in SOURCE_JOBS}, source_allowed, set(SOURCE_JOBS))


def main():
    try:
        check(json.loads(os.environ["NEEDS"]), os.environ)
    except (KeyError, ValueError, TypeError) as error:
        print(f"Blocking CI rejected: {error}")
        raise SystemExit(1) from None
    print("All applicable blocking CI dependencies from both contracts succeeded.")


if __name__ == "__main__":
    main()
