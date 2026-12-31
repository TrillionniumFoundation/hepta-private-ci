#!/usr/bin/env python3
"""Exact Artifacts child-worker delegation; no product source or deadline changes."""
import collections
import re
import xml.etree.ElementTree as ET

PACKAGE = "codex-hepta-learning-artifacts"
SCHEMA = "hepta.artifacts.parent-delegated-selection.v1"
HELPER_PARENTS = {
    "owner_host::tests::owner_host_process_fault_worker":
        "owner_host::tests::owner_host_process_kill_reopen_matrix",
    "pft_boundary_candidate::tests::shard_publication_tests::owner_sharded_cold_worker":
        "pft_boundary_candidate::tests::shard_publication_tests::owner_sharded_ack_is_rechecked_in_a_fresh_process",
}
DELEGATED_CHILDREN = ("owner_host::tests::owner_host_process_fault_worker",)
ORDINARY_WORKERS = (
    "pft_boundary_candidate::tests::shard_publication_tests::owner_sharded_cold_worker",
)
SOURCE_PATHS = {
    "owner_host::tests::owner_host_process_fault_worker":
        "codex-rs/hepta-learning-artifacts/src/owner_host.rs",
    "pft_boundary_candidate::tests::shard_publication_tests::owner_sharded_cold_worker":
        "codex-rs/hepta-learning-artifacts/src/pft_parameter_shards_publication_tests.rs",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def admit_inventory(data):
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and suites, "compiled suites missing")
    compiled, ignored = [], []
    for binary, suite in suites.items():
        require(suite.get("binary-id") == binary and suite.get("package-name") == PACKAGE
                and suite.get("status") == "listed", "unbound compiled suite")
        cases = suite.get("testcases")
        require(isinstance(cases, dict), "missing case map")
        for name, row in cases.items():
            require(isinstance(name, str) and name and row.get("kind") == "test"
                    and row.get("filter-match") == {"status": "matches"}
                    and type(row.get("ignored")) is bool, "unreviewed compiled case")
            key = [binary, name]
            compiled.append(key)
            if row["ignored"]:
                ignored.append(key)
    compiled.sort()
    require(compiled and len({tuple(x) for x in compiled}) == len(compiled)
            and type(data.get("test-count")) is int and data["test-count"] == len(compiled),
            "compiled identities or total differ")
    helpers = sorted([PACKAGE, name] for name in DELEGATED_CHILDREN)
    parents = sorted([PACKAGE, name] for name in HELPER_PARENTS.values())
    require(sorted(ignored) == helpers, "exact original ignored fault worker required")
    selected = [x for x in compiled if x not in helpers]
    require(all(parent in selected for parent in parents), "original subprocess parent missing")
    require(all([PACKAGE, worker] in selected for worker in ORDINARY_WORKERS),
            "ordinary cold-process worker missing")
    binaries = sorted({x[0] for x in selected})
    return {"schema": SCHEMA, "package": PACKAGE,
            "compiled_test_ids": compiled, "compiled_test_count": len(compiled),
            "compiled_binary_ids": sorted(suites),
            "selected_test_ids": selected, "selected_test_count": len(selected),
            "delegated_child_ids": helpers, "required_parent_ids": parents,
            "reported_test_skip_count": sum(x[0] in binaries for x in helpers),
            "skipped_binary_ids": sorted(set(suites) - set(binaries)),
            "child_parent_ids": [
                {"child": [PACKAGE, child], "parent": [PACKAGE, parent],
                 "source_path": SOURCE_PATHS[child],
                 "standalone_child_qualified": False}
                for child, parent in sorted(HELPER_PARENTS.items())],
            "whole_product_qualified": False}


def command_arguments(selection):
    require(selection.get("schema") == SCHEMA and selection.get("package") == PACKAGE,
            "selection schema")
    children = " | ".join("(binary_id(=" + binary + ") & test(=" + name + "))"
                          for binary, name in selection["delegated_child_ids"])
    require(children, "missing delegation filter")
    return ["--run-ignored", "all", "-E", "not (" + children + ")",
            "--success-output", "immediate"]


def admit_execution(data, selection, cases, log):
    require(selection == admit_inventory(data), "compiled selection changed")
    selected = selection["selected_test_ids"]
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(actual and len(actual) == len({tuple(x) for x in actual})
            and collections.Counter(map(tuple, actual)) == collections.Counter(map(tuple, selected)),
            "JUnit does not equal every independent compiled test")
    for case in cases:
        for element in case.iter():
            tag = element.tag.split("}")[-1].lower()
            require(tag not in ("failure", "error", "skipped")
                    and "rerun" not in tag and "retry" not in tag and "flaky" not in tag,
                    "unsuccessful or retried independent test")
    plain = re.sub(r"\x1b\[[0-9;:]*m", "", log)
    skipped = re.findall(r"(\d+)\s+(?:tests?\s+)?skipped\b", plain)
    expected = selection["reported_test_skip_count"]
    require((bool(skipped) or expected == 0) and all(int(x) == expected for x in skipped),
            "reported test filtering differs from the exact delegated fault worker")
    skipped_binaries = re.findall(r"(\d+)\s+(?:binary|binaries)\s+skipped\b", plain)
    expected_binaries = len(selection["skipped_binary_ids"])
    require((bool(skipped_binaries) or expected_binaries == 0)
            and all(int(x) == expected_binaries for x in skipped_binaries),
            "reported binary filtering differs")
    by_id = {(case.get("classname"), case.get("name")): case for case in cases}
    return {
        "selection_schema": SCHEMA,
        "compiled_test_count": selection["compiled_test_count"],
        "independent_executed_test_count": len(actual),
        "independent_executed_test_ids": sorted(actual),
        "delegated_child_count": len(selection["delegated_child_ids"]),
        "delegated_child_ids": selection["delegated_child_ids"],
        "original_parent_protocols": [
            {**row, "parent_junit_attributes": dict(by_id[tuple(row["parent"])].attrib),
             "original_parent_success_observed": True,
             "worker_executed_by_original_parent_protocol": True}
            for row in selection["child_parent_ids"]],
        "reported_test_skip_count": expected,
        "skipped_binary_ids": selection["skipped_binary_ids"],
        "standalone_child_success_not_claimed": True,
        "whole_product_qualified": False,
    }
