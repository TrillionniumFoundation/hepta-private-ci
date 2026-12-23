"""Validate the complete frozen Agentd inventory and one original nextest run."""

import json
import re
import xml.etree.ElementTree as ET

PACKAGE = "codex-hepta-agentd"
REQUIRED = [
    "dev_owner_cli_private_state_is_create_only_locked_and_secret_free",
    "dev_owner_cli_refuses_authority_drift_and_unresolved_publication",
    "dev_owner_cli_refuses_same_uid_public_key_file_and_linked_root",
]


def require(value, message):
    if not value:
        raise ValueError(message)


def checked_pins(repo, path, sha):
    pins = json.loads(path.read_bytes())
    for name, pin in pins["files"].items():
        raw = (repo / name).read_bytes()
        require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"],
                "frozen source pin differs: " + name)
    return pins


def inventory_report(path):
    value = json.loads(path.read_bytes())
    cases = {}
    for binary_id, suite in value["rust-suites"].items():
        require(suite["package-name"] == PACKAGE and suite["binary-id"] == binary_id,
                "unexpected inventory package or binary identity")
        require(suite["status"] == "listed", "a full-package suite was filtered out")
        for name, case in suite["testcases"].items():
            require(case["kind"] == "test" and type(case["ignored"]) is bool,
                    "unexpected inventory case kind")
            expected = (dict(status="mismatch", reason="ignored") if case["ignored"]
                        else dict(status="matches"))
            require(case["filter-match"] == expected, "unexpected test filter: " + name)
            key = (binary_id, name)
            require(key not in cases, "duplicate inventory identity")
            cases[key] = case["ignored"]
    require(cases and len(cases) == value["test-count"], "incomplete full test inventory")
    required = [(PACKAGE + "::dev_memory_current_owner", name) for name in REQUIRED]
    require(all(key in cases and cases[key] is False for key in required),
            "new CLI controls absent or ignored in original inventory")
    return cases, required


def original_report(junit, log, inventory):
    expected, required = inventory_report(inventory)
    actual = {}
    for case in ET.parse(junit).iter("testcase"):
        key = (case.attrib.get("classname"), case.attrib.get("name"))
        require(key not in actual and key in expected, "unexpected or duplicate JUnit identity")
        require(case.find("error") is None and case.find("failure") is None,
                "original package test failed: " + str(key))
        require(not any("rerun" in child.tag.lower() or "flaky" in child.tag.lower()
                        for child in case), "JUnit contains a retry")
        skipped = case.find("skipped") is not None
        require(skipped == expected[key], "JUnit skip differs from frozen inventory")
        actual[key] = dict(status="skipped" if skipped else "passed",
                           seconds=case.attrib.get("time"))
    active = {key for key, ignored in expected.items() if not ignored}
    require(active == {key for key, row in actual.items() if row["status"] == "passed"},
            "original run did not pass every unfiltered, nonignored inventory case")
    clean = re.sub(r"\x1b\[[0-9;]*m", "", log)
    summaries = re.findall(
        r"(?m)^\s*Summary\s+\[[^\]]+\]\s+(\d+)\s+tests?\s+run:\s*(.+)$", clean)
    require(len(summaries) == 1, "expected one original nextest summary")
    total, details = summaries[0]
    require(not re.search(r"flaky|retried|cancelled|timed out", details, re.I),
            "unexpected summary outcome")
    counts = {key: int(value) for value, key in re.findall(
        r"(\d+)\s+(passed|failed|skipped)\b", details)}
    counts.setdefault("failed", 0)
    counts.setdefault("skipped", 0)
    expected_counts = dict(passed=len(active), failed=0, skipped=len(expected) - len(active))
    require(counts == expected_counts and int(total) == len(active),
            "original summary differs from complete inventory")
    require(all(actual.get(key, {}).get("status") == "passed" for key in required),
            "required actual CLI control did not pass exactly once")
    return dict(counts=counts, summary=summaries[0],
                inventory_count=len(expected), required=required,
                cases=[dict(binary_id=k[0], name=k[1], **row)
                       for k, row in sorted(actual.items())],
                ignored_inventory=[list(k) for k, ignored in sorted(expected.items()) if ignored],
                junit_ignored_present=sum(row["status"] == "skipped" for row in actual.values()),
                skip_scope="Every active case must appear once and pass. Original ignored cases "
                           "remain in the complete inventory and summary; JUnit may omit them.",
                no_test_filters=True, retries=0)
