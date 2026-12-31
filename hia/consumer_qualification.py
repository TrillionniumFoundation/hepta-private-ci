"""Additional full-crate and identity admission for the existing HIA validator.

All tests still run through the repository's original just/nextest commands.
Historical capsules are identity obligations, never previous passing results.
"""
import ast
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import agentd_fixture_policy as P
import qualification_artifacts_policy as A
import qualification_evidence_policy as E
import qualification_eval_policy as I
import qualification_required_agentd as REQUIRED
import qualification_custody as C
import same_domain_obligations as SD
import crash_fixture_policy as fixtures
import core_test_support as core_support
import core_runtime_workspace as core_workspace

SUPPORTING = (
    "codex-core", "codex-extension-api",
    "codex-hepta-agent-protocol", "codex-hepta-cognitive-types",
    "codex-hepta-contracts", "codex-hepta-infer-core",
    "codex-hepta-learning-ledger", E.PACKAGE, I.PACKAGE,
)
NATIVE_SUPPORTING = ("codex-core",)
CAPSULES = {
    "agentd": ("qualification_agentd_original_ids.json",
               "5eac4d1c201885c0b7d8c62bb62eef1fd133955ebfcfc2c92dbde96bd469dd67"),
    "artifacts": ("qualification_artifacts_original_ids.json",
                 "286de15752f3725a8706a5926fe5f73309658fd4e763abec4cb50b0465660880"),
    "p3": ("qualification_p3_original_ids.json",
           "5894001071cc4f54f229721b960cc9dd2be4e61f9b58e3083cdeeba993f02316"),
}
RISK_CASES = (
    "risk_budget_survives_file_recovery_and_rejects_replay_excess_and_policy_rebinding",
    "failed_provider_consumption_is_not_refunded_or_released_again_after_cold_reopen",
    "competing_fence_and_nonappend_transitions_cannot_reset_budget_history",
    "uncertain_committed_write_remains_spent_and_poisoned_until_reconciled",
)


def capsule(repo, name):
    relative, digest = CAPSULES[name]
    path = repo / "hia/tests/fixtures" / relative
    C.require(C.sha(path) == digest, "original identity capsule changed: " + name)
    return json.loads(path.read_bytes())


def required_agentd(repo):
    path = repo / "hia/tests/fixtures/qualification_required_agentd.json"
    value = json.loads(path.read_bytes())
    C.require(value["schema"] == "hepta.hia.required-agentd-identities.v1"
              and value["historical_pass_transferred"] is False,
              "required Agentd identity schema differs")
    return value


def admit_agentd_plan(repo, plan, native):
    mode = "native" if native else "default"
    old = capsule(repo, "agentd")
    C.require(old["schema"] == "hepta.retrieval-candidate.original-agentd-dual-identities.v1"
              and old["workflow_run"] == 50120765134
              and old["tests_executed_now"] is False
              and old["current_source_qualified"] is False
              and old["whole_product_qualified"] is False,
              "historical Agentd capsule boundary changed")
    C.require(set(plan["profiles"]) == set(P.PROFILES) == set(old["modes"][mode]),
              "the original three Agentd profiles are required")
    details = {}
    for profile in P.PROFILES:
        row = old["modes"][mode][profile]
        previous = row["identities"]
        count = (328 if native else 323) if profile == "production" else (3 if profile == "read-only" else 6)
        current = plan["profiles"][profile]["selected_test_ids"]
        C.require(len(previous) == row["test_count"] == count
                  and len(set(map(tuple, previous))) == count
                  and set(map(tuple, previous)) <= set(map(tuple, current)),
                  "an original Agentd identity disappeared: " + profile)
        details[profile] = {"original_count": count, "current_count": len(current)}
    production = set(map(tuple, plan["profiles"]["production"]["selected_test_ids"]))
    obligations = required_agentd(repo)["modes"][mode]
    for label, rows in obligations.items():
        C.require(rows and len(rows) == len(set(map(tuple, rows)))
                  and set(map(tuple, rows)) <= production,
                  "a required retrieval/cold/publication identity disappeared: " + label)
    artifacts = capsule(repo, "artifacts")
    C.require(len(artifacts["required_agentd_in_both_modes"]) == 10
              and set(map(tuple, artifacts["required_agentd_in_both_modes"])) <= production,
              "an original Artifacts consumer disappeared from Agentd")
    return {"profiles": details, "required_current_cases": REQUIRED.admit_successor_cases(plan, native),
            "same_domain_cases": SD.admit_agentd_plan(plan),
            "all_original_and_required_ids_retained": True, "historical_pass_transferred": False}


def admit_same_domain_owner_manifest(repo, owners):
    """Keep the complete product owners and their original feature domains."""
    features = SD.admit_feature_manifest(repo)
    C.require(isinstance(owners, list) and owners
              and all(isinstance(row, dict) and isinstance(row.get("package"), str)
                      for row in owners), "missing actual consumer manifest")
    packages = [row["package"] for row in owners]
    C.require(len(packages) == len(set(packages)), "duplicate complete consumer owner")
    required = {SD.AGENTD, SD.WORKER, SD.BELLMAN}
    C.require(required <= set(packages) and SD.EVAL not in packages,
              "full Agentd, Worker and Bellman owners required; Eval stays default")
    return {"required_both_mode_owners": sorted(required),
            "actual_owner_packages": packages, "feature_manifest": features,
            "default_eval_original_complete_parent_protocols": True,
            "behavior_qualified": False, "historical_pass_transferred": False}


def full_inventory_command(package, native, config):
    command = ["cargo", "nextest", "list", "--locked", "-p", package,
               "--config-file", str(config), "--profile", "local",
               "--ignore-default-filter", "--run-ignored", "all", "--message-format", "json"]
    if package == fixtures.app_server_fixture_policy.PACKAGE:
        command.append("--tests")
    if native:
        command.extend(fixtures.native_feature_arguments(package))
    return command


def admit_full_inventory(repo, path, package, native):
    data, ids = C.inventory_rows(path, package)
    result = {"inventory": C.identity(path), "compiled_test_ids": ids}
    if package in ("codex-hepta-objective", "codex-hepta-intelligence"):
        original = capsule(repo, "p3")
        rows = [row for row in original["full_crate_profiles"]
                if row["package"] == package and row["native"] is native]
        C.require(len(rows) == 1, "unknown original Objective/Intelligence profile")
        old = rows[0]["original_complete_test_ids"]
        C.require(len(old) == rows[0]["original_count"] == (78 if package.endswith("objective") and not native else 91 if package.endswith("objective") else 102)
                  and set(map(tuple, old)) <= set(map(tuple, ids)),
                  "an original Objective/Intelligence test disappeared")
        result["original_p3_count"] = len(old)
    result["historical_pass_transferred"] = False
    return result


def capture_stage(run, repo, package, native, config, env, dependencies, label,
                  command=None, selection_check=None):
    config_before = C.identity(config)
    C.require(run.summary["external_configuration_hashes"].get(str(config)) == config_before["sha256"],
              "nextest configuration lacks its original binding")
    def admitted(item):
        C.require(C.identity(config) == config_before, "nextest configuration changed during compilation")
        result = admit_full_inventory(repo, Path(item["stdout"]), package, native)
        if selection_check is not None:
            result["selection"] = selection_check(item)
        result["configuration"] = config_before
        result["preserved"] = C.capture(run, Path(item["stdout"]), package, label)
        return result
    return run.stage(label + "-compiled-custody",
        command or full_inventory_command(package, native, config),
        cwd=repo / "codex-rs", env=env, depends=dependencies, check=admitted)


def verify_execution(stage, saved, expected=None, *, original_stage=None):
    result = stage["result"]
    C.require(C.identity(result["inventory"]["path"]) == result["inventory"],
              "compiled inventory changed before execution admission")
    C.require(C.identity(result["configuration"]["path"]) == result["configuration"],
              "nextest configuration changed during execution")
    result["actual_ELFs_after_execution"] = C.verify_preserved(result["preserved"], True)
    if original_stage is not None:
        original = original_stage["result"]
        C.require(original["preserved"] == result["preserved"]
                  and original["compiled_test_ids"] == result["compiled_test_ids"]
                  and original["configuration"] == result["configuration"],
                  "runtime execution does not belong to the original captured bundle")
        # The original transport replayer reads this original capture.
        # Copy only the result of the actual post-execution ELF check.
        original["actual_ELFs_after_execution"] = dict(result["actual_ELFs_after_execution"])
    return C.exact_junit(saved, expected if expected is not None else result["compiled_test_ids"])


def risk_budget_ids(ids):
    found = []
    for name in RISK_CASES:
        matches = [row for row in ids if row[0] == I.PACKAGE
                   and row[1].endswith("::risk_budget_tests::" + name)]
        C.require(len(matches) == 1, "fixed main risk-budget identity missing or ambiguous: " + name)
        found.extend(matches)
    return sorted(found)


def delegated_admission(repo, data, package):
    policy = {A.PACKAGE: A, E.PACKAGE: E, I.PACKAGE: I}[package]
    selection = policy.admit_inventory(data)
    result = {"selection": selection}
    if package == A.PACKAGE:
        old = capsule(repo, "artifacts")
        C.require(len(old["independent_artifacts_ids"]) == 190
                  and len(set(map(tuple, old["independent_artifacts_ids"]))) == 190
                  and set(map(tuple, old["independent_artifacts_ids"]))
                      <= set(map(tuple, selection["selected_test_ids"])),
                  "an original Artifacts independent identity disappeared")
        pairs = [{key: row[key] for key in ("child", "parent", "source_path", "standalone_child_qualified")}
                 for row in old["original_parent_protocols"]]
        C.require(selection["child_parent_ids"] == pairs, "original Artifact parent protocols changed")
        result["parent_sources"] = [C.identity(repo / p) for p in sorted(set(A.SOURCE_PATHS.values()))]
    else:
        result["parent_sources"] = policy.admit_source(repo)
    if package == I.PACKAGE:
        result["risk_budget_ids"] = risk_budget_ids(selection["compiled_test_ids"])
        result["same_domain_cases"] = SD.admit_eval_selection(selection)
    return result


def additional_default_packages(run, repo, config, env, dependencies, owner_command, junit_result, packages=None):
    import tomllib
    env = {**env, "CARGO_TARGET_DIR": run.summary["cargo_targets"]["default"]}
    env.pop("CODEX_HIA_NATIVE_LIB_DIR", None)
    junit = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
    results = []
    for package in ((*SUPPORTING, A.PACKAGE) if packages is None else packages):
        label = "default-" + package + "-complete-support"
        owner_env, owner_dependencies, support_state = dict(env), dependencies, None
        runtime_state, runtime_dependencies = None, ()
        if package == core_support.PACKAGE:
            owner_env, owner_dependencies, support_state = core_support.prepare_support(
                run, repo, False, config, owner_env, dependencies, label=label)
        policy = {A.PACKAGE: A, E.PACKAGE: E, I.PACKAGE: I}.get(package)
        admitted = None
        def extra(item, pkg=package):
            data = json.loads(Path(item["stdout"]).read_bytes())
            return delegated_admission(repo, data, pkg)
        current = capture_stage(run, repo, package, False, config, owner_env, owner_dependencies, label,
                                selection_check=extra if policy else None)
        original_current = current
        execution_dependencies = (*owner_dependencies, current)
        if package == core_support.PACKAGE:
            runtime_state, runtime_dependencies, current = core_workspace.prepare_runtime(
                run, repo, False, config, owner_env, owner_dependencies, current, label)
            execution_dependencies = runtime_dependencies
            bound = run.stage(label + "-support-admission", depends=execution_dependencies,
                check=lambda _: core_support.admit_runtime(
                    repo, config, owner_env, support_state, current, run.output, label, run=run))
            execution_dependencies += (bound,)
        if junit.exists():
            C.put(run.output / "reports" / (label + "-previous.xml"), junit.read_bytes())
            junit.unlink()
        command = owner_command(package, False, config)
        if policy and current["status"] == "passed":
            admitted = current["result"]["selection"]
            C.require(command[-2:] == ["--run-ignored", "all"], "ordinary owner command changed")
            command = [*command[:-2], "--test-threads", "1" if package == A.PACKAGE else "2",
                       *policy.command_arguments(admitted["selection"])]
        elif not policy:
            command.extend(["--test-threads", "2"])
        else:
            command = None
        if runtime_state is not None and runtime_state.get("ready") is True:
            command = core_workspace.execution_command(command, runtime_state)
        def checked(item, pkg=package, current_stage=current, current_policy=policy,
                    delegated=admitted, stage_label=label, original_stage=original_current):
            saved = run.output / "reports" / (stage_label + ".xml")
            C.put(saved, junit.read_bytes())
            if current_policy is None:
                exact = verify_execution(current_stage, saved,
                    original_stage=original_stage if pkg == core_support.PACKAGE else None)
                result = junit_result(saved, Path(item["stderr"]))
                result["exact_execution"] = exact
                return result
            data = json.loads(Path(current_stage["stdout"]).read_bytes())
            C.require(delegated_admission(repo, data, pkg) == delegated,
                      "delegated source/compiled identity changed")
            selected = delegated["selection"]
            exact = verify_execution(current_stage, saved, selected["selected_test_ids"])
            cases = list(ET.parse(saved).getroot().iter("testcase"))
            log = Path(item["stderr"]).read_text(errors="replace")
            result = (current_policy.admit_execution(data, selected, cases, log)
                      if pkg == A.PACKAGE else
                      current_policy.admit_execution(data, selected, cases, log, repo))
            return {**result, "tests": len(cases), "junit": str(saved), "sha256": C.sha(saved),
                    "exact_execution": exact, "historical_pass_transferred": False}
        results.append(run.stage(label, command, cwd=repo / "codex-rs", env=owner_env,
                                 depends=execution_dependencies, check=checked))
        if support_state is not None:
            # Test failure must not hide drift of helpers or the runtime audit.
            run.stage(label + "-support-posthash", depends=owner_dependencies,
                check=lambda _: core_support.recheck(
                    repo, config, owner_env, support_state, completed=True, run=run))
        if runtime_state is not None:
            run.stage(label + "-runtime-posthash", depends=runtime_dependencies,
                check=lambda _: core_workspace.recheck(
                    runtime_state, run=run, label=label, completed=True))
    return results

def additional_native_packages(run, repo, config, env, dependencies, owner_command, junit_result, packages=None):
    """Retain and execute each additional owner's complete native inventory."""
    import tomllib
    env = {**env, "CARGO_TARGET_DIR": run.summary["cargo_targets"]["native"]}
    junit = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
    results = []
    for package in (NATIVE_SUPPORTING if packages is None else packages):
        C.require(package in NATIVE_SUPPORTING, "unknown additional native owner: " + package)
        label = "native-" + package + "-complete-support"
        owner_env, owner_dependencies, support_state = dict(env), dependencies, None
        runtime_state, runtime_dependencies = None, ()
        if package == core_support.PACKAGE:
            owner_env, owner_dependencies, support_state = core_support.prepare_support(
                run, repo, True, config, owner_env, dependencies, label=label)
        current = capture_stage(run, repo, package, True, config, owner_env, owner_dependencies, label)
        original_current = current
        execution_dependencies = (*owner_dependencies, current)
        if package == core_support.PACKAGE:
            runtime_state, runtime_dependencies, current = core_workspace.prepare_runtime(
                run, repo, True, config, owner_env, owner_dependencies, current, label)
            execution_dependencies = runtime_dependencies
            bound = run.stage(label + "-support-admission", depends=execution_dependencies,
                check=lambda _: core_support.admit_runtime(
                    repo, config, owner_env, support_state, current, run.output, label, run=run))
            execution_dependencies += (bound,)
        if junit.exists():
            C.put(run.output / "reports" / (label + "-previous.xml"), junit.read_bytes())
            junit.unlink()
        command = owner_command(package, True, config)
        command.extend(["--test-threads", "2"])
        if runtime_state is not None and runtime_state.get("ready") is True:
            command = core_workspace.execution_command(command, runtime_state)
        def checked(item, current_stage=current, stage_label=label,
                    original_stage=original_current, pkg=package):
            saved = run.output / "reports" / (stage_label + ".xml")
            C.put(saved, junit.read_bytes())
            exact = verify_execution(current_stage, saved,
                original_stage=original_stage if pkg == core_support.PACKAGE else None)
            result = junit_result(saved, Path(item["stderr"]))
            result["exact_execution"] = exact
            return result
        results.append(run.stage(label, command, cwd=repo / "codex-rs", env=owner_env,
                                 depends=execution_dependencies, check=checked))
        if support_state is not None:
            # Test failure must not hide drift of helpers or the runtime audit.
            run.stage(label + "-support-posthash", depends=owner_dependencies,
                check=lambda _: core_support.recheck(
                    repo, config, owner_env, support_state, completed=True, run=run))
        if runtime_state is not None:
            run.stage(label + "-runtime-posthash", depends=runtime_dependencies,
                check=lambda _: core_workspace.recheck(
                    runtime_state, run=run, label=label, completed=True))
    return results


def check_selection(stage, selection):
    compiled = stage["result"]["compiled_test_ids"]
    previous = selection.get("compiled_test_ids")
    if previous is None:
        previous = [*selection["selected_test_ids"], *selection["excluded_fixture_ids"]]
    C.require(len(previous) == len(set(map(tuple, previous)))
              and set(map(tuple, previous)) == set(map(tuple, compiled)),
              "fixture selection differs from the freshly retained compiled inventory")
    return {"full_compiled_identity_match": True}



TIMESTAMP_ORIGINAL_FIXTURES = {
    "hia/objective_timestamp.buffer_contract.json":
        "hia/tests/fixtures/objective_timestamp_buffer_contract_original.json",
    "hia/tests/test_objective_timestamp_abi.py":
        "hia/tests/fixtures/objective_timestamp_abi_original.py.txt",
}
TIMESTAMP_CURRENT_ABI = (
    10501, "21a7a6954218135abadebf7bb9d6b7a98f39da16873861f21c63456efaf83f23",
)


def _timestamp_current_inputs(repo, bindings):
    """Retain original inputs and verify the added current-source bindings."""
    by_path = {row["path"]: row for row in bindings}
    current = {}
    for relative in TIMESTAMP_ORIGINAL_FIXTURES:
        path = repo / relative
        C.require(path.is_file() and not path.is_symlink(),
                  "missing original algorithm input: " + relative)
        current[relative] = path.read_bytes()

    if all(len(raw) == by_path[path]["bytes"]
           and hashlib.sha256(raw).hexdigest() == by_path[path]["sha256"]
           for path, raw in current.items()):
        return []
    original = {}
    for relative, fixture in TIMESTAMP_ORIGINAL_FIXTURES.items():
        path = repo / fixture
        C.require(path.is_file() and not path.is_symlink(),
                  "missing retained original algorithm input: " + fixture)
        raw = path.read_bytes()
        row = by_path[relative]
        C.require(len(raw) == row["bytes"]
                  and hashlib.sha256(raw).hexdigest() == row["sha256"],
                  "retained original algorithm input changed: " + fixture)
        original[relative] = raw
    abi_path = "hia/tests/test_objective_timestamp_abi.py"
    abi = current[abi_path]
    C.require((len(abi), hashlib.sha256(abi).hexdigest()) == TIMESTAMP_CURRENT_ABI,
              "unreviewed timestamp ABI source-binding extension")
    previous = ast.parse(original[abi_path])
    extended = ast.parse(abi)

    path_nodes = [node for node in extended.body if isinstance(node, ast.Assign)
                  and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                  and node.targets[0].id == "QUALIFICATION_PATHS"]
    validators = [node for node in extended.body if isinstance(node, ast.FunctionDef)
                  and node.name == "qualification_sources"]
    C.require(len(path_nodes) == len(validators) == 1,
              "timestamp current-source additions differ")
    paths = ast.literal_eval(path_nodes[0].value)
    extended.body.remove(path_nodes[0])
    extended.body.remove(validators[0])
    verify = next(node for node in extended.body
                  if isinstance(node, ast.FunctionDef) and node.name == "verify")
    added_call = ast.dump(ast.parse(
        "qualification_files = qualification_sources(contract, report)").body[0])
    calls = [node for node in verify.body if ast.dump(node) == added_call]
    C.require(len(calls) == 1, "timestamp binding admission is missing or repeated")
    verify.body.remove(calls[0])

    inventories = [node for node in verify.body if isinstance(node, ast.Assign)
                   and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                   and node.targets[0].id == "files" and isinstance(node.value, ast.List)]
    C.require(len(inventories) == 1 and inventories[0].value.elts,
              "timestamp input inventory differs")
    last = inventories[0].value.elts[-1]
    C.require(isinstance(last, ast.Starred) and isinstance(last.value, ast.Name)
              and last.value.id == "qualification_files",
              "timestamp current-source recheck is missing")
    inventories[0].value.elts.pop()
    C.require(ast.dump(previous) == ast.dump(extended),
              "original timestamp ABI algorithms or test obligations changed")
    contract_path = "hia/objective_timestamp.buffer_contract.json"
    expected = json.loads(original[contract_path])
    expected.update({
        "integration_parent": "1f68ac4ac23b8b7a0b292f3a8f0a730066bd3bea",
        "hepta_revision": "dc7c2d68440cc030426054e19665b6f20a85290a",
        "source_selection": {
            "revision": "0f3d844e0a8caa475af0a57076681a194d5a02e7",
            "old_hepta_revision": "dc7c2d68440cc030426054e19665b6f20a85290a",
            "historical_qualification_transferred": False,
        },
    })

    current_rows = []
    C.require(isinstance(paths, tuple) and len(paths) == len(set(paths)) == 11,
              "timestamp current source inventory differs")
    for relative in paths:
        rel = Path(relative)
        path = repo / rel
        C.require(not rel.is_absolute() and ".." not in rel.parts
                  and path.is_file() and not path.is_symlink(),
                  "missing current timestamp qualification source: " + relative)
        raw = path.read_bytes()
        current_rows.append({"path": relative, "bytes": len(raw),
                             "sha256": hashlib.sha256(raw).hexdigest()})
    expected["qualification_sources"] = current_rows
    C.require(current[contract_path] == (json.dumps(expected, indent=2) + "\n").encode(),
              "timestamp contract algorithms or current source bindings changed")
    return [{"path": relative, "original_fixture": fixture,
             "original_bytes": by_path[relative]["bytes"],
             "original_sha256": by_path[relative]["sha256"],
             "current_bytes": len(current[relative]),
             "current_sha256": hashlib.sha256(current[relative]).hexdigest(),
             "original_algorithms_and_tests_preserved": True}
            for relative, fixture in TIMESTAMP_ORIGINAL_FIXTURES.items()]

def admit_algorithm_inputs(repo):
    value = capsule(repo, "p3")
    C.require(value["schema"] == "hepta.objective-timestamp.final66-required-obligations.v1"
              and value["future_merged_source_qualified"] is False
              and value["old_success_transferred"] is False
              and value["canonical_source"]["commit"] == "bb66dbde4c2188167064b68c67ae201c9d8fdacf",
              "original Objective timestamp obligations changed")
    rows = value["unchanged_algorithm_input_bindings"]
    C.require(len(rows) == len({row["path"] for row in rows}) == 8,
              "all original timestamp algorithm inputs are required")
    extensions = _timestamp_current_inputs(repo, rows)
    extension_paths = {row["path"] for row in extensions}
    for row in rows:
        if row["path"] in extension_paths:
            continue
        rel = Path(row["path"])
        C.require(not rel.is_absolute() and ".." not in rel.parts
                  and (repo / rel).is_file() and not (repo / rel).is_symlink()
                  and (repo / rel).stat().st_size == row["bytes"]
                  and C.sha(repo / rel) == row["sha256"],
                  "original algorithm input changed: " + row["path"])
    lock_path = repo / "hia/toolchain.json"
    C.require(lock_path.is_file() and not lock_path.is_symlink(),
              "current toolchain lock must be an ordinary file")
    lock_raw = lock_path.read_bytes()
    lock = json.loads(lock_raw)
    C.require(value["compiler_revision"] == 'dc7c2d68440cc030426054e19665b6f20a85290a'
              and value["bootstrap_sha256"] == '515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a',
              "immutable historical compiler provenance differs")
    # This source-obligation stage precedes manifest and native-build admission.
    # Preserve historical provenance here; the later current-build gates bind
    # the selected lock to its actual compiler, B1/B2/B3 and complete module set.
    C.require(isinstance(lock, dict) and lock.get("schema") == "codex.hia.toolchain.v1",
              "unknown current toolchain lock schema")
    for identity, width in ((lock.get("revision"), 40), (lock.get("bootstrap_sha256"), 64)):
        C.require(isinstance(identity, str) and len(identity) == width
                  and all(character in "0123456789abcdef" for character in identity),
                  "current toolchain requires exact revision and bootstrap identities")
    modules = lock.get("modules")
    C.require(lock.get("target") == "x86_64-unknown-linux-gnu"
              and isinstance(modules, list) and modules
              and all(isinstance(module, str) for module in modules)
              and len(modules) == len(set(modules)) and "objective_timestamp" in modules,
              "explicit current target and complete unique module inventory are required")
    lock_digest = hashlib.sha256(lock_raw).hexdigest()
    C.require(C.sha(lock_path) == lock_digest, "current toolchain lock changed during preflight")
    return {"original_algorithm_inputs_verified": 8, "current_input_extensions": extensions,
            "historical_pass_transferred": False,
            "original_compiler_revision": value["compiler_revision"],
            "original_bootstrap_sha256": value["bootstrap_sha256"],
            "current_compiler_revision": lock["revision"],
            "current_bootstrap_sha256": lock["bootstrap_sha256"],
            "current_toolchain_lock_sha256": lock_digest, "current_build_qualified": False}


def formal_report(run, repo, path, name, key, rustc, lock, positive_report):
    native = {"path": str(run.output / "native")}
    def record(path, digest=None):
        row = C.identity(path)
        C.require(digest is None or row["sha256"] == digest, "formal evidence bytes differ")
        entries = run.summary.setdefault("formal_input_identities", {})
        C.require(str(path) not in entries or entries[str(path)] == row,
                  "formal evidence changed during this run")
        entries[str(path)] = row
        return row
    if name == "patch_application-abi":
        import patch_application_ci
        return patch_application_ci.admit_abi(repo, run.output / "native", path, record=record)
    if name == "patch-application-public-v2":
        import patch_application_public_ci
        return patch_application_public_ci.admit(run, repo, path, rustc, record)
    if name == "native-source-layout-abi":
        value = json.loads(path.read_bytes())
        C.require(value.get("schema") == "codex.hia.native-source-layout-abi.v1" and value.get("passed") is True
                  and value.get("native_calls") == value.get("case_count") == len(value.get("cases", [])) == 563
                  and value.get("inputs_unchanged") is True and value.get("original_limits_preserved") is True,
                  "source layout original full ABI population differs")
        labels = [row["label"] for row in value["cases"]]
        C.require(len(set(labels)) == 563 and hashlib.sha256(json.dumps(labels, separators=(",", ":")).encode()).hexdigest()
                  == "e7b88015e65a59b7ea530e356da45b6aaee6ae624f1d8f33834b488f1bc284b3",
                  "source layout original case identities differ")
        record(path)
        work = path.parent / (path.stem + "-work")
        C.require(work.is_dir() and not work.is_symlink(), "source layout actual observer evidence is missing")
        for artifact in sorted(work.rglob("*")):
            C.require(not artifact.is_symlink(), "source layout observer evidence symlink")
            if artifact.is_file():
                record(artifact)
        return positive_report(path, key)
    if name == "objective-timestamp-receipt":
        return p3_raw_result(path, "build", repo, native, rustc, lock, record)
    if name == "objective_timestamp-abi":
        return p3_raw_result(path, "timestamp", repo, native, rustc, lock, record)
    if name == "current-admission":
        return p3_raw_result(path, "admission", repo, native, rustc, lock, record)
    if name == "fd-build-receipt":
        return p3_raw_result(path, "fd", repo, native, rustc, lock, record)
    if name == "cognitive_learned_order-abi":
        return admit_learned_order_result(path, native, record, repo, rustc, lock)
    return positive_report(path, key)


def p3_raw_result(path, kind, repo, native, rustc, lock, record):
    value = json.loads(path.read_bytes())
    report = record(path)
    C.require(value.get('skipped', 0) == 0, 'P3 raw gate skipped work')
    if kind == 'timestamp':
        C.require(value['schema'] == 'codex.hia.objective-timestamp-abi.v1'
                and value['passed'] is True and value['native_abi_passed'] is True
                and value['production_admission'] is True
                and value['native_calls'] == 40745 and value['oracle_cases'] == 40039
                and value['boundary_calls'] == 450 and value['concurrent_calls'] == 256
                and value['native_build']['module_count'] == len(lock['modules'])
                and value['native_build']['profile'] == 'current-locked'
                and value['native_build']['current_manifest_verified'] is True
                and value['native_build']['compiler_generations_verified'] == ['B1', 'B2', 'B3'],
                'formal P3 raw/current-bundle admission differs')
        work = path.parent / (path.stem + '-work')
        original = value['original']
        C.require(type(original['exit_code']) is int and original['exit_code'] == 0
                and original['cases'] == 40039
                and original['argv'] == [str(rustc), '--edition=2024', '-O',
                    str(work / 'original.rs'), '-o', str(work / 'original')],
                'fresh original Rust oracle invocation differs')
        inputs = value['inputs']
        required = [repo / 'hia/objective_timestamp.hepta',
                    repo / 'hia/objective_timestamp.buffer_contract.json',
                    repo / 'hia/tests/fixtures/objective_timestamp_admission_original.rs.txt',
                    Path(native['path']) / 'libcodex_hia_objective_timestamp.so',
                    rustc, work / 'original.rs', work / 'original']
        C.require(all(str(p) in inputs for p in required), 'P3 raw report omitted its actual source or ELF')
        for name, digest in inputs.items():
            source = Path(name)
            C.require(source == rustc or source.is_relative_to(repo)
                    or source.is_relative_to(Path(native['path'])) or source.is_relative_to(work),
                    'P3 raw input is outside its original scope')
            record(source, digest)
        C.require(work.is_dir() and not work.is_symlink(), 'fresh P3 oracle output missing')
        for artifact in sorted(work.rglob('*')):
            C.require(not artifact.is_symlink(), 'P3 oracle evidence symlink')
            if artifact.is_file():
                record(artifact)
        return {'report': report, 'native_calls': 40745, 'oracle_cases': 40039,
                'boundary_calls': 450, 'concurrent_calls': 256, 'current_modules': len(lock['modules']),
                'fresh_original_rust_oracle_retained': True}
    if kind == 'build':
        C.require(value['status'] == 'passed' and value['mutation_module'] == 'objective_timestamp'
                and value['checks'] == len(value['cases'])
                and len(set(value['cases'])) == len(value['cases'])
                and all('accepted-' + module in value['cases'] for module in lock['modules']),
                'P3 build-receipt admission did not cover every current module')
    else:
        C.require(value.get('passed') is True and value.get('checks'), 'P3 original admission failed')
        if kind == 'admission':
            build_path = Path(native['path']) / 'build.json'
            record(build_path, value['build_report_sha256'])
            build = json.loads(build_path.read_bytes())
            C.require(value['bootstrap_sha256'] == build['compiler_sha256'] == lock['bootstrap_sha256'],
                    'P3 current-build compiler identity differs')
            original_names = ['current-complete-network-admission', 'current-complete-unified-admission',
                'current-build-cannot-claim-historical43', 'changed-B2-image',
                'self-reported-compiler-without-lock-identity', 'seed-only-is-not-native',
                'omitted-current-module', 'changed-producing-revision', 'changed-namespaced-library',
                'changed-static-link-record', 'changed-unified-machine-object']
            positive_names = set(original_names[:2])
            if build.get('source_package_framing') == 'native-hia-source-package-layout-v1':
                positive_names.add('source-layout-unchanged')
            C.require([row['name'] for row in value['checks'][:11]] == original_names
                    and len({row['name'] for row in value['checks']}) == len(value['checks'])
                    and positive_names <= {row['name'] for row in value['checks']}
                    and all(type(row['accepted']) is bool
                            and row['accepted'] == (row['name'] in positive_names)
                            for row in value['checks']),
                    'P3 original current-build controls differ')
    return {'report': report, 'checks': len(value['checks'])
            if isinstance(value['checks'], list) else value['checks']}



def _admit_learned_order_sources(repo, directory, value, record):
    """Bind the current caller inventory without changing the original comparator."""
    sources = value["source_and_library"]
    contract_path = repo / "hia/cognitive_learned_order.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    rows = contract.get("qualification_sources")
    script = repo / "hia/tests/test_cognitive_learned_order_abi.py"
    tree = ast.parse(script.read_bytes())
    declared = [ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "QUALIFICATION_PATHS"]
    C.require(len(declared) == 1 and isinstance(rows, list) and rows
              and value.get("current_qualification_sources") == rows
              and [row.get("path") for row in rows] == list(declared[0]),
              "learned-order current caller inventory differs")
    expected = {str(repo / "hia/cognitive_learned_order.hepta"),
                str(directory / "libcodex_hia_cognitive_learned_order.so"),
                str(script), str(repo / "hia/tests/cognitive_learned_order_original.py"),
                str(contract_path)}
    seen = set()
    for row in rows:
        C.require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"}),
                  "learned-order caller binding fields differ")
        relative = Path(row["path"])
        C.require(not relative.is_absolute() and ".." not in relative.parts
                  and relative.as_posix() == row["path"] and row["path"] not in seen,
                  "learned-order caller path is unsafe or repeated")
        seen.add(row["path"])
        path = repo / relative
        C.require(type(row["bytes"]) is int and path.stat().st_size == row["bytes"]
                  and sources.get(str(path)) == row["sha256"],
                  "learned-order caller source binding differs")
        raw = path.read_bytes()
        C.require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                  "learned-order caller bytes differ")
        if "git_blob" in row:
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            C.require(blob == row["git_blob"], "learned-order caller Git blob differs")
        expected.add(str(path))
    C.require(set(sources) == expected, "learned-order source and library inventory differs")
    for name, digest in sources.items():
        record(Path(name), digest)


def admit_learned_order_result(path, native, record, repo, rustc, lock):
    """Bind the original fresh comparator differential to the current full bundle."""
    value = json.loads(path.read_bytes())
    report = record(path)
    C.require(value['schema'] == 'codex.hia.cognitive-learned-order-abi.v1'
            and value['passed'] is True and value['production_admission'] is True
            and value['original_cases'] == 1564 and value['native_calls'] == 3372
            and value['malformed_cases'] == 79 and value['concurrent_calls'] == 64
            and value['failed'] == 0 and value['skipped'] == 0
            and value['native_build']['profile'] == 'current-locked'
            and value['native_build']['module_count'] == len(lock['modules'])
            and value['native_build']['current_manifest_verified'] is True
            and value['native_build']['compiler_generations_verified'] == ['B1', 'B2', 'B3']
            and value['compiler_sha256'] == lock['bootstrap_sha256']
            and value['compiler_bootstrap_executed_by_raw_gate'] is False
            and 'development_scope' not in value,
            'original learned-order differential/current-bundle admission differs')
    directory = Path(native['path'])
    work = path.parent / (path.stem + '-work')
    original = value['original']
    fixture = repo / 'hia/tests/fixtures/cognitive_learned_order/cognitive_ranker.rs.txt'
    fixture_raw = fixture.read_bytes()
    fixture_sha = '31ba564230f41353c4402155c6ea61e9be9f18fe1c1b851f38ba4befabdc920e'
    fixture_oid = 'cd0a1860b11c33c152b3d59ad331c3bb311924fc'
    C.require(hashlib.sha256(fixture_raw).hexdigest() == original['fixture_sha256'] == fixture_sha
            and hashlib.sha1(b'blob ' + str(len(fixture_raw)).encode() + b'\0' + fixture_raw).hexdigest()
                == original['fixture_git_oid'] == fixture_oid
            and original['source_commit'] == 'bb66dbde4c2188167064b68c67ae201c9d8fdacf',
            'frozen original learned-order comparator fixture differs')
    comparator = [line.strip() for line in fixture_raw.decode().splitlines()
                  if line.strip().startswith('scored.sort_by(') and line.strip().endswith(');')]
    C.require(comparator == [original['comparator']], 'original comparator extraction differs')
    compiler = rustc
    oracle_source, oracle = work / 'oracle/original.rs', work / 'oracle/original'
    C.require(original['selected_rustc'] == str(compiler)
            and original['compiler'] == str(compiler.resolve(strict=True))
            and original['command'] == [str(compiler.resolve(strict=True)), '--edition=2024',
                '-C', 'opt-level=2', str(oracle_source), '-o', str(oracle)]
            and type(original['compile_returncode']) is int and original['compile_returncode'] == 0,
            'fresh original learned-order compiler invocation differs')
    for source, expected in ((fixture, fixture_sha), (compiler, original['compiler_sha256']),
                             (oracle_source, original['harness_sha256']), (oracle, original['binary_sha256']),
                             (work / 'original-input.bin', value['input_sha256']),
                             (work / 'original-output.bin', value['original_output_sha256'])):
        record(source, expected)
    actual_inputs = value['inputs']
    for required in (directory / 'build.json', repo / 'hia/toolchain.json',
                     repo / 'hia/joint_module_roles.json', repo / 'hia/cognitive_learned_order.hepta',
                     directory / 'libcodex_hia_cognitive_learned_order.so'):
        C.require(str(required) in actual_inputs, 'learned-order report omitted its actual current input')
    for name, digest in actual_inputs.items():
        source = Path(name)
        C.require(source.is_relative_to(repo) or source.is_relative_to(directory),
                'learned-order current input leaves the frozen source/native scope')
        record(source, digest)
    _admit_learned_order_sources(repo, directory, value, record)
    C.require(work.is_dir() and not work.is_symlink(), 'fresh learned-order oracle output missing')
    for item in sorted(work.rglob('*')):
        C.require(not item.is_symlink(), 'learned-order oracle evidence symlink')
        if item.is_file():
            record(item)
    return {'report': report, 'original_cases': 1564, 'native_calls': 3372,
            'malformed_cases': 79, 'concurrent_calls': 64, 'current_modules': len(lock['modules']),
            'fresh_original_rust_oracle_retained': True, 'historical_qualification_transferred': False}

def supporting_packages(owners):
    packages = {row['package'] for row in owners}
    C.require(E.PACKAGE not in packages and I.PACKAGE not in packages,
              'Evidence and Eval retain their original default parent protocols')
    C.require(A.PACKAGE in packages, 'Artifacts must retain its current complete two-mode owner')
    return tuple(package for package in SUPPORTING if package not in packages)


def supporting_native_packages(owners):
    packages = {row["package"] for row in owners}
    return tuple(package for package in NATIVE_SUPPORTING if package not in packages)


def capture_existing_stage(run, repo, package, native, config, inventory, dependencies, label):
    """Preserve an already compiled full inventory without replaying its command."""
    def admitted(_):
        configuration = C.identity(config)
        C.require(run.summary['external_configuration_hashes'].get(str(config)) == configuration['sha256'],
                  'existing inventory configuration is unbound')
        result = admit_full_inventory(repo, Path(inventory['stdout']), package, native)
        result['configuration'] = configuration
        result['preserved'] = C.capture(run, Path(inventory['stdout']), package, label)
        return result
    return run.stage(label + '-compiled-custody', depends=(*dependencies, inventory), check=admitted)


def artifact_original_admission(repo, retained, selected):
    data = json.loads(Path(retained['stdout']).read_bytes())
    original = delegated_admission(repo, data, A.PACKAGE)
    C.require(original['selection']['selected_test_ids'] == selected['selected_test_ids']
              and original['selection']['delegated_child_ids'] == selected['excluded_fixture_ids'],
              'original Artifact protocols differ from current recorder selection')
    return original


def artifact_original_execution(repo, retained, selected, saved, log):
    original = artifact_original_admission(repo, retained, selected)
    data = json.loads(Path(retained['stdout']).read_bytes())
    cases = list(ET.parse(saved).getroot().iter('testcase'))
    return A.admit_execution(data, original['selection'], cases, Path(log).read_text(errors='replace'))


def matrix_formal_report(run, repo, path, name, key, rustc, lock, positive_report):
    result = formal_report(run, repo, path, name, key, rustc, lock, positive_report)
    if isinstance(result.get('report'), dict):
        result = {**result, 'report_identity': result['report'],
                  'report': result['report']['path'], 'sha256': result['report']['sha256']}
    return result
