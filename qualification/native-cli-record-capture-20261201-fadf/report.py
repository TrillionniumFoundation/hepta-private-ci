"""Read a fresh original nextest report without substituting a filtered run."""

import json
import re
import xml.etree.ElementTree as ET


ORIGINAL_REQUIRED = [
    "native_app_server::tests::capture_tests::capture_rejects_changed_payload_identity_transport_and_terminal",
    "native_app_server::tests::capture_tests::unsuccessful_settlement_and_capacity_never_publish_a_success_sample",
    "native_app_server::tests::replay_tests::native_turn_replay_rejects_context_external_inputs_and_expanded_memory",
    "native_app_server::tests::replay_tests::native_turn_replay_revalidates_exact_memory_cell_workspace_and_withdrawals",
    "native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone",
]
REQUIRED = [("codex-hepta-infer-worker-host", name) for name in ORIGINAL_REQUIRED] + [
    ("codex-hepta-infer-worker-host", "native_app_server::tests::record_tests::" + name)
    for name in [
        "native_record_concurrent_publish_is_private_and_create_only",
        "native_record_rejects_context_and_full_serialized_bounds_without_publication",
        "native_record_refuses_symlinks_public_parents_and_replaced_parent",
    ]
] + [
    ("codex-hepta-infer-worker-host::native_capture_cli", name)
    for name in [
        "native_cli_capture_requires_opt_in_and_a_fresh_settled_success",
        "native_cli_capture_preflight_refuses_context_and_existing_destination",
    ]
]


def require(value, message):
    if not value:
        raise ValueError(message)


def original_report(junit, log, packages):
    tree = ET.parse(junit)
    cases = []
    for case in tree.iter("testcase"):
        status = "passed"
        for tag, state in [("error", "error"), ("failure", "failed"), ("skipped", "skipped")]:
            if case.find(tag) is not None:
                status = state
                break
        cases.append(dict(name=case.attrib.get("name"), package=case.attrib.get("classname"),
                          status=status, seconds=case.attrib.get("time")))
    require(cases, "JUnit has no test cases")
    keys = [(row["package"], row["name"]) for row in cases]
    require(len(keys) == len(set(keys)), "duplicate JUnit case identity")
    clean = re.sub(r"\x1b\[[0-9;]*m", "", log)
    summaries = re.findall(
        r"(?m)^\s*Summary\s+\[[^\]]+\]\s+(\d+)\s+tests?\s+run:\s*(.+)$", clean)
    require(len(summaries) == 1, "expected one original nextest summary")
    run_count, details = summaries[0]
    counts = {key: int(value) for value, key in re.findall(
        r"(\d+)\s+(passed|failed|skipped)\b", details)}
    require("passed" in counts and "skipped" in counts, "incomplete original summary")
    counts.setdefault("failed", 0)
    require(counts["failed"] == 0 and int(run_count) == counts["passed"],
            "original package failure or nonstandard outcome")
    require(all(row["status"] in {"passed", "skipped"} for row in cases),
            "JUnit contains a failed or errored test")
    require(sum(row["status"] == "passed" for row in cases) == counts["passed"],
            "fresh JUnit and original passed count differ")
    for package in packages:
        require(any(row["status"] == "passed" and
                    (row["package"] == package or row["package"].startswith(package + "::"))
                    for row in cases), "requested package absent from JUnit: " + package)
    for package, name in REQUIRED:
        rows = [row for row in cases if row["package"] == package
                and row["name"] == name]
        require(len(rows) == 1 and rows[0]["status"] == "passed",
                "required original/native case absent or not passed: " + name)
    return dict(counts=counts, summary=summaries[0], cases=cases,
                required=REQUIRED, junit_skipped=sum(row["status"] == "skipped" for row in cases),
                skip_scope="Original nextest summary is authoritative for skipped count; "
                           "required native cases must each appear once and pass.",
                no_test_filters=True, retries=0)


def checked_pins(repo, path, sha):
    pins = json.loads(path.read_bytes())
    for name, pin in pins["files"].items():
        raw = (repo / name).read_bytes()
        require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"],
                "frozen source pin differs: " + name)
    return pins
