"""Read-only reconciliation of nextest catalogs, hash partitions and JUnit terminals.

Consumes locally captured artifacts, never executes a test or invokes Cargo.
This is an evidence diagnostic, not a CI gate or an attestation of the producer.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_pin(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(data):
    def unique(pairs):
        out = dict(pairs)
        require(len(pairs) == len(out), "duplicate JSON property")
        return out

    return json.loads(data, object_pairs_hook=unique)


def catalog(data, binaries, all_cases=None):
    """Map each (binary ID, exact test name) to (ignored attribute, mismatch reason)."""
    suites = data["rust-suites"]
    require(set(suites) == set(binaries), "suite and binary catalogs differ")
    cases = {}
    n = 0
    for binary, suite in suites.items():
        for key in ("binary-id", "binary-name", "package-id", "kind", "build-platform"):
            require(suite[key] == binaries[binary][key], "suite identity differs")
        require(suite["binary-id"] == binary, "binary ID differs")
        status = suite.get("status", "listed")
        tests = suite["testcases"]
        if status != "listed":
            require(
                status in ("skipped", "skipped-default-filter")
                and not tests
                and all_cases is not None,
                "unexpanded full catalog",
            )
            for key, (ignored, _) in all_cases.items():
                if key[0] == binary:
                    cases[key] = (ignored, "suite:" + status)
            continue
        n += len(tests)
        for name, test in tests.items():
            match = test["filter-match"]
            reason = None
            if match["status"] == "mismatch":
                reason = match["reason"]
                require(isinstance(reason, str) and reason, "missing filter reason")
            else:
                require(match["status"] == "matches", "unknown filter state")
            require(type(test["ignored"]) is bool, "missing ignored flag")
            cases[binary, name] = (test["ignored"], reason)
    require(n == data["test-count"], "inconsistent listed test count")
    if all_cases is None:
        require(
            all(reason is None for _, reason in cases.values()), "incomplete catalog"
        )
    else:
        require(set(cases) == set(all_cases), "different test identifiers")
        require(
            all(cases[k][0] == all_cases[k][0] for k in cases), "ignored flag differs"
        )
    return cases


def terminals(xml):
    """Read nextest Jenkins JUnit, ignoring captured stdout and stderr."""
    root = ET.fromstring(xml)
    require(root.tag == "testsuites", "expected nextest JUnit testsuites")
    observed = {}
    totals = Counter()
    for suite in root.findall("testsuite"):
        counts = Counter()
        for case in suite.findall("testcase"):
            binary = suite.attrib["name"]
            key = (binary, case.attrib["name"])
            require(
                case.get("classname", binary) == binary and key not in observed,
                "ambiguous or repeated JUnit identifier",
            )
            tags = Counter(element.tag for element in case)
            require(
                not (
                    set(tags)
                    - {
                        "failure",
                        "error",
                        "skipped",
                        "flakyFailure",
                        "flakyError",
                        "rerunFailure",
                        "rerunError",
                        "system-out",
                        "system-err",
                        "properties",
                    }
                ),
                "unknown JUnit field",
            )
            end = [k for k in ("failure", "error", "skipped") for _ in range(tags[k])]
            require(len(end) <= 1, "ambiguous terminal status")
            state = end[0] if end else "pass"
            flaky = tags["flakyFailure"] + tags["flakyError"]
            retries = tags["rerunFailure"] + tags["rerunError"]
            require(not flaky or state == "pass", "inconsistent flaky status")
            require(
                not retries or state in ("failure", "error"),
                "inconsistent rerun status",
            )
            observed[key] = (state, flaky + retries)
            counts[state] += 1
        check_totals(suite, counts)
        totals.update(counts)
    check_totals(root, totals)
    return observed


def check_totals(node, counts):
    for field, expected in (
        ("tests", sum(counts.values())),
        ("errors", counts["error"]),
        ("failures", counts["failure"]),
        ("skipped", counts["skipped"]),
    ):
        if field in node.attrib:
            require(int(node.attrib[field]) == expected, "JUnit totals differ")


def coverage(directory, archive_sha, context_sha, capture_sha, archive=None):
    """Check a capture manifest against independently supplied archive and context pins."""
    raw_manifest = (directory / "capture.json").read_bytes()
    require(digest(raw_manifest) == capture_sha, "capture manifest pin")
    manifest = read_json(raw_manifest)
    identity = manifest["identity"]
    require(manifest["schema"] == 1, "capture schema")
    require(
        re.fullmatch("[0-9a-f]{64}", archive_sha)
        and identity["archive_sha256"] == archive_sha,
        "archive pin",
    )
    require(digest(canonical(identity)) == context_sha, "context pin")
    if archive is not None:
        require(
            archive.stat().st_size == identity["archive_size"]
            and file_pin(archive) == archive_sha,
            "archive bytes",
        )
    count = identity["partitions"]
    require(type(count) is int and count > 0, "partition count")
    producer = identity["producer"]
    require(
        producer[:3] == ["cargo", "nextest", "archive"]
        and producer.count("--archive-file") == 1,
        "archive producer",
    )
    archive_path = producer[producer.index("--archive-file") + 1]
    filters = identity["filters"]
    require(
        isinstance(filters, list)
        and not any(
            flag.split("=")[0] in ("--archive-file", "--partition", "--profile")
            for flag in filters
        ),
        "selection flags",
    )
    events = {event["name"]: event for event in manifest["events"]}
    require(len(events) == len(manifest["events"]), "repeated event")
    missing_reports = []
    nonzero_runs = []

    def artifact(name, action, extra, partition=None):
        event = events.pop(name, None)
        if event is None and action == "run":
            missing_reports.append(partition)
            return None
        require(event is not None, "missing catalog or partition plan")
        command = [
            "cargo",
            "nextest",
            action,
            "--profile",
            identity["profile"],
            "--archive-file",
            archive_path,
        ]
        if action == "list":
            command += ["--message-format", "json"]
        command += extra
        if partition:
            command += ["--partition", partition]
        require(
            event["argv"] == command
            and event["partition"] == partition
            and event["context_sha256"] == context_sha
            and event["archive_sha256"] == archive_sha,
            "event does not match archive, context or command",
        )
        require(type(event["exit"]) is int, "missing exit status")
        if event["exit"] != 0:
            require(action == "run", "unsuccessful listing")
            nonzero_runs.append(partition)
        path = directory / name
        if action == "run" and not path.is_file():
            missing_reports.append(partition)
            return None
        raw = path.read_bytes()
        require(digest(raw) == event["sha256"], "artifact digest")
        return read_json(raw) if action == "list" else terminals(raw)

    binaries = artifact("binaries.json", "list", ["--list-type", "binaries-only"])[
        "rust-binaries"
    ]
    full = catalog(
        artifact(
            "all.json", "list", ["--ignore-default-filter", "--run-ignored", "all"]
        ),
        binaries,
    )
    policy = catalog(artifact("selected.json", "list", filters), binaries, full)
    eligible = {key for key, (_, reason) in policy.items() if reason is None}
    excluded = Counter(reason for _, reason in policy.values() if reason is not None)
    require("partition" not in excluded, "partition on unpartitioned list")
    placements = Counter()
    reports = []
    states = Counter()
    retries = 0
    missing = set()
    for i in range(1, count + 1):
        part = f"hash:{i}/{count}"
        plan = catalog(
            artifact(f"plan-{i}.json", "list", filters, part), binaries, full
        )
        for key, (_, reason) in plan.items():
            if key in eligible:
                require(
                    reason in (None, "partition"), "changed selection within partition"
                )
            else:
                require(plan[key] == policy[key], "excluded test changed")
        assigned = {key for key, (_, reason) in plan.items() if reason is None}
        placements.update(assigned)
        actual = artifact(f"result-{i}.xml", "run", ["--no-fail-fast", *filters], part)
        observed = actual or {}
        require(observed.keys() <= assigned, "result not in this partition")
        subtotal = Counter(state for state, _ in observed.values())
        states.update(subtotal)
        retries += sum(k for _, k in observed.values())
        absent = assigned - observed.keys()
        missing.update(absent)
        reports.append(
            dict(
                partition=part,
                assigned=len(assigned),
                states=dict(subtotal),
                missing=len(absent),
                junit_present=actual is not None,
            )
        )
    require(not events, "extra capture events")
    require(
        placements == Counter(eligible), "eligible tests not partitioned exactly once"
    )
    complete = not (missing or missing_reports or states["skipped"])
    return dict(
        mode=identity["mode"],
        archive_sha256=archive_sha,
        context_sha256=context_sha,
        capture_sha256=capture_sha,
        archive_bytes_checked=archive is not None,
        binaries=len(binaries),
        catalog=len(full),
        ignored_attributes=sum(ignored for ignored, _ in full.values()),
        excluded=dict(excluded),
        selected=len(eligible),
        partition_exact=True,
        reports=reports,
        missing_reports=missing_reports,
        nonzero_runs=nonzero_runs,
        states=dict(states),
        extra_attempts=retries,
        missing_terminals=len(missing),
        missing_set_sha256=digest(canonical(sorted(missing))),
        execution_coverage_complete=complete,
        all_selected_passed=bool(eligible)
        and complete
        and not nonzero_runs
        and states["pass"] == len(eligible),
    )


def partial_report(started, separately_skipped, distinct_passes, recovered_retries):
    """Fallback for a truncated run where there is no complete test list or archive."""
    require(
        0 <= recovered_retries <= distinct_passes <= started
        and separately_skipped >= 0,
        "partial counters",
    )
    return dict(
        mode="partial-summary-only",
        planned=started,
        separately_skipped=separately_skipped,
        distinct_passes=distinct_passes,
        recovered_retry_attempts=recovered_retries,
        unconfirmed_by_pass=started - distinct_passes,
        missing_terminals=None,
        partition_exact=None,
        execution_coverage_complete=None,
        all_selected_passed=None,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--context-sha256", required=True)
    parser.add_argument("--capture-sha256", required=True)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    try:
        result = coverage(
            args.capture,
            args.archive_sha256,
            args.context_sha256,
            args.capture_sha256,
            args.archive,
        )
    except (
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        OSError,
        ET.ParseError,
    ) as error:
        parser.exit(2, f"Capture could not be reconciled ({type(error).__name__}).\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
