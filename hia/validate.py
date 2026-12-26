#!/usr/bin/env python3
"""Validate the current HIA migration on Linux x86-64 with Python 3.11+.

Example:
  python3 hia/validate.py --output /path/outside/checkout/new-run

HIA_SOURCE or --hepta-root may select an existing, exact, clean Hepta checkout.
Otherwise the locked revision is fetched into the new output directory. All
native/Cargo output, temporary files, reports and command logs stay outside the
source checkout. A failed stage does not suppress independent owner tests.
This gate covers the admitted owners and the ABI cases named in summary.json;
it does not transfer historical qualification or qualify the whole product.
"""

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time
import tomllib
import xml.etree.ElementTree as ET


import agentd_fixture_policy
import agentd_test_support
import app_server_fixture_policy
import app_server_test_support
import core_test_support
import core_runtime_workspace as core_workspace
import artifact_fixture_policy
import exec_server_version_support
from consumer_manifest import select_consumers
from crash_fixture_policy import admit_result, has_fixture, native_feature_arguments, prepare_selection
import memory_fixture_policy
import native_source_preparation as source_preparation
import supervisor_fixture_policy
import supervisor_test_support
from platform_manifest import native_links, platform_entries
from runtime_test_support import (admit_codex_cli, owner_dependencies, owner_environment,
                                  prepare_codex_cli, prepare_runtime_support)
from validation_paths import create_validation_temporary_directory
import validation_matrix
import target_provenance
import qualification_custody as custody
import qualification_transport as transport
import consumer_qualification as qualification


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def source_state(repo):
    state = {"revision": git(repo, "rev-parse", "HEAD"),
             "tree": git(repo, "rev-parse", "HEAD^{tree}"),
             "status": git(repo, "status", "--porcelain", "--untracked-files=normal")}
    require(not state["status"], "source checkout must be clean; commit changes before validation")
    return state


def manifest(repo):
    """Derive test selection from the manifest and cross-check actual link sites."""
    lock = json.loads((repo / "hia/toolchain.json").read_text())
    roles = json.loads((repo / "hia/joint_module_roles.json").read_text())
    require(lock["schema"] == "codex.hia.toolchain.v1", "unknown toolchain schema")
    require(roles["schema"] == "codex.hia.joint-module-roles.v1", "unknown roles schema")
    require(re.fullmatch(r"[0-9a-f]{40}", lock["revision"]), "toolchain requires an exact commit")
    require(lock["target"] == "x86_64-unknown-linux-gnu", "unsupported native target")
    modules = lock["modules"]
    rows = roles["modules"]
    require(modules and len(modules) == len(set(modules)), "empty or duplicate module inventory")
    require(len(rows) == len(modules) and {r["module"] for r in rows} == set(modules),
            "joint roles and locked modules differ")
    platform_rows, platform_sources = platform_entries(repo, lock, roles)
    platform_names = [row["module"] for row in platform_rows]
    rows = [*rows, *platform_rows]
    owners, expected, sources, domain_abi = {}, {}, dict(platform_sources), []
    for row in rows:
        name = row["module"]
        require(re.fullmatch(r"[a-z0-9_]+", name), "invalid module name")
        require(row["hia_source"] == f"hia/{name}.hepta", f"source path differs: {name}")
        path = repo / row["hia_source"]
        sources[row["hia_source"]] = sha(path)
        require(sources[row["hia_source"]] == row["source_sha256"], f"source hash differs: {name}")
        profile = (lock["fd_transfer_profile"] if name in platform_names else
                   lock.get("entry_profiles", {}).get(name, "borrowed-buffers-u32-v1"))
        require(row["entry_profile"] == profile, f"entry profile differs: {name}")
        if "raw_abi_gate" in row:
            require(row["raw_abi_gate"] == f"test_{name}_abi.py" and
                    (repo / "hia/tests" / row["raw_abi_gate"]).is_file(),
                    f"missing domain ABI gate: {name}")
            domain_abi.append(name)
        sites = row["production_link_sites"]
        require(len(sites) == len(set(sites)), f"duplicate link sites: {name}")
        require((row["role"] == "current_opt_in_production" and bool(sites))
                or (row["role"] == "retained_oracle_only" and not sites),
                f"unknown or inconsistent role: {name}")
        for site in sites:
            build = (repo / site).resolve(strict=True)
            require(build.is_relative_to(repo / "codex-rs") and build.name == "build.rs",
                    f"invalid production link site: {site}")
            expected.setdefault(site, set()).add(name)
    actual = {}
    for path in sorted((repo / "codex-rs").rglob("build.rs")):
        linked = native_links(path.read_text(), platform_names)
        if linked:
            require(len(linked) == len(set(linked)), f"duplicate native link: {path}")
            site = path.relative_to(repo).as_posix()
            actual[site] = set(linked)
            cargo = tomllib.loads(path.with_name("Cargo.toml").read_text())
            require("hia-native" in cargo.get("features", {}), f"missing feature: {site}")
            package = cargo["package"]["name"]
            require(package not in owners, f"duplicate owner package: {package}")
            owners[package] = {"package": package, "path": str(path.parent.relative_to(repo)),
                               "modules": sorted(linked)}
    require(actual == expected and owners, "manifest and actual native link sites differ")
    return {"lock": lock, "owners": select_consumers(repo, rows, owners),
            "link_owners": [owners[p] for p in sorted(owners)],
            "domain_abi_modules": domain_abi,
            "source_hashes": sources, "module_count": len(modules),
            "platform_components": platform_names, "platform_count": len(platform_rows),
            "roles_sha256": sha(repo / "hia/joint_module_roles.json")}


def git_oracles(repo):
    """Expose immutable historical inputs for explicit setup; never fetch."""
    tree = ast.parse((repo / "hia/tests/test_responses_dispatch_abi.py").read_text())
    values = {n.targets[0].id: n.value.value for n in tree.body
              if isinstance(n, ast.Assign) and len(n.targets) == 1
              and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}
    revision, path, digest = (values[key] for key in ("ORIGINAL", "OWNER", "OWNER_SHA"))
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "oracle revision must be an exact commit")
    require(re.fullmatch(r"[0-9a-f]{64}", digest), "oracle requires an exact SHA256")
    require(path.startswith("codex-rs/") and ".." not in Path(path).parts, "invalid oracle path")
    rows = [{"revision": revision, "path": path, "sha256": digest}]
    claim = repo / "hia/tests/operations_claim_transition_oracle.py"
    if claim.is_file():
        tree = ast.parse(claim.read_text())
        values = {n.targets[0].id: n.value.value for n in tree.body
                  if isinstance(n, ast.Assign) and len(n.targets) == 1
                  and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}
        revision, tree, path, digest = (values[key] for key in ("REVISION", "TREE", "LOCK_PATH", "LOCK_SHA"))
        require(re.fullmatch(r"[0-9a-f]{40}", revision) and re.fullmatch(r"[0-9a-f]{40}", tree),
                "original claim workspace requires exact commit and tree identities")
        require(path == "codex-rs/Cargo.lock" and re.fullmatch(r"[0-9a-f]{64}", digest),
                "original claim workspace requires an exact historical lock")
        rows.append({"revision": revision, "tree": tree, "path": path, "sha256": digest,
                     "workspace": "operations-claim"})
    ndu = repo / "hia/tests/ndu_fixed_oracle.py"
    if ndu.is_file():
        tree = ast.parse(ndu.read_text())
        values = {n.targets[0].id: n.value.value for n in tree.body
                  if isinstance(n, ast.Assign) and len(n.targets) == 1
                  and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}
        revision, tree, path, digest = (values[key] for key in ("REVISION", "TREE", "LOCK_PATH", "LOCK_SHA"))
        require(re.fullmatch(r"[0-9a-f]{40}", revision) and re.fullmatch(r"[0-9a-f]{40}", tree),
                "original NDU workspace requires exact commit and tree identities")
        require(path == "codex-rs/Cargo.lock" and re.fullmatch(r"[0-9a-f]{64}", digest),
                "original NDU workspace requires an exact historical lock")
        rows.append({"revision": revision, "tree": tree, "path": path, "sha256": digest,
                     "workspace": "ndu-fixed"})
    confidence = repo / "hia/tests/fixtures/memory_engram_confidence/source.json"
    if confidence.is_file():
        manifest = json.loads(confidence.read_text())
        require(manifest.get("schema") == "codex.hia.memory-engram-confidence-original-rust.v1",
                "original confidence source manifest schema differs")
        source = manifest["source_authority"]
        revision = source["revision"]
        require(re.fullmatch(r"[0-9a-f]{40}", revision),
                "original confidence source requires an exact commit")
        for authority, expected_path in (
                (source, "codex-rs/hepta-memory-retrieval/src/engram.rs"),
                (manifest["fixed_type_authority"], "codex-rs/hepta-types/src/fixed.rs")):
            require(authority["path"] == expected_path
                    and type(authority["bytes"]) is int and authority["bytes"] > 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original confidence source requires exact file identities")
            rows.append({"revision": revision, "path": authority["path"],
                         "sha256": authority["sha256"], "bytes": authority["bytes"],
                         "git_blob": authority["git_blob"], "ancestor": True})
    return rows


def admit_git_oracles(repo):
    rows = git_oracles(repo)
    for row in rows:
        object_id = row["revision"] + ":" + row["path"]
        result = subprocess.run(["git", "cat-file", "blob", object_id], cwd=repo,
                                env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
                                capture_output=True)
        require(result.returncode == 0,
                f"missing historical oracle {object_id}; explicitly fetch --list-oracles inputs first")
        require(hashlib.sha256(result.stdout).hexdigest() == row["sha256"],
                f"historical oracle hash differs: {object_id}")
        if "git_blob" in row:
            require(len(result.stdout) == row["bytes"]
                    and git(repo, "rev-parse", object_id) == row["git_blob"],
                    "historical oracle file identity differs")
        if row.get("ancestor"):
            ancestry = subprocess.run(
                ["git", "--no-replace-objects", "-c", "core.fsmonitor=false",
                 "merge-base", "--is-ancestor", row["revision"], "HEAD"], cwd=repo,
                env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, capture_output=True)
            require(ancestry.returncode == 0, "historical oracle ancestor is unavailable")
        if "tree" in row:
            require(git(repo, "rev-parse", row["revision"] + "^{tree}") == row["tree"],
                    "historical oracle workspace tree differs")
    return rows


def positive_report(path, count):
    value = json.loads(path.read_text())
    passed = value.get("passed") is True or value.get("status") == "passed"
    require(passed and value.get("passed", True) is True
            and value.get("status", "passed") == "passed", f"report did not pass: {path}")
    require(value.get("skipped", 0) == 0, f"report contains skipped checks: {path}")
    observed = value.get(count)
    if count == "checks" and isinstance(observed, list):
        # Current build admission records both accepted inputs and successful
        # rejection cases. accepted=False is an expected outcome, not a failure.
        require(all(isinstance(row, dict) and row for row in observed),
                f"invalid check records: {path}")
        observed = len(observed)
    require(type(observed) is int and observed > 0, f"zero or missing {count}: {path}")
    return {"report": str(path), "sha256": sha(path), count: observed}


def junit_result(path, log, selection=None):
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    require(cases, "nextest produced no executed test cases")
    bad = [case for case in cases if any(case.find(tag) is not None
                                       for tag in ("failure", "error", "skipped"))]
    require(not bad, "nextest JUnit contains failed, errored or skipped cases")
    for suite in root.iter("testsuite"):
        require(int(suite.get("tests", "-1")) == len(list(suite.iter("testcase"))),
                "nextest JUnit test count differs from actual case records")
        require(all(int(suite.get(k, "0")) == 0 for k in ("failures", "errors", "skipped")),
                "nextest JUnit contains unsuccessful suite counts")
    # Ordinary owners run every test. Reviewed fixture/profile selections must
    # match their actual compiled identities, JUnit cases and precise skip counts.
    # Cargo/nextest retain SGR color codes when CI requests colored output.
    # Normalize only presentation in memory; keep the original evidence bytes.
    output = re.sub(r"\x1b\[[0-9;:]*m", "", log.read_text(errors="replace"))
    skipped = re.findall(r"(\d+)\s+(?:tests?\s+)?skipped\b", output)
    result = {"tests": len(cases), "junit": str(path), "sha256": sha(path)}
    if selection is None:
        require(not any(int(n) for n in skipped), "nextest reported skipped tests")
    elif selection.get("schema") == app_server_fixture_policy.SCHEMA:
        result.update(app_server_fixture_policy.admit_result(
            selection, cases, skipped, output))
    elif selection.get("schema") == agentd_fixture_policy.SELECTION_SCHEMA:
        result.update(agentd_fixture_policy.admit_result(selection, cases, skipped,
                                                        output))
    else:
        result.update(admit_result(selection, cases, skipped))
    return result


class Run:
    """Persist each attempt before starting it, and retain failures independently."""

    def __init__(self, output):
        self.output = output
        for name in ("logs", "reports", "tmp"):
            (output / name).mkdir()
        self.summary = {"schema": "codex.hia.validation.v1", "status": "running", "stages": [],
                        "whole_product_qualified": False,
                        "cargo_targets": {mode: str(output / "cargo" / mode)
                                          for mode in ("default", "native")},
                        "external_configuration_hashes": {},
                        "external_artifact_hashes": {},
                        "driver": {"path": str(Path(__file__).resolve()),
                                   "sha256": sha(Path(__file__))},
                        "raw_abi_modules": ["seek_sequence", "token_budget", "responses_dispatch",
                                            "responses_stream_state", "responses_websocket_state",
                                            "request_retry"]}
        self.save()

    def save(self):
        temporary = self.output / "summary.json.new"
        temporary.write_text(json.dumps(self.summary, indent=2) + "\n")
        temporary.replace(self.output / "summary.json")

    def stage(self, name, command=None, *, cwd=None, env=None, check=None, depends=()):
        item = {"name": name, "status": "running"}
        self.summary["stages"].append(item)
        missing = [d["name"] for d in depends if d["status"] != "passed"]
        if missing:
            item.update(status="blocked", dependencies=missing)
            self.save()
            print(f"BLOCKED {name}: {', '.join(missing)}", flush=True)
            return item
        started = time.monotonic()
        if command:
            item["command"] = [str(arg) for arg in command]
            item["cwd"] = str(cwd)
            item["stdout"] = str(self.output / "logs" / f"{name}.stdout")
            item["stderr"] = str(self.output / "logs" / f"{name}.stderr")
        self.save()
        print(f"RUN {name}", flush=True)
        try:
            if command:
                with Path(item["stdout"]).open("xb") as out, Path(item["stderr"]).open("xb") as err:
                    process = subprocess.run(item["command"], cwd=cwd, env=env, stdout=out, stderr=err)
                item["returncode"] = process.returncode
            if check:
                item["result"] = check(item)
            if command:
                require(item["returncode"] == 0, f"command exited with {item['returncode']}")
            item["status"] = "passed"
        except Exception as error:
            item.update(status="failed", error=f"{type(error).__name__}: {error}")
        finally:
            item["seconds"] = round(time.monotonic() - started, 3)
            self.save()
        print(f"{item['status'].upper()} {name}", flush=True)
        return item

    def finish(self):
        passed = bool(self.summary["stages"]) and all(
            item["status"] == "passed" for item in self.summary["stages"])
        self.summary["status"] = "passed" if passed else "failed"
        self.save()
        return 0 if passed else 1


def owner_command(package, native, config, agentd_selection=None):
    args = ["just", "test", "-p", package, "--locked", "--config-file", str(config),
            "--profile", "local", "--ignore-default-filter", "--no-tests", "fail", "--retries", "0"]
    if package == memory_fixture_policy.PACKAGE:
        args.extend(memory_fixture_policy.command_arguments())
    elif package == agentd_fixture_policy.PACKAGE:
        require(agentd_selection is not None, "Agentd requires its compiled profile selection")
        args.extend(agentd_fixture_policy.command_arguments(agentd_selection))
    elif package == supervisor_fixture_policy.PACKAGE:
        args.extend(supervisor_fixture_policy.command_arguments())
    elif package == app_server_fixture_policy.PACKAGE:
        args.extend(app_server_fixture_policy.command_arguments())
    elif not has_fixture(package):
        args.extend(["--run-ignored", "all"])
    if native:
        args.extend(native_feature_arguments(package))
    return args


def agentd_owner_tests(run, repo, native, config, environment, dependencies, junit):
    """Keep incompatible Agentd writer profiles separate and require their full union."""
    policy = agentd_fixture_policy
    prefix = ("native-" if native else "default-") + policy.PACKAGE
    original = config
    config = run.output / (("native" if native else "default") + "-agentd-nextest.toml")
    configured = run.stage(prefix + "-configuration", depends=dependencies,
        check=lambda _: policy.write_configuration(original, config))
    dependencies = (*dependencies, configured)
    config_sha = configured.get("result", {}).get("sha256")
    if configured["status"] == "passed":
        run.summary["external_configuration_hashes"][str(config)] = config_sha
    environment, cli = prepare_codex_cli(run, repo, native, environment, dependencies)
    dependencies = (*dependencies, cli)

    def configuration_admission(_):
        require(sha(config) == config_sha, "Agentd nextest configuration changed")
        return admit_codex_cli(cli["result"], native)

    inventories = {}
    for profile in policy.PROFILES:
        name = prefix + "-" + profile + "-selection"
        def inventory_result(item, current=profile):
            require(sha(config) == config_sha, "Agentd nextest configuration changed")
            return policy.admit_inventory(repo, Path(item["stdout"]), current)
        inventories[profile] = run.stage(name, policy.inventory_command(profile, native, config),
            cwd=repo / "codex-rs", env=environment, depends=dependencies, check=inventory_result)
    planned = run.stage(prefix + "-offline-plan", depends=tuple(inventories.values()),
        check=lambda _: policy.plan_selections({profile: item["result"]
                                                for profile, item in inventories.items()}))
    complete = run.summary.get("complete_consumer_gate_enabled", False)
    required = (run.stage(prefix + "-original-and-required-identities", depends=(planned,),
        check=lambda _: qualification.admit_agentd_plan(repo, planned["result"], native))
        if complete else planned)
    results = {}
    for profile in policy.PROFILES:
        name = prefix + "-" + profile
        if planned["status"] != "passed":
            results[profile] = run.stage(name, depends=(planned,))
            continue
        selection = planned["result"]["profiles"][profile]
        admitted = run.stage(name + "-configuration-admission", depends=(planned,),
            check=configuration_admission)
        profile_environment, profile_dependencies, support_state = agentd_test_support.prepare_profile(
            run, repo, native, profile, environment, (planned, admitted, required), cli, selection)
        def current_selection(item, current=profile, expected=selection):
            configuration_admission(item)
            actual = policy.admit_inventory(repo, Path(item["stdout"]), current)
            require(all(actual[key] == expected[key] for key in
                        ("compiled_test_ids", "compiled_binary_ids", "source_hashes")),
                    "Agentd profile changed after planning")
            return actual
        retained = (qualification.capture_stage(run, repo, policy.PACKAGE, native, config,
            profile_environment, profile_dependencies, name,
            command=policy.inventory_command(profile, native, config),
            selection_check=current_selection) if complete else planned)
        profile_dependencies = (*profile_dependencies, required, retained)
        if junit.exists():
            shutil.copyfile(junit, run.output / "reports" / f"{name}-previous.xml")
            junit.unlink()
        def result(item, current=selection, stage_name=name):
            saved = run.output / "reports" / f"{stage_name}.xml"
            shutil.copyfile(junit, saved)
            configuration_admission(item)
            exact = (qualification.verify_execution(retained, saved, current["selected_test_ids"])
                     if complete else None)
            actual = junit_result(saved, Path(item["stderr"]), current)
            if complete:
                actual["exact_execution"] = exact
            return actual
        command = owner_command(policy.PACKAGE, native, config, selection)
        if complete:
            command += ["--test-threads", "2"]
        results[profile] = run.stage(name, command,
            cwd=repo / "codex-rs", env=profile_environment, check=result, depends=profile_dependencies)
        agentd_test_support.finish_profile(
            run, name, profile_environment, support_state, results[profile])
    run.stage(prefix + "-offline-coverage", depends=tuple(results.values()),
        check=lambda _: policy.admit_coverage(repo, planned["result"],
                            {profile: item["result"] for profile, item in results.items()}))


def owner_tests(run, repo, owners, native, config, environment, dependencies, runtime_support=None):
    mode = "native" if native else "default"
    complete = run.summary.get("complete_consumer_gate_enabled", False)
    environment = {**environment, "CARGO_TARGET_DIR": run.summary["cargo_targets"][mode]}
    if not native:
        environment.pop("CODEX_HIA_NATIVE_LIB_DIR", None)
    store = Path(tomllib.loads(config.read_text())["store"]["dir"])
    require(store.is_absolute(), "nextest store must use an explicit external path")
    junit = store / "local/junit.xml"
    for owner in owners:
        env = owner_environment(environment, owner["package"], runtime_support)
        if owner["package"] == artifact_fixture_policy.PACKAGE:
            env = artifact_fixture_policy.owner_environment(
                env, run.output / "reports" / (mode + "-artifact"))
        deps = owner_dependencies(dependencies, owner["package"], runtime_support)
        if owner["package"] == agentd_fixture_policy.PACKAGE:
            agentd_owner_tests(run, repo, native, config, env, deps, junit)
            continue
        if owner["package"] == exec_server_version_support.PACKAGE:
            exec_server_version_support.run_owner(
                run, repo, native, config, env, deps, owner_command,
                qualification=qualification if complete else None)
            continue
        name = f"{mode}-{owner['package']}"
        cli = None
        if owner["package"] == "codex-hepta-infer-worker-host":
            env, cli = prepare_codex_cli(run, repo, native, env, deps, consumer="worker")
            deps += (cli,)
            admitted = run.stage(name + "-cli-admission", depends=deps,
                check=lambda _: admit_codex_cli(cli["result"], native))
            deps += (admitted,)
        owner_config = config
        owner_config_sha256 = None
        if owner["package"] == memory_fixture_policy.PACKAGE:
            owner_config = run.output / f"{mode}-memory-nextest.toml"
            configured = run.stage(name + "-configuration", depends=deps,
                check=lambda _, path=owner_config: memory_fixture_policy.write_configuration(config, path))
            deps += (configured,)
            if configured["status"] == "passed":
                owner_config_sha256 = configured["result"]["sha256"]
                run.summary["external_configuration_hashes"][str(owner_config)] = owner_config_sha256
            environment_holder = dict(env)
            evidence_root = run.output / "reports" / "memory-crash" / mode
            def prepare_memory_environment(_):
                prepared = memory_fixture_policy.owner_environment(env, evidence_root)
                environment_holder.clear()
                environment_holder.update(prepared)
                return {"evidence_root": str(evidence_root),
                        "inherited_fixture_keys_cleared": sorted(set(env) - set(prepared))}
            prepared = run.stage(name + "-fixture-environment", depends=deps,
                                 check=prepare_memory_environment)
            deps += (prepared,)
            env = environment_holder
        support_module = None
        support_state = None
        runtime_state, runtime_dependencies = None, ()
        support_dependencies = ()
        if owner["package"] == supervisor_fixture_policy.PACKAGE:
            support_module = supervisor_test_support
        elif owner["package"] == app_server_fixture_policy.PACKAGE:
            support_module = app_server_test_support
        elif owner["package"] == core_test_support.PACKAGE:
            support_module = core_test_support
        if support_module is not None:
            env, deps, support_state = support_module.prepare_support(
                run, repo, native, owner_config, env, deps)
            support_dependencies = deps
        selection = prepare_selection(run, repo, owner["package"], native, owner_config, env, deps)
        if selection is not None:
            deps += (selection,)
        if owner["package"] == memory_fixture_policy.PACKAGE:
            admitted = run.stage(name + "-configuration-admission", depends=deps,
                check=lambda _: memory_fixture_policy.admit_configuration(owner_config, owner_config_sha256))
            deps += (admitted,)
        if support_state is not None and support_module is not core_test_support:
            def support_admission(_):
                if support_module is app_server_test_support:
                    require(selection is not None and selection["status"] == "passed",
                            "App support requires its actual compiled test selection")
                    return support_module.admit_runtime(repo, owner_config, env, support_state,
                                                        selection["result"], run.output)
                return support_module.recheck(repo, owner_config, env, support_state)
            admitted = run.stage(name + "-support-admission", depends=deps, check=support_admission)
            deps += (admitted,)
        retained = None
        current_custody = complete or support_module is core_test_support
        if current_custody:
            retained = qualification.capture_stage(run, repo, owner["package"], native, owner_config,
                env, deps, name)
            deps += (retained,)
            if selection is not None:
                checked_selection = run.stage(name + "-current-selection-custody", depends=deps,
                    check=lambda _: qualification.check_selection(retained, selection["result"]))
                deps += (checked_selection,)
            if owner["package"] == artifact_fixture_policy.PACKAGE:
                original_protocols = run.stage(name + "-original-parent-protocols", depends=deps,
                    check=lambda _: qualification.artifact_original_admission(repo, retained, selection["result"]))
                deps += (original_protocols,)
        original_retained = retained
        if support_module is core_test_support:
            # Keep original custody, then bind the equally complete remapped
            # inventory before Nextest installs per-test helper variables.
            if retained is not None:
                runtime_state, runtime_dependencies, retained = core_workspace.prepare_runtime(
                    run, repo, native, owner_config, env, support_dependencies, retained, name)
                deps = runtime_dependencies
            bound = run.stage(name + "-support-admission", depends=deps,
                check=lambda _: core_test_support.admit_runtime(
                    repo, owner_config, env, support_state, retained, run.output, name, run=run))
            deps += (bound,)
        # Preserve an earlier manual/cached run before requiring a fresh receipt.
        if junit.exists():
            shutil.copyfile(junit, run.output / "reports" / f"{name}-previous.xml")
            junit.unlink()
        def result(item):
            saved = run.output / "reports" / f"{name}.xml"
            shutil.copyfile(junit, saved)
            if owner_config_sha256 is not None:
                memory_fixture_policy.admit_configuration(owner_config, owner_config_sha256)
            if cli is not None:
                admit_codex_cli(cli["result"], native)
            exact = (qualification.verify_execution(retained, saved,
                selection["result"]["selected_test_ids"] if selection is not None else None,
                original_stage=original_retained if runtime_state is not None else None)
                if current_custody else None)
            actual = junit_result(saved, Path(item["stderr"]),
                                  selection["result"] if selection is not None else None)
            if current_custody:
                actual["exact_execution"] = exact
                if owner["package"] == artifact_fixture_policy.PACKAGE:
                    actual["original_parent_protocols"] = qualification.artifact_original_execution(
                        repo, retained, selection["result"], saved, item["stderr"])
            return actual
        command = owner_command(owner["package"], native, owner_config)
        if runtime_state is not None and runtime_state.get("ready") is True:
            command = core_workspace.execution_command(command, runtime_state)
        if complete and owner["package"] == "codex-hepta-infer-worker-host":
            command.extend(["--test-threads", "2"])
        run.stage(name, command, cwd=repo / "codex-rs",
                  env=env, check=result, depends=deps)
        if support_state is not None:
            # Retain input failures independently, including after a failing test.
            run.stage(name + "-support-posthash", depends=support_dependencies,
                check=lambda _: support_module.recheck(
                    repo, owner_config, env, support_state,
                    **({"completed": True, "run": run} if support_module is core_test_support else
                       {"completed": True} if support_module is app_server_test_support else {})))
        if runtime_state is not None:
            run.stage(name + "-runtime-posthash", depends=runtime_dependencies,
                check=lambda _: core_workspace.recheck(
                    runtime_state, run=run, label=name, completed=True))



def write_nextest_configuration(repo, config, store):
    text = (repo / "codex-rs/.config/nextest.toml").read_text()
    parsed = tomllib.loads(text)
    require(not parsed.get("store") and
            parsed["profile"]["local"]["junit"]["path"] == "junit.xml",
            "expected the existing local JUnit profile without a custom store")
    require(store.is_absolute() and not store.is_relative_to(repo),
            "nextest store must be outside the source checkout")
    config.write_text("[store]\ndir = " + json.dumps(str(store)) + "\n\n" + text)
    return {"path": str(config), "sha256": sha(config), "profile": "local",
            "store": str(store)}


def validate(repo, output, hepta_root, rustc, targets=None, original_workspace=None,
             feature_mode=None, complete_consumers=False, *,
             ndu_original_workspace=None, native_source_producer=None, native_archive=None, consumer_mode=None,
             native_elf_naming=None, native_source_preparation=None, native_elf_shared=None,
             native_source_layout=None):
    if feature_mode is not None:
        require(feature_mode in ("both", "default", "native"), "invalid consumer mode")
        require(consumer_mode is None, "select only one consumer mode option")
        consumer_mode = "all" if feature_mode == "both" else feature_mode
    elif consumer_mode is None:
        consumer_mode = "all"
    require(native_source_preparation is None or native_source_producer is not None,
            "prepared source evidence requires an explicit native source producer")
    require(native_source_layout is None or (native_source_producer is not None and native_elf_naming is not None),
            "native source layout requires explicit source producer and ELF naming selections")
    modes = validation_matrix.consumer_modes(consumer_mode)
    run = Run(output)
    leases, claims = {}, {}
    source_retained = native_before = final_custody = transported = None
    run.summary["complete_consumer_gate_enabled"] = complete_consumers
    run.summary["output_root"] = str(output)
    run.summary["consumer_mode"] = consumer_mode
    run.summary["feature_mode"] = "both" if consumer_mode == "all" else consumer_mode
    if targets:
        run.summary["cargo_targets"] = {key: str(value) for key, value in targets.items()}
    temporary = run.stage("temporary-directory",
                          check=lambda _: create_validation_temporary_directory(output))
    if temporary["status"] != "passed":
        return run.finish()
    run.summary["temporary_directory"] = temporary["result"]
    base = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "CARGO_TERM_COLOR": "never",
            "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0", "NEXTEST_TEST_THREADS": "2",
            **{name: temporary["result"]["path"] for name in ("TMPDIR", "TEMP", "TMP")}}
    # Avoid inheriting an unrecorded compiler wrapper, native artifact selection
    # or flags. Callers must make these choices in checked repository config.
    for name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
                 "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CODEX_HIA_SIMILAR_POLICY_CONFIG",
                 "CODEX_HIA_NATIVE_LIB_DIR", "LD_PRELOAD", "CARGO_TARGET_DIR", "RUSTC", "CARGO_BUILD_RUSTC"):
        base.pop(name, None)
    try:
        source = run.stage("source", check=lambda _: source_state(repo))
        source_retained, obligations = source, source
        if complete_consumers:
            source_retained = run.stage("current-source-retention", depends=(source,),
                check=lambda _: custody.archive_source(run, repo))
            obligations = run.stage("original-full-crate-obligations", depends=(source_retained,),
                check=lambda _: qualification.admit_algorithm_inputs(repo))
        inventory = run.stage("manifest", check=lambda _: manifest(repo))
        if inventory["status"] != "passed":
            return run.finish()
        data = inventory["result"]
        lock, owners = data["lock"], data["owners"]
        if complete_consumers:
            run.summary["same_domain_owner_admission"] = qualification.admit_same_domain_owner_manifest(repo, owners)
        run.summary["plan"] = validation_matrix.plan(data, consumer_mode, hepta_root is not None,
                                                        native_archive=native_archive is not None,
                                                        native_elf_naming=native_elf_naming is not None,
                                                        native_source_preparation=native_source_preparation is not None,
                                                        native_elf_shared=native_elf_shared is not None,
                                                        complete_consumers=complete_consumers,
                                                        native_source_layout=native_source_layout is not None)
        bound = run.stage("input-identity", depends=(source, inventory),
                          check=lambda _: validation_matrix.identity(repo, data, source["result"]))
        run.summary["input_identity"] = bound.get("result")
        oracle = run.stage("dispatch-original", check=lambda _: admit_git_oracles(repo))
        run.summary["raw_abi_modules"].extend(data["domain_abi_modules"])
        run.summary.update(source_root=str(repo), platform_count=data["platform_count"],
                           platform_components=data["platform_components"], owner_count=len(owners),
                           link_owner_count=len(data["link_owners"]), toolchain=lock)
        run.save()
        hepta = hepta_root or output / "hepta"
        if hepta_root is None:
            init = run.stage("hepta-init", ["git", "init", str(hepta)], cwd=output, env=base)
            fetch = run.stage("hepta-fetch", ["git", "-C", str(hepta), "fetch", "--no-tags",
                              "--depth=1", lock["repository"], lock["revision"]],
                              cwd=output, env=base, depends=(init,))
            run.stage("hepta-checkout", ["git", "-C", str(hepta), "checkout", "--detach",
                      lock["revision"]], cwd=output, env=base, depends=(fetch,))
        def compiler_source(_):
            state = source_state(hepta)
            require(state["revision"] == lock["revision"], "Hepta HEAD differs from toolchain.json")
            require(not output.is_relative_to(hepta), "output must be outside an existing Hepta checkout")
            return state
        compiler = run.stage("hepta-source", check=compiler_source)
        base.update(HIA_SOURCE=str(hepta), HEPTA_SOURCE=str(hepta))
        def rust_tool(_):
            actual = rustc
            if actual is None:
                actual = Path(subprocess.check_output(["rustup", "which", "rustc"],
                              cwd=repo / "codex-rs", env=base, text=True).strip())
            actual = actual.resolve(strict=True)
            version = subprocess.check_output([str(actual), "-Vv"], env=base, text=True)
            return {"path": str(actual), "sha256": sha(actual), "version": version}
        rust = run.stage("rustc", check=rust_tool)
        if rust["status"] == "passed":
            base["RUSTC"] = rust["result"]["path"]
            base["HIA_ORACLE_RUSTC"] = rust["result"]["path"]
        native = output / "native"
        build_command = [sys.executable, repo / "hia/build.py", "--hepta-root", hepta, "--output", native]
        if native_source_producer is not None:
            build_command.extend(["--native-source-producer", native_source_producer])
            run.summary["native_source_selection"] = {
                "path": str(native_source_producer), "sha256": sha(native_source_producer)}
        if native_archive is not None:
            build_command.extend(["--native-archive", native_archive])
            run.summary["native_archive_selection"] = {
                "path": str(native_archive), "sha256": sha(native_archive)}
        if native_elf_naming is not None:
            build_command.extend(["--native-elf-naming", native_elf_naming])
            selection_hash = sha(native_elf_naming)
            run.summary["native_elf_naming_selection"] = {
                "path": str(native_elf_naming), "sha256": selection_hash}
            run.summary["external_configuration_hashes"][str(native_elf_naming)] = selection_hash
        if native_elf_shared is not None:
            build_command.extend(["--native-elf-shared", native_elf_shared])
            selection_hash = sha(native_elf_shared)
            run.summary["native_elf_shared_selection"] = {
                "path": str(native_elf_shared), "sha256": selection_hash}
            run.summary["external_configuration_hashes"][str(native_elf_shared)] = selection_hash
        if native_source_layout is not None:
            build_command.extend(["--native-source-layout", native_source_layout])
            selection_hash = sha(native_source_layout)
            run.summary["native_source_layout_selection"] = {
                "path": str(native_source_layout), "sha256": selection_hash}
            run.summary["external_configuration_hashes"][str(native_source_layout)] = selection_hash
        build = run.stage("native-build", build_command, cwd=repo, env=base, depends=(source, compiler))
        preparation_dependency = ()
        if native_source_preparation is not None:
            def prepared_source(_):
                path = output / "reports/native-source-preparation.json"
                evidence = output / "reports/native-source-preparation"
                record, captured = source_preparation.capture(
                    native_source_preparation, native_source_producer, hepta, native, evidence)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
                run.summary["external_artifact_hashes"].update({str(p): digest for p, digest in captured.items()})
                return positive_report(path, "checks")
            # The selected build remains unusable until its fresh source evidence is admitted.
            build = run.stage("native-source-preparation", depends=(source, compiler, build), check=prepared_source)
            preparation_dependency = (build,)
        native_env = {**base, "CODEX_HIA_NATIVE_LIB_DIR": str(native)}
        run.summary["environment"] = {key: native_env.get(key) for key in
            ("HIA_SOURCE", "HEPTA_SOURCE", "CODEX_HIA_NATIVE_LIB_DIR", "RUSTC", "TMPDIR")}
        run.save()
        config = output / "nextest.toml"
        def nextest_configuration(_):
            return write_nextest_configuration(repo, config, output / "nextest")
        configured = run.stage("nextest-configuration", check=nextest_configuration)
        if configured["status"] == "passed":
            run.summary["external_configuration_hashes"][str(config)] = configured["result"]["sha256"]
        runtime_support = prepare_runtime_support(run, repo, owners, base)
        checks = [
            ("bridge-feature-routes", "test_hia_bridge_feature_routes.py", [], "checks"),
            ("build-receipt", "test_build_receipt.py", ["--artifacts", native], "checks"),
            ("current-admission", "test_current_build_admission.py", ["--artifacts", native], "checks"),
            ("token-admission", "test_scalar_build_admission.py",
             ["--artifacts", native, "--module", "token_budget"], "checks"),
            ("prefix-admission", "test_scalar_build_admission.py",
             ["--artifacts", native, "--module", "prefix_admission"], "checks"),
            ("seek-abi", "test_seek_sequence.py", ["--library", native / "libcodex_hia_seek_sequence.so",
             "--symbol", "codex_hia_seek_sequence"], "boundary_calls"),
            ("token-abi", "test_token_budget_abi.py", ["--library-dir", native], "native_calls"),
        ]
        if native_archive is not None:
            checks.append(("native-archive-budget", "test_native_archive_budget.py",
                           ["--artifacts", native, "--hepta-root", hepta], "checks"))
        if native_elf_naming is not None:
            checks.append(("native-elf-naming-budget", "test_native_elf_naming_budget.py",
                           ["--artifacts", native, "--hepta-root", hepta], "checks"))
            checks.append(("native-elf-remainders-budget", "test_native_elf_remainders_budget.py",
                           ["--artifacts", native, "--hepta-root", hepta], "checks"))
        if native_elf_shared is not None:
            checks.append(("native-elf-shared-budget", "test_native_elf_shared_budget.py",
                           ["--artifacts", native], "native_calls"))
        if native_source_layout is not None:
            checks.append(("native-source-layout-abi", "test_native_source_layout_abi.py",
                           ["--artifacts", native, "--hepta-root", hepta], "native_calls"))
        if "fd_transfer" in data["platform_components"]:
            checks.append(("fd-build-receipt", "test_fd_transfer_build.py",
                           ["--artifacts", native], "checks"))
        domain_modules = list(run.summary["raw_abi_modules"][2:])
        if "learning_ledger_envelope" in domain_modules:
            require("learning_ledger_event" in domain_modules,
                    "Ledger envelope verification requires its joint event gate")
            # The event gate executes the original Rust oracle and both native
            # codecs. The envelope gate verifies that exact report and its files.
            domain_modules.remove("learning_ledger_envelope")
            domain_modules.append("learning_ledger_envelope")
        for module in domain_modules:
            arguments = ["--library-dir", native, "--build-profile", "current-locked"]
            if module == "operations_claim_transition" and original_workspace is not None:
                arguments.extend(["--original-workspace", original_workspace])
            if module == "ndu_fixed" and ndu_original_workspace is not None:
                arguments.extend(["--original-workspace", ndu_original_workspace])
            if module == "learning_ledger_envelope":
                arguments.extend(["--event-report",
                                  output / "reports/learning_ledger_event-abi.json"])
            checks.append((f"{module}-abi", f"test_{module}_abi.py", arguments,
                           "checks" if module == "learning_ledger_envelope" else "native_calls"))
        if complete_consumers and "objective_timestamp" in lock["modules"]:
            checks.append(("objective-timestamp-receipt", "test_build_receipt.py",
                           ["--artifacts", native, "--mutation-module", "objective_timestamp"], "checks"))
        checked_gates = {}
        for name, script, arguments, count in checks:
            report = output / "reports" / f"{name}.json"
            command = [sys.executable, repo / "hia/tests" / script, *arguments, "--report", report]
            if script in ("test_hia_bridge_feature_routes.py",
                          "test_build_receipt.py", "test_seek_sequence.py",
                          "test_fd_transfer_build.py", "test_supervisor_restart_abi.py",
                          "test_agent_run_deadline_abi.py",
                          "test_neuron_plasticity_abi.py",
                          "test_neuron_temporal_credit_abi.py",
                          "test_neuron_interval_plan_abi.py",
                          "test_neuron_calibration_abi.py",
                          "test_intuition_calibrated_abi.py",
                          "test_intuition_admission_abi.py",
                          "test_neuron_runtime_config_abi.py",
                          "test_neuron_output_plan_abi.py",
                          "test_neuron_calibration_profile_abi.py",
                          "test_neuron_tick_input_abi.py",
                          "test_binary64_affine_abi.py",
                          "test_inference_admission_abi.py",
                          "test_inference_journal_budget_abi.py",
                          "test_memory_engram_sparse_select_abi.py",
                          "test_memory_engram_confidence_abi.py",
                          "test_native_reserve_admission_abi.py", "test_native_dispatch_admission_abi.py",
                          "test_native_event_admission_abi.py",
                          "test_native_observation_admission_abi.py",
                          "test_knowledge_query_rules_abi.py",
                          "test_agent_run_transition_abi.py",
                          "test_cognitive_context_lease_abi.py",
                          "test_ndu_fixed_abi.py", "test_automation_interval_math_abi.py",
                          "test_ndu_recursive_abi.py",
                          "test_learning_ledger_event_abi.py",
                          "test_prompt_lifecycle_revision_abi.py",
                          "test_prompt_portfolio_step_abi.py",
                          "test_artifact_registry_decision_abi.py",
                          "test_learning_ledger_append_abi.py",
                          "test_learning_ledger_retrieval_abi.py") and "RUSTC" in base:
                command.extend(["--rustc", base["RUSTC"]])
            deps = ((build, rust, oracle) if script in
                    ("test_responses_dispatch_abi.py", "test_operations_claim_transition_abi.py",
                     "test_ndu_fixed_abi.py")
                    else (build, rust))
            if script == "test_learning_ledger_envelope_abi.py":
                deps += (checked_gates["learning_ledger_event-abi"],)
            gate_environment = native_env
            if script == "test_cognitive_learned_order_abi.py":
                # The fresh oracle must select the compiler admitted by this run,
                # including when PATH resolves rustc to a rustup proxy.
                gate_environment = {**native_env, "HIA_ORACLE_RUSTC": base["RUSTC"]}
            if script == "test_ndu_fixed_abi.py":
                # The frozen Rust oracle must use its historical Cargo profiles.
                # Current consumer build settings belong only to the current lane.
                removed_profiles = sorted(key for key in native_env
                                          if key.startswith("CARGO_PROFILE_"))
                gate_environment = {key: value for key, value in native_env.items()
                                    if key not in removed_profiles}
                run.summary["ndu_original_profile_environment"] = {
                    "removed_current_override_keys": removed_profiles,
                    "historical_profiles_overridden": False,
                }
            checked = run.stage(name, command, cwd=repo, env=gate_environment, depends=deps,
                                check=lambda _, p=report, key=count, n=name: qualification.matrix_formal_report(
                                    run, repo, p, n, key, Path(base["RUSTC"]), lock, positive_report)
                                    if complete_consumers else positive_report(p, key))
            checked_gates[name] = checked
            if name == "ndu_fixed-abi":
                # Retain the complete original 32-byte ABI gate. Its actual Rust
                # answer stream is the sole arithmetic oracle for both wire formats.
                convergence_report = output / "reports/ndu-fixed-convergence-abi.json"
                legacy_sha = sha(report) if checked["status"] == "passed" else "unavailable"
                run.stage("ndu-fixed-convergence-abi",
                          [sys.executable, repo / "hia/tests/test_ndu_fixed_convergence_abi.py",
                           "--library-dir", native, "--legacy-report", report,
                           "--legacy-report-sha256", legacy_sha, "--report", convergence_report],
                          cwd=repo, env=native_env, depends=(checked,),
                          check=lambda _, p=convergence_report: positive_report(p, "native_calls"))
        if complete_consumers:
            native_snapshot = run.stage("native-artifacts-before-consumers", depends=(build,),
                check=lambda _: custody.native_inventory(native))
            if native_snapshot["status"] == "passed":
                native_before = native_snapshot["result"]
        def claim(mode, environment):
            lease = target_provenance.Lease(
                repo, Path(run.summary["cargo_targets"][mode]), mode, base.get("RUSTC"), environment,
                output / "reports" / (mode + "-target-provenance.json"),
                native if mode == "native" else None)
            leases[mode] = lease
            return lease.acquire()
        if "default" in modes:
            claims["default"] = run.stage("default-target-origin", depends=(source, rust, bound, configured),
                                          check=lambda _: claim("default", base))
            complete_dependencies = (source, source_retained, obligations, rust, configured, claims["default"], *preparation_dependency)
            if complete_consumers:
                qualification.additional_default_packages(run, repo, config, base, complete_dependencies,
                    owner_command, junit_result, packages=qualification.supporting_packages(owners))
            owner_tests(run, repo, owners, False, config, base,
                        complete_dependencies, runtime_support)
        if "native" in modes:
            policy_report = output / "reports/policy-prepare.json"
            def policy_configuration(_):
                value = json.loads(policy_report.read_text())
                require(value.get("passed") is True, "policy preparation did not pass")
                require(set(value["environment"]) == {"RUSTC_WRAPPER", "CODEX_HIA_SIMILAR_POLICY_CONFIG"},
                        "unexpected policy environment")
                native_env.update(value["environment"])
                return {"report": str(policy_report), "actual_compiler_artifacts_qualified": False}
            prepare = run.stage("policy-prepare", [sys.executable, repo / "hia/prepare_unified_diff_policy.py",
                                "--repo", repo, "--rustc", base.get("RUSTC", "missing-rustc"),
                                "--config", output / "policy/config.json",
                                "--receipt-root", output / "policy/receipts", "--bind-input",
                                config, "--report", policy_report], cwd=repo, env=base,
                                depends=(source, rust, configured, *preparation_dependency), check=policy_configuration)
            native_gates = (checked_gates["current-admission"],)
            if "fd_transfer" in data["platform_components"]:
                native_gates += (checked_gates["fd-build-receipt"],)
            claims["native"] = run.stage("native-target-origin",
                depends=(source, rust, bound, build, *native_gates),
                check=lambda _: claim("native", native_env))
            # A real Cargo artifact event is necessary to admit both fresh and cached
            # similar arithmetic policy receipts; configuration alone is not evidence.
            policy_env = {**native_env, "CARGO_TARGET_DIR": run.summary["cargo_targets"]["native"]}
            # A new qualification has a new receipt root. Cargo may otherwise reuse
            # similar without invoking its wrapper, leaving no defining-crate receipt
            # for this run. Refresh only this crate in the owned native cache.
            refreshed = run.stage("policy-defining-crate-refresh",
                                  ["cargo", "clean", "--locked", "-p", "similar", "--target-dir",
                                   run.summary["cargo_targets"]["native"]],
                                  cwd=repo / "codex-rs", env=policy_env, depends=(build, prepare, claims["native"]))
            policy_build = run.stage("policy-consumer-build", ["cargo", "build", "--locked",
                                     "-p", "codex-apply-patch", "--lib", "--features",
                                     "codex-apply-patch/hia-native", "--message-format=json"],
                                     cwd=repo / "codex-rs", env=policy_env, depends=(refreshed,))
            def policy_admission(item):
                value = json.loads(Path(item["stdout"]).read_text())
                require(value.get("passed") is True and value.get("consumer_artifacts"),
                        "no admitted compiler artifact")
                return {"consumer_artifacts": len(value["consumer_artifacts"])}
            admitted = run.stage("policy-admission", [sys.executable, repo / "hia/similar_policy.py",
                                 "--verify-cargo-log", output / "logs/policy-consumer-build.stdout"],
                                 cwd=repo, env=policy_env, depends=(policy_build,), check=policy_admission)
            # Owners are separate invocations so a broken crate cannot hide the other
            # results or turn a zero-test crate into a successful aggregate count.
            for owner in owners:
                deps = (source, source_retained, obligations, rust, build, configured, claims["native"])
                env = native_env if prepare["status"] == "passed" else {**base,
                      "CODEX_HIA_NATIVE_LIB_DIR": str(native)}
                if "unified_diff" in owner["modules"]:
                    deps += (admitted,)
                owner_tests(run, repo, [owner], True, config, env, deps, runtime_support)
            if complete_consumers:
                deps = (source, source_retained, obligations, rust, build, configured,
                        claims["native"], admitted)
                env = native_env if prepare["status"] == "passed" else {**base,
                      "CODEX_HIA_NATIVE_LIB_DIR": str(native)}
                qualification.additional_native_packages(run, repo, config, env, deps,
                    owner_command, junit_result,
                    packages=qualification.supporting_native_packages(owners))
        def unchanged(_):
            require(sha(Path(__file__)) == run.summary["driver"]["sha256"],
                    "validation driver changed during execution")
            require(source_state(repo) == source.get("result"), "source identity changed during validation")
            require(manifest(repo) == data, "HIA source/owner manifest changed during validation")
            require(validation_matrix.identity(repo, data, source["result"]) == bound.get("result"),
                    "frozen source bytes changed during validation")
            require(source_state(hepta) == compiler.get("result"), "compiler source changed during validation")
            for path, expected in run.summary["external_configuration_hashes"].items():
                require(sha(Path(path)) == expected, "external nextest configuration changed: " + path)
            for path, expected in run.summary["external_artifact_hashes"].items():
                require(sha(Path(path)) == expected, "external runtime fixture changed: " + path)
            return {"unchanged": True}
        postcheck = run.stage("inputs-unchanged", check=unchanged)
        if complete_consumers:
            final_custody = run.stage("current-source-native-and-retained-ELFs-final",
                check=lambda _: custody.finish(run, repo, source_retained, native_before))
        for mode in modes:
            run.stage(mode + "-target-provenance", depends=(claims[mode], postcheck),
                      check=lambda item, selected=mode: leases[selected].finish(all(
                          row["status"] == "passed" for row in run.summary["stages"] if row is not item)))
        if complete_consumers:
            transported = run.stage(transport.STAGE, check=lambda _: transport.freeze(run))
        run.stage("plan-coverage", check=lambda _: validation_matrix.coverage(
            run.summary, run.summary["plan"], finishing=True))
    except Exception as error:
        run.summary["stages"].append({"name": "orchestration", "status": "failed",
                                      "error": f"{type(error).__name__}: {error}"})
    finally:
        if complete_consumers and final_custody is None:
            run.stage("current-source-native-and-retained-ELFs-final",
                check=lambda _: custody.finish(run, repo, source_retained, native_before))
        if complete_consumers and transported is None:
            run.stage(transport.STAGE, check=lambda _: transport.freeze(run))
        for lease in leases.values():
            lease.abort("validation did not complete its target provenance stage")
        run.save()
    return run.finish()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path, help="new directory outside both checkouts")
    action.add_argument("--list-oracles", action="store_true",
                        help="print immutable Git oracle inputs for explicit setup; never fetch")
    parser.add_argument("--hepta-root", type=Path, default=os.environ.get("HIA_SOURCE"))
    parser.add_argument("--rustc", type=Path, help="actual rustc binary; default: rustup which rustc")
    parser.add_argument("--native-source-producer", type=Path,
                        help="explicit pinned native producer selection; forwarded without fallback")
    parser.add_argument("--native-source-layout", type=Path,
                        help="explicit HIA source-package layout; requires producer and ELF naming")
    parser.add_argument("--native-source-preparation", type=Path,
                        help="fresh official cold/bootstrap preparation directory; capture for matrix replay")
    parser.add_argument("--native-archive", type=Path,
                        help="explicit HIA archive selection; independent of source producer")
    parser.add_argument("--native-elf-naming", type=Path,
                        help="explicit HIA ELF naming selection; independent of source producer and archive")
    parser.add_argument("--native-elf-shared", type=Path,
                        help="explicit HIA shared linker; independent of producer, archive and naming")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--consumer-mode", choices=("all", "default", "native"), default=None,
                       help="complete consumer mode; common source/build/ABI gates always run")
    modes.add_argument("--feature-mode", choices=("both", "default", "native"),
                       help="compatible owner mode selection; both runs complete default/native consumers")
    parser.add_argument("--default-target-dir", type=Path, help="external reusable default Cargo cache")
    parser.add_argument("--native-target-dir", type=Path, help="separate external native Cargo cache")
    parser.add_argument("--operations-original-workspace", type=Path,
                        help="prepared historical operations oracle checkout; no current lock substitution")
    parser.add_argument("--ndu-original-workspace", type=Path,
                        help="prepared historical NDU oracle checkout; no current lock substitution")
    args = parser.parse_args()
    if args.feature_mode is not None:
        args.consumer_mode = "all" if args.feature_mode == "both" else args.feature_mode
    elif args.consumer_mode is None:
        args.consumer_mode = "all"
    repo = args.repo.resolve(strict=True)
    if args.list_oracles:
        print(json.dumps(git_oracles(repo), indent=2))
        return 0
    output = args.output.resolve()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        parser.error("this native gate currently requires Linux x86-64")
    if output.is_relative_to(repo):
        parser.error("--output must be outside the source checkout")
    hepta = args.hepta_root.resolve(strict=True) if args.hepta_root else None
    original = args.operations_original_workspace.resolve(strict=True) if args.operations_original_workspace else None
    ndu_original = args.ndu_original_workspace.resolve(strict=True) if args.ndu_original_workspace else None
    originals = [path for path in (original, ndu_original) if path is not None]
    for path in originals:
        if path.is_relative_to(repo) or repo.is_relative_to(path) or output.is_relative_to(path):
            parser.error("the original oracle workspace must be separate from the current checkout and output")
    if hepta and output.is_relative_to(hepta):
        parser.error("--output must be outside the Hepta checkout")
    preparation = args.native_source_preparation.resolve(strict=True) if args.native_source_preparation else None
    if args.native_source_layout and (not args.native_source_producer or not args.native_elf_naming):
        parser.error("native source layout requires explicit source producer and ELF naming selections")
    if preparation and (not args.native_source_producer or output.is_relative_to(preparation)):
        parser.error("source preparation requires an explicit producer and a separate output")
    targets = {mode: (getattr(args, mode + "_target_dir") or output / "cargo" / mode).resolve()
               for mode in ("default", "native")}
    for target in targets.values():
        if target.is_relative_to(repo) or (hepta and target.is_relative_to(hepta)):
            parser.error("Cargo target directories must be outside both source checkouts")
        if any(target.is_relative_to(path) for path in originals):
            parser.error("Cargo target directories must be outside the original oracle workspace")
        if preparation and target.is_relative_to(preparation):
            parser.error("Cargo targets must be outside prepared source evidence")
    if any(targets[a].is_relative_to(targets[b])
           for a, b in (("default", "native"), ("native", "default"))):
        parser.error("default and native Cargo target directories must be separate")
    try:
        output.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error("--output already exists; preserve prior attempts and choose a new directory")
    producer = args.native_source_producer.resolve(strict=True) if args.native_source_producer else None
    archive = args.native_archive.resolve(strict=True) if args.native_archive else None
    naming = args.native_elf_naming.resolve(strict=True) if args.native_elf_naming else None
    shared = args.native_elf_shared.resolve(strict=True) if args.native_elf_shared else None
    layout = args.native_source_layout.resolve(strict=True) if args.native_source_layout else None
    return validate(repo, output, hepta, args.rustc, targets=targets,
                    original_workspace=original, ndu_original_workspace=ndu_original,
                    native_source_producer=producer, native_archive=archive, consumer_mode=args.consumer_mode,
                    native_elf_naming=naming, native_source_preparation=preparation, native_elf_shared=shared,
                    complete_consumers=True, native_source_layout=layout)


if __name__ == "__main__":
    raise SystemExit(main())
