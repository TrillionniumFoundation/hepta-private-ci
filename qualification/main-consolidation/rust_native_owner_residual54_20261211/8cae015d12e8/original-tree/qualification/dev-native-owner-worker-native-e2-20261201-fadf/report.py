"""Validate one full seven-package inventory and its original unfiltered run."""
import hashlib
import json
import re
import xml.etree.ElementTree as ET


def require(value, message):
    if not value:
        raise ValueError(message)


NATIVE_PARENT = (
    "codex-hepta-agentd::native_worker_dev_owner",
    "native_worker_live_capture_reaches_separate_dev_owner_and_cold_memory",
)
NATIVE_PROFILE = "hepta.native-worker-dev-owner-physical-fixture.v1"

EXPECTED_EXPLICIT_PARENTS = {
    NATIVE_PARENT,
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
            "explicit parent identities must be the four exact distinct required parents")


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


def _object(value, label):
    require(type(value) is dict and value, "missing " + label + " object")
    return value


def _pairs(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "duplicate JSON key")
        value[key] = item
    return value


def _json_object(raw, label):
    def invalid_constant(value):
        raise ValueError("non-finite JSON constant: " + value)
    return _object(json.loads(raw, object_pairs_hook=_pairs,
                              parse_constant=invalid_constant), label)


def native_fixture_report(log):
    """Retain one checked data report from the exact passing frozen native case.

    These checks bind reported bytes to one another. Owner signature checking,
    actual process execution and cold-store observations remain the native test's
    responsibility; checksums and this Python result confer no authority.
    """
    matches = []
    for line in log.splitlines():
        if not line.lstrip().startswith("{"):
            continue
        try:
            value = _json_object(line, "log JSON")
        except ValueError:
            require(NATIVE_PROFILE not in line, "malformed native fixture JSON")
            continue
        if value.get("profile") == NATIVE_PROFILE:
            matches.append(value)
    require(len(matches) == 1, "expected one actual native fixture JSON")
    value = matches[0]
    fields = {
        "profile", "provider_requests", "worker_invocations", "worker_exit_codes",
        "worker_stdout", "worker_metadata_stderr", "exported_record_json", "owner_uid",
        "bootstrap_signed_head_checked", "record_signed_head_checked", "cold_memory",
        "cold_cut", "memory_revisions", "cold_kg_nodes_and_edges", "fresh_records",
        "confirmed_replay_refused", "live_worker_owner_combination",
        "external_user_trajectory", "verified_replay", "training_authority",
        "physical_cost_meter",
    }
    require(set(value) == fields, "native fixture field inventory differs")
    for name, expected in {"provider_requests": 1, "worker_invocations": 2, "owner_uid": 0,
                           "memory_revisions": 1, "fresh_records": 1}.items():
        require(type(value[name]) is int and value[name] == expected,
                "native fixture counter differs: " + name)
    exits = value["worker_exit_codes"]
    require(type(exits) is list and len(exits) == 2 and all(type(code) is int for code in exits)
            and exits[0] == 0 and exits[1] != 0, "native fixture Worker outcomes differ")
    kg = value["cold_kg_nodes_and_edges"]
    require(type(kg) is list and len(kg) == 2 and
            all(type(count) is int and count == 0 for count in kg), "native fixture added KG rows")
    for name in ("confirmed_replay_refused", "live_worker_owner_combination"):
        require(value[name] is True, "native fixture did not confirm " + name)
    for name in ("external_user_trajectory", "verified_replay", "training_authority",
                 "physical_cost_meter"):
        require(value[name] is False, "native fixture exceeded its scope: " + name)
    for name in ("worker_stdout", "worker_metadata_stderr", "exported_record_json"):
        require(type(value[name]) is str and value[name], "missing native fixture bytes: " + name)
    raw = value["exported_record_json"].encode("utf-8")
    record = _json_object(value["exported_record_json"], "exported record")
    require(record.get("profile") == "hepta.native.observed-turn-memory.v1",
            "native fixture record profile differs")
    output = _json_object(value["worker_stdout"], "Worker output")
    payload = record.get("output_payload")
    require(type(payload) is list and payload and
            all(type(byte) is int and 0 <= byte <= 255 for byte in payload),
            "native fixture output payload bytes differ")
    require(_json_object(bytes(payload).decode("utf-8"), "captured output") == output,
            "captured output differs from actual Worker stdout")
    receipts = [_json_object(line, "Worker metadata")
                for line in value["worker_metadata_stderr"].splitlines()]
    require(len(receipts) == 2 and
            receipts[0].get("profile") == "hepta.native.observed-turn-export.v1" and
            receipts[1].get("profile") == "hepta.native.dev-owner-stored-record-receipt.v1",
            "native fixture Worker receipt sequence differs")
    exported, stored = receipts
    digest = hashlib.sha256(raw).hexdigest()
    require(type(exported.get("bytes")) is int and exported["bytes"] == len(raw) and
            exported.get("record_sha256") == stored.get("record_sha256") == digest,
            "native fixture record bytes or checksum differs")
    observation = record.get("observation_digest")
    require(type(observation) is list and len(observation) == 32 and
            all(type(byte) is int and 0 <= byte <= 255 for byte in observation),
            "native fixture observation digest bytes differ")
    require(exported.get("observation_digest") == stored.get("observation_digest") ==
            bytes(observation).hex(), "native fixture observation identity differs")
    require(type(record.get("owner")) is str and record["owner"] and
            record["owner"] == stored.get("owner_agent_id") and
            type(record.get("generation")) is int and record["generation"] == 1 and
            type(stored.get("generation")) is int and stored["generation"] == 1,
            "native fixture owner or generation differs")
    memory = _object(value["cold_memory"], "cold Memory")
    memory_id = _object(memory.get("id"), "cold Memory identity")
    require(type(stored.get("memory_id")) is str and stored["memory_id"] and
            memory_id.get("memory_id") == stored["memory_id"] and
            type(memory_id.get("revision")) is int and memory_id["revision"] == 1 and
            type(stored.get("memory_revision")) is int and stored["memory_revision"] == 1 and
            memory.get("content") == value["exported_record_json"] and
            memory.get("content_sha256") == digest, "native fixture cold Memory bytes differ")
    boot = _object(value["bootstrap_signed_head_checked"], "checked bootstrap head")
    current = _object(value["record_signed_head_checked"], "checked record head")
    cut = _object(value["cold_cut"], "cold cut")
    ack = _object(current.get("last_ack"), "checked record Ack")
    require(boot.get("phase") == current.get("phase") == "Ready" and
            type(boot.get("revision")) is int and boot["revision"] == 3 and
            type(current.get("revision")) is int and current["revision"] == 5,
            "native fixture owner transitions differ")
    for name in ("mutation_receipt_sha256", "reported_memory_state_sha256"):
        require(type(stored.get(name)) is str and re.fullmatch(r"[0-9a-f]{64}", stored[name]),
                "invalid native fixture digest: " + name)
    require(current.get("cut") == ack.get("cut") == cut and
            stored["reported_memory_state_sha256"] == cut.get("state_digest") and
            stored["mutation_receipt_sha256"] == ack.get("mutation_receipt_digest"),
            "native fixture owner Ack and cold cut differ")
    return value


def explicit_report(log, profile):
    clean = re.sub(r"\x1b\[[0-9;]*m", "", log)
    require(len(re.findall(r"(?m)^test " + re.escape(profile["case"]) + r" \.\.\. ok$", clean)) == 1,
            "explicit parent did not pass once")
    summary = re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                         r"(\d+) measured; (\d+) filtered out;", clean)
    filtered = len(profile["all_cases"]) - 1
    require(summary == [("1", "0", "0", "0", str(filtered))],
            "explicit same-binary parent summary differs")
    result = dict(binary_id=profile["binary_id"], case=profile["case"], passed=1, failed=0,
                  ignored=0, filtered_out=filtered, exact_parent_executions=1,
                  scope=profile["scope"])
    if (profile["binary_id"], profile["case"]) == NATIVE_PARENT:
        result["native_fixture"] = native_fixture_report(clean)
    return result
