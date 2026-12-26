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
        "a0607cfa75d8eda0f65c4117156d030075048282ac622fb97c4605b888d48857",
    "codex-rs/hepta-memory/src/local_compact_executor_tests.rs":
        "0a890a4b9d2d735f41cd0fb597eadc61eacf3d67a1c920cc2d4398d34addd1fb",
    "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs":
        "4867b2200c892a5b55aabbe6f97f8920a37fc7616e5303b2488b8df58a717fcc",
    "codex-rs/hepta-memory/src/cognitive_kg_benchmark_tests.rs":
        "abfb970c3931af5c7de8219762425fb2fe94d1c9455806976191c5044b390716",
    "codex-rs/hepta-memory/src/cognitive_retrieval_observation_tests.rs":
        "86a844d382b6fe9363c49a3e99423dcc8d97b245958d4bb4854d759bed34ecfb",
    "codex-rs/hepta-memory/src/cognitive_kg_history_tests.rs":
        "a1b1b0dd64ac6472f2e8504d921c73c16724e456388d94ebbb722e9b6a56105f",
}
# The current file only appends the five settlement test module declarations.
# Preserve the complete original fixture independently of its renewed full hash.
ORIGINAL_SOURCE_PREFIXES = {
    "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs": {
        "bytes": 102753,
        "sha256": "03a9cba1b1a4f3547491ed0185814d2155eaa7f952185a88361c77a9e0d76e7b",
    },
}
IGNORED_HELPERS = {"cognitive_store_tests::kg_projection_crash_child"}
FIXTURE_ENVIRONMENT_PREFIXES = (
    "HEPTA_KG_BENCH_", "HEPTA_MEMORY_PROCESS_SOAK_", "HEPTA_MEMORY_H4_CRASH_PROBE_",
    "HEPTA_KG_CRASH_", "HEPTA_COGNITIVE_BOOTSTRAP_CRASH_",
    "HEPTA_MEMORY_SQLITE_PRAGMA_LOCK_",
    "HEPTA_MEMORY_PROVIDER_PROBE_",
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


def admit_sources(repo):
    observed = {name: hashlib.sha256((repo / name).read_bytes()).hexdigest()
                for name in SOURCES}
    require(observed == SOURCES, "memory fixture source needs renewed review")
    for name, original in ORIGINAL_SOURCE_PREFIXES.items():
        data = (repo / name).read_bytes()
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
