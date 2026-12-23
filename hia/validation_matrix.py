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
import sqlite_owned_resource_v7_ci as sqlite_v7
import memory_sqlite_owner_ci as memory_sqlite

import app_server_test_support as app_support
import agentd_fixture_policy as agentd
import agentd_test_support
import hepta_cli_support
import crash_fixture_policy as fixtures
import exec_server_version_support as exec_support
import native_elf_shared_backend as shared

MODES = ("default", "native")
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
         native_source_preparation=False, native_elf_shared=False, complete_consumers=False):
    """Generate every applicable stage from current consumers and their existing policies."""
    require(type(native_elf_naming) is bool, "ELF naming selection must be explicit")
    require(type(native_elf_shared) is bool, "ELF shared selection must be explicit")
    require(type(native_source_preparation) is bool, "source preparation selection must be explicit")
    modes = consumer_modes(mode)
    require(type(complete_consumers) is bool, "complete consumer selection must be explicit")
    v6 = data.get("sqlite_durable_session_v6", False)
    require(type(v6) is bool, "V6 source-provider selection must be explicit")
    v7 = data.get("sqlite_owned_resource_v7", False)
    require(type(v7) is bool, "V7 source-provider selection must be explicit")
    memory_owner = data.get("memory_sqlite_owner", False)
    require(type(memory_owner) is bool and (not memory_owner or v6),
            "Memory SQLite owner requires its explicit V6 source provider")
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
    if "fd_transfer" in data["platform_components"]:
        reports["fd-build-receipt"] = "checks"
    if "fd_sync" in data["platform_components"]:
        reports["fd-sync-build-receipt"] = "checks"
    for module in (*BASE_ABI, *data["domain_abi_modules"]):
        reports[module + "-abi"] = "checks" if module == "learning_ledger_envelope" else "native_calls"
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
    if memory_owner and "native" in modes:
        require(memory_sqlite.PACKAGE in packages, "Memory SQLite owner requires its complete consumer")
        names += [memory_sqlite.RUNTIME + suffix for suffix in memory_sqlite.SUFFIXES]
        cases[memory_sqlite.RUNTIME] = {
            "package": memory_sqlite.PACKAGE, "mode": "native", "memory_sqlite_owner": True,
            "features": [memory_sqlite.PACKAGE + "/hia-native", memory_sqlite.FEATURE]}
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
        if "default" in modes and exec_support.PACKAGE in packages:
            names.append(exec_support.resume_guard.STAGE)
        if "objective_timestamp" in data["lock"].get("modules", []):
            reports["objective-timestamp-receipt"] = "checks"
        if "default" in modes:
            for package in qualification.supporting_packages(data["owners"]):
                name = "default-" + package + "-complete-support"
                names.append(name + "-compiled-custody")
                cases[name] = {"package": package, "mode": "default", "complete_support": True}
        if "codex-cli" in packages:
            for selected in modes:
                names.append(selected + "-hepta-cli-build")
                reports[selected + "-hepta-cli-runtime"] = "checks"
                if selected == "native":
                    names += [selected + "-hepta-cli" + suffix for suffix in
                              ("-rustc-sysroot", "-policy-configuration", "-policy-defining-crate-refresh",
                               "-policy-admission")]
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
    names += list(reports) + list(cases)
    require(len(names) == len(set(names)), "duplicate planned stage")
    return {"schema": "codex.hia.consumer-plan.v1", "consumer_mode": mode,
            "consumer_modes": list(modes), "compiler_prepared": compiler_prepared,
            "native_archive": native_archive, "native_elf_naming": native_elf_naming,
            "native_source_preparation": native_source_preparation,
            "native_elf_shared": native_elf_shared, "owner_packages": packages,
            "complete_consumer_gate_enabled": complete_consumers,
            "sqlite_durable_session_v6": v6,
            "sqlite_owned_resource_v7": v7,
            "memory_sqlite_owner": memory_owner,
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
    return {"plan_sha256": canonical_digest(expected), "stages": len(stages),
            "owner_runs": len(expected["junit"])}


def replay_exec_inventory(path, receipt, original=None):
    require(digest(path) == receipt["record"]["sha256"], "Exec inventory bytes changed")
    selected = exec_support.inventory_selection(json.loads(path.read_text()), original)
    prior = {key: value for key, value in receipt.items() if key not in ("record", "binaries")}
    require(selected == prior, "Exec compiled selection differs from its admitted receipt")
    return {**selected, "record": receipt["record"]}


def admit_package_report(repo, path):
    """Re-admit one complete local consumer report before packaging its CLI."""
    import validate
    summary = json.loads(path.read_text())
    require(summary.get("schema") == "codex.hia.validation.v1" and
            summary.get("status") == "passed" and summary.get("whole_product_qualified") is False,
            "unsuccessful or overclaimed validation summary")
    selected = summary.get("plan", {})
    options = ("compiler_prepared", "native_archive", "native_elf_naming",
               "native_source_preparation", "native_elf_shared")
    require(all(type(selected.get(key)) is bool for key in options) and
            selected.get("complete_consumer_gate_enabled") is True,
            "packaging requires the complete current consumer qualification")
    mode = summary.get("consumer_mode")
    require(mode in MODES, "packaging requires one consumer mode")
    source = validate.source_state(repo)
    data = validate.manifest(repo)
    expected = plan(data, mode, **{key: selected[key] for key in options}, complete_consumers=True)
    admitted = coverage(summary, expected)
    stages = {row["name"]: row for row in summary["stages"]}
    bound = identity(repo, data, source)
    require(summary.get("input_identity") == bound and
            stages["input-identity"].get("result") == bound and
            stages["source"].get("result") == source and
            stages["manifest"].get("result") == data and
            stages["plan-coverage"].get("result") == admitted,
            "package qualification source or coverage receipts differ")
    compiler = stages["hepta-source"].get("result", {})
    require(compiler.get("revision") == data["lock"]["revision"] and
            compiler.get("status") == "" and re.fullmatch(r"[0-9a-f]{40}", compiler.get("tree", "")),
            "package qualification compiler pin or tree differs")
    check_evidence(repo, path.parent, summary)
    return admitted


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
        if owner.get("memory_sqlite_owner"):
            selected = memory_sqlite.replay(repo, root, summary, validate.owner_command)
            result = validate.junit_result(xml, log, selected)
        elif owner.get("complete_support"):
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
        if complete and not owner.get("complete_support"):
            custody_name = (prefix if package == exec_support.PACKAGE else name) + "-compiled-custody"
            raw, ids = transport.replay_bundle(root, summary, transported, stages[custody_name])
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
    if complete and "codex-cli" in expected["owner_packages"]:
        for mode in expected["consumer_modes"]:
            hepta_cli_support.replay(repo, root, summary, transported, mode == "native")
    if complete and "default" in expected["consumer_modes"] and exec_support.PACKAGE in expected["owner_packages"]:
        exec_support.resume_guard.replay(repo, root, summary, transported,
                                        stages[exec_support.resume_guard.STAGE])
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
        require(result[key] == recorded[key], "ABI report count differs: " + name)
    if expected.get("sqlite_durable_session_v6", False):
        sqlite_v6.replay(repo, root, summary)
    if expected.get("sqlite_owned_resource_v7", False):
        sqlite_v7.replay(repo, root, summary)
        if sqlite_v7.RUNTIME in expected["junit"]:
            sqlite_v7.replay_runtime(repo, root, summary, validate.owner_command)


def admit_pair(repo, paths, revision, job_result, native_archive=False, native_elf_naming=False,
               native_source_producer=False, hepta_root=None, native_elf_shared=False,
               complete_consumers=False):
    import validate
    require(job_result == "success", "one or more matrix jobs did not succeed")
    require(len(paths) == 2, "exactly two matrix summaries are required")
    source = validate.source_state(repo)
    require(source["revision"] == revision, "aggregate checkout differs from the run commit")
    data = validate.manifest(repo)
    bound = identity(repo, data, source)
    require(type(native_source_producer) is bool and (not native_source_producer or hepta_root is not None),
            "prepared source producer admission requires the exact compiler checkout")
    seen, compiler, rust, producer_identity = set(), None, None, None
    for path in paths:
        summary = json.loads(path.read_text())
        mode = summary.get("consumer_mode")
        require(mode in MODES and mode not in seen, "missing or duplicate consumer mode")
        seen.add(mode)
        require(summary.get("schema") == "codex.hia.validation.v1" and
                summary.get("status") == "passed" and summary.get("whole_product_qualified") is False,
                "unsuccessful or overclaimed validation summary")
        expected = plan(data, mode, True, native_archive, native_elf_naming,
                        native_source_preparation=native_source_producer, native_elf_shared=native_elf_shared,
                        complete_consumers=complete_consumers)
        admitted = coverage(summary, expected)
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
    require(seen == set(MODES), "incomplete consumer mode coverage")
    return {"schema": "codex.hia.consumer-matrix.v1", "status": "passed",
            "input_identity": bound, "consumer_modes": list(MODES),
            "owner_packages": [owner["package"] for owner in data["owners"]],
            "native_source_identity": producer_identity,
            "native_elf_shared": native_elf_shared,
            "whole_product_qualified": False}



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
                               native_elf_shared=args.native_elf_shared, complete_consumers=True), indent=2))


if __name__ == "__main__":
    main()
