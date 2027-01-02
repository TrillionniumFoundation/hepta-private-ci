"""Run every memory test while invoking crash children only through their parents."""

import hashlib
import json
from pathlib import Path
import tomllib


PACKAGE = "codex-hepta-memory"
BINARY = PACKAGE
SCHEMA = "codex.hia.memory-fixture-selection.v1"
ORIGINAL_INVENTORY = "hia/tests/fixtures/cognitive_revision_original.tests.json"
ORIGINAL_INVENTORY_SHA256 = "c6c7c25b9d35a400aa205069b3861c4ea15685dcf66972e0e6c812ad3bfdf3f0"
HELPERS = {
    "cognitive_store_tests::kg_projection_crash_child":
        "cognitive_store_tests::qualification_kg_projection_crash_windows_restore_exact_predecessor",
    "local_compact_executor_tests::host_restart_replay_process_helper":
        "local_compact_executor_tests::host_restart_reopen_replay_process_soak",
    "local_lease_outbox_tests::qualification_durable_writer_crash_helper":
        "local_lease_outbox_tests::qualification_durable_writer_crash_reopen_probe",
}
PARENTS = (
    "cognitive_kg_benchmark_tests::history::qualification_kg_history_reopen_no_resurrection",
    "cognitive_kg_benchmark_tests::qualification_knowledge_graph_capacity_receipt",
    "cognitive_retrieval::observation::tests::target_host_owner_retrieval_reports_latency_percentiles",
    "cognitive_store_tests::qualification_kg_projection_crash_windows_restore_exact_predecessor",
    "local_compact_executor_tests::host_restart_reopen_replay_process_soak",
    "local_compact_executor_tests::sqlite_1000_operation_seeded_reopen_replay_stress",
    "local_lease_outbox_tests::qualification_durable_writer_crash_reopen_probe",
)
SOURCES = {
    "codex-rs/hepta-memory/src/cognitive_store_tests.rs":
        "058196983187f2f272b177ba1a87ab5ff8c2bc9d35dc55a2452253b604f5508e",
    "codex-rs/hepta-memory/src/local_compact_executor_tests.rs":
        "6deb58d4281e307f202963df08c2b90e0b9acfd66eb1476a2d5ccfb91751500a",
    "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs":
        "34c6d957440e8d5e2a00ef082663494428329310fdb8bfdd19f8b84b7af95b19",
    "codex-rs/hepta-memory/src/cognitive_kg_benchmark_tests.rs":
        "42c20313602c5e00871b0d5ac1993989e4925c78f1ab6335ab0bfee1bdf9c7ca",
    "codex-rs/hepta-memory/src/cognitive_retrieval_observation_tests.rs":
        "2c93a7f96292a3e334048bb5366626ceb9557560b2a0030576cf27968e2a1c52",
    "codex-rs/hepta-memory/src/cognitive_kg_history_tests.rs":
        "d91e0a0e4a7ca362e8425afb50dfda22109ccd2e618eb557e0d3ff1a84d362f1",
}
# Preserve the complete historical prefix independently of the current full hash.
# The reviewed inverse accounts for comments, private-directory setup and the
# capacity fixture while retaining the original source and all its assertions.
ORIGINAL_SOURCE_PREFIXES = {
    "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs": {
        "bytes": 102753,
        "sha256": "03a9cba1b1a4f3547491ed0185814d2155eaa7f952185a88361c77a9e0d76e7b",
    },
}
ORIGINAL_SOURCE_VIEWS = {
    "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs": {
        "path": "hia/tests/fixtures/memory_outbox_source_inverse.json",
        "manifest_sha256": "8d7613292b92144f05303024be8cb4488f2218e74c8fa5c75f30fdf3a3a819d5",
        "original_bytes": 103188,
        "original_sha256": "4867b2200c892a5b55aabbe6f97f8920a37fc7616e5303b2488b8df58a717fcc"
    }
}
IGNORED_HELPERS = {"cognitive_store_tests::kg_projection_crash_child"}
FIXTURE_ENVIRONMENT_PREFIXES = (
    "HEPTA_KG_BENCH_", "HEPTA_MEMORY_PROCESS_SOAK_", "HEPTA_MEMORY_H4_CRASH_PROBE_",
    "HEPTA_KG_CRASH_", "HEPTA_COGNITIVE_BOOTSTRAP_CRASH_",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def command_arguments():
    # Include the seven original ignored qualification parents. Only the three
    # exact child identities are excluded from standalone nextest execution.
    children = " | ".join("test(=" + name + ")" for name in sorted(HELPERS))
    expression = "not (binary_id(=" + BINARY + ") & (" + children + "))"
    return ["--run-ignored", "all", "--test-threads", "1", "-E", expression,
            "--success-output", "immediate"]


def owner_environment(environment, evidence_root):
    env = {key: value for key, value in environment.items()
           if key != "HEPTA_KG_HISTORY_CORRECTIONS"
           and not key.startswith(FIXTURE_ENVIRONMENT_PREFIXES)}
    evidence_root = Path(evidence_root)
    require(evidence_root.is_absolute(), "memory crash evidence must use an absolute path")
    evidence_root.mkdir(parents=True, exist_ok=False)
    env["HEPTA_MEMORY_CRASH_EVIDENCE_ROOT"] = str(evidence_root)
    return env


def configuration_overrides():
    # These unchanged workloads include 1,000 physical reopen/replay operations.
    # The harness watchdog is separate from their original child deadlines and
    # product latency assertions. Both feature modes use the same policy.
    return "\n".join(
        "\n[[profile.local.overrides]]\n"
        "filter = 'package(" + PACKAGE + ") & test(=" + parent + ")'\n"
        'slow-timeout = { period = "30s", terminate-after = 60 }\n'
        "retries = 0\n" for parent in PARENTS
    )


def write_configuration(original, output):
    original_text = original.read_text()
    before = tomllib.loads(original_text)
    text = original_text + configuration_overrides()
    after = tomllib.loads(text)
    expected = tomllib.loads(configuration_overrides())["profile"]["local"]["overrides"]
    actual = after["profile"]["local"]["overrides"]
    require(actual[-len(PARENTS):] == expected, "memory watchdog overrides differ")
    if "overrides" in before["profile"]["local"]:
        after["profile"]["local"]["overrides"] = actual[:-len(PARENTS)]
    else:
        del after["profile"]["local"]["overrides"]
    require(after == before, "memory configuration changed unrelated settings")
    with output.open("x") as stream:
        stream.write(text)
    return {"path": str(output), "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "original_sha256": hashlib.sha256(original.read_bytes()).hexdigest(),
            "qualification_parent_count": len(PARENTS), "qualification_watchdog_seconds": 1800}


def admit_configuration(path, expected_sha256):
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    require(actual == expected_sha256, "memory nextest configuration changed")
    return {"path": str(path), "sha256": actual}


def original_inventory(repo):
    raw = (repo / ORIGINAL_INVENTORY).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == ORIGINAL_INVENTORY_SHA256,
            "original compiled memory inventory changed")
    data = json.loads(raw)
    require(data["schema"] == "codex.hia.memory-original-test-inventory.v1"
            and data["revision"] == "de690add2c00700ce33deb34c41469599966f5c8"
            and data["package"] == PACKAGE and data["compiled_count"] == len(data["cases"]) == 313,
            "original compiled memory inventory identity differs")
    expected = {(row["binary"], row["name"]): row["ignored"] for row in data["cases"]}
    require(len(expected) == 313, "duplicate original memory test identity")
    return expected


def original_source_view(repo, name):
    """Recover the reviewed complete source without modifying the current file."""
    message = "original memory fixture prefix changed: " + name
    try:
        require(name in ORIGINAL_SOURCE_PREFIXES and name in ORIGINAL_SOURCE_VIEWS,
                message)
        record = ORIGINAL_SOURCE_VIEWS[name]
        raw = (repo / name).read_bytes()
        encoded = (repo / record["path"]).read_bytes()
        require(hashlib.sha256(encoded).hexdigest() == record["manifest_sha256"],
                message)
        inverse = json.loads(encoded)
        require(inverse["schema"] == "codex.hia.memory-fixture-source-inverse.v1"
                and inverse["path"] == name
                and inverse["historical_qualification_transferred"] is False
                and inverse["native_qualification_transferred"] is False,
                message)
        require(inverse["current"]["bytes"] == len(raw)
                and inverse["current"]["sha256"] == hashlib.sha256(raw).hexdigest(),
                message)
        require(inverse["original"]["bytes"] == record["original_bytes"]
                and inverse["original"]["sha256"] == record["original_sha256"],
                message)
        lines = raw.decode().splitlines(keepends=True)
        last_start = len(lines) + 1
        require(type(inverse["changes"]) is list, message)
        for change in reversed(inverse["changes"]):
            start, end = change["current_start"], change["current_end"]
            require(type(start) is int and type(end) is int
                    and 0 <= start <= end <= len(lines) and end < last_start,
                    message)
            require(type(change["current_lines"]) is list
                    and type(change["original_lines"]) is list
                    and all(type(line) is str for line in
                            change["current_lines"] + change["original_lines"])
                    and lines[start:end] == change["current_lines"], message)
            lines[start:end] = change["original_lines"]
            last_start = start
        restored = "".join(lines).encode()
        require(len(restored) == record["original_bytes"]
                and hashlib.sha256(restored).hexdigest() == record["original_sha256"],
                message)
        return restored
    except (KeyError, OSError, TypeError, UnicodeError, ValueError) as error:
        raise ValueError(message) from error


def admit_sources(repo):
    observed = {name: hashlib.sha256((repo / name).read_bytes()).hexdigest()
                for name in SOURCES}
    require(observed == SOURCES, "memory fixture source needs renewed review")
    for name, original in ORIGINAL_SOURCE_PREFIXES.items():
        data = original_source_view(repo, name)
        require(len(data) >= original["bytes"]
                and hashlib.sha256(data[:original["bytes"]]).hexdigest() == original["sha256"],
                "original memory fixture prefix changed: " + name)
    return observed


def admit_inventory(repo, path):
    observed = admit_sources(repo)
    original = original_inventory(repo)
    data = json.loads(path.read_text())
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and suites, "missing compiled memory inventory")
    selected, excluded, parents, compiled = [], [], [], {}
    for binary, suite in suites.items():
        require(suite.get("binary-id") == binary and suite.get("package-name") == PACKAGE
                and suite.get("status") == "listed", "unexpected memory test suite")
        cases = suite.get("testcases")
        require(isinstance(cases, dict) and cases, "empty memory test suite")
        for name, case in cases.items():
            key = [binary, name]
            require(case.get("kind") == "test", "unexpected memory inventory entry")
            require(case.get("filter-match") == {"status": "matches"},
                    "filtered memory inventory entry: " + binary + "::" + name)
            compiled[(binary, name)] = case.get("ignored")
            if binary == BINARY and (name in HELPERS or name in PARENTS):
                require(case.get("ignored") is (name in PARENTS or name in IGNORED_HELPERS),
                        "reviewed memory qualification ignored state changed")
                if name in HELPERS:
                    excluded.append(key)
                else:
                    parents.append(key)
                    selected.append(key)
            else:
                require(case.get("ignored") is False and
                        case.get("filter-match") == {"status": "matches"},
                        "unreviewed ignored or filtered memory test: " + binary + "::" + name)
                selected.append(key)
    require(sorted(excluded) == [[BINARY, name] for name in sorted(HELPERS)],
            "reviewed memory child missing or duplicated")
    require(sorted(parents) == [[BINARY, name] for name in sorted(PARENTS)],
            "required memory qualification parent missing")
    require(type(data.get("test-count")) is int and
            data["test-count"] == len(selected) + len(HELPERS), "memory inventory count differs")
    require(all(key in compiled and compiled[key] is ignored for key, ignored in original.items()),
            "original memory test omitted or ignored state changed")
    return {
        "schema": SCHEMA, "package": PACKAGE,
        "inventory": str(path),
        "inventory_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source_hashes": observed,
        "original_inventory_sha256": ORIGINAL_INVENTORY_SHA256,
        "required_original_test_count": len(original),
        "compiled_test_count": data["test-count"], "selected_test_count": len(selected),
        "selected_test_ids": sorted(selected), "excluded_fixture_count": len(HELPERS),
        "excluded_fixture_ids": sorted(excluded), "required_parent_ids": sorted(parents),
        "helper_parent_ids": [[[BINARY, child], [BINARY, parent]]
                             for child, parent in sorted(HELPERS.items())],
        "qualification_watchdog_seconds": 1800, "retries": 0,
        "child_deadlines_and_workloads_unchanged": True,
    }


def admit_result(selection, cases, skipped):
    children = [[BINARY, name] for name in sorted(HELPERS)]
    parents = [[BINARY, name] for name in sorted(PARENTS)]
    require(selection.get("schema") == SCHEMA and selection.get("package") == PACKAGE
            and selection.get("source_hashes") == SOURCES
            and selection.get("original_inventory_sha256") == ORIGINAL_INVENTORY_SHA256
            and selection.get("required_original_test_count") == 313,
            "unbound memory fixture selection")
    require(selection.get("excluded_fixture_ids") == children
            and selection.get("excluded_fixture_count") == len(children)
            and selection.get("required_parent_ids") == parents,
            "memory fixture selection identities differ")
    require(selection.get("helper_parent_ids") == [[[BINARY, child], [BINARY, parent]]
            for child, parent in sorted(HELPERS.items())], "memory helper parent binding differs")
    selected = selection.get("selected_test_ids", [])
    require(selected == sorted(selected) and len({tuple(key) for key in selected}) == len(selected)
            and selection.get("selected_test_count") == len(selected)
            and selection.get("compiled_test_count") == len(selected) + len(children),
            "memory selection counts differ")
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(len({tuple(key) for key in actual}) == len(actual) and sorted(actual) == selected,
            "memory JUnit cases differ from compiled selection")
    require(all(parent in actual for parent in parents) and
            not any(child in actual for child in children),
            "memory parent missing or child counted as an independent result")
    require(skipped and all(int(count) == len(children) for count in skipped),
            "nextest skip count differs from the three reviewed memory children")
    return {
        "compiled_test_count": selection["compiled_test_count"],
        "executed_test_count": len(actual), "excluded_fixture_count": len(children),
        "excluded_fixture_ids": children, "qualification_parent_ids": parents,
        "helper_parent_ids": selection["helper_parent_ids"],
        "selection_inventory": selection["inventory"],
        "selection_sha256": selection["inventory_sha256"], "fixture_source_hashes": SOURCES,
        "original_inventory_sha256": ORIGINAL_INVENTORY_SHA256,
        "required_original_test_count": 313,
        "qualification_watchdog_seconds": 1800,
    }
