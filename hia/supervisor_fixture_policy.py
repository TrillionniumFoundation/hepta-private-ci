"""Delegate the one controlled Supervisor process fixture to both real parents."""
import hashlib
import json
from collections import Counter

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


def admit_inventory(repo, path):
    source_hash = hashlib.sha256((repo / SOURCE).read_bytes()).hexdigest()
    require(source_hash == SOURCE_SHA256, "Supervisor fixture source needs renewed review")
    data = json.loads(path.read_text())
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and suites, "missing compiled Supervisor inventory")
    selected, excluded = [], []
    for binary, suite in suites.items():
        require(suite.get("binary-id") == binary and suite.get("package-name") == PACKAGE
                and suite.get("status") == "listed", "unexpected Supervisor test suite")
        cases = suite.get("testcases")
        require(isinstance(cases, dict), "missing compiled Supervisor cases")
        for name, case in cases.items():
            key = [binary, name]
            require(case.get("kind") == "test", "unexpected Supervisor inventory entry")
            if key == [BINARY, WORKER]:
                require(case.get("ignored") is True and case.get("filter-match") ==
                        {"status": "mismatch", "reason": "ignored"},
                        "Supervisor child must remain an explicitly ignored process fixture")
                excluded.append(key)
            else:
                require(case.get("ignored") is False and
                        case.get("filter-match") == {"status": "matches"},
                        "unreviewed ignored or filtered Supervisor test: " + binary + "::" + name)
                selected.append(key)
    require(excluded == [[BINARY, WORKER]], "controlled Supervisor child missing or duplicated")
    require(selected and len(selected) == len(set(map(tuple, selected))) and
            type(data.get("test-count")) is int and data["test-count"] == len(selected) + 1,
            "Supervisor compiled count or identity mismatch")
    require(all([BINARY, parent] in selected for parent in PARENTS),
            "a real Supervisor process parent is missing")
    return {
        "schema": SCHEMA,
        "inventory": str(path),
        "inventory_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source": SOURCE, "source_sha256": source_hash,
        "compiled_test_count": data["test-count"],
        "selected_test_count": len(selected),
        "selected_test_ids": sorted(selected),
        "excluded_fixture_count": 1,
        "excluded_fixture_ids": excluded,
        "required_parent_ids": [[BINARY, parent] for parent in PARENTS],
        "historical_pass_transferred": False,
    }


def admit_result(selection, cases, skipped):
    require(selection.get("schema") == SCHEMA and selection.get("source") == SOURCE
            and selection.get("source_sha256") == SOURCE_SHA256,
            "unbound Supervisor fixture selection")
    require(selection.get("excluded_fixture_ids") == [[BINARY, WORKER]]
            and selection.get("excluded_fixture_count") == 1
            and selection.get("required_parent_ids") == [[BINARY, parent] for parent in PARENTS],
            "unexpected Supervisor fixture delegation")
    selected = selection.get("selected_test_ids", [])
    require(selected and len(selected) == len(set(map(tuple, selected))) and
            selection.get("selected_test_count") == len(selected)
            and selection.get("compiled_test_count") == len(selected) + 1,
            "Supervisor selection counts differ")
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(len(actual) == len(set(map(tuple, actual))) and
            Counter(map(tuple, actual)) == Counter(map(tuple, selected)),
            "Supervisor JUnit differs from the complete independent test multiset")
    require(all([BINARY, parent] in actual for parent in PARENTS),
            "actual Supervisor process parent result missing")
    require(skipped and all(int(count) == 1 for count in skipped),
            "Supervisor skip count differs from its one controlled child")
    return {
        "compiled_test_count": selection["compiled_test_count"],
        "executed_test_count": len(actual),
        "excluded_fixture_count": 1,
        "excluded_fixture_ids": [[BINARY, WORKER]],
        "required_parent_ids": [[BINARY, parent] for parent in PARENTS],
        "selection_inventory": selection["inventory"],
        "selection_sha256": selection["inventory_sha256"],
        "fixture_source_sha256": SOURCE_SHA256,
        "historical_pass_transferred": False,
    }
