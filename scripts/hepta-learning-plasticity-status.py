#!/usr/bin/env python3
"""Report expiring observations of explicitly listed learning.plasticity commands.

Only hepta_ci_exec v1 records with matching clean source identities and unchanged
logs can be passed observations. This artifact does not prove module completion,
all shards, required workflows, target-host qualification, acceptance or release.
"""

import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

import hepta_ci_exec

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TTL_HOURS = 336
MAX_RECEIPTS = 32
MAX_RECORD_BYTES = 128 * 1024
MAX_LOG_BYTES = 64 * 1024 * 1024
MAX_TOTAL_LOG_BYTES = 256 * 1024 * 1024
MAX_BINDING_BYTES = 2 * 1024 * 1024
MAX_WORKFLOW_BYTES = 64 * 1024
BINDINGS = {
    "implementationMap": "docs/modules/learning.plasticity/IMPLEMENTATION_MAP.json",
    "hostProfile": "docs/modules/learning.plasticity/OPERATIONS.md",
}
WORKFLOWS = (
    "CI required",
    "Architecture required",
    "Hepta Agentd process qualification",
    "Hepta Lane F shadow qualification",
    "live runtime structural canary",
)


class InvalidReceipt(ValueError):
    def __init__(self, message: str, state: str = "invalid") -> None:
        super().__init__(message)
        self.state = state


def require(condition: bool, message: str, state: str = "invalid") -> None:
    if not condition:
        raise InvalidReceipt(message, state)


def git(*args: str) -> str:
    return hepta_ci_exec.git(*args, repository=ROOT)


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def read_regular(path: Path, maximum: int) -> bytes:
    """Read one bounded regular file; reject links and concurrent replacement."""
    initial = path.lstat()
    require(stat.S_ISREG(initial.st_mode), f"not a regular file: {path}")
    require(initial.st_size <= maximum, f"file exceeds {maximum} bytes: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(
            stat.S_ISREG(before.st_mode)
            and (before.st_dev, before.st_ino) == (initial.st_dev, initial.st_ino),
            f"file changed before reading: {path}",
        )
        data = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    final = path.lstat()

    def identity(value: os.stat_result) -> tuple:
        return (
            value.st_dev,
            value.st_ino,
            value.st_mode,
            value.st_size,
            value.st_mtime_ns,
            value.st_ctime_ns,
        )

    require(
        len(data) <= maximum
        and len(data) == before.st_size
        and identity(initial) == identity(before) == identity(after) == identity(final),
        f"file changed or exceeded its bound: {path}",
    )
    return data


def json_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def parse_json(raw: bytes) -> object:
    def invalid_constant(value: str) -> None:
        raise InvalidReceipt(f"invalid JSON number: {value}")

    return json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=json_object,
        parse_constant=invalid_constant,
    )


def parse_receipt(raw: str) -> tuple[str, Path]:
    name, separator, value = raw.partition("=")
    if (
        not separator
        or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", name) is None
        or not value
        or len(value) > 4096
    ):
        raise argparse.ArgumentTypeError(
            "receipt must be NAME=PATH with a bounded name"
        )
    return name, Path(value)


def timestamp(value: object) -> dt.datetime:
    require(isinstance(value, str) and len(value) <= 64, "invalid record timestamp")
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.tzinfo is not None, "record timestamp must include its timezone")
    return parsed.astimezone(dt.timezone.utc)


def iso(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def workflow_observations() -> list[dict]:
    raw = os.environ.get("HEPTA_REQUIRED_WORKFLOWS_JSON", "")
    if not raw:
        return [
            {"name": name, "state": "not_observed", "verified": False}
            for name in WORKFLOWS
        ]
    require(
        len(raw.encode("utf-8")) <= MAX_WORKFLOW_BYTES, "workflow input is too large"
    )
    rows = parse_json(raw.encode("utf-8"))
    require(
        isinstance(rows, list) and len(rows) <= 64,
        "workflow input must be a bounded array",
    )
    result = []
    for row in rows:
        require(
            isinstance(row, dict)
            and set(row) <= {"name", "state", "headSha", "runId", "url"}
            and isinstance(row.get("name"), str)
            and 0 < len(row["name"]) <= 256
            and isinstance(row.get("state"), str)
            and 0 < len(row["state"]) <= 64
            and all(
                isinstance(value, str) and len(value) <= 4096 for value in row.values()
            ),
            "invalid external workflow observation",
        )
        # Supplied observations are descriptions, not verified workflow results.
        result.append({**row, "verified": False})
    return result


def context() -> dict:
    result = {
        "lane": os.environ.get("HEPTA_CI_LANE", ""),
        "source_sha": os.environ.get("SOURCE_SHA", ""),
        "base_sha": os.environ.get("BASE_SHA", ""),
        "tested_sha": os.environ.get("TESTED_SHA", ""),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "job": os.environ.get("GITHUB_JOB"),
        "identity": None,
        "source_tree": None,
        "errors": [],
    }
    try:
        result["identity"] = hepta_ci_exec.identity(repository=ROOT)
        for name in ("source_sha", "tested_sha"):
            require(
                re.fullmatch(r"[0-9a-f]{40}", result[name]) is not None,
                f"explicit valid {name} is required",
            )
        before = result["identity"]
        require(not before["dirty"], "current checkout is not clean")
        require(
            before["commit"] == result["tested_sha"],
            "current HEAD differs from TESTED_SHA",
        )
        result["source_tree"] = git("rev-parse", f"{result['source_sha']}^{{tree}}")
        require(
            re.fullmatch(r"[0-9a-f]{40}", result["source_tree"]) is not None,
            "invalid source tree",
        )
        if result["lane"] == "source-head":
            require(
                result["tested_sha"] == result["source_sha"],
                "source lane differs from SOURCE_SHA",
            )
            if result["base_sha"]:
                require(
                    re.fullmatch(r"[0-9a-f]{40}", result["base_sha"]) is not None,
                    "invalid BASE_SHA",
                )
        elif result["lane"] == "base-merge":
            require(
                re.fullmatch(r"[0-9a-f]{40}", result["base_sha"]) is not None,
                "invalid BASE_SHA",
            )
            require(
                before["parents"] == [result["base_sha"], result["source_sha"]],
                "merge parents differ from BASE_SHA and SOURCE_SHA",
            )
            result["merge_tree"] = git(
                "merge-tree", "--write-tree", result["base_sha"], result["source_sha"]
            )
            require(
                before["tree"] == result["merge_tree"],
                "merge tree does not match the actual merge",
            )
        else:
            raise InvalidReceipt("explicit source-head or base-merge lane is required")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        result["errors"].append(str(error))
    return result


def observe_receipt(
    name: str,
    path: Path,
    expected: dict,
    observed_at: dt.datetime,
    ttl_hours: int,
    log_budget: list[int],
) -> dict:
    path = path if path.is_absolute() else ROOT / path
    row = {"name": name, "path": str(path), "state": "not_observed"}
    try:
        require(
            not path.resolve().is_relative_to(ROOT),
            "record is inside the source checkout",
        )
        raw = read_regular(path, MAX_RECORD_BYTES)
        row.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        record = parse_json(raw)
        require(isinstance(record, dict), "record must be a JSON object")
        require(
            type(record.get("schema_version")) is int and record["schema_version"] == 1,
            "unsupported execution record",
        )
        row["recordStatus"] = record.get("status")
        row["command"] = record.get("command")
        row["lane"] = record.get("lane")
        row["sourceCommit"] = record.get("source_sha")
        row["baseCommit"] = record.get("base_sha")
        row["testedCommit"] = record.get("tested_sha")
        require(
            not expected["errors"],
            "current source identity is not validated",
            "identity_mismatch",
        )
        for key in (
            "lane",
            "source_sha",
            "base_sha",
            "tested_sha",
            "run_id",
            "run_attempt",
            "job",
        ):
            require(
                record.get(key) == expected[key],
                f"record {key} differs from the actual lane/run",
                "identity_mismatch",
            )
        command = record.get("command")
        require(
            isinstance(command, list)
            and 0 < len(command) <= 256
            and all(
                isinstance(part, str) and 0 < len(part) <= 4096 for part in command
            ),
            "invalid command argv",
        )
        cwd = record.get("working_directory")
        require(
            isinstance(cwd, str) and len(cwd) <= 4096 and Path(cwd).is_absolute(),
            "invalid working directory",
        )
        require(
            Path(cwd).resolve(strict=True).is_relative_to(ROOT),
            "command belongs to another checkout",
            "identity_mismatch",
        )
        status = record.get("status")
        if status in ("running", "queued", "not_observed"):
            row["state"] = status
            return row
        if status in ("failed", "rejected", "interrupted"):
            row["state"] = "timed_out" if record.get("timed_out") is True else status
            row["error"] = record.get("error") or "execution record did not pass"
            row["exitCode"] = record.get("exit_code")
            return row
        require(
            status == "passed", "execution record is not a recognized terminal result"
        )
        require(
            record.get("before") == record.get("after") == expected["identity"]
            and isinstance(record.get("before"), dict)
            and record["before"].get("dirty") is False
            and isinstance(record.get("after"), dict)
            and record["after"].get("dirty") is False,
            "record before/after differs from the actual clean source",
            "identity_mismatch",
        )
        if expected["lane"] == "base-merge":
            require(
                record.get("recomputed_merge_tree") == expected["merge_tree"],
                "record merge tree differs from the independently computed tree",
                "identity_mismatch",
            )
        require(not record.get("error"), "passed record contains an error")
        for key in ("returncode", "command_exit_code", "exit_code"):
            require(
                type(record.get(key)) is int and record[key] == 0,
                f"{key} is not zero",
                "failed",
            )
        require(
            record.get("timed_out") is False,
            "command timed out or has no timeout result",
            "timed_out",
        )
        require(
            record.get("output_limit_exceeded") is False,
            "command output was incomplete",
            "failed",
        )
        for key in (
            "minimum_tests",
            "observed_passed_tests",
            "observed_failed_tests",
            "log_bytes",
        ):
            require(
                type(record.get(key)) is int and 0 <= record[key] <= 2**31 - 1,
                f"invalid {key}",
            )
        require(
            record["observed_failed_tests"] == 0
            and record["observed_passed_tests"] >= record["minimum_tests"],
            "required tests did not pass",
            "failed",
        )
        elapsed = record.get("elapsed_seconds")
        require(
            type(elapsed) in (int, float) and math.isfinite(elapsed) and elapsed >= 0,
            "invalid elapsed duration",
        )
        started, finished = (
            timestamp(record.get("started_at")),
            timestamp(record.get("finished_at")),
        )
        require(
            started <= finished <= observed_at,
            "record timestamps are out of order or in the future",
        )
        expires = finished + dt.timedelta(hours=ttl_hours)
        row.update(
            startedAt=iso(started), finishedAt=iso(finished), expiresAt=iso(expires)
        )
        require(observed_at < expires, "execution observation expired", "expired")
        log_name = record.get("log_file")
        require(
            isinstance(log_name, str)
            and len(log_name) <= 255
            and re.fullmatch(re.escape(path.name) + r"\.[0-9a-f]{32}\.log", log_name)
            is not None,
            "log name is not the execution record's sibling log",
        )
        require(
            isinstance(record.get("log_sha256"), str)
            and re.fullmatch(r"[0-9a-f]{64}", record["log_sha256"]) is not None,
            "invalid log digest",
        )
        require(
            record["log_bytes"] <= MAX_LOG_BYTES
            and record["log_bytes"] <= log_budget[0],
            "log input limit exceeded",
        )
        log_budget[0] -= record["log_bytes"]
        log = read_regular(
            path.with_name(log_name), min(MAX_LOG_BYTES, record["log_bytes"])
        )
        require(
            len(log) == record["log_bytes"]
            and hashlib.sha256(log).hexdigest() == record["log_sha256"],
            "log bytes differ from the execution record",
        )
        counts = hepta_ci_exec.observed_test_counts(
            log.decode("utf-8", errors="replace")
        )
        require(
            counts
            == (record["observed_passed_tests"], record["observed_failed_tests"]),
            "log summaries differ from the execution record",
        )
        row.update(
            state="passed",
            workingDirectory=cwd,
            commandExitCode=0,
            minimumTests=record["minimum_tests"],
            observedPassedTests=counts[0],
            observedFailedTests=counts[1],
            log={
                "path": str(path.with_name(log_name)),
                "bytes": len(log),
                "sha256": record["log_sha256"],
            },
        )
    except FileNotFoundError as error:
        row.update(state="not_observed", error=str(error))
    except (OSError, ValueError, OverflowError, RecursionError) as error:
        row.update(state=getattr(error, "state", "invalid"), error=str(error))
    return row


def build_status(receipts: list[tuple[str, Path]], ttl_hours: int) -> dict:
    require(
        type(ttl_hours) is int and 1 <= ttl_hours <= DEFAULT_TTL_HOURS,
        "TTL must be within 1..336 hours",
    )
    require(len(receipts) <= MAX_RECEIPTS, "too many execution records")
    require(
        len({name for name, _ in receipts}) == len(receipts), "duplicate receipt names"
    )
    for name, _ in receipts:
        require(
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", name) is not None,
            "invalid receipt name",
        )
    observed_at = utc_now()
    expected = context()
    bindings = {}
    for name, relative in BINDINGS.items():
        binding = {"path": relative, "checkout": "tested"}
        try:
            raw = read_regular(ROOT / relative, MAX_BINDING_BYTES)
            binding.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
        except (OSError, ValueError) as error:
            binding["error"] = str(error)
            expected["errors"].append(f"{name}: {error}")
        bindings[name] = binding
    budget = [MAX_TOTAL_LOG_BYTES]
    rows = [
        observe_receipt(name, path, expected, observed_at, ttl_hours, budget)
        for name, path in sorted(receipts, key=lambda item: item[0])
    ]
    after = None
    try:
        after = hepta_ci_exec.identity(repository=ROOT)
        require(
            after == expected["identity"], "source changed during report generation"
        )
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        expected["errors"].append(str(error))
    if expected["errors"]:
        for row in rows:
            if row["state"] == "passed":
                row.update(
                    state="identity_mismatch", error="source identity validation failed"
                )
    states = {row["state"] for row in rows}
    all_passed = bool(rows) and states == {"passed"} and not expected["errors"]
    state = (
        "passed"
        if all_passed
        else "failed"
        if expected["errors"]
        or states - {"passed", "running", "queued", "not_observed"}
        else "not_observed"
        if not rows or states == {"not_observed"}
        else "incomplete"
    )
    expires = min(
        [observed_at + dt.timedelta(hours=ttl_hours)]
        + [timestamp(row["expiresAt"]) for row in rows if "expiresAt" in row]
    )
    actual = expected["identity"] or {}
    return {
        "schema": "hepta.learning-plasticity-exact-head-status.v2",
        "schemaVersion": 2,
        "authority": "ephemeral_qualification_observation_only",
        "module": "learning.plasticity",
        "observationScope": "explicitly_listed_commands_only",
        "source": {
            "commit": actual.get("commit"),
            "tree": actual.get("tree"),
            "sourceCommit": expected["source_sha"],
            "sourceTree": expected["source_tree"],
            "testedCommit": expected["tested_sha"],
            "testedTree": actual.get("tree"),
            "lane": expected["lane"],
            "baseCommit": expected["base_sha"] or None,
            "branch": os.environ.get("GITHUB_HEAD_REF")
            or os.environ.get("GITHUB_REF_NAME")
            or "local",
            "repository": os.environ.get("GITHUB_REPOSITORY")
            or "TrillionniumFoundation/hepta-private-ci",
        },
        "identityValidation": {
            "state": "matched" if not expected["errors"] else "identity_mismatch",
            "before": expected["identity"],
            "after": after,
            "errors": expected["errors"],
        },
        "bindings": bindings,
        "workflowRun": {
            "id": expected["run_id"],
            "attempt": expected["run_attempt"],
            "job": expected["job"],
            "workflow": os.environ.get("GITHUB_WORKFLOW"),
            "event": os.environ.get("GITHUB_EVENT_NAME"),
        },
        "requiredWorkflowObservations": workflow_observations(),
        "testReceipts": rows,
        "commandObservations": {
            "state": state,
            "listed": len(rows),
            "passed": sum(row["state"] == "passed" for row in rows),
        },
        "observedAt": iso(observed_at),
        "expiresAt": iso(expires),
        "claimBoundary": {
            "sourceExecutionObserved": all_passed,
            "moduleQualificationProved": False,
            "allShardsObserved": False,
            "requiredWorkflowCompletionProved": False,
            "targetHostExecutionProved": False,
            "physicalRollbackDomainIndependenceProved": False,
            "independentAcceptance": False,
            "activation": False,
            "release": False,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--receipt",
        action="append",
        default=[],
        type=parse_receipt,
        help="observe a hepta_ci_exec v1 record as NAME=PATH",
    )
    parser.add_argument("--ttl-hours", type=int, default=DEFAULT_TTL_HOURS)
    args = parser.parse_args(argv)
    try:
        require(
            not args.output.resolve().is_relative_to(ROOT),
            "status output must be outside the source checkout",
        )
        status = build_status(args.receipt, args.ttl_hours)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(status, stream, indent=2, sort_keys=True)
            stream.write("\n")
        return 0 if status["commandObservations"]["state"] == "passed" else 1
    except (
        OSError,
        ValueError,
        OverflowError,
        RecursionError,
        subprocess.SubprocessError,
    ) as error:
        print(f"learning.plasticity status not generated: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
