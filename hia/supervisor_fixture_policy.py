"""Select every Supervisor owner test; run the paired worker only through its parents."""

import hashlib
import json


PACKAGE = "codex-hepta-supervisor"
BINARY = PACKAGE + "::paired_process_product"
WORKER = "paired_child_process"
PARENTS = (
    "two_real_pairs_restart_one_without_peer_pid_churn",
    "five_real_pairs_adopt_all_ten_children_and_isolate_one_matrix_crash",
)
SOURCE = "codex-rs/hepta-supervisor/tests/paired_process_product.rs"
SOURCE_SHA256 = "1e7b29a137576fde935489fd670e4a2a123d202ae1e9d751b6a944b761cee86a"
SCHEMA = "codex.hia.supervisor-fixture-selection.v1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def native_features():
    # Both real native consumers were qualified together. This never enables
    # the independent qualification or production-authority Cargo features.
    return ["codex-hepta-memory/hia-native", PACKAGE + "/hia-native"]


def command_arguments():
    expression = "not (binary_id(=" + BINARY + ") & test(=" + WORKER + "))"
    return ["--run-ignored", "all", "--test-threads", "1", "-E", expression,
            "--success-output", "final", "--failure-output", "final"]


def admit_inventory(repo, path):
    source_hash = hashlib.sha256((repo / SOURCE).read_bytes()).hexdigest()
    require(source_hash == SOURCE_SHA256, "Supervisor paired fixture source needs renewed review")
    data = json.loads(path.read_text())
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and suites, "missing compiled Supervisor inventory")
    selected, excluded = [], []
    for binary, suite in suites.items():
        require((binary == PACKAGE or binary.startswith(PACKAGE + "::"))
                and suite.get("binary-id") == binary
                and suite.get("package-name") == PACKAGE
                and suite.get("status") == "listed",
                "unexpected Supervisor test suite")
        cases = suite.get("testcases")
        # The feature-gated SIGKILL binary is legitimately empty in this
        # ordinary owner profile. Empty suites do not become executed cases.
        require(isinstance(cases, dict), "missing Supervisor test cases")
        for name, case in cases.items():
            key = [binary, name]
            require(case.get("kind") == "test"
                    and case.get("filter-match") == {"status": "matches"},
                    "filtered or unexpected Supervisor inventory entry")
            if key == [BINARY, WORKER]:
                require(case.get("ignored") is True,
                        "paired worker must remain an explicitly ignored child fixture")
                excluded.append(key)
            else:
                require(case.get("ignored") is False,
                        "unreviewed ignored Supervisor test: " + binary + "::" + name)
                selected.append(key)
    require(excluded == [[BINARY, WORKER]], "reviewed paired worker missing or duplicated")
    require(type(data.get("test-count")) is int
            and data["test-count"] == len(selected) + 1,
            "compiled Supervisor inventory count differs")
    require(all([BINARY, parent] in selected for parent in PARENTS),
            "a required real paired recovery parent is missing")
    return {
        "schema": SCHEMA, "package": PACKAGE,
        "inventory": str(path), "inventory_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source": SOURCE, "source_sha256": source_hash,
        "compiled_test_count": data["test-count"], "selected_test_count": len(selected),
        "selected_test_ids": sorted(selected), "excluded_fixture_count": 1,
        "excluded_fixture_ids": excluded,
        "required_parent_ids": sorted([BINARY, parent] for parent in PARENTS),
        "helper_parent_ids": [[[BINARY, WORKER], [BINARY, parent]] for parent in PARENTS],
        "qualification_feature_requested": False,
        "original_deadlines_and_workloads_unchanged": True, "retries": 0,
    }


def admit_result(selection, cases, skipped):
    parents = sorted([BINARY, parent] for parent in PARENTS)
    require(selection.get("schema") == SCHEMA and selection.get("package") == PACKAGE
            and selection.get("source") == SOURCE
            and selection.get("source_sha256") == SOURCE_SHA256,
            "unbound Supervisor fixture selection")
    require(selection.get("excluded_fixture_ids") == [[BINARY, WORKER]]
            and selection.get("excluded_fixture_count") == 1
            and selection.get("required_parent_ids") == parents
            and selection.get("helper_parent_ids") ==
            [[[BINARY, WORKER], [BINARY, parent]] for parent in PARENTS],
            "Supervisor child/parent binding differs")
    selected = selection.get("selected_test_ids", [])
    require(selected == sorted(selected)
            and len({tuple(key) for key in selected}) == len(selected)
            and selection.get("selected_test_count") == len(selected)
            and selection.get("compiled_test_count") == len(selected) + 1,
            "Supervisor selection counts differ")
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(len({tuple(key) for key in actual}) == len(actual) and sorted(actual) == selected,
            "Supervisor JUnit cases differ from the complete compiled selection")
    require(all(parent in actual for parent in parents) and [BINARY, WORKER] not in actual,
            "paired parent missing or child counted as an independent result")
    require(all(case.find(tag) is None for case in cases
                for tag in ("failure", "error", "skipped", "flakyFailure", "flakyError",
                            "rerunFailure", "rerunError")),
            "Supervisor JUnit contains unsuccessful or retried cases")
    require(skipped and all(int(count) == 1 for count in skipped),
            "nextest skip count differs from the single reviewed paired child")
    return {
        "compiled_test_count": selection["compiled_test_count"],
        "executed_test_count": len(actual), "excluded_fixture_count": 1,
        "excluded_fixture_ids": [[BINARY, WORKER]], "recovery_parent_ids": parents,
        "helper_parent_ids": selection["helper_parent_ids"],
        "selection_inventory": selection["inventory"],
        "selection_sha256": selection["inventory_sha256"],
        "fixture_source_sha256": SOURCE_SHA256,
        "qualification_feature_requested": False,
    }
