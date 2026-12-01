#!/usr/bin/env python3
"""DRAFT public Hepta33 qualification: installed compiler, one build, two fixed tests."""
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import resource
import stat
import subprocess
import sys
import time
import zipfile

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
MODULE = "qualification/wsp_homogeneous_hepta33_bridge_20261201"
ENTRY_MODULE = MODULE + "/public_qualification_v1"
TOOLCHAIN = "1.100.0"
RUSTC = "/home/runner/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/rustc"
RUSTC_PIN = {"bytes": 647568, "sha256": "5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0"}
RUSTC_VERSION_PIN = {"bytes": 198, "sha256": "be69adad9137eaa0bdac1dd07e2fe286b1831fc8bad193ea27806ca0c7c8e7c6"}
CPU = 200
WALL = 420
MAX_ARCHIVE = 16 << 20
BUILD_CONTROL_SINGLE_FILE = 128 << 20
WORK_LIMIT = 500_000
LIMB_LIMIT = 5_000_000
TESTS = (
    "public_controls::wide_exact_extremes_and_refusal_prefix",
    "public_controls::actual_33_interface_independent_b_due_and_fee_scope",
)
SOURCES = {
    "source/lib.rs", "source/law_adapter.rs", "source/wide_dyadic.rs",
    "source/exact_maps.rs", "source/public_controls.rs", "run_official.py",
}
DEPENDENCIES = set()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def read_regular(path, maximum):
    metadata = path.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > maximum:
        raise ValueError("regular bounded file required")
    raw = path.read_bytes()
    if len(raw) != metadata.st_size:
        raise ValueError("file size changed while reading")
    return raw


def parse_control(name, stdout):
    wide = name == TESTS[0]
    role = "WIDE" if wide else "BRIDGE"
    if stdout.count(role + "_RESULT Ok(())") != 1 \
            or "test result: ok. 1 passed; 0 failed;" not in stdout:
        raise ValueError("exact single original test result and returned prefix")
    pattern = (role + r"_WORK Work \{ limits: Limits \{ magnitude_bits: ([0-9]+), "
               r"absolute_exponent: ([0-9]+), operation_attempts: ([0-9]+), limb_iterations: ([0-9]+) \}, "
               r"operations_attempted: ([0-9]+), operations_returned: ([0-9]+), "
               r"limb_iterations_attempted: ([0-9]+), limb_iterations_admitted: ([0-9]+) \}")
    rows = re.findall(pattern, stdout)
    if len(rows) != 1:
        raise ValueError("one complete actual main Work record")
    bits, exponent, op_limit, limb_limit, attempted, returned, limb_attempted, limb_admitted = map(int, rows[0])
    if (bits, exponent, op_limit, limb_limit) != (65536, 65536, WORK_LIMIT, LIMB_LIMIT) \
            or attempted != returned or attempted > op_limit \
            or limb_attempted != limb_admitted or limb_attempted > limb_limit:
        raise ValueError("fixed exact scalar limits and successful main counters")
    if wide:
        if attempted != 11 or stdout.count("WIDE_RETURNED_VALUES ") != 1 \
                or stdout.count("WIDE_REFUSALS ") != 1:
            raise ValueError("fixed wide main operation census and separate refusal records")
        for label, code in (("alignment_bit_cap", "BitCap"), ("operation_cap", "OperationBudget"),
                            ("limb_cap", "LimbBudget"), ("nonfinite", "NonFinite")):
            if stdout.count('("' + label + '", "Err(' + code + ')"') != 1:
                raise ValueError("four distinct preserved public refusal prefixes")
    else:
        if stdout.count("BRIDGE_RETURNED_PREFIXES ") != 1 \
                or stdout.count("BRIDGE_VALUES ") != 1 \
                or stdout.count("BRIDGE_CONTROLLER_PLANS ") != 1:
            raise ValueError("complete map/value/controller prefix sections")
        labels = ["root_chart"]
        for branch in ("failure", "success0", "success1"):
            labels.extend([branch] + [branch + "_" + part for part in
                           ("point", "fee", "terminal", "pullback", "value")])
        labels.extend(["wait", "wait_point", "wait_fee", "wait_terminal", "wait_pullback", "wait_value"])
        for action in (0, 4, 5):
            labels.extend(["current_terminal_" + str(action), "current_value_" + str(action)])
        if len(labels) != 31 or any(stdout.count('("' + label + '", Prefix {') != 1 for label in labels):
            raise ValueError("all 31 fixed native returned-prefix records")
    return {
        "name": name, "status": "PASS",
        "main_work": {"magnitude_bits": bits, "absolute_exponent": exponent,
                      "operation_limit": op_limit, "limb_limit": limb_limit,
                      "operations_attempted": attempted, "operations_returned": returned,
                      "limb_iterations_attempted": limb_attempted, "limb_iterations_admitted": limb_admitted},
        "separate_refusal_work_records": 4 if wide else 0,
        "map_value_prefix_records": 0 if wide else 31,
        "stdout": pin(stdout.encode("utf-8")),
        "stdout_stderr_unmodified": True,
        "asserted_closed_form_fixture_scope_only": True,
    }


def main():
    started_cpu, started_wall = time.process_time(), time.monotonic()
    initial_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    os.umask(0o077)
    if len(sys.argv) != 4 or not sys.dont_write_bytecode:
        raise ValueError("require -B, protocol, complete protocol SHA and fresh output")
    protocol_path, expected_sha, output_path = sys.argv[1:]
    raw_protocol = read_regular(Path(protocol_path), 1 << 20)
    protocol = json.loads(raw_protocol)
    if pin(raw_protocol)["sha256"] != expected_sha or len(expected_sha) != 64:
        raise ValueError("protocol whole identity")
    if protocol.get("schema") != "hepta-homogeneous-hepta33-public-control-protocol-v1" \
            or protocol.get("status") != "FROZEN_FOR_ONE_PUBLIC_NATIVE_CONTROL_RUN":
        raise ValueError("DRAFT refuses every command")
    limits_expected = {
        "controlled_CPU_seconds": CPU, "controlled_wall_seconds": WALL,
        "single_process_address_space_bytes": 1 << 30,
        "build_control_single_file_bytes": BUILD_CONTROL_SINGLE_FILE,
        "artifact_bytes": MAX_ARCHIVE,
    }
    if protocol.get("toolchain") != TOOLCHAIN or protocol.get("limits") != limits_expected \
            or protocol.get("test_names_in_order") != list(TESTS):
        raise ValueError("fixed public scope and budget")
    if set(protocol.get("executable_sources", {})) != SOURCES \
            or set(protocol.get("dependency_sources", {})) != DEPENDENCIES:
        raise ValueError("exact executable and dependency source closure")
    official = {key: os.environ.get(key) for key in (
        "GITHUB_ACTIONS", "GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID",
        "GITHUB_RUN_NUMBER", "GITHUB_RUN_ATTEMPT", "GITHUB_JOB", "GITHUB_REF",
    )}
    if official["GITHUB_ACTIONS"] != "true" or official["GITHUB_REPOSITORY"] != REPOSITORY \
            or official["GITHUB_RUN_NUMBER"] != "1" or official["GITHUB_RUN_ATTEMPT"] != "1" \
            or official["GITHUB_REF"] != protocol.get("execution_ref"):
        raise ValueError("unique official execution metadata")
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("declared Linux x86_64 machine profile")
    out = Path(output_path)
    if not out.is_absolute() or out.is_symlink():
        raise ValueError("absolute fresh output")
    out.mkdir(mode=0o700)
    artifacts = out / "artifact"
    artifacts.mkdir()
    write(artifacts / "PROTOCOL.original.json", raw_protocol)
    write(artifacts / "OFFICIAL_INVOCATION.json", encoded(official))
    root = Path(__file__).resolve().parent
    repository_root = root.parents[2]
    core_root = repository_root / MODULE
    staged_root = artifacts / "source" / MODULE
    phases, control_results = [], []
    complete = False
    failure = None
    binary = None
    final_accepted = False
    final_budget_passed = False
    command_cleanup = "NO_COMMAND_STARTED"
    sources = {}
    source_locations = {}
    copied = {}
    child_environment = {}
    compiler_files = {}

    def cost():
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        child = (usage.ru_utime + usage.ru_stime
                 - initial_children.ru_utime - initial_children.ru_stime)
        own = time.process_time() - started_cpu
        return {
            "self_CPU_seconds": own, "waited_child_CPU_seconds": child,
            "controlled_CPU_seconds": own + child,
            "wall_seconds": time.monotonic() - started_wall,
        }

    def phase(name, argv, max_wall, max_cpu, file_limit=BUILD_CONTROL_SINGLE_FILE,
              known_native_leaf=False):
        nonlocal command_cleanup
        before = cost()
        remaining_wall = min(max_wall, WALL - before["wall_seconds"])
        remaining_cpu = min(max_cpu, CPU - before["controlled_CPU_seconds"])
        if remaining_wall <= 0 or remaining_cpu <= 0:
            raise TimeoutError("cumulative controlled budget before command")
        row = {
            "name": name, "argv": argv, "before": before, "exit_code": None,
            "started": False, "finished": False, "single_file_limit_bytes": file_limit,
            "command_wall_limit": remaining_wall, "command_CPU_soft_limit": max(1, math.ceil(remaining_cpu)),
            "known_native_leaf": known_native_leaf,
        }
        phases.append(row)
        write(artifacts / "logs" / (name + ".intent.json"), encoded(row))

        def limits():
            soft = max(1, math.ceil(remaining_cpu))
            resource.setrlimit(resource.RLIMIT_CPU, (soft, soft + 1))
            resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
            resource.setrlimit(resource.RLIMIT_FSIZE, (file_limit, file_limit))

        row["started"] = True
        command_cleanup = "COMMAND_IN_PROGRESS"
        try:
            with (artifacts / "logs" / (name + ".stdout")).open("xb") as stdout, \
                 (artifacts / "logs" / (name + ".stderr")).open("xb") as stderr:
                process = subprocess.run(
                    argv, cwd=staged_root, env=child_environment,
                    stdout=stdout, stderr=stderr, preexec_fn=limits,
                    timeout=remaining_wall, check=False,
                )
            row["exit_code"] = process.returncode
            row["finished"] = True
            command_cleanup = "SYNCHRONOUS_COMMAND_RETURNED"
        except BaseException:
            command_cleanup = "UNKNOWN_ON_COMMAND_EXCEPTION_NO_TREE_CLEANUP_CLAIM"
            raise
        finally:
            row["after"] = cost()
            write(artifacts / "logs" / (name + ".receipt.json"), encoded(row))
        if row["exit_code"] != 0:
            if not known_native_leaf:
                command_cleanup = "UNKNOWN_ON_COMMAND_EXCEPTION_NO_TREE_CLEANUP_CLAIM"
            raise RuntimeError("public command failed: " + name)
        if row["after"]["controlled_CPU_seconds"] > CPU or row["after"]["wall_seconds"] > WALL:
            raise TimeoutError("cumulative controlled budget after returned command")

    try:
        source_manifest = {}
        for name in sorted(SOURCES):
            owner_entry = name == "run_official.py"
            relative = (ENTRY_MODULE if owner_entry else MODULE) + "/" + name
            original = (root if owner_entry else core_root) / name
            source_locations[relative] = original
            sources[relative] = read_regular(original, 1 << 20)
            if pin(sources[relative]) != protocol["executable_sources"][name]:
                raise ValueError("original core or new owner source whole pin")
        for relative in sorted(DEPENDENCIES):
            source_locations[relative] = repository_root / relative
            sources[relative] = read_regular(repository_root / relative, 1 << 20)
            if pin(sources[relative]) != protocol["dependency_sources"][relative]:
                raise ValueError("unchanged dependency source whole pin")
        if sources[MODULE + "/source/public_controls.rs"].count(b"#[test]") != 2:
            raise ValueError("exactly two new public test functions")
        for relative, body in sorted(sources.items()):
            copied[relative] = artifacts / "source" / relative
            write(copied[relative], body)
            source_manifest[relative] = pin(body)
        write(artifacts / "SOURCE_MANIFEST.json", encoded(source_manifest))
        if not os.environ.get("PATH") or not os.environ.get("HOME"):
            raise ValueError("official PATH/HOME missing")
        child_environment.update(
            PATH=os.environ["PATH"], HOME=os.environ["HOME"],
            LANG="C.UTF-8", LC_ALL="C.UTF-8",
        )
        write(artifacts / "CHILD_ENVIRONMENT_POLICY.json", encoded({
            "passed_environment_keys": sorted(child_environment),
            "no_other_inherited_environment_variables": True,
            "inherited_compiler_wrappers_and_RUSTFLAGS_not_passed": True,
            "all_compiler_commands_use_literal_admitted_driver": True,
            "Cargo_and_rustup_commands": 0,
            "external_crate_dependencies": 0,
            "GitHub_provider_or_user_tokens_not_passed": True,
            "system": platform.system(), "machine": platform.machine(),
        }))
        rustc_raw = read_regular(Path(RUSTC), 64 << 20)
        compiler_files = {"rustc": pin(rustc_raw)}
        write(artifacts / "COMPILER_FILES.before.json", encoded({
            "files": compiler_files, "rustc_expected_whole_pin": RUSTC_PIN,
            "automatic_install": False, "rustup_shim_or_fallback": False,
            "Cargo_invoked": False,
        }))
        if compiler_files["rustc"] != RUSTC_PIN or not rustc_raw.startswith(b"\x7fELF"):
            raise ValueError("literal installed rustc driver whole identity")
        phase("01_rustc", [RUSTC, "--version", "--verbose"], 10, 5)
        rustc_version_raw = read_regular(artifacts / "logs/01_rustc.stdout", 1 << 20)
        compiler_text = rustc_version_raw.decode("utf-8")
        if pin(rustc_version_raw) != RUSTC_VERSION_PIN \
                or not compiler_text.startswith("rustc " + TOOLCHAIN + " ") \
                or "\nhost: x86_64-unknown-linux-gnu\n" not in compiler_text:
            raise ValueError("complete observed compiler version and fixed release/host")
        write(artifacts / "TOOLCHAIN_OBSERVATION.json", encoded({
            "rustc": compiler_files["rustc"], "rustc_verbose": compiler_text,
            "rustc_version_stdout": pin(rustc_version_raw),
            "Cargo_invoked": False, "external_crate_dependencies": 0,
            "whole_toolchain_dependency_closure_certified": False,
            "standalone_public_profile": "direct-installed-rust-1.100.0",
            "Runtime_1_95_ABI_or_production_qualification": False,
        }))
        build_before = cost()
        build_directory = out / "build"
        build_directory.mkdir()
        test_path = build_directory / "hepta33-public-tests"
        # The five reviewed Rust files form one standalone crate, with no
        # external dependency, old tests, Cargo or toolchain installation.
        compile_flags = [
            "--edition=2024", "--target=x86_64-unknown-linux-gnu",
            "-Copt-level=3", "-Ccodegen-units=1", "-Clto=off",
            "-Cdebug-assertions=off", "-Coverflow-checks=off",
            "-Cdebuginfo=0", "-Cpanic=unwind", "--emit=link",
        ]
        phase("02_build_tests", [
            RUSTC, *compile_flags,
            "--crate-name", "hepta_homogeneous_hepta33_public", "--test",
            str(staged_root / "source/lib.rs"),
            "-o", str(test_path),
        ], 180, 90)
        build_after = cost()
        if build_after["wall_seconds"] - build_before["wall_seconds"] > 180 \
                or build_after["controlled_CPU_seconds"] - build_before["controlled_CPU_seconds"] > 90:
            raise TimeoutError("single test build budget")
        raw_elf = read_regular(test_path, 8 << 20)
        if not raw_elf.startswith(b"\x7fELF"):
            raise ValueError("actual direct-rustc native test ELF")
        binary = pin(raw_elf)
        write(artifacts / "CONTROL_TEST.elf", raw_elf)
        (artifacts / "CONTROL_TEST.elf").chmod(0o700)
        write(artifacts / "BUILD_IDENTITY.json", encoded({
            "profile": "direct-installed-rust-1.100.0",
            "compiler": compiler_files["rustc"], "flags": compile_flags,
            "test_ELF": binary, "build_before": build_before, "build_after": build_after,
            "build_CPU_limit": 90, "build_wall_limit": 180,
            "compile_commands": 1, "Cargo_commands": 0, "dependency_test_builds": 0,
            "external_crate_dependencies": 0,
        }))
        for index, name in enumerate(TESTS):
            phase_name = "03_control_" + str(index + 1)
            phase(phase_name, [
                str(artifacts / "CONTROL_TEST.elf"), name,
                "--exact", "--nocapture", "--test-threads=1",
            ], 60, 20, file_limit=MAX_ARCHIVE, known_native_leaf=True)
            stdout_raw = read_regular(artifacts / "logs" / (phase_name + ".stdout"), MAX_ARCHIVE)
            row = parse_control(name, stdout_raw.decode("utf-8"))
            row["stderr"] = pin(read_regular(artifacts / "logs" / (phase_name + ".stderr"), MAX_ARCHIVE))
            row["phase"] = phase_name
            control_results.append(row)
            write(artifacts / "controls" / (str(index + 1) + ".json"), encoded(row))
        for relative, body in sources.items():
            if read_regular(source_locations[relative], 1 << 20) != body \
                    or read_regular(copied[relative], 1 << 20) != body:
                raise ValueError("original or staged source changed during commands")
        if pin(read_regular(Path(RUSTC), 64 << 20)) != compiler_files["rustc"]:
            raise ValueError("installed compiler changed during controls")
        if len(control_results) != 2 or [r["name"] for r in control_results] != list(TESTS):
            raise ValueError("two fixed tests in original order")
        totals = {key: sum(row["main_work"][key] for row in control_results) for key in
                  ("operations_attempted", "operations_returned",
                   "limb_iterations_attempted", "limb_iterations_admitted")}
        write(artifacts / "CONTROL_RESULTS.json", encoded({
            "tests": control_results, "summed_main_work": totals,
            "separate_refusal_work_records": 4,
            "fixed_native_returned_prefix_records": 31,
            "old_control_runs": 0, "private_arrays": 0,
            "source_counts_are_not_CPU_costs": True,
            "source_F64_filter_fee_or_Hepta_quality_certified": False,
        }))
        complete = True
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        report = {
            "schema": "hepta-homogeneous-hepta33-public-control-result-v1",
            "controls_complete": complete, "failure": failure,
            "test_ELF": binary,
            "compiler_command_files": compiler_files,
            "phases": phases, "controls_returned_and_parsed": control_results,
            "cost_prefix": cost(), "cost_includes_compiler_observation_build_controls": True,
            "toolchain_install_commands": 0, "Cargo_commands": 0,
            "Runtime_1_95_qualification": False,
            "tail_after_report_unmeasured": True, "command_cleanup_scope": command_cleanup,
            "P_ALL_tree_cleanup_certification": False,
            "public_signed_dyadic_and_exact_real_33map_scope": True,
            "original_F64_fee_emission_filter_equivalence": False,
            "complete_Bellman_compiler_certified": False,
            "whole_domain_IEEE_or_RNE_word_oracle_certificate": False,
            "Hepta_H49_or_ordered_F64_DP_qualification": False,
            "external_model_or_DAG_source_authority": False,
            "private_inputs": 0, "model_downloads": 0, "training_calls": 0,
            "random_draws": 0, "GPU": 0, "production_adoption": False,
            "automatic_retry": False,
        }
        write(artifacts / "RESULT.json", encoded(report))
        if command_cleanup == "UNKNOWN_ON_COMMAND_EXCEPTION_NO_TREE_CLEANUP_CLAIM":
            write(out / "ENVELOPE_FAILURE.json", encoded({
                "controls_complete": False, "result": report,
                "archive_readback_not_attempted": True,
                "unknown_writer_directory_not_traversed": True, "prefix_deleted": False,
            }))
            return 2
        try:
            members, manifest = [], {}
            retained_bytes = 0
            for path in sorted(artifacts.rglob("*")):
                metadata = path.lstat()
                if stat.S_ISDIR(metadata.st_mode):
                    continue
                if not stat.S_ISREG(metadata.st_mode):
                    raise ValueError("only regular artifact members")
                retained_bytes += metadata.st_size
                if retained_bytes > MAX_ARCHIVE:
                    raise ValueError("cumulative artifact cap before member read")
                members.append(path)
                manifest[path.relative_to(artifacts).as_posix()] = pin(read_regular(path, MAX_ARCHIVE))
            manifest_raw = encoded({"schema": "hepta-native-public-artifact-members-v1", "files": manifest})
            if retained_bytes + len(manifest_raw) > MAX_ARCHIVE:
                raise ValueError("artifact cap including manifest")
            write(artifacts / "MANIFEST.json", manifest_raw)
            members.append(artifacts / "MANIFEST.json")
            with zipfile.ZipFile(out / "RESULTS.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
                for path in sorted(members):
                    archive.write(path, path.relative_to(artifacts).as_posix())
            raw_archive = (out / "RESULTS.zip").read_bytes()
            archive_pin = pin(raw_archive)
        except BaseException as exc:
            write(out / "ARCHIVE_REFUSAL.json", encoded({
                "controls_complete": complete, "controlled_run_accepted": False,
                "failure": {"type": type(exc).__name__, "message": str(exc)},
                "cost_prefix": cost(), "original_files_retained_without_deletion": True,
                "complete_archive_available": False, "tail_after_receipt": "UNKNOWN",
            }))
            return 2
        final_cost = cost()
        final_budget_passed = (final_cost["controlled_CPU_seconds"] <= CPU
                               and final_cost["wall_seconds"] <= WALL)
        final_accepted = complete and final_budget_passed and len(raw_archive) <= MAX_ARCHIVE
        final_acceptance = {
            "schema": "hepta-homogeneous-hepta33-public-final-acceptance-v1",
            "controls_complete": complete, "observed_budget_passed": final_budget_passed,
            "archive_cap_passed": len(raw_archive) <= MAX_ARCHIVE,
            "controlled_run_accepted": final_accepted, "archive": archive_pin,
            "members": len(members), "cost_after_archive_read_and_hash": final_cost,
            "observed_cost_covers": "source/compiler admission, version observations, build, controls, member hashes, compression, full ZIP read and SHA256",
            "original_RESULT_and_archive_unchanged": True,
            "final_receipt_write_stdout_upload_job_exit_tail": "UNKNOWN",
            "official_terminal_and_independent_archive_readback_still_required": True,
        }
        write(out / "FINAL_ACCEPTANCE.json", encoded(final_acceptance))
        print(json.dumps(final_acceptance, sort_keys=True))
    return 0 if final_accepted else (2 if not final_budget_passed else 1)


if __name__ == "__main__":
    raise SystemExit(main())
