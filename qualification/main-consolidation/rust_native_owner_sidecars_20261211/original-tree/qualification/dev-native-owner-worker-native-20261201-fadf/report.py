"""Validate one full seven-package inventory and its original unfiltered run."""
import json
import re
import xml.etree.ElementTree as ET


def require(value, message):
    if not value:
        raise ValueError(message)


EXPECTED_EXPLICIT_PARENTS = {
    ("codex-hepta-agentd::dev_memory_owner_rpc",
     "dev_owner_rpc_cross_uid_state_and_revocation"),
    ("codex-hepta-agentd::dev_native_memory_owner",
     "dev_native_memory_real_owner_serializes_writes_and_revokes"),
    ("codex-hepta-agentd::dev_native_memory_owner",
     "dev_native_memory_wrong_initial_cut_stays_pending_without_write"),
}


def check_explicit_parents(profiles):
    actual = [(profile["binary_id"], profile["case"]) for profile in profiles]
    require(len(actual) == len(set(actual)) and set(actual) == EXPECTED_EXPLICIT_PARENTS,
            "explicit parent identities must be the three exact distinct required parents")


def checked_pins(repo, path, sha):
    pins = json.loads(path.read_bytes())
    for name, pin in pins["files"].items():
        raw = (repo / name).read_bytes()
        require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"],
                "frozen source pin differs: " + name)
    return pins


def identities(rows, label):
    pairs = [tuple(row) for row in rows]
    require(all(len(row) == 2 and all(isinstance(part, str) and part for part in row)
                for row in pairs), "invalid " + label + " identities")
    require(len(pairs) == len(set(pairs)), "duplicate " + label + " identity")
    return set(pairs)


def inventory_report(path, inputs):
    value = json.loads(path.read_bytes())
    packages = set(inputs["packages"])
    required = identities(inputs["required"], "required")
    ignored_expected = identities(inputs["original_ignored"], "original ignored")
    ignored_expected |= identities(inputs["explicit_ignored"], "explicit ignored")
    require(not (required & ignored_expected), "required case cannot be ignored")
    cases, seen_packages = {}, set()
    for binary_id, suite in value["rust-suites"].items():
        require(suite["package-name"] in packages and suite["binary-id"] == binary_id,
                "unexpected inventory package or binary identity")
        require(suite["status"] == "listed", "a complete-package suite was filtered out")
        seen_packages.add(suite["package-name"])
        for name, case in suite["testcases"].items():
            require(case["kind"] == "test" and type(case["ignored"]) is bool,
                    "unexpected inventory case kind")
            expected = (dict(status="mismatch", reason="ignored") if case["ignored"]
                        else dict(status="matches"))
            require(case["filter-match"] == expected, "unexpected test filter: " + name)
            key = (binary_id, name)
            require(key not in cases, "duplicate inventory identity")
            cases[key] = case["ignored"]
    require(seen_packages == packages, "requested complete package absent from inventory")
    require(cases and len(cases) == value["test-count"], "incomplete full test inventory")
    ignored = {key for key, ignored in cases.items() if ignored}
    require(ignored == ignored_expected, "original or explicit ignored identities differ")
    require(all(key in cases and cases[key] is False for key in required),
            "required case absent or ignored in complete inventory")
    for profile in inputs["explicit_parents"]:
        key = (profile["binary_id"], profile["case"])
        require(key in ignored, "explicit parent is not retained as ignored")
        suite = value["rust-suites"].get(profile["binary_id"])
        require(suite and set(suite["testcases"]) == set(profile["all_cases"]),
                "explicit parent suite cases differ")
        require(suite["binary-name"] == profile["binary_name"]
                and suite["package-name"] == profile["package"] and suite["kind"] == "test",
                "explicit parent suite identity differs")
    return cases, sorted(required)


def original_report(junit, log, inventory, inputs):
    expected, required = inventory_report(inventory, inputs)
    actual = {}
    for case in ET.parse(junit).iter("testcase"):
        key = (case.attrib.get("classname"), case.attrib.get("name"))
        require(key not in actual and key in expected, "unexpected or duplicate JUnit identity")
        require(case.find("error") is None and case.find("failure") is None,
                "complete package test failed: " + str(key))
        require(not any("rerun" in child.tag.lower() or "flaky" in child.tag.lower()
                        for child in case), "JUnit contains a retry")
        skipped = case.find("skipped") is not None
        require(skipped == expected[key], "JUnit skip differs from frozen inventory")
        actual[key] = dict(status="skipped" if skipped else "passed",
                           seconds=case.attrib.get("time"))
    active = {key for key, ignored in expected.items() if not ignored}
    require(active == {key for key, row in actual.items() if row["status"] == "passed"},
            "run did not pass every unfiltered nonignored inventory case")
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
            "required case did not pass exactly once")
    for package in inputs["packages"]:
        require(any(row["status"] == "passed" and
                    (key[0] == package or key[0].startswith(package + "::"))
                    for key, row in actual.items()), "requested package has no passing case")
    return dict(counts=counts, summary=summaries[0], inventory_count=len(expected),
                required=required, cases=[dict(binary_id=key[0], name=key[1], **row)
                    for key, row in sorted(actual.items())],
                ignored_inventory=[list(key) for key, ignored in sorted(expected.items()) if ignored],
                junit_ignored_present=sum(row["status"] == "skipped" for row in actual.values()),
                skip_scope="Every active inventory identity must pass once. Original and explicit "
                           "ignored identities remain in the inventory and summary; JUnit may omit them.",
                no_test_filters=True, retries=0)


def explicit_report(log, profile):
    clean = re.sub(r"\x1b\[[0-9;]*m", "", log)
    require(len(re.findall(r"(?m)^test " + re.escape(profile["case"]) + r" \.\.\. ok$", clean)) == 1,
            "explicit parent did not pass once")
    summary = re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                         r"(\d+) measured; (\d+) filtered out;", clean)
    filtered = len(profile["all_cases"]) - 1
    require(summary == [("1", "0", "0", "0", str(filtered))],
            "explicit same-binary parent summary differs")
    return dict(binary_id=profile["binary_id"], case=profile["case"], passed=1, failed=0,
                ignored=0, filtered_out=filtered, exact_parent_executions=1,
                scope=profile["scope"])
