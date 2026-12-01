#!/usr/bin/env python3
"""V2 source-only DRAFT: installed compiler, one public build, same three tests."""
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
MODULE = "qualification/wsp_homogeneous_roundoff_20261201"
ENTRY_MODULE = "qualification/wsp_homogeneous_roundoff_v2_20261201"
DEPENDENCY = "qualification/wsp_homogeneous_belief_circuit_20261201"
TOOLCHAIN = "1.100.0"
RUSTC = "/home/runner/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/rustc"
RUSTC_PIN = {"bytes": 647568, "sha256": "5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0"}
RUSTC_VERSION_PIN = {"bytes": 198, "sha256": "be69adad9137eaa0bdac1dd07e2fe286b1831fc8bad193ea27806ca0c7c8e7c6"}
CPU = 200
WALL = 420
MAX_ARCHIVE = 16 << 20
BUILD_CONTROL_SINGLE_FILE = 128 << 20
WORK_LIMIT = 20_000_000
TESTS = (
    "controls::literal_ops_encoding_max_and_failure_prefix",
    "controls::strict_gap_near_tie_and_positive_scale",
    "controls::nonstochastic_global_loss_and_refusals",
)
EXPECTED_COUNTS = (
    {"native_binary_op_started": 18, "native_relu_word_select": 4,
     "circuit_final_admission": 2, "circuit_node_attempt": 18,
     "lowering_final_admission": 2, "DAG_final_admission": 0,
     "public_exact_reference_action": 0, "point_action_decision": 0},
    {"native_binary_op_started": 4, "native_relu_word_select": 0,
     "circuit_final_admission": 6, "DAG_final_admission": 8,
     "public_exact_reference_action": 16, "point_action_decision": 8},
    {"native_binary_op_started": 0, "native_relu_word_select": 0,
     "circuit_final_admission": 2, "DAG_final_admission": 2,
     "public_exact_reference_action": 12, "point_action_decision": 4},
)
SOURCES = {
    "Cargo.toml", "Cargo.lock", "src/lib.rs", "src/dyadic.rs",
    "src/machine.rs", "src/circuit.rs", "src/dag.rs", "src/lowering.rs",
    "src/controls.rs", "run_official.py",
}
DEPENDENCIES = {
    DEPENDENCY + "/Cargo.toml", DEPENDENCY + "/src/lib.rs",
    DEPENDENCY + "/src/rational.rs",
}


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
    short = name.split("::")[-1]
    starts = re.findall(r"CONTROL_START ([A-Za-z_]+)", stdout)
    pattern = (r"CONTROL_COMPLETE ([A-Za-z_]+) work=Work \{ limit: ([0-9]+), "
               r"attempted_units: ([0-9]+), counts: (\{[^\r\n]*\}) \}")
    records = re.findall(pattern, stdout)
    if starts != [short] or len(records) != 1 or records[0][0] != short:
        raise ValueError("one matching original control start and completion")
    if "test result: ok. 1 passed; 0 failed;" not in stdout:
        raise ValueError("exact single-test native harness result")
    _, limit, attempted, raw_counts = records[0]
    counts = json.loads(raw_counts)
    if not isinstance(counts, dict) or any(
            not isinstance(key, str) or type(value) is not int or value < 0
            for key, value in counts.items()):
        raise ValueError("actual Work count format")
    limit, attempted = int(limit), int(attempted)
    if limit != WORK_LIMIT or attempted > limit or sum(counts.values()) != attempted:
        raise ValueError("complete Work ledger identity")
    expected = EXPECTED_COUNTS[TESTS.index(name)]
    if any(counts.get(key, 0) != value for key, value in expected.items()):
        raise ValueError("predeclared meaningful work census")
    extra_budget_prefixes = 0
    if name == TESTS[2]:
        rows = [line for line in stdout.splitlines()
                if line.startswith("CIRCUIT_RETURN role=first_node_budget_refusal ")]
        if len(rows) != 2 or any(
                "error=Some(Budget)" not in line
                or 'work=Work { limit: 0, attempted_units: 1, counts: {"circuit_node_attempt": 1} }' not in line
                for line in rows):
            raise ValueError("two retained separate budget-zero Work prefixes")
        extra_budget_prefixes = 2
    return {
        "name": name, "status": "PASS", "work": {
            "limit": limit, "attempted_units": attempted, "counts": counts,
        },
        "additional_separate_Work_budget_zero_node_attempts": extra_budget_prefixes,
        "stdout": pin(stdout.encode("utf-8")),
        "test_stdout_and_stderr_retained_without_rewriting": True,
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
    if protocol.get("schema") != "hepta-homogeneous-roundoff-native-control-protocol-v2" \
            or protocol.get("status") != "FROZEN_FOR_ONE_PUBLIC_NATIVE_CONTROL_RUN":
        raise ValueError("DRAFT refuses every command")
    limits_expected = {
        "controlled_CPU_seconds": CPU, "controlled_wall_seconds": WALL,
        "single_process_address_space_bytes": 2 << 30,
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
    repository_root = root.parent.parent
    core_root = repository_root / MODULE
    staged_root = artifacts / "source" / MODULE
    phases, control_results = [], []
    complete = False
    failure = None
    binary = None
    dependency_binary = None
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
            resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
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
        if sources[MODULE + "/src/controls.rs"].count(b"#[test]") != 3:
            raise ValueError("exactly three new public test functions")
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
            "Cargo_manifests_authenticated_but_not_executed": True,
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
            "Cargo_invoked": False, "Cargo_manifests_authenticated_but_not_executed": True,
            "whole_toolchain_dependency_closure_certified": False,
            "standalone_public_profile": "direct-installed-rust-1.100.0",
            "Runtime_1_95_ABI_or_production_qualification": False,
        }))
        build_before = cost()
        build_directory = out / "build"
        build_directory.mkdir()
        dependency_path = build_directory / "libhepta_homogeneous_belief_circuit_public.rlib"
        test_path = build_directory / "roundoff-public-tests"
        # These are an explicit new direct-rustc profile, not a Cargo build claim.
        compile_flags = [
            "--edition=2024", "--target=x86_64-unknown-linux-gnu",
            "-Copt-level=3", "-Ccodegen-units=1", "-Clto=off",
            "-Cdebug-assertions=off", "-Coverflow-checks=off",
            "-Cdebuginfo=0", "-Cpanic=unwind", "--emit=link",
        ]
        phase("02_build_dependency", [
            RUSTC, *compile_flags,
            "--crate-name", "hepta_homogeneous_belief_circuit_public",
            "--crate-type=rlib",
            str(artifacts / "source" / DEPENDENCY / "src/lib.rs"),
            "-o", str(dependency_path),
        ], 180, 90)
        raw_dependency = read_regular(dependency_path, 8 << 20)
        if not raw_dependency.startswith(b"!<arch>\n"):
            raise ValueError("actual exact dependency rlib archive")
        dependency_binary = pin(raw_dependency)
        write(artifacts / "EXACT_DEPENDENCY.rlib", raw_dependency)
        build_progress = cost()
        phase("03_build_tests", [
            RUSTC, *compile_flags,
            "--crate-name", "hepta_homogeneous_roundoff_public", "--test",
            str(staged_root / "src/lib.rs"),
            "--extern", "hepta_homogeneous_belief_circuit_public=" + str(dependency_path),
            "-o", str(test_path),
        ], 180 - (build_progress["wall_seconds"] - build_before["wall_seconds"]),
           90 - (build_progress["controlled_CPU_seconds"] - build_before["controlled_CPU_seconds"]))
        build_after = cost()
        if build_after["wall_seconds"] - build_before["wall_seconds"] > 180 \
                or build_after["controlled_CPU_seconds"] - build_before["controlled_CPU_seconds"] > 90:
            raise TimeoutError("shared dependency plus test build budget")
        raw_elf = read_regular(test_path, 8 << 20)
        if not raw_elf.startswith(b"\x7fELF"):
            raise ValueError("actual direct-rustc native test ELF")
        binary = pin(raw_elf)
        write(artifacts / "CONTROL_TEST.elf", raw_elf)
        (artifacts / "CONTROL_TEST.elf").chmod(0o700)
        write(artifacts / "BUILD_IDENTITY.json", encoded({
            "profile": "direct-installed-rust-1.100.0",
            "compiler": compiler_files["rustc"], "flags": compile_flags,
            "dependency_rlib": dependency_binary, "test_ELF": binary,
            "build_before": build_before, "build_after": build_after,
            "shared_build_CPU_limit": 90, "shared_build_wall_limit": 180,
            "compile_commands": 2, "Cargo_commands": 0, "dependency_test_builds": 0,
            "original_Cargo_manifest_and_lock_retained_as_source_metadata": True,
        }))
        for index, name in enumerate(TESTS):
            phase_name = "05_control_" + str(index + 1)
            phase(phase_name, [
                str(artifacts / "CONTROL_TEST.elf"), name,
                "--exact", "--nocapture", "--test-threads=1",
            ], 20, 10, known_native_leaf=True)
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
        if pin(read_regular(Path(RUSTC), 64 << 20)) != compiler_files["rustc"] \
                or pin(read_regular(dependency_path, 8 << 20)) != dependency_binary:
            raise ValueError("installed compiler or compiled dependency changed during controls")
        total_counts = {}
        for row in control_results:
            for key, count in row["work"]["counts"].items():
                total_counts[key] = total_counts.get(key, 0) + count
        if (total_counts.get("native_binary_op_started", 0),
            total_counts.get("native_relu_word_select", 0),
            total_counts.get("public_exact_reference_action", 0),
            total_counts.get("circuit_final_admission", 0),
            total_counts.get("DAG_final_admission", 0)) != (22, 4, 28, 10, 10):
            raise ValueError("whole predeclared observed work census")
        write(artifacts / "CONTROL_RESULTS.json", encoded({
            "tests": control_results, "summed_main_Work_counts": total_counts,
            "extra_separate_budget_zero_node_attempts": 2,
            "native_returned_words": 26, "expected_nonfinite_return_words": 2,
            "old_compiler_calls": 0, "old_dependency_controls": 0,
            "source_counts_are_not_CPU_costs": True,
        }))
        complete = True
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        report = {
            "schema": "hepta-homogeneous-roundoff-native-control-result-v2",
            "controls_complete": complete, "failure": failure,
            "test_ELF": binary, "compiled_dependency_rlib": dependency_binary,
            "compiler_command_files": compiler_files,
            "phases": phases, "controls_returned_and_parsed": control_results,
            "cost_prefix": cost(), "cost_includes_compiler_observation_build_controls": True,
            "toolchain_install_commands": 0, "Cargo_commands": 0,
            "Runtime_1_95_qualification": False,
            "tail_after_report_unmeasured": True, "command_cleanup_scope": command_cleanup,
            "P_ALL_tree_cleanup_certification": False,
            "pointwise_observed_binary_residual_scope": True,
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
            "schema": "hepta-homogeneous-roundoff-native-final-acceptance-v2",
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
