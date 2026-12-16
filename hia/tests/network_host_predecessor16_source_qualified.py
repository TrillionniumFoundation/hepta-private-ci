"""Admit one explicitly approved, newly source-qualified native16 package.

The original frozen-inode reader remains a separate, unchanged domain. This
reader never compiles, executes, creates evidence or retries that old domain.
"""

import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil

from network_host_predecessor16 import externs
from network_host_predecessor16 import link_file_shape
from network_host_predecessor16 import options
from network_host_predecessor16 import tree_identity
from source_qualified_predecessor16_evidence import FROZEN_READER_SHA
from source_qualified_predecessor16_evidence import MODULES
from source_qualified_predecessor16_evidence import RUSTC_SHA
from source_qualified_predecessor16_evidence import SOURCES
from source_qualified_predecessor16_evidence import WORKFLOW_RUNNER_SHA
from source_qualified_predecessor16_evidence import digest
from source_qualified_predecessor16_evidence import git_object
from source_qualified_predecessor16_evidence import json_record
from source_qualified_predecessor16_evidence import recheck
from source_qualified_predecessor16_evidence import regular
from source_qualified_predecessor16_evidence import require
from source_qualified_predecessor16_evidence import tree_files


DEPENDENCIES = ("serde", "serde_json", "anyhow", "multimap", "codex_utils_absolute_path")
PROFILE = Path(__file__).with_suffix(".json")
WORKFLOW_BODIES = Path(__file__).with_name("network_host_predecessor16_source_qualified_workflows.json")
WORKFLOW_BODIES_SHA = "5fd37346d5664b59d483016b8ed59d613d022af8c1be0715cd614e285b1b3e23"
PREFLIGHT_SHA = "eeab2212b5bffdf495622e91f84c187fbc7372857893b23b0e066b522c84f236"
ENVIRONMENT_SHA = "b4dbeedfbece2a6388bdfad467950c1ef8b38e561ef66d65b5a2a2c59cdcae51"
LAUNCHER_SHA = "beae573595cbeccd3627a2de4c4958651fb89c26c9c8e6a90ce36717f2ff28c8"
PLATFORM_TOOLS = ("cargo", "cc", "ld", "ar", "nm", "objcopy", "ldd", "bash", "sh")
PLATFORM_SELECTION_ENV = (
    "LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT", "LD_ORIGIN_PATH", "LD_ASSUME_KERNEL",
    "LD_HWCAP_MASK", "LD_BIND_NOW", "GLIBC_TUNABLES", "LIBRARY_PATH", "COMPILER_PATH",
    "GCC_EXEC_PREFIX", "CC", "CXX", "AR", "CFLAGS", "CPPFLAGS", "CXXFLAGS", "LDFLAGS",
    "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CARGO_BUILD_TARGET", "RUSTC_LINKER",
)


def platform_environment_selection(environment):
    """Capture only inputs that select compiler, linker or loader behavior."""
    names = set(PLATFORM_SELECTION_ENV)
    names.update(name for name in environment
                 if re.fullmatch(r"CARGO_TARGET_[A-Z0-9_]+_(?:LINKER|RUSTFLAGS|RUNNER)", name))
    return {name: environment.get(name) for name in sorted(names)}


def consumer_platform_inputs(platform, rustc_argument, cargo_argument, environment):
    """Resolve this caller's actual tools before it can execute a subprocess."""
    selection = platform_environment_selection(environment)
    require(selection == platform["selection_environment"],
            "consumer compiler/linker/loader selection environment differs")
    require(set(platform["tools"]) == set(PLATFORM_TOOLS), "platform tool inventory differs")
    path = environment.get("PATH", os.defpath)
    compiler = shutil.which(os.fspath(rustc_argument), path=path)
    require(compiler is not None and str(Path(compiler).resolve(strict=True)) == platform["rustc"],
            "consumer compiler path differs before process execution")
    compiler_record = regular(Path(compiler).resolve(strict=True))
    require(compiler_record["sha256"] == platform["rustc_sha256"] == RUSTC_SHA,
            "consumer compiler bytes differ before process execution")
    selected = {}
    for name in PLATFORM_TOOLS:
        value = shutil.which(os.fspath(cargo_argument) if name == "cargo" else name, path=path)
        require(value is not None, "consumer platform tool is absent: " + name)
        selected[name] = regular(Path(value).resolve(strict=True))
        require(selected[name] == platform["tools"][name],
                "consumer selected another platform tool: " + name)
    return {"rustc": compiler_record, "tools": selected, "environment": selection}


def unique(rows, description):
    rows = list(rows)
    require(len(rows) == 1, "expected one " + description)
    return rows[0]


def member_name(value):
    path = PurePosixPath(value)
    require(path.parts and not path.is_absolute() and path.as_posix() == value
            and path.parts[0] == "files" and ".." not in path.parts and "\0" not in value,
            "invalid independent package member")
    return value


def complete_marker(text, marker):
    values = [json.loads(line[len(marker):]) for line in text.splitlines() if line.startswith(marker)]
    result = unique(values, "original completion record " + marker)
    require(result.get("passed") is True, "original completion did not pass")
    return result


def workflow_source_binding(capture, publication):
    require((capture["root"], capture["commit"], capture["tree"])
            == (publication["root"], publication["revision"], publication["tree"]), "workflow publication identity differs")
    indexed = {row["path"]: row for row in capture["files"]}
    expected = {row["relative_path"]: row for row in publication["files"]}
    require(len(indexed) == len(capture["files"]) and set(indexed) == set(expected), "workflow source inventory is incomplete")
    for path, row in expected.items():
        require(indexed[path]["mode"] == row["git_mode"] and all(indexed[path][key] == row[key]
                for key in ("git_blob", "bytes", "sha256", "device", "inode", "mtime_ns", "ctime_ns")),
                "workflow source bytes or captured physical identity differ: " + path)


def inspect_package(bundle, manifest):
    """Check a candidate's complete structure; public admission also requires approved digests."""
    bundle = Path(bundle)
    require(bundle.resolve(strict=True) == bundle and bundle.is_dir(), "noncanonical package root")
    require(manifest["schema"] == "codex.hia.source-qualified-owner16-link-package.v1",
            "wrong source-qualified package schema")
    by_source, by_member, protected = {}, {}, []
    for row in manifest["files"]:
        name = member_name(row["member"])
        source = Path(row["source"])
        require(source.is_absolute() and str(source) == row["source"] and ".." not in source.parts,
                "noncanonical original source name")
        require(row["source"] not in by_source and name not in by_member, "duplicate package mapping")
        actual = regular(bundle / name, independent=True)
        require(row["mode"] in (0o644, 0o755) and actual["mode"] == row["mode"]
                and actual["bytes"] == row["bytes"] and actual["sha256"] == row["sha256"],
                "independent package bytes or mode differ: " + name)
        by_source[row["source"]] = bundle / name
        by_member[name] = row
        protected.append(actual)
    inventory = tree_files(bundle / "files", independent=True)
    require({"files/" + row["relative_path"] for row in inventory["files"]} == set(by_member)
            and inventory["directories"] == manifest["directories"], "complete package inventory differs")
    require(len(by_source) == manifest["files_count"]
            and sum(row["bytes"] for row in manifest["files"]) == manifest["bytes"], "package extent differs")

    def mapped(path, expected=None, extent=None):
        require(str(path) in by_source, "required input absent from package: " + str(path))
        result = by_source[str(path)]
        row = by_member[str(result.relative_to(bundle))]
        require((expected is None or row["sha256"] == expected) and (extent is None or row["bytes"] == extent),
                "package evidence cross-reference differs")
        return result

    def decoded(path, expected=None):
        return json.loads(mapped(path, expected).read_bytes())

    publications = {}
    for role, expected in SOURCES.items():
        snapshot = decoded(manifest["source_snapshots"][role])
        require((snapshot["revision"], snapshot["tree"]) == expected and snapshot["role"] == role,
                "source-qualified publication tuple differs")
        commit = bytes.fromhex(snapshot["raw_commit_hex"])
        require(git_object("commit", commit) == expected[0]
                and commit.splitlines()[0] == ("tree " + expected[1]).encode(), "complete publication commit differs")
        entries = [{"path": row["relative_path"], "mode": row["git_mode"], "object": row["git_blob"]}
                   for row in snapshot["files"]]
        tree, index = tree_identity(entries)
        require(tree == expected[1] and len(index) == len(snapshot["files"]), "partial or mixed source tree")
        for row in snapshot["files"]:
            original = str(Path(snapshot["root"]) / row["relative_path"])
            require(original == row["path"], "source snapshot path differs")
            data = mapped(original, row["sha256"], row["bytes"]).read_bytes()
            require(git_object("blob", data) == row["git_blob"], "copied source blob differs from exact publication")
            member = by_member[str(mapped(original).relative_to(bundle))]
            require(member["mode"] == (0o755 if row["git_mode"] == "100755" else 0o644), "copied source mode differs from Git tree")
            if row["git_mode"] == "120000":
                require(data.decode() == row["symlink_text"] == member["git_symlink_text_materialized"],
                        "materialized Git symlink text differs")
        publications[role] = snapshot

    recipe_record, recipes = json_record(WORKFLOW_BODIES.resolve(strict=True))
    require(recipe_record["sha256"] == WORKFLOW_BODIES_SHA
            and recipes["schema"] == "codex.hia.published-predecessor-original-workflow-bodies.v1",
            "frozen original workflow script inventory differs")
    protected.append(recipe_record)
    provision = manifest["provision_evidence"]
    preflight = decoded(provision["preflight"], PREFLIGHT_SHA)
    mapped(provision["environment"], ENVIRONMENT_SHA)
    mapped(provision["launcher"], LAUNCHER_SHA)
    require(preflight["passed"] is True and preflight["host_namespace_and_tmp_unchanged"] is True
            and preflight["qualified_launcher_sha256"] == LAUNCHER_SHA
            and preflight["rustc_sha256"] == RUSTC_SHA, "actual provisioning evidence differs")
    workflows = {}
    for role, count in (("native15", 39), ("native16", 41)):
        workflow_root = Path(manifest["workflow_roots"][role])
        result = decoded(workflow_root / "RESULT.json")
        require(result["schema"] == "codex.hia.published-owner-original-workflow.v1"
                and result["passed"] is True and result["profile"] == role
                and result["executed_original_validation_blocks"] == count
                and result["runner_sha256"] == WORKFLOW_RUNNER_SHA and result["runner_unchanged"] is True
                and result["original_budget_seconds"] == 3600 and result["elapsed_seconds"] <= 3600
                and result["actual_ci_claimed"] is False, "original workflow is not completely qualified")
        require((result["source"]["commit"], result["source"]["tree"]) == SOURCES[role]
                and all(result[key] is True for key in ("source_bytes_and_identity_unchanged", "original_scripts_unchanged",
                    "original_workflow_unchanged", "host_namespace_and_tmp_unchanged")), "workflow source custody differs")
        source_before = decoded(workflow_root / "SOURCE_BEFORE.json")
        require(source_before == decoded(workflow_root / "SOURCE_AFTER.json"),
                "workflow terminal source read differs")
        workflow_source_binding(source_before["codex"], publications[role])
        workflow_source_binding(source_before["Hepta"], publications["compiler"])
        recipe = recipes["workflows"][role]
        source_workflow = mapped(Path(publications[role]["root"]) / ".github/workflows/codex-hia-native.yml")
        workflow_bytes = source_workflow.read_bytes()
        require(git_object("blob", workflow_bytes) == recipe["workflow_git_blob"]
                and digest(workflow_bytes) == recipe["workflow_sha256"] and len(workflow_bytes) == recipe["workflow_bytes"],
                "original complete workflow source differs")
        expected_steps = recipe["steps"]
        require(len(result["steps"]) == len(expected_steps)
                and [row["index"] for row in result["steps"]] == list(range(len(expected_steps))), "workflow index set differs")
        expected_script_paths = {str(workflow_root / "scripts" / f"{index:03d}.sh")
                                 for index, row in enumerate(expected_steps) if "run" in row}
        require({path for path in by_source if Path(path).is_relative_to(workflow_root / "scripts")} == expected_script_paths,
                "complete original script inventory differs")
        for index, expected_step in enumerate(expected_steps):
            actual_step = result["steps"][index]
            require(actual_step["name"] == expected_step["name"] and actual_step["condition"] == expected_step.get("if"),
                    "original workflow step name or condition changed")
            if "run" in expected_step:
                script_bytes = mapped(workflow_root / "scripts" / f"{index:03d}.sh").read_bytes()
                require(script_bytes == expected_step["run"].encode(), "original complete shell body changed")
                if index in (2, 3):
                    require(actual_step["kind"] == "preprovisioned-system-or-toolchain"
                            and actual_step["proof_sha256"] == PREFLIGHT_SHA, "provisioning step was mislabeled as a test")
                else:
                    require(actual_step["kind"] == "original-shell" and actual_step["original_script_sha256"] == digest(script_bytes),
                            "original validation step was omitted or relabeled")
            else:
                expected_kind = "local-evidence-no-ci-upload" if "upload-artifact" in expected_step["uses"] else "preprovisioned-action"
                require(actual_step["kind"] == expected_kind, "original action evidence kind differs")
        plan = decoded(workflow_root / "PLAN.json")
        require(plan["workflow_sha256"] == recipe["workflow_sha256"] and plan["validation_blocks"] == count
                and plan["original_shell_blocks"] == count + 2 and plan["preprovisioned_steps_zero_based"] == [2, 3]
                and plan["preflight_sha256"] == PREFLIGHT_SHA and plan["environment_sha256"] == ENVIRONMENT_SHA
                and plan["launcher_sha256"] == LAUNCHER_SHA and plan["runner"]["sha256"] == WORKFLOW_RUNNER_SHA,
                "original workflow orchestration inputs differ")
        mapped(plan["runner"]["path"], plan["runner"]["sha256"], plan["runner"]["bytes"])
        executed = 0
        for step in result["steps"]:
            require(step["outcome"] == "success", "original workflow member did not pass")
            if step["kind"] != "original-shell":
                continue
            executed += 1
            require(step["returncode"] == 0 and step["script_unchanged"] is True and step["timeout_cleanup"] is None,
                    "original shell timeout or failure")
            namespace = step["namespace"]
            require(namespace["uid"] == namespace["euid"] == namespace["gid"] == 1000
                    and namespace["user_namespace_unchanged"] is True and namespace["private_mount_namespace"] is True
                    and int(namespace["cap_eff"], 16) == int(namespace["cap_prm"], 16) == int(namespace["cap_amb"], 16) == 0
                    and namespace["temporary_filesystem"] == "private tmpfs"
                    and namespace["temporary_capacity_bytes"] == 16 * 1024 ** 3
                    and namespace["persistent_disk_or_reboot_qualification"] is False,
                    "original workflow execution privilege or namespace differs")
            mapped(workflow_root / "scripts" / f"{step['index']:03d}.sh", step["original_script_sha256"])
            for stream in ("stdout", "stderr"):
                row = step["logs"][stream]
                mapped(row["path"], row["sha256"], row["bytes"])
        require(executed == count, "original workflow case selection differs")
        workflows[role] = result

    builds = {}
    for role, count in (("native15", 15), ("native16", 16)):
        root = Path(manifest["native_roots"][role])
        source = Path(publications[role]["root"])
        build = decoded(root / "build.json")
        require(build["status"] == "built" and build["build_mode"] == "native-selfhost"
                and build["compiler_fixed_point"] is True and tuple(build["modules"]) == MODULES[:count]
                and tuple(build["toolchain"]["modules"]) == MODULES[:count]
                and build["toolchain"]["revision"] == SOURCES["compiler"][0], "wrong predecessor native profile")
        members = [row for row in manifest["files"] if Path(row["source"]).is_relative_to(root)]
        require(len(members) == (204 if role == "native15" else 216), "incomplete original native construction")
        for field, relative in (("toolchain_lock_sha256", "hia/toolchain.json"), ("build_driver_sha256", "hia/build.py"),
                                ("cargo_helper_sha256", "hia/cargo_build.rs")):
            mapped(source / relative, build[field])
        seed = build["bootstrap_seed"]
        require(seed["ok"] is True and seed["seed_only"] is True and seed["output"] == str(root / "bootstrap/B0.so"),
                "missing real bootstrap seed")
        mapped(seed["output"], seed["artifact_sha256"], seed["artifact_bytes"])
        compiler_source = Path(publications["compiler"]["root"]) / "examples/hia_bootstrap/selfhost.hepta"
        mapped(compiler_source, seed["source_sha256"])
        prior = seed["artifact_sha256"]
        require(len(build["bootstrap_generations"]) == 3, "missing native compiler generation")
        for index, generation in enumerate(build["bootstrap_generations"], 1):
            require(generation["case"] == f"B{index}" and generation["status"] == "returned"
                    and generation["abi_status"] == 0 and generation["source_unchanged"] is True
                    and not generation["forbidden_compiler_modules_loaded"]
                    and generation["format"] == ("seed-shared" if index == 1 else "flat-x86-64")
                    and generation["artifact_sha256"] == prior
                    and generation["produced_sha256"] == build["compiler_sha256"]
                    and generation["produced_image"] == str(root / f"bootstrap/B{index}.image.bin")
                    and generation["input_sha256"] == generation["source_sha256"] == seed["source_sha256"],
                    "native compiler chain or fixed point differs")
            mapped(generation["produced_image"], generation["produced_sha256"], generation["produced_bytes"])
            mapped(root / f"bootstrap/B{index}.input.bin", generation["input_sha256"], generation["input_bytes"])
            prior = generation["produced_sha256"]
        for name, module in build["modules"].items():
            mapped(source / "hia" / (name + ".hepta"), module["source_sha256"])
            compilation, link = module["compilation"], module["codex_link_abi"]
            require(compilation["status"] == "returned" and compilation["abi_status"] == 0
                    and compilation["source_unchanged"] is True and not compilation["forbidden_compiler_modules_loaded"]
                    and compilation["format"] == "flat-x86-64" and compilation["artifact_sha256"] == build["compiler_sha256"]
                    and compilation["produced_image"] == str(root / (name + ".o")), "module did not use exact B3")
            mapped(compilation["produced_image"], compilation["produced_sha256"], compilation["produced_bytes"])
            require(link["symbol"] == "codex_hia_" + name and not link["undefined_symbols"], "module entry/import shape differs")
            for field in ("archive", "object", "library"):
                mapped(root / link[field], link[field + "_sha256"])
            mapped(root / (name + ".so"), module["library_sha256"], module["library_bytes"])
        builds[role] = build

    public_reports = {}
    for role in ("native15", "native16"):
        public = decoded(manifest["public_reports"][role])
        require(public["passed"] is True, "public owner gate did not pass")
        source = Path(publications[role]["root"])
        for name, expected in public["source_sha256"].items():
            mapped(source / name, expected)
        for name, expected in public["native_inputs"].items():
            mapped(Path(manifest["native_roots"][role]) / name, expected)
        for command in public["commands"]:
            require(command["returncode"] == 0 and command.get("timed_out", False) is False,
                    "public owner command failed or timed out")
            for stream in ("stdout", "stderr"):
                row = command[stream]
                mapped(row["path"], row["sha256"], row["bytes"])
        public_reports[role] = public
    public = public_reports["native16"]
    require(len(public["source_sha256"]) == 54 and public["three_baseline_performance_required"] is True
            and public["three_baseline_performance_executed"] is True and public["performance_qualification"] is False
            and set(public["performance"]) == {"original", "native15", "native16"}, "three public owner baselines are incomplete")
    production = decoded(manifest["three_baseline_result"])
    require(production["schema"] == "codex.hia.fresh-owner16-required-three-baseline.v1"
            and production["passed"] is True and production["inputs_unchanged"] is True
            and production["original_workflow_blocks"] == {"native15": 39, "native16": 41}
            and production["original_budget_seconds"] == 3600 and production["elapsed_seconds"] <= 3600
            and production["public_report"]["path"] == manifest["public_reports"]["native16"],
            "fresh owner16 production receipt differs")
    mapped(production["public_report"]["path"], production["public_report"]["sha256"], production["public_report"]["bytes"])
    production_root = Path(manifest["three_baseline_result"]).parent
    require(decoded(production_root / "SOURCE_BEFORE.json") == publications
            and decoded(production_root / "SOURCE_AFTER.json") == publications,
            "complete required-baseline source snapshots differ")
    invocation = decoded(production_root / "INVOCATION.json")
    required_rustc = Path(decoded(manifest["platform_inventory"])["rustc"])
    expected_public_command = ["/usr/bin/python3", "-B", str(Path(publications["native16"]["root"]) / "hia/tests/test_native_command_dispatch.py"),
                               "--library-dir", manifest["native_roots"]["native16"], "--rustc", str(required_rustc),
                               "--cargo", str(required_rustc.with_name("cargo")), "--target-dir", manifest["native16_target"],
                               "--predecessor-manifest", manifest["fresh15_descriptor"], "--require-predecessor",
                               "--report", manifest["public_reports"]["native16"]]
    require(invocation["command"] == expected_public_command and invocation["returncode"] == 0
            and invocation["timeout_cleanup"] is None, "required-baseline invocation differs")
    namespace = invocation["namespace"]
    require(namespace["uid"] == namespace["euid"] == namespace["gid"] == 1000
            and namespace["groups"] == preflight["groups"]
            and namespace["user_namespace_unchanged"] is True and namespace["private_mount_namespace"] is True
            and int(namespace["cap_eff"], 16) == int(namespace["cap_prm"], 16) == int(namespace["cap_amb"], 16) == 0
            and namespace["temporary_filesystem"] == "private tmpfs"
            and namespace["temporary_capacity_bytes"] == 16 * 1024 ** 3
            and namespace["persistent_disk_or_reboot_qualification"] is False,
            "required-baseline execution environment differs")
    for stream in ("stdout", "stderr"):
        row = invocation[stream]
        mapped(row["path"], row["sha256"], row["bytes"])
    descriptor = decoded(manifest["fresh15_descriptor"])
    require(descriptor["schema"] == "codex.hia.source-qualified-owner15-for-unchanged-owner16.v1"
            and descriptor["published_revision"] == SOURCES["native15"][0]
            and descriptor["public_report"] == manifest["public_reports"]["native15"], "fresh15 capture tuple differs")
    mapped(descriptor["source_manifest"], descriptor["source_manifest_sha256"])
    mapped(descriptor["public_report"], descriptor["public_report_sha256"])
    require(public["predecessor"]["status"] == "validated_frozen_source_only_artifacts"
            and public["predecessor"]["descriptor"] == manifest["fresh15_descriptor"], "old prelinked predecessor was used")
    for name, expected in public["predecessor_inputs"].items():
        mapped(name, expected)
    for label, result in public["performance"].items():
        require(result["compiled_now"] is True and result["executed_now"] is True and result["skipped"] == 0
                and result["build_method"] == "current_rustc_compile" and len(result["rows"]) == 16,
                "prior performance executable or result was reused")
        call = unique((row for row in public["commands"] if row["label"] == "run-performance-" + label), "baseline execution")
        completion = complete_marker(mapped(call["stdout"]["path"]).read_text(), "command_dispatch_performance=")
        require(all(result[key] == value for key, value in completion.items()) and completion["label"] == label,
                "performance report differs from actual completion stream")
        mapped(call["command"][0], result["binary_sha256"])
    expected_rows = [[row[key] for key in ("case", "iterations", "checksum", "rules", "paths", "command_bytes")]
                     for row in public["performance"]["original"]["rows"]]
    require(all([[row[key] for key in ("case", "iterations", "checksum", "rules", "paths", "command_bytes")]
                  for row in result["rows"]] == expected_rows for result in public["performance"].values()),
            "original three-baseline workloads differ")
    for kind in ("public", "effects", "allocations", "failures"):
        call = unique((row for row in public["commands"] if row["label"] == "run-" + kind), "public execution")
        completion = complete_marker(mapped(call["stdout"]["path"]).read_text(), "command_dispatch_" + kind + "=")
        require(all(public[kind][key] == value for key, value in completion.items()), "public report differs from raw stream")
        mapped(call["command"][0], public[kind]["binary_sha256"])
    prior_public = public_reports["native15"]
    prior_build = prior_public["builds"]["native"]
    prior_captures = {kind: decoded(row["path"], row["sha256"])
                      for kind, row in prior_build["compiler_captures"].items()}
    require(set(prior_captures) == {"lib", "bin"}
            and 'feature="hia-native"' in prior_captures["lib"]["argv"], "native15 exact captures differ")
    prior_call = unique((row for row in prior_public["commands"] if row["label"] == "build-native"), "native15 Cargo build")
    prior_cargo = [json.loads(line) for line in mapped(prior_call["stdout"]["path"]).read_text().splitlines() if line]
    require(unique((row for row in prior_cargo if row.get("reason") == "build-finished"), "native15 Cargo completion")["success"] is True,
            "native15 Cargo completion differs")
    prior_units = [row for row in prior_cargo if row.get("reason") == "compiler-artifact"]
    require(prior_units == manifest["native15_cargo_units"], "native15 complete Cargo units differ")
    for unit in prior_units:
        for name in unit["filenames"]:
            mapped(name)
    prior_lib, prior_bin = externs(prior_captures["lib"]), externs(prior_captures["bin"])
    require(prior_bin["codex_execpolicy"] == prior_build["dependencies"]["codex_execpolicy"]["path"],
            "native15 did not consume captured owner")
    mapped(prior_build["rlib"], prior_build["rlib_sha256"])
    mapped(prior_build["binary"], prior_build["binary_sha256"])
    for name in DEPENDENCIES:
        unique((unit for unit in prior_units if unit["target"]["name"] == name
                and prior_lib[name] in unit["filenames"] and prior_bin[name] in unit["filenames"]), "native15 dependency " + name)
        mapped(prior_lib[name])
        mapped(prior_bin[name])
    for kind in ("public", "allocations", "failures"):
        call = unique((row for row in prior_public["commands"] if row["label"] == "run-" + kind), "native15 public execution")
        completion = complete_marker(mapped(call["stdout"]["path"]).read_text(), "allowed_prefixes_" + kind + "=")
        require(all(prior_public[kind][key] == value for key, value in completion.items()), "native15 completion differs")
        mapped(call["command"][0], prior_public[kind]["binary_sha256"])

    platform = decoded(manifest["platform_inventory"])
    rustc = Path(platform["rustc"])
    require(platform["schema"] == "codex.hia.source-qualified-owner16-platform.v1"
            and platform["rustc_sha256"] == RUSTC_SHA and public["rustc"] == public_reports["native15"]["rustc"] == platform["rustc_verbose"],
            "full compiler identity differs")
    toolchain = Path(platform["sysroot"])
    require(rustc == toolchain / "bin/rustc", "compiler is outside admitted sysroot")
    actual_sysroot = tree_files(toolchain)
    require(actual_sysroot == platform["sysroot_inventory"], "full compiler/sysroot bytes or custody differ")
    protected.extend(actual_sysroot["files"])
    recheck(platform["external_files"])
    protected.extend(platform["external_files"])
    require(regular(rustc)["sha256"] == RUSTC_SHA, "compiler executable differs")
    require(all(row["compiler"] == str(rustc) for row in prior_captures.values()), "native15 exact compiler path differs")
    dynamic_names = set()
    require(len(set(manifest["link_input_paths"])) == len(manifest["link_input_paths"]), "duplicate link input")
    for name in manifest["link_input_paths"]:
        dynamic_names.update(link_file_shape(mapped(name), bundle, toolchain))
    require(dynamic_names <= set(platform["resolved_dynamic_names"]), "undeclared platform dynamic library")

    build = public["builds"]["native"]
    captures = {kind: decoded(row["path"], row["sha256"]) for kind, row in build["compiler_captures"].items()}
    require(set(captures) == {"lib", "bin"} and all(row["compiler"] == str(rustc) for row in captures.values())
            and 'feature="hia-native"' in captures["lib"]["argv"], "exact lib/bin compiler capture differs")
    call = unique((row for row in public["commands"] if row["label"] == "build-native"), "native Cargo build")
    expected_cargo = [str(rustc.with_name("cargo")), "build", "--locked", "-p", "codex-execpolicy", "--bin", "codex-execpolicy",
                      "--target-dir", manifest["native16_target"], "--message-format=json", "--features", "hia-native"]
    require(call["command"] == expected_cargo, "original native Cargo argv differs")
    cargo = [json.loads(line) for line in mapped(call["stdout"]["path"]).read_text().splitlines() if line]
    require(unique((row for row in cargo if row.get("reason") == "build-finished"), "Cargo completion")["success"] is True,
            "native Cargo did not complete")
    units = [row for row in cargo if row.get("reason") == "compiler-artifact"]
    scripts = [{key: row[key] for key in ("package_id", "linked_libs", "linked_paths")}
               for row in cargo if row.get("reason") == "build-script-executed"]
    require(units == manifest["cargo_units"] and len(units) == 234
            and scripts == manifest["build_script_linkage"] and len(scripts) == 35, "complete Cargo closure differs")
    for unit in units:
        for name in unit["filenames"]:
            mapped(name)
    lib, binary = externs(captures["lib"]), externs(captures["bin"])
    for extern in (lib, binary):
        for name in extern.values():
            require(any(name in unit["filenames"] for unit in units), "captured extern is not a Cargo unit")
            mapped(name)
    require(set(build["dependencies"]) == {"codex_execpolicy", *DEPENDENCIES}, "direct dependency inventory differs")
    owner = build["dependencies"]["codex_execpolicy"]
    owner_unit = unique((unit for unit in units if unit["target"]["name"] == "codex_execpolicy"
                         and owner["path"] in unit["filenames"]), "owner unit")
    require("hia-native" in owner_unit["features"] and binary["codex_execpolicy"] == owner["path"]
            and owner["sha256"] == build["rlib_sha256"], "actual native owner linkage differs")
    mapped(owner["path"], owner["sha256"])
    owner_copy = mapped(build["rlib"], build["rlib_sha256"])
    mapped(build["binary"], build["binary_sha256"])
    dependencies = {}
    for name in DEPENDENCIES:
        unit = unique((unit for unit in units if unit["target"]["name"] == name
                       and lib[name] in unit["filenames"] and binary[name] in unit["filenames"]), "dependency " + name)
        recorded = build["runtime_units"][name]
        require(all(unit[key] == recorded[key] for key in ("package_id", "features", "profile", "filenames"))
                and build["dependencies"][name]["path"] == binary[name], "dependency pair crossed")
        mapped(lib[name], recorded["metadata_sha256"])
        dependencies[name] = {"path": str(mapped(binary[name], build["dependencies"][name]["sha256"])),
                              "sha256": build["dependencies"][name]["sha256"]}
    expected_directories = {("native", manifest["native_roots"]["native16"])}
    linkage = []
    for kind, capture in captures.items():
        require(not any(word.startswith("@") for word in capture["argv"])
                and not any(value.startswith(("link-arg", "linker=")) for value in options(capture["argv"], "-C")),
                "unreviewed response file or explicit linker input")
        expected_directories.update(tuple(value.split("=", 1)) for value in options(capture["argv"], "-L"))
        linkage.extend({"capture": kind, "flag": "-l", "value": value} for value in options(capture["argv"], "-l"))
    for script in scripts:
        expected_directories.update(tuple(value.split("=", 1)) for value in script["linked_paths"])
    directories = {}
    for row in manifest["directory_mapping"]:
        key = row["kind"], row["source"]
        require(key not in directories and row["kind"] in ("native", "dependency"), "ambiguous search root")
        name = member_name(row["member"])
        destination = bundle / name
        require(destination.resolve(strict=True) == destination and destination.is_dir(), "mapped search directory differs")
        expected = {str(mapped(path).relative_to(destination)) for path in by_source if Path(path).is_relative_to(Path(row["source"]))}
        actual = {item["relative_path"] for item in tree_files(destination, independent=True)["files"]}
        require(expected == actual, "search-directory closure is incomplete or crossed")
        directories[key] = str(destination)
    require(set(directories) == expected_directories and len(directories) == 4
            and linkage == manifest["capture_linkage"], "complete four-directory link plan differs")
    expected_link_inputs = {name for unit in [*prior_units, *units] for name in unit["filenames"]}
    link_roots = [Path(path) for _, path in expected_directories]
    link_roots.extend(Path(value) for value in manifest["native_roots"].values())
    expected_link_inputs.update(name for name in by_source if any(Path(name).is_relative_to(root) for root in link_roots))
    expected_link_inputs.update((build["rlib"], build["binary"], prior_build["rlib"], prior_build["binary"]))
    require(set(manifest["link_input_paths"]) == expected_link_inputs, "link input shape checks omitted or crossed inputs")
    for script in scripts:
        for value in script["linked_libs"]:
            require(value.startswith("static="), "unreviewed build-script dynamic linkage")
            archive = "lib" + value.removeprefix("static=") + ".a"
            require(any(str(Path(path.split("=", 1)[-1]) / archive) in by_source for path in script["linked_paths"]),
                    "build-script archive is absent from complete search closure")
    for row in linkage:
        require(row["value"].startswith("static=codex_hia_"), "unknown direct owner native link")
        archive = "lib" + row["value"].removeprefix("static=") + ".a"
        expected = public["native_inputs"][archive]
        copies = [Path(path) / archive for (kind, _), path in directories.items() if kind == "native" and (Path(path) / archive).is_file()]
        require(len(copies) == 2 and all(regular(path)["sha256"] == expected for path in copies), "native archive copies disagree")
    recheck(protected)
    return {"build": {"rlib": str(owner_copy), "rlib_sha256": build["rlib_sha256"], "dependencies": dependencies,
                      "link_search_paths": [{"kind": kind, "path": path} for (kind, _), path in sorted(directories.items())]},
            "native_root": directories[("native", manifest["native_roots"]["native16"])],
            "rustc": str(rustc), "rustc_verbose": public["rustc"], "protected": protected,
            "inventory": inventory, "public": public, "files_count": len(by_source), "platform": platform,
            "sysroot": toolchain, "sysroot_inventory": actual_sysroot,
            "mapped": by_source, "directory_mapping": directories, "dynamic_names": sorted(dynamic_names),
            "original_consumer_cwd": str(Path(publications["native16"]["root"]) / "codex-rs")}


def mapped_consumer_command(original, admitted, bundle, output):
    """Map every explicit original consumer input without changing the command."""
    command = list(original)
    files = admitted["mapped"]
    directories = {source: destination for (_, source), destination in admitted["directory_mapping"].items()}
    for index, value in enumerate(command):
        if value in files:
            command[index] = str(files[value])
        elif "=" in value:
            prefix, name = value.split("=", 1)
            if name in files:
                command[index] = prefix + "=" + str(files[name])
            elif name in directories:
                command[index] = prefix + "=" + directories[name]
    require(command[0] == admitted["rustc"] and command[-2] == "-o", "original consumer command shape differs")
    command[-1] = str(output)
    for value in command[1:-2]:
        candidate = value.split("=", 1)[-1]
        if candidate.startswith("/"):
            require(Path(candidate).is_relative_to(bundle), "consumer explicit input escaped independent package")
    return command


def independent_proof(proof, admitted, manifest, bundle, manifest_digest):
    require(proof["schema"] == "codex.hia.source-qualified-owner16-independent-consumer-proof.v1"
            and proof["passed"] is True and proof["manifest_sha256"] == manifest_digest
            and proof["new_consumer_compiled"] is True and proof["new_consumer_executed"] is True
            and proof["before_after_bytes_and_identity_equal"] is True and proof["old_binary_reused"] is False,
            "independent package consumer proof is incomplete")
    require(proof["input_member_sha256"] == {row["member"]: row["sha256"] for row in manifest["files"]
            if row["category"] != "package-proof-output"}, "proof input set differs from complete construction closure")
    require(set(proof["consumers"]) == {"allocations", "performance"}
            and len(proof["commands"]) == 6, "independent consumer gate selection differs")
    require(proof["working_directory"] == admitted["original_consumer_cwd"],
            "independent consumer changed the original relative-path context")
    selection = proof["platform_selection"]
    require(proof["platform_inputs_unchanged"] is True
            and selection["tools"] == admitted["platform"]["tools"]
            and selection["environment"] == admitted["platform"]["selection_environment"]
            and selection["rustc"]["path"] == admitted["rustc"]
            and selection["rustc"]["sha256"] == RUSTC_SHA,
            "independent consumer selected another platform")
    historical_root = Path(proof["construction_package_root"])
    historical = {**admitted,
                  "mapped": {name: historical_root / path.relative_to(bundle) for name, path in admitted["mapped"].items()},
                  "directory_mapping": {key: str(historical_root / Path(path).relative_to(bundle))
                                        for key, path in admitted["directory_mapping"].items()}}
    for kind, row in proof["consumers"].items():
        label = "performance-native16" if kind == "performance" else kind
        original = unique((call for call in admitted["public"]["commands"] if call["label"] == "compile-" + label), "original package consumer")
        expected = mapped_consumer_command(original["command"], historical, historical_root, Path(row["binary_path"]))
        compile_call = unique((call for call in proof["commands"] if call["label"] == "compile-" + kind), "independent compile")
        symbols = unique((call for call in proof["commands"] if call["label"] == "symbols-" + kind), "independent symbols")
        execution = unique((call for call in proof["commands"] if call["label"] == "run-" + kind), "independent execution")
        require(compile_call["command"] == expected
                and symbols["command"] == ["nm", "--defined-only", "--extern-only", row["binary_path"]]
                and execution["command"] == [row["binary_path"], *(["native16"] if kind == "performance" else [])],
                "independent consumer argv differs from original mapped command")
        for call in (compile_call, symbols, execution):
            require(call["returncode"] == 0 and call["timed_out"] is False
                    and call["timeout_seconds"] == (300 if call is execution else 180)
                    and call["cwd"] == admitted["original_consumer_cwd"],
                    "independent command budget/outcome/context differs")
            namespace = call["namespace"]
            require(namespace["uid"] == namespace["euid"] == namespace["gid"] == 1000
                    and namespace["user_namespace_unchanged"] is True and namespace["private_mount_namespace"] is True
                    and int(namespace["cap_eff"], 16) == int(namespace["cap_prm"], 16) == int(namespace["cap_amb"], 16) == 0
                    and namespace["temporary_filesystem"] == "private tmpfs"
                    and namespace["temporary_capacity_bytes"] == 16 * 1024 ** 3
                    and namespace["persistent_disk_or_reboot_qualification"] is False,
                    "independent consumer execution privilege or namespace differs")
            for stream in ("stdout", "stderr"):
                item = call[stream]
                actual = regular(admitted["mapped"][item["path"]])
                require((actual["sha256"], actual["bytes"]) == (item["sha256"], item["bytes"]), "proof stream differs")
        binary = regular(admitted["mapped"][row["binary_path"]])
        require(binary["sha256"] == row["binary_sha256"], "independent consumer executable differs")
        symbol_text = admitted["mapped"][symbols["stdout"]["path"]].read_text()
        require(re.search(r"\bT codex_hia_command_dispatch$", symbol_text, re.MULTILINE), "independent consumer missed real native owner")
        completed = complete_marker(admitted["mapped"][execution["stdout"]["path"]].read_text(), "command_dispatch_" + kind + "=")
        require(completed == row["completion"], "independent raw completion differs")
        original_result = admitted["public"]["performance"]["native16"] if kind == "performance" else admitted["public"][kind]
        if kind == "performance":
            fields = ("case", "iterations", "checksum", "rules", "paths", "command_bytes")
            require(completed["label"] == "native16" and completed["skipped"] == 0 and len(completed["rows"]) == 16
                    and [[item[key] for key in fields] for item in completed["rows"]]
                    == [[item[key] for key in fields] for item in original_result["rows"]], "independent performance workload changed")
        else:
            require(all(original_result[key] == value for key, value in completed.items()), "independent allocation observations changed")


def approved_admission(path, expected):
    require(isinstance(expected, str) and re.fullmatch(r"[0-9a-f]{64}", expected), "explicit rebuilt descriptor SHA256 required")
    frozen = regular(Path(__file__).with_name("network_host_predecessor16.py").resolve())
    require(frozen["sha256"] == FROZEN_READER_SHA, "original frozen reader bytes changed")
    profile_record, profiles = json_record(PROFILE.resolve(strict=True))
    require(profiles["schema"] == "codex.hia.approved-source-qualified-owner16-profiles.v1", "wrong approved profile schema")
    profile = unique((row for row in profiles["profiles"] if row["descriptor_sha256"] == expected), "explicitly approved rebuilt profile")
    descriptor_record, descriptor = json_record(Path(path).absolute())
    require(descriptor_record["sha256"] == expected and descriptor["schema"] == "codex.hia.approved-source-qualified-owner16.v1",
            "descriptor is not the approved new domain")
    bundle = Path(descriptor["package_root"])
    manifest_record, manifest = json_record(bundle / "manifest.json")
    proof_record, proof = json_record(bundle / "proof.json")
    require(manifest_record["sha256"] == descriptor["manifest_sha256"] == profile["manifest_sha256"]
            and proof_record["sha256"] == descriptor["proof_sha256"] == profile["proof_sha256"], "approved package/proof tuple differs")
    require(all(row["links"] == 1 for row in (descriptor_record, manifest_record, proof_record)),
            "top-level package evidence is hard-linked")
    require({name: tuple(value) for name, value in profile["sources"].items()} == SOURCES
            and profile["rustc_sha256"] == RUSTC_SHA, "approved source/compiler tuple differs")
    require({item.name for item in bundle.iterdir()} == {"files", "manifest.json", "proof.json", "descriptor.json"}
            and descriptor_record["path"] == str(bundle / "descriptor.json"), "unlisted top-level package input")
    admitted = inspect_package(bundle, manifest)
    independent_proof(proof, admitted, manifest, bundle, manifest_record["sha256"])
    admitted["protected"].extend((frozen, profile_record, descriptor_record, manifest_record, proof_record))
    admitted.update(bundle=bundle, descriptor=descriptor, descriptor_record=descriptor_record,
                    manifest_record=manifest_record, proof=proof)
    return admitted


def rebuilt_predecessor_output_guard(args, target, artifacts):
    require(args.predecessor_manifest is None and args.predecessor_manifest_sha256 is None,
            "frozen and rebuilt predecessor descriptors cannot be combined")
    admitted = approved_admission(args.rebuilt_predecessor_manifest, args.rebuilt_predecessor_manifest_sha256)
    original_roots = [Path(path) for path in admitted["descriptor"]["protected_original_roots"]]
    original_roots.append(Path(__file__).resolve().parents[2])
    for output in (target, artifacts, args.report):
        resolved = Path(output).resolve()
        require(all(not resolved.is_relative_to(root) and not root.is_relative_to(resolved)
                    for root in [admitted["bundle"], *original_roots]), "consumer output overlaps protected predecessor")
    admitted["consumer_platform"] = {
        "platform": {key: admitted["platform"][key] for key in
                     ("rustc", "rustc_sha256", "tools", "selection_environment")},
        "rustc_argument": args.rustc, "cargo_argument": args.cargo,
        "selection": consumer_platform_inputs(admitted["platform"], args.rustc, args.cargo, os.environ),
    }
    args._rebuilt_predecessor_admission = admitted


def load_rebuilt_predecessor16(args, report, target, rustc, rustc_verbose):
    admitted = args._rebuilt_predecessor_admission
    require(str(Path(rustc).resolve(strict=True)) == admitted["rustc"] and rustc_verbose == admitted["rustc_verbose"],
            "consumer complete compiler identity differs")
    recheck(admitted["protected"])
    report["rebuilt_predecessor_custody"] = {"files": admitted["protected"], "inventory": admitted["inventory"],
                                            "bundle_root": str(admitted["bundle"]), "sysroot": str(admitted["sysroot"]),
                                            "sysroot_inventory": admitted["sysroot_inventory"],
                                            "consumer_platform": admitted["consumer_platform"]}
    report["predecessor_inputs"] = {row["path"]: row["sha256"] for row in admitted["protected"]}
    report["predecessor"] = {"status": "validated_source_qualified_owner16", "rustc": rustc_verbose,
        "published_revision": SOURCES["native16"][0], "published_tree": SOURCES["native16"][1],
        "manifest_sha256": admitted["manifest_record"]["sha256"], "manifest_path": admitted["manifest_record"]["path"],
        "bundle_root": str(admitted["bundle"]), "promotion_descriptor_sha256": admitted["descriptor_record"]["sha256"],
        "owner_rlib": admitted["build"]["rlib"], "owner_rlib_sha256": admitted["build"]["rlib_sha256"],
        "independent_files_verified": admitted["files_count"], "native_module_count": 16,
        "owner_built_during_production": True, "owner_rebuilt_now": False, "compiled_now": False, "executed_now": False,
        "new_harness_processes": {}, "existing_performance_binary_reused": False,
        "original_frozen_manifest_or_inode_identity_claimed": False, "performance_qualification": False,
        "compiler_identity_scope": "actual rustc/Cargo, complete sysroot and resolved platform tools; current linker/loader selection is bound before execution and at terminal readback",
        "external_platform_dynamic_names": admitted["dynamic_names"]}
    return admitted["build"], Path(admitted["native_root"])


def verify_rebuilt_predecessor16_inputs(report):
    custody = report["rebuilt_predecessor_custody"]
    selected = custody["consumer_platform"]
    require(consumer_platform_inputs(selected["platform"], selected["rustc_argument"],
                                     selected["cargo_argument"], os.environ) == selected["selection"],
            "consumer platform selection changed after execution")
    recheck(custody["files"])
    require(tree_files(Path(custody["bundle_root"]) / "files", independent=True) == custody["inventory"],
            "package inventory or physical custody changed after consumers")
    require(tree_files(Path(custody["sysroot"])) == custody["sysroot_inventory"],
            "complete compiler/sysroot inventory changed after consumers")
    require({path.name for path in Path(custody["bundle_root"]).iterdir()}
            == {"files", "manifest.json", "proof.json", "descriptor.json"}, "package top-level inventory changed")
    report["predecessor"]["inputs_unchanged_after_consumers"] = True
