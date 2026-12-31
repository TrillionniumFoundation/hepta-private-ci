"""Complete consumer-mode plans and admission of independently executed CI reports."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import target_provenance
import consumer_qualification as qualification
import qualification_transport as transport
import sqlite_durable_session_v6_ci as sqlite_v6
import sqlite_durable_session_v6_runtime as sqlite_v6_runtime
import sqlite_owned_resource_v7_ci as sqlite_v7
import patch_application_ci as application

import app_server_test_support as app_support
import core_test_support as core_support
import core_runtime_workspace as core_workspace
import agentd_fixture_policy as agentd
import agentd_test_support
import crash_fixture_policy as fixtures
import exec_server_version_support as exec_support
import native_elf_shared_backend as shared
import native_source_layout_backend as layout

MODES = ("default", "native")
CORE_RUNTIME_SUFFIXES = ("-runtime-source-copy", "-runtime-binaries-metadata",
                        "-runtime-cargo-metadata", "-runtime-compiled-custody", "-runtime-posthash")
BASE_ABI = ("responses_dispatch", "responses_stream_state", "responses_websocket_state", "request_retry")


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def consumer_modes(mode):
    require(mode in ("all", *MODES), "unknown consumer mode")
    return MODES if mode == "all" else (mode,)


def identity(repo, data, source):
    paths = ("hia/toolchain.json", "hia/joint_module_roles.json", "hia/validate.py",
             "hia/validation_matrix.py", "hia/consumer_manifest.py", "hia/native_source_preparation.py",
             "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml")
    return {"source": source, "files": {path: digest(repo / path) for path in paths},
            "source_files_sha256": canonical_digest(target_provenance.source_files(repo.resolve(strict=True))),
            "manifest_sha256": canonical_digest(data)}


def plan(data, mode, compiler_prepared, native_archive=False, native_elf_naming=False,
         native_source_preparation=False, native_elf_shared=False, complete_consumers=False,
         native_source_layout=False, native_link_receipt=False, native_fd_link_receipt=False):
    """Generate every applicable stage from current consumers and their existing policies."""
    require(type(native_link_receipt) is bool, "link receipt selection must be explicit")
    require(type(native_fd_link_receipt) is bool, "FD receipt selection must be explicit")
    require(type(native_elf_naming) is bool, "ELF naming selection must be explicit")
    require(type(native_elf_shared) is bool, "ELF shared selection must be explicit")
    require(type(native_source_preparation) is bool, "source preparation selection must be explicit")
    require(type(native_source_layout) is bool and (not native_source_layout or native_elf_naming),
            "source layout selection requires explicit ELF naming")
    modes = consumer_modes(mode)
    require(type(complete_consumers) is bool, "complete consumer selection must be explicit")
    v6 = data.get("sqlite_durable_session_v6", False)
    require(type(v6) is bool, "V6 source-provider selection must be explicit")
    v7 = data.get("sqlite_owned_resource_v7", False)
    require(type(v7) is bool, "V7 source-provider selection must be explicit")
    names = ["temporary-directory", "source", "manifest", "input-identity", "dispatch-original",
             "hepta-source", "rustc", "native-build", "nextest-configuration",
             "inputs-unchanged", "plan-coverage"]
    if not compiler_prepared:
        names += ["hepta-init", "hepta-fetch", "hepta-checkout"]
    reports = {"bridge-feature-routes": "checks",
               "build-receipt": "checks", "current-admission": "checks",
               "token-admission": "checks", "prefix-admission": "checks",
               "seek-abi": "boundary_calls", "token-abi": "native_calls"}
    if native_source_preparation:
        reports["native-source-preparation"] = "checks"
    if v6:
        reports.update({name: "checks" for name in sqlite_v6.STAGES})
        reports["sqlite-v6-container-lifecycle-controls"] = "checks"
    if v7:
        reports.update({name: "checks" for name in sqlite_v7.STAGES})
    if native_archive:
        reports["native-archive-budget"] = "checks"
    if native_elf_naming:
        reports["native-elf-naming-budget"] = "checks"
        reports["native-elf-remainders-budget"] = "checks"
    if native_elf_shared:
        reports["native-elf-shared-budget"] = "native_calls"
    if native_source_layout:
        reports["native-source-layout-abi"] = "native_calls"
    if native_link_receipt:
        reports["native-link-receipt-abi"] = "native_calls"
    if native_fd_link_receipt:
        reports["native-fd-link-receipt-abi"] = "native_calls"
    if "fd_transfer" in data["platform_components"]:
        reports["fd-build-receipt"] = "checks"
    if "fd_sync" in data["platform_components"]:
        reports["fd-sync-build-receipt"] = "checks"
    for module in (*BASE_ABI, *data["domain_abi_modules"]):
        reports[module + "-abi"] = "checks" if module == "learning_ledger_envelope" else "native_calls"
    if "agent_run_start_cancel" in data["domain_abi_modules"]:
        reports["agent-run-drain-abi"] = "native_calls"
        reports["agent-run-indeterminate-abi"] = "native_calls"
    if "agent_run_transition" in data["domain_abi_modules"]:
        reports["agent-run-remove-closed-abi"] = "native_calls"
    if "objective_timestamp" in data["domain_abi_modules"]:
        reports["objective-timestamp-receipt"] = "checks"
    if set(data["domain_abi_modules"]) & {"ndu_aggregation", "ndu_preference"}:
        names.append("ndu-original-candidate")
        reports.update({"ndu-original-dependencies": "checks", "ndu-original-reference": "checks"})
    if "ndu_fixed" in data["domain_abi_modules"]:
        reports["ndu-fixed-convergence-abi"] = "native_calls"
    packages = [owner["package"] for owner in data["owners"]]
    require(len(packages) == len(set(packages)), "duplicate manifest consumer")
    if "codex-hepta-runtime" in packages:
        names += ["runtime-fsync-source", "runtime-fsync-build"]
        reports["runtime-fsync-probe"] = "checks"
    if exec_support.PACKAGE in packages:
        names += ["exec-release-" + role + suffix for role in ("minimum", "latest")
                  for suffix in ("-download", "-version")]
    cases = {}
    if v6 and "native" in modes:
        names += [sqlite_v6_runtime.RUNTIME + suffix for suffix in
                  ("-environment", "-compiled-custody", "-pretest", "-posthash")]
        cases[sqlite_v6_runtime.RUNTIME] = {"package": sqlite_v6_runtime.PACKAGE, "mode": "native",
                                           "features": [sqlite_v6_runtime.FEATURE], "v6_resource": True}
    if v7 and "native" in modes:
        names += [sqlite_v7.RUNTIME + suffix for suffix in ("-fixture-environment", "-compiled-custody", "-pretest", "-posthash")]
        cases[sqlite_v7.RUNTIME] = {"package": sqlite_v7.PACKAGE, "mode": "native",
                                  "features": [sqlite_v7.FEATURE], "v7_resource": True}
    for selected in modes:
        names += [selected + "-target-origin", selected + "-target-provenance"]
        for package in packages:
            prefix = selected + "-" + package
            if package == agentd.PACKAGE:
                names += [prefix + "-configuration", selected + "-agentd-codex-build",
                          prefix + "-offline-plan", prefix + "-offline-coverage"]
                for profile in agentd.PROFILES:
                    name = prefix + "-" + profile
                    names += [name + suffix for suffix in
                              ("-selection", "-configuration-admission", "-support-build",
                               "-support-freeze", "-runtime-binding", "-support-posthash")]
                    cases[name] = {"package": package, "mode": selected, "profile": profile}
            elif package == exec_support.PACKAGE:
                names += [prefix + suffix for suffix in
                          ("-source-admission", "-current-cli", "-inventory", "-skew-inventory")]
                for layer in ("minimum", "current-smoke", "latest"):
                    name = prefix if layer == "minimum" else prefix + "-" + layer
                    names += [name + "-binary-admission", name + "-binary-posthash"]
                    cases[name] = {"package": package, "mode": selected, "layer": layer}
            else:
                cases[prefix] = {"package": package, "mode": selected}
                if fixtures.has_fixture(package):
                    names.append(prefix + "-selection")
                if package == fixtures.memory_fixture_policy.PACKAGE:
                    names += [prefix + suffix for suffix in
                              ("-configuration", "-fixture-environment", "-configuration-admission")]
                if package in (fixtures.app_server_fixture_policy.PACKAGE,
                               fixtures.supervisor_fixture_policy.PACKAGE):
                    names += [prefix + suffix for suffix in
                              ("-support-environment", "-support-build",
                               "-support-admission", "-support-posthash")]
                if package == fixtures.app_server_fixture_policy.PACKAGE:
                    names.append(prefix + "-zsh-fixture")
                if package == core_support.PACKAGE:
                    if not complete_consumers:
                        names.append(prefix + "-compiled-custody")
                    names += [prefix + suffix for suffix in (*core_support.STAGE_SUFFIXES, *CORE_RUNTIME_SUFFIXES)]
    if "native" in modes and agentd.PACKAGE in packages:
        names += ["native-agentd-codex" + suffix for suffix in
                  ("-rustc-sysroot", "-policy-configuration", "-policy-defining-crate-refresh",
                   "-policy-admission")]
    if "codex-hepta-infer-worker-host" in packages:
        for selected in modes:
            prefix = selected + "-codex-hepta-infer-worker-host"
            names += [selected + "-worker-codex-build", prefix + "-cli-admission"]
            if selected == "native":
                names += [selected + "-worker-codex" + suffix for suffix in
                          ("-rustc-sysroot", "-policy-configuration", "-policy-defining-crate-refresh",
                           "-policy-admission")]
    if complete_consumers:
        names += ["current-source-retention", "original-full-crate-obligations",
                  "native-artifacts-before-consumers",
                  "current-source-native-and-retained-ELFs-final", transport.STAGE]
        if "objective_timestamp" in data["lock"].get("modules", []):
            reports["objective-timestamp-receipt"] = "checks"
        if "default" in modes:
            for package in qualification.supporting_packages(data["owners"]):
                name = "default-" + package + "-complete-support"
                names.append(name + "-compiled-custody")
                if package == core_support.PACKAGE:
                    names += [name + suffix for suffix in (*core_support.STAGE_SUFFIXES, *CORE_RUNTIME_SUFFIXES)]
                cases[name] = {"package": package, "mode": "default", "complete_support": True}
        if "native" in modes:
            for package in qualification.supporting_native_packages(data["owners"]):
                name = "native-" + package + "-complete-support"
                names.append(name + "-compiled-custody")
                if package == core_support.PACKAGE:
                    names += [name + suffix for suffix in (*core_support.STAGE_SUFFIXES, *CORE_RUNTIME_SUFFIXES)]
                cases[name] = {"package": package, "mode": "native", "complete_support": True}
        for selected in modes:
            for package in packages:
                prefix = selected + "-" + package
                if package == agentd.PACKAGE:
                    names += [prefix + "-original-and-required-identities"]
                    names += [prefix + "-" + profile + "-compiled-custody"
                              for profile in agentd.PROFILES]
                else:
                    names.append(prefix + "-compiled-custody")
                    if fixtures.has_fixture(package):
                        names.append(prefix + "-current-selection-custody")
                    if package == fixtures.artifact_fixture_policy.PACKAGE:
                        names.append(prefix + "-original-parent-protocols")
    if "native" in modes:
        names += ["policy-prepare", "policy-defining-crate-refresh", "policy-consumer-build",
                  "policy-admission"]
        if "patch_application" in data["lock"].get("modules", []):
            names.append(application.CALLER_STAGE + "-target")
            reports[application.CALLER_STAGE] = "complete_public_pairs"
    names += list(reports) + list(cases)
    require(len(names) == len(set(names)), "duplicate planned stage")
    return {"schema": "codex.hia.consumer-plan.v1", "consumer_mode": mode,
            "consumer_modes": list(modes), "compiler_prepared": compiler_prepared,
            "native_archive": native_archive, "native_elf_naming": native_elf_naming,
            "native_source_preparation": native_source_preparation,
            "native_elf_shared": native_elf_shared, "native_source_layout": native_source_layout,
            "native_link_receipt": native_link_receipt,
            "native_fd_link_receipt": native_fd_link_receipt,
            "owner_packages": packages,
            "complete_consumer_gate_enabled": complete_consumers,
            "sqlite_durable_session_v6": v6,
            "sqlite_owned_resource_v7": v7,
            "stages": sorted(names), "junit": cases, "reports": reports}


def coverage(summary, expected, *, finishing=False):
    require(summary.get("plan") == expected, "consumer plan changed or differs from current source")
    rows = summary.get("stages", [])
    stages = {row["name"]: row for row in rows}
    require(len(rows) == len(stages) and set(stages) == set(expected["stages"]),
            "missing, duplicate or unexpected applicable stages")
    for name, row in stages.items():
        status = "running" if finishing and name == "plan-coverage" else "passed"
        require(row.get("status") == status, "unsuccessful stage: " + name)
        require(row.get("returncode", 0) == 0, "nonzero stage: " + name)
    for name, deadline in (("ndu-original-dependencies", 130), ("ndu-original-reference", 610),
                           ("ndu_aggregation-abi", 60), ("ndu_preference-abi", 60)):
        if name in expected["reports"]:
            row = stages[name]
            require(row.get("wall_seconds") == deadline and row.get("timeout") is False
                    and row.get("outer_group_absent") is True
                    and type(row.get("outer_group_kill_attempts")) is int and row["outer_group_kill_attempts"] == 0
                    and type(row.get("outer_reap_attempts")) is int and row["outer_reap_attempts"] == 0
                    and all(key in row and row[key] is None
                            for key in ("primary_error", "cleanup_error", "reap_error")),
                    "NDU stage deadline/outer cleanup evidence differs: " + name)
    for name in expected["junit"]:
        count = stages[name].get("result", {}).get("tests")
        require(type(count) is int and count > 0, "zero or missing executed owner cases: " + name)
    for name, key in expected["reports"].items():
        count = stages[name].get("result", {}).get(key)
        require(type(count) is int and count > 0, "zero or missing gate checks: " + name)
    require(stages["inputs-unchanged"].get("result") == {"unchanged": True}, "missing post-run input check")
    if "native" in expected["consumer_modes"]:
        count = stages["policy-admission"].get("result", {}).get("consumer_artifacts")
        require(type(count) is int and count > 0, "missing actual policy compiler artifacts")
    if application.CALLER_STAGE in expected["reports"]:
        require(stages[application.CALLER_STAGE + "-target"].get("result") == {
                    "target": str(Path(summary["output_root"]) / "cargo" / application.CALLER_STAGE),
                    "observed_empty": True}, "application caller target was not freshly owned")
    return {"plan_sha256": canonical_digest(expected), "stages": len(stages),
            "owner_runs": len(expected["junit"])}


def replay_exec_inventory(path, receipt, original=None):
    require(digest(path) == receipt["record"]["sha256"], "Exec inventory bytes changed")
    selected = exec_support.inventory_selection(json.loads(path.read_text()), original)
    prior = {key: value for key, value in receipt.items() if key not in ("record", "binaries")}
    require(selected == prior, "Exec compiled selection differs from its admitted receipt")
    return {**selected, "record": receipt["record"]}


def replay_core_custody(root, summary, stage):
    """Recheck ordinary-mode retained files before the original bundle replay."""
    result = stage["result"]
    bundle = result["preserved"]
    records = [result["configuration"],
               *[item["preserved"] for item in
                 (*bundle["executables"], *bundle["non_test_binaries"])]]
    entries = {}
    for original in records:
        relative = transport.relative(summary, original["path"])
        path = root / relative
        require(path.is_file() and not path.is_symlink()
                and path.resolve(strict=True).is_relative_to(root.resolve(strict=True)),
                "ordinary Core retained file is missing or outside its evidence root")
        actual = qualification.C.identity(path)
        require({**actual, "path": original["path"]} == original,
                "ordinary Core retained file bytes or mode changed: " + relative)
        require(relative not in entries or entries[relative] == original,
                "ordinary Core retained identities disagree")
        entries[relative] = original
    return transport.replay_bundle(root, summary, entries, stage)


def check_evidence(repo, root, summary):
    """Re-admit downloaded XML, compiled selections and positive ABI reports."""
    import validate
    stages = {row["name"]: row for row in summary["stages"]}
    expected = summary["plan"]
    complete = expected.get("complete_consumer_gate_enabled", False)
    transported = transport.replay(repo, root, summary) if complete else None
    agentd_plans, agentd_results = {}, {}
    for mode in expected["consumer_modes"]:
        prefix = mode + "-" + agentd.PACKAGE
        if prefix + "-offline-plan" in stages:
            inventories = {profile: agentd.admit_inventory(
                repo, root / "logs" / (prefix + "-" + profile + "-selection.stdout"), profile)
                for profile in agentd.PROFILES}
            agentd_plans[mode] = agentd.plan_selections(inventories)
            agentd_results[mode] = {}
    for name, owner in expected["junit"].items():
        package, mode = owner["package"], owner["mode"]
        prefix = mode + "-" + package
        recorded = stages[name]["result"]
        xml = root / "reports" / (name + ".xml")
        log = root / "logs" / (name + ".stderr")
        expected_hash = (recorded["junit"]["sha256"] if isinstance(recorded.get("junit"), dict)
                         else recorded["sha256"])
        require(digest(xml) == expected_hash, "JUnit bytes changed: " + name)
        if owner.get("complete_support"):
            result = replay_supporting_owner(repo, root, summary, transported, stages, name, owner, xml, log)
        elif package == exec_support.PACKAGE:
            full = replay_exec_inventory(root / "logs" / (prefix + "-inventory.stdout"),
                                         stages[prefix + "-inventory"]["result"])
            selected = full if owner["layer"] == "minimum" else replay_exec_inventory(
                root / "logs" / (prefix + "-skew-inventory.stdout"),
                stages[prefix + "-skew-inventory"]["result"], full)
            result = exec_support.admit_junit(xml, log, selected)
        else:
            selected = None
            inventory = root / "logs" / (prefix + "-selection.stdout")
            if package == agentd.PACKAGE:
                selected = agentd_plans[mode]["profiles"][owner["profile"]]
            elif package == fixtures.memory_fixture_policy.PACKAGE:
                selected = fixtures.memory_fixture_policy.admit_inventory(repo, inventory)
            elif package == fixtures.supervisor_fixture_policy.PACKAGE:
                selected = fixtures.supervisor_fixture_policy.admit_inventory(repo, inventory)
            elif package == fixtures.app_server_fixture_policy.PACKAGE:
                selected = fixtures.app_server_fixture_policy.admit_inventory(repo, inventory, mode == "native")
            elif package == fixtures.artifact_fixture_policy.PACKAGE:
                selected = fixtures.artifact_fixture_policy.replay_inventory(
                    repo, inventory, stages[prefix + "-selection"]["result"],
                    root / "reports" / (mode + "-artifact"))
            elif fixtures.has_fixture(package):
                selected = fixtures.admit_inventory(repo, inventory)
            result = validate.junit_result(xml, log, selected)
            if package == agentd.PACKAGE:
                agentd_test_support.replay_support(
                    root, name, selected, stages[name + "-support-freeze"]["result"],
                    stages[name + "-support-posthash"]["result"],
                    root / "logs" / (name + "-support-build.stdout"))
                agentd_results[mode][owner["profile"]] = result
        if (complete or package == core_support.PACKAGE) and not owner.get("complete_support"):
            custody_name = (prefix if package == exec_support.PACKAGE else name) + "-compiled-custody"
            raw, ids = (transport.replay_bundle(root, summary, transported, stages[custody_name])
                        if complete else replay_core_custody(root, summary, stages[custody_name]))
            chosen = (selected["selected"] if package == exec_support.PACKAGE else
                      selected["selected_test_ids"] if selected is not None else ids)
            qualification.C.exact_junit(xml, chosen)
            if selected is not None and package != exec_support.PACKAGE:
                qualification.check_selection(stages[custody_name], selected)
            if package == fixtures.artifact_fixture_policy.PACKAGE:
                original = qualification.delegated_admission(repo, raw, package)
                require(original["selection"]["selected_test_ids"] == chosen,
                        "original Artifact parent selection differs")
                qualification.A.admit_execution(raw, original["selection"],
                    list(qualification.ET.parse(xml).getroot().iter("testcase")),
                    log.read_text(errors="replace"))
        require(result["tests"] == recorded["tests"], "JUnit count differs from stage receipt: " + name)
        if package == fixtures.app_server_fixture_policy.PACKAGE:
            app_support.replay_runtime(root, prefix, selected,
                                       stages[prefix + "-support-build"]["result"],
                                       stages[prefix + "-support-posthash"]["result"])
        if package == core_support.PACKAGE:
            current_stage = stages[name + "-runtime-compiled-custody"]
            core_workspace.replay_runtime(root, name, current_stage,
                                          stages[name + "-runtime-posthash"])
            current = current_stage["result"]
            selected_core = {"inventory": current["inventory"]["path"],
                             "inventory_sha256": current["inventory"]["sha256"],
                             "selected_test_ids": current["compiled_test_ids"]}
            core_support.replay_runtime(root, name, selected_core,
                                        stages[name + "-support-build"]["result"],
                                        stages[name + "-support-posthash"]["result"])
        if package == fixtures.artifact_fixture_policy.PACKAGE:
            current = {key: (row["bytes"], row["sha256"])
                       for key, row in result["fixture_reports"].items()}
            admitted = {key: (row["bytes"], row["sha256"])
                        for key, row in recorded["fixture_reports"].items()}
            require(current == admitted, "artifact child completion bytes changed: " + name)
    for mode, selected in agentd_plans.items():
        agentd.admit_coverage(repo, selected, agentd_results[mode])
        if complete:
            qualification.admit_agentd_plan(repo, selected, mode == "native")
    for name, key in expected["reports"].items():
        recorded = stages[name]["result"]
        report = (root / "runtime-fsync/probe.json" if name == "runtime-fsync-probe"
                  else root / "reports" / Path(recorded["report"]).name)
        if name == "runtime-fsync-probe":
            checks = json.loads(report.read_text()).get("checks", [])
            require(len(checks) == 9 and all(row.get("passed") is True for row in checks),
                    "runtime fsync evidence did not pass all nine checks")
        require(digest(report) == recorded["sha256"], "ABI report bytes changed: " + name)
        result = validate.positive_report(report, key)
        if name == application.ABI_STAGE:
            application.admit_abi(repo, root / "native", report,
                                  source_root=summary["source_root"],
                                  native_root=Path(summary["output_root"]) / "native")
        if name == application.CALLER_STAGE:
            import patch_application_public_ci
            patch_application_public_ci.replay(repo, root, summary, recorded)
        require(result[key] == recorded[key], "ABI report count differs: " + name)
    if expected.get("sqlite_durable_session_v6", False):
        sqlite_v6.replay(repo, root, summary)
        if sqlite_v6_runtime.RUNTIME in expected["junit"]:
            sqlite_v6_runtime.replay_runtime(repo, root, summary, validate.owner_command)
    if expected.get("sqlite_owned_resource_v7", False):
        sqlite_v7.replay(repo, root, summary)
        if sqlite_v7.RUNTIME in expected["junit"]:
            sqlite_v7.replay_runtime(repo, root, summary, validate.owner_command)



def admit_source_layout(repo, root, summary, selected):
    """Bind the selected matrix lane to its actual build and full ABI population."""
    require(type(selected) is bool, "explicit matrix source layout selection required")
    build_path = root / "native/build.json"
    build = json.loads(build_path.read_bytes())
    if not selected:
        require("native_source_layout_selection" not in summary and "source_package_framing" not in build,
                "unselected matrix claims native source layout")
        return
    selection = summary.get("native_source_layout_selection", {})
    canonical = repo / "hia/native_source_layout.selection.json"
    require(set(selection) == {"path", "sha256"} and isinstance(selection["path"], str) and
            Path(selection["path"]).is_absolute() and selection["sha256"] == digest(canonical),
            "matrix source layout selection differs from checked canonical bytes")
    require(build.get("status") == "built" and build.get("source_package_framing") == layout.MODE,
            "matrix did not execute the selected source layout build")
    producer = root / "native/native-producer/producer-receipt.json"
    from native_source_batches import NATIVE_SCHEMA
    producer_schema = json.loads(producer.read_bytes()).get("schema")
    require(digest(producer) == build["native_producer_receipt_sha256"] and
            (producer_schema == "codex.hia.native-source-producer.v6" and
             "native_producer_batch_schema" not in build or
             producer_schema == build.get("native_producer_batch_schema") == NATIVE_SCHEMA),
            "matrix selected source layout producer differs")
    if producer_schema == NATIVE_SCHEMA:
        from native_source_preparation import official
        admission = official(Path(__file__).resolve().parent / "tests", "native_producer_admission")
        admission.admit(root / "native", build, repo / "hia")
    value = json.loads((root / "reports/native-source-layout-abi.json").read_bytes())
    require(value.get("schema") == "codex.hia.native-source-layout-abi.v1" and value.get("passed") is True and
            value.get("skipped") == 0 and value.get("native_calls") == value.get("case_count") == 563 and
            value.get("inputs_unchanged") is True and value.get("original_limits_preserved") is True and
            value.get("product_qualified") is False and value.get("production_selected") is False,
            "matrix source layout did not retain its original complete ABI gate")
    require(value.get("build_report_sha256") == digest(build_path) and
            value.get("selection_sha256") == selection["sha256"] and
            value.get("library_sha256") == json.loads(canonical.read_bytes())["kernel_image_sha256"],
            "source layout ABI evidence belongs to another build, selection or image")


def admit_link_receipt(repo, root, summary, selected):
    """Re-admit the selected native emitter and its exact ABI case inventory."""
    require(type(selected) is bool, "explicit matrix link receipt selection required")
    build_path = root / "native/build.json"
    build = json.loads(build_path.read_bytes())
    if not selected:
        require("native_link_receipt_selection" not in summary, "unselected matrix claims native receipts")
        require(not any(key.startswith("link_receipt_") for key in build),
                "unselected build claims native link receipts")
        return
    from native_source_preparation import official
    admission = official(repo / "hia/tests", "native_link_receipt_admission")
    require(admission.selected(build) is True, "matrix/build link receipt choice differs")
    selection = summary.get("native_link_receipt_selection", {})
    canonical = repo / "hia/native_link_receipt.selection.json"
    require(set(selection) == {"path", "sha256"} and type(selection["path"]) is str
            and Path(selection["path"]).is_absolute() and selection["sha256"] == digest(canonical),
            "matrix link receipt selection differs from canonical bytes")
    admission.admit(root / "native", build, repo / "hia")
    gate = official(repo / "hia/tests", "test_native_link_receipt_abi")
    value = json.loads((root / "reports/native-link-receipt-abi.json").read_bytes())
    require(value.get("schema") == "codex.hia.native-link-receipt-abi.v1"
            and value.get("passed") is True and value.get("skipped") == 0
            and value.get("inputs_unchanged") is True and value.get("original_limits_preserved") is True
            and value.get("whole_native_delivery_qualified") is False
            and value.get("build_report_sha256") == digest(build_path)
            and value.get("selection_sha256") == digest(canonical)
            and value.get("source_sha256") == digest(repo / "hia/tests/test_native_link_receipt_abi.py")
            and value.get("case_ids") == gate.case_ids(build)
            and value.get("native_calls") == len(gate.case_ids(build))
            and value.get("original_receipts") == len(build["toolchain"]["modules"])
            and value.get("observer_budget_refusals") == 2,
            "matrix canonical receipt ABI evidence is incomplete or belongs to another build")


def admit_fd_link_receipt(repo, root, summary, selected):
    """Re-admit the selected native emitter and its exact ABI case inventory."""
    require(type(selected) is bool, "explicit matrix link receipt selection required")
    build_path = root / "native/build.json"
    build = json.loads(build_path.read_bytes())
    if not selected:
        require("native_fd_link_receipt_selection" not in summary, "unselected matrix claims native receipts")
        require(not any(key.startswith("fd_link_receipt_") for key in build),
                "unselected build claims native link receipts")
        return
    from native_source_preparation import official
    admission = official(repo / "hia/tests", "native_fd_link_receipt_admission")
    require(admission.selected(build) is True, "matrix/build link receipt choice differs")
    selection = summary.get("native_fd_link_receipt_selection", {})
    canonical = repo / "hia/native_fd_link_receipt.selection.json"
    require(set(selection) == {"path", "sha256"} and type(selection["path"]) is str
            and Path(selection["path"]).is_absolute() and selection["sha256"] == digest(canonical),
            "matrix link receipt selection differs from canonical bytes")
    admission.admit(root / "native", build, repo / "hia")
    gate = official(repo / "hia/tests", "test_native_fd_link_receipt_abi")
    value = json.loads((root / "reports/native-fd-link-receipt-abi.json").read_bytes())
    require(value.get("schema") == "codex.hia.native-fd-link-receipt-abi.v1"
            and value.get("passed") is True and value.get("skipped") == 0
            and value.get("inputs_unchanged") is True and value.get("original_limits_preserved") is True
            and value.get("whole_native_delivery_qualified") is False
            and value.get("build_report_sha256") == digest(build_path)
            and value.get("selection_sha256") == digest(canonical)
            and value.get("source_sha256") == digest(repo / "hia/tests/test_native_fd_link_receipt_abi.py")
            and value.get("case_ids") == gate.case_ids(build)
            and value.get("native_calls") == len(gate.case_ids(build))
            and value.get("original_receipts") == len(build["toolchain"]["platform_components"])
            and value.get("original_writer_profile_versions") == 12
            and value.get("writer_profile_versions_are_format_fixtures") is True
            and value.get("original_writer_sha256") == digest(repo / "hia/tests/fixtures/native_fd_link_receipt/fd_build_218.py")
            and value.get("observer_budget_refusals") == 2,
            "matrix canonical receipt ABI evidence is incomplete or belongs to another build")


def _admit_reports(repo, paths, revision, job_result, native_archive=False, native_elf_naming=False,
               native_source_producer=False, hepta_root=None, native_elf_shared=False,
               complete_consumers=False, native_source_layout=False, native_link_receipt=False, native_fd_link_receipt=False, *,
                   expected_modes=MODES, compiler_prepared=True):
    import validate
    require(job_result == "success", "one or more matrix jobs did not succeed")
    require(expected_modes and len(set(expected_modes)) == len(expected_modes) and
            set(expected_modes) <= set(MODES) and len(paths) == len(expected_modes),
            "exactly the requested consumer reports are required")
    require(type(compiler_prepared) is bool, "compiler preparation selection must be explicit")
    source = validate.source_state(repo)
    require(source["revision"] == revision, "aggregate checkout differs from the run commit")
    data = validate.manifest(repo)
    bound = identity(repo, data, source)
    require(type(native_source_producer) is bool and (not native_source_producer or hepta_root is not None),
            "prepared source producer admission requires the exact compiler checkout")
    require(type(native_source_layout) is bool and (not native_source_layout or
            (native_source_producer and native_elf_naming)),
            "matrix source layout requires the explicit prepared producer and ELF naming")
    seen, compiler, rust, producer_identity = set(), None, None, None
    admitted_modes = {}
    for path in paths:
        summary = json.loads(path.read_text())
        mode = summary.get("consumer_mode")
        require(mode in expected_modes and mode not in seen, "missing or duplicate consumer mode")
        seen.add(mode)
        require(summary.get("schema") == "codex.hia.validation.v1" and
                summary.get("status") == "passed" and summary.get("whole_product_qualified") is False,
                "unsuccessful or overclaimed validation summary")
        expected = plan(data, mode, compiler_prepared, native_archive, native_elf_naming,
                        native_source_preparation=native_source_producer, native_elf_shared=native_elf_shared,
                        complete_consumers=complete_consumers, native_source_layout=native_source_layout,
                        native_link_receipt=native_link_receipt, native_fd_link_receipt=native_fd_link_receipt)
        admitted = coverage(summary, expected)
        admitted_modes[mode] = admitted
        admit_source_layout(repo, path.parent, summary, native_source_layout)
        admit_link_receipt(repo, path.parent, summary, native_link_receipt)
        admit_fd_link_receipt(repo, path.parent, summary, native_fd_link_receipt)
        if native_archive:
            selection = summary.get("native_archive_selection", {})
            require(set(selection) == {"path", "sha256"} and isinstance(selection["path"], str) and
                    Path(selection["path"]).is_absolute() and
                    selection["sha256"] == digest(repo / "hia/native_archive.selection.json"),
                    "matrix archive selection differs from checked canonical bytes")
        else:
            require("native_archive_selection" not in summary, "unselected matrix claims native archive")
        if native_elf_naming:
            selection = summary.get("native_elf_naming_selection", {})
            require(set(selection) == {"path", "sha256"} and isinstance(selection["path"], str) and
                    Path(selection["path"]).is_absolute() and
                    selection["sha256"] == digest(repo / "hia/native_elf_naming.selection.json"),
                    "matrix ELF naming selection differs from checked canonical bytes")
        else:
            require("native_elf_naming_selection" not in summary,
                    "unselected matrix claims native ELF naming")
        if native_elf_shared:
            selection = summary.get("native_elf_shared_selection", {})
            require(set(selection) == {"path", "sha256"} and isinstance(selection["path"], str) and
                    Path(selection["path"]).is_absolute() and
                    selection["sha256"] == digest(repo / "hia/native_elf_shared.selection.json"),
                    "matrix ELF shared selection differs from checked canonical bytes")
            build_path = path.parent / "native/build.json"
            build = json.loads(build_path.read_text())
            require(build.get("schema") == shared.SCHEMA and build.get("shared_linking") == shared.MODE and
                    build.get("status") == "built", "matrix did not execute the selected shared build")
            report = json.loads((path.parent / "reports/native-elf-shared-budget.json").read_text())
            require(report.get("build_report_sha256") == digest(build_path) and
                    report.get("selection_sha256") == selection["sha256"],
                    "shared budget evidence belongs to another build or selection")
        else:
            require("native_elf_shared_selection" not in summary,
                    "unselected matrix claims native ELF shared linking")
        stages = {row["name"]: row for row in summary["stages"]}
        if native_source_producer:
            import native_source_preparation as prepared
            selection = summary.get("native_source_selection", {})
            require(set(selection) == {"path", "sha256"} and isinstance(selection["path"], str) and
                    Path(selection["path"]).is_absolute(), "matrix source selection is missing or malformed")
            captured_path = path.parent / "reports/native-source-preparation.json"
            captured = json.loads(captured_path.read_text())
            require(digest(captured_path) == stages["native-source-preparation"]["result"]["sha256"],
                    "prepared source stage report changed")
            observed = prepared.replay(path.parent / "reports/native-source-preparation", hepta_root, captured)
            require(selection["sha256"] == observed["selection_sha256"],
                    "component source selection differs from admitted preparation")
            original = json.loads((path.parent / "reports/native-source-preparation/preparation.json").read_text())
            require(selection["path"] == str(Path(original["root"]) / "selection.json"),
                    "component source selection did not name this prepared input")
            native_build = path.parent / "native/build.json"
            require(digest(native_build) == observed["producing_build_sha256"],
                    "matrix build differs from captured prepared source consumer")
            require(producer_identity is None or producer_identity == observed["identity"],
                    "matrix native producer/compiler/full source identities differ")
            producer_identity = observed["identity"]
        else:
            require("native_source_selection" not in summary, "unselected matrix claims native source producer")
        require(summary.get("input_identity") == bound and
                stages["input-identity"].get("result") == bound and
                stages["source"].get("result") == source and
                stages["manifest"].get("result") == data,
                "candidate commit, tree, lock or source receipts differ")
        require(stages["plan-coverage"].get("result") == admitted, "coverage receipt differs")
        current_compiler = stages["hepta-source"].get("result", {})
        current_rust = stages["rustc"].get("result", {})
        require(current_compiler.get("revision") == data["lock"]["revision"] and
                current_compiler.get("status") == "" and
                re.fullmatch(r"[0-9a-f]{40}", current_compiler.get("tree", "")),
                "compiler pin or tree differs")
        rust_identity = {key: current_rust.get(key) for key in ("sha256", "version")}
        require(re.fullmatch(r"[0-9a-f]{64}", rust_identity["sha256"] or "") and
                isinstance(rust_identity["version"], str) and rust_identity["version"],
                "missing actual Rust compiler identity")
        if native_source_producer:
            require(current_compiler == producer_identity["pin"],
                    "matrix compiler source differs from the admitted prepared producer")
        require(compiler is None or compiler == current_compiler, "matrix compiler sources differ")
        require(rust is None or rust == rust_identity, "matrix Rust compilers differ")
        compiler, rust = current_compiler, rust_identity
        for selected in expected["consumer_modes"]:
            name = selected + "-target-provenance"
            recorded = stages[name]["result"]
            target_report = path.parent / "reports" / (selected + "-target-provenance.json")
            require(digest(target_report) == recorded.get("sha256"), "target provenance report changed")
            result = target_provenance.replay(
                repo, target_report, source, selected, summary["cargo_targets"][selected],
                summary["source_root"], current_rust, path.parent / "native/build.json")
            require({key: value for key, value in result.items() if key != "report"} ==
                    {key: value for key, value in recorded.items() if key != "report"} and
                    stages[selected + "-target-origin"]["result"].get("identity") == result["identity"],
                    "target origin/completion evidence differs")
        check_evidence(repo, path.parent, summary)
    require(seen == set(expected_modes), "incomplete consumer mode coverage")
    return {"status": "passed",
            "input_identity": bound, "consumer_modes": list(expected_modes),
            "owner_packages": [owner["package"] for owner in data["owners"]],
            "native_source_identity": producer_identity,
            "native_elf_shared": native_elf_shared, "native_source_layout": native_source_layout,
            "native_link_receipt": native_link_receipt,
            "native_fd_link_receipt": native_fd_link_receipt,
            "whole_product_qualified": False}, admitted_modes


def admit_pair(repo, paths, revision, job_result, native_archive=False, native_elf_naming=False,
               native_source_producer=False, hepta_root=None, native_elf_shared=False,
               complete_consumers=False, native_source_layout=False, native_link_receipt=False, native_fd_link_receipt=False):
    require(job_result == "success", "one or more matrix jobs did not succeed")
    require(len(paths) == 2, "exactly two matrix summaries are required")
    result, _ = _admit_reports(
        repo, paths, revision, job_result, native_archive, native_elf_naming,
        native_source_producer, hepta_root, native_elf_shared, complete_consumers,
        native_source_layout, native_link_receipt, native_fd_link_receipt)
    return {"schema": "codex.hia.consumer-matrix.v1", **result}


def admit_package_report(repo, path, hepta_root=None):
    """Re-admit one complete local owner report through the current matrix gates."""
    import validate
    summary = json.loads(path.read_text())
    require(summary.get("schema") == "codex.hia.validation.v1" and
            summary.get("status") == "passed" and summary.get("whole_product_qualified") is False,
            "unsuccessful or overclaimed validation summary")
    selected = summary.get("plan", {})
    options = ("compiler_prepared", "native_archive", "native_elf_naming",
               "native_source_preparation", "native_elf_shared", "native_source_layout", "native_link_receipt", "native_fd_link_receipt")
    require(all(type(selected.get(key)) is bool for key in options) and
            selected.get("complete_consumer_gate_enabled") is True,
            "packaging requires the complete current consumer qualification")
    mode = summary.get("consumer_mode")
    require(mode in MODES, "packaging requires one consumer mode")
    source = validate.source_state(repo)
    require(source.get("status") == "", "packaging requires the current clean source")
    _, admitted = _admit_reports(
        repo, [path], source["revision"], "success", selected["native_archive"],
        selected["native_elf_naming"], selected["native_source_preparation"], hepta_root,
        selected["native_elf_shared"], True, selected["native_source_layout"], selected["native_link_receipt"],
        selected["native_fd_link_receipt"],
        expected_modes=(mode,), compiler_prepared=selected["compiler_prepared"])
    return admitted[mode]



def replay_supporting_owner(repo, root, summary, entries, stages, name, owner, xml, log):
    current = stages[name + "-compiled-custody"]
    data, ids = transport.replay_bundle(root, summary, entries, current)
    package = owner["package"]
    selected_policy = {qualification.E.PACKAGE: qualification.E,
                       qualification.I.PACKAGE: qualification.I}.get(package)
    if selected_policy is None:
        qualification.C.exact_junit(xml, ids)
        import validate
        return validate.junit_result(xml, log)
    admitted = qualification.delegated_admission(repo, data, package)
    selection = admitted["selection"]
    qualification.C.exact_junit(xml, selection["selected_test_ids"])
    cases = list(qualification.ET.parse(xml).getroot().iter("testcase"))
    result = selected_policy.admit_execution(
        data, selection, cases, log.read_text(errors="replace"), repo)
    require(result.get("historical_pass_transferred", False) is False,
            "supporting owner transferred a historical result")
    return {**result, "tests": len(cases)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--job-result", required=True)
    parser.add_argument("--native-source-producer", action="store_true")
    parser.add_argument("--native-source-layout", action="store_true")
    parser.add_argument("--native-link-receipt", action="store_true")
    parser.add_argument("--native-fd-link-receipt", action="store_true")
    parser.add_argument("--hepta-root", type=Path)
    parser.add_argument("--native-archive", action="store_true")
    parser.add_argument("--native-elf-naming", action="store_true")
    parser.add_argument("--native-elf-shared", action="store_true")
    args = parser.parse_args()
    paths = sorted(args.reports.rglob("summary.json"))
    print(json.dumps(admit_pair(args.repo.resolve(strict=True), paths,
                               args.expected_revision, args.job_result, args.native_archive,
                               args.native_elf_naming, args.native_source_producer,
                               args.hepta_root.resolve(strict=True) if args.hepta_root else None,
                               native_elf_shared=args.native_elf_shared, complete_consumers=True,
                               native_source_layout=args.native_source_layout,
                               native_link_receipt=args.native_link_receipt,
                               native_fd_link_receipt=args.native_fd_link_receipt), indent=2))


if __name__ == "__main__":
    main()
