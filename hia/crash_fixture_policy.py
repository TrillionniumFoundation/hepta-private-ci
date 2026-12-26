"""Admit one source-bound crash worker only through its real recovery parents."""
import hashlib
import json

import app_server_fixture_policy
import artifact_fixture_policy
import memory_fixture_policy
import supervisor_fixture_policy

PACKAGE = "codex-hepta-operations"
BINARY = PACKAGE + "::destination_recovery_binding"
WORKER = "destination_crash_worker"
PARENTS = (
    "process_loss_after_commit_reconciles_without_repeating_domain_effect",
    "process_loss_before_commit_rolls_back_domain_and_receipt_together",
)
SOURCE = "codex-rs/hepta-operations/tests/destination_recovery_binding.rs"
SOURCE_SHA256 = "3d93741282202bf9540a3f9ce2fcdce68f5e3527953051cb9c13b4450f65e290"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def has_fixture(package):
    return package in (PACKAGE, memory_fixture_policy.PACKAGE, supervisor_fixture_policy.PACKAGE,
                       app_server_fixture_policy.PACKAGE, artifact_fixture_policy.PACKAGE)


def native_feature_arguments(package):
    if package == app_server_fixture_policy.PACKAGE:
        features = app_server_fixture_policy.native_features()
    else:
        features = (supervisor_fixture_policy.native_features()
                    if package == supervisor_fixture_policy.PACKAGE else [package + "/hia-native"])
    return ["--features", ",".join(features)]


def inventory_command(package, native, config):
    require(has_fixture(package), "no reviewed fixture policy for this owner")
    command = ["cargo", "nextest", "list", "--locked", "-p", package,
               "--config-file", str(config), "--profile", "local",
               "--ignore-default-filter", "--message-format", "json"]
    if package == app_server_fixture_policy.PACKAGE:
        command.extend(["--tests", "--run-ignored", "all"])
    if native:
        command.extend(native_feature_arguments(package))
    if package in (memory_fixture_policy.PACKAGE, supervisor_fixture_policy.PACKAGE):
        command.extend(["--run-ignored", "all"])
    return command


def admit_inventory(repo, path):
    source_hash = hashlib.sha256((repo / SOURCE).read_bytes()).hexdigest()
    require(source_hash == SOURCE_SHA256, "recovery fixture source needs renewed review")
    data = json.loads(path.read_text())
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and suites, "missing compiled test inventory")
    selected, excluded = [], []
    for binary, suite in suites.items():
        require(suite.get("binary-id") == binary and suite.get("package-name") == PACKAGE
                and suite.get("status") == "listed", "unexpected recovery test suite")
        cases = suite.get("testcases")
        require(isinstance(cases, dict) and cases, "empty recovery test suite")
        for name, case in cases.items():
            key = [binary, name]
            require(case.get("kind") == "test", "unexpected test inventory entry")
            if key == [BINARY, WORKER]:
                require(case.get("ignored") is True and case.get("filter-match") ==
                        {"status": "mismatch", "reason": "ignored"},
                        "crash worker must be an explicitly ignored child fixture")
                excluded.append(key)
            else:
                require(case.get("ignored") is False and
                        case.get("filter-match") == {"status": "matches"},
                        "unreviewed ignored or filtered test: " + binary + "::" + name)
                selected.append(key)
    require(excluded == [[BINARY, WORKER]], "reviewed crash worker missing or duplicated")
    require(type(data.get("test-count")) is int and
            data["test-count"] == len(selected) + 1, "compiled test inventory count differs")
    require(all([BINARY, parent] in selected for parent in PARENTS),
            "a required real crash recovery parent is missing")
    return {
        "schema": "codex.hia.crash-fixture-selection.v1",
        "inventory": str(path),
        "inventory_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source": SOURCE, "source_sha256": source_hash,
        "compiled_test_count": data["test-count"], "selected_test_count": len(selected),
        "selected_test_ids": sorted(selected), "excluded_fixture_count": 1,
        "excluded_fixture_ids": excluded,
        "required_parent_ids": [[BINARY, parent] for parent in PARENTS],
    }


def prepare_selection(run, repo, package, native, config, environment, dependencies):
    if not has_fixture(package):
        return None
    name = ("native-" if native else "default-") + package + "-selection"
    admit = {memory_fixture_policy.PACKAGE: memory_fixture_policy.admit_inventory,
             supervisor_fixture_policy.PACKAGE: supervisor_fixture_policy.admit_inventory,
             PACKAGE: admit_inventory,
             artifact_fixture_policy.PACKAGE:
                 lambda current_repo, current_path: artifact_fixture_policy.admit_inventory(
                     current_repo, current_path, environment[artifact_fixture_policy.PREFIX_ENV]),
             app_server_fixture_policy.PACKAGE:
                 lambda current_repo, current_path: app_server_fixture_policy.admit_inventory(
                     current_repo, current_path, native)}[package]
    return run.stage(name, inventory_command(package, native, config),
                     cwd=repo / "codex-rs", env=environment, depends=dependencies,
                     check=lambda item: admit(repo, run.output / "logs" /
                                                        (name + ".stdout")))


def admit_result(selection, cases, skipped):
    if selection.get("schema") == artifact_fixture_policy.SCHEMA:
        return artifact_fixture_policy.admit_result(selection, cases, skipped)
    if selection.get("schema") == supervisor_fixture_policy.SCHEMA:
        return supervisor_fixture_policy.admit_result(selection, cases, skipped)
    if selection.get("schema") == memory_fixture_policy.SCHEMA:
        return memory_fixture_policy.admit_result(selection, cases, skipped)
    require(selection.get("schema") == "codex.hia.crash-fixture-selection.v1"
            and selection.get("source") == SOURCE
            and selection.get("source_sha256") == SOURCE_SHA256,
            "unbound recovery selection")
    require(selection.get("excluded_fixture_ids") == [[BINARY, WORKER]]
            and selection.get("excluded_fixture_count") == 1,
            "unexpected fixture exclusion")
    selected = selection.get("selected_test_ids", [])
    require(selection.get("selected_test_count") == len(selected)
            and selection.get("compiled_test_count") == len(selected) + 1,
            "selection counts differ")
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(len({tuple(key) for key in actual}) == len(actual)
            and sorted(actual) == selected, "JUnit cases differ from compiled test selection")
    require(all([BINARY, parent] in actual for parent in PARENTS),
            "actual crash recovery parent result missing")
    require(skipped and all(int(count) == 1 for count in skipped),
            "nextest skip count differs from the single reviewed child fixture")
    return {
        "compiled_test_count": selection["compiled_test_count"],
        "executed_test_count": len(actual), "excluded_fixture_count": 1,
        "excluded_fixture_ids": [[BINARY, WORKER]],
        "recovery_parent_ids": [[BINARY, parent] for parent in PARENTS],
        "selection_inventory": selection["inventory"],
        "selection_sha256": selection["inventory_sha256"],
        "fixture_source_sha256": SOURCE_SHA256,
    }
