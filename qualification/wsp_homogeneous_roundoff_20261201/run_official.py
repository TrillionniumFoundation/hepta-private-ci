#!/usr/bin/env python3
"""Source-only DRAFT: one public build, three exact native tests, no model APIs."""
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
DEPENDENCY = "qualification/wsp_homogeneous_belief_circuit_20261201"
TOOLCHAIN = "1.95.0"
CPU = 200
WALL = 420
MAX_ARCHIVE = 16 << 20
SETUP_SINGLE_FILE = 1 << 30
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
    if protocol.get("schema") != "hepta-homogeneous-roundoff-native-control-protocol-v1" \
            or protocol.get("status") != "FROZEN_FOR_ONE_PUBLIC_NATIVE_CONTROL_RUN":
        raise ValueError("DRAFT refuses every command")
    limits_expected = {
        "controlled_CPU_seconds": CPU, "controlled_wall_seconds": WALL,
        "single_process_address_space_bytes": 2 << 30,
        "setup_single_file_bytes": SETUP_SINGLE_FILE,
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
            relative = MODULE + "/" + name
            source_locations[relative] = root / name
            sources[relative] = read_regular(root / name, 1 << 20)
            if pin(sources[relative]) != protocol["executable_sources"][name]:
                raise ValueError("own executable source whole pin")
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
        cargo_home = out / "cargo-home"
        cargo_home.mkdir()
        # Cargo searches ancestor config files. Refuse even a surprising runner
        # config instead of silently allowing injected flags or compiler wrappers.
        for ancestor in (staged_root, *staged_root.parents, cargo_home):
            for name in ("config", "config.toml"):
                if (ancestor / ".cargo" / name).exists():
                    raise ValueError("unexpected Cargo ancestor configuration")
        if not os.environ.get("PATH") or not os.environ.get("HOME"):
            raise ValueError("official setup PATH/HOME missing")
        child_environment.update(
            PATH=os.environ["PATH"], HOME=os.environ["HOME"],
            LANG="C.UTF-8", LC_ALL="C.UTF-8",
            CARGO_HOME=str(cargo_home), CARGO_TARGET_DIR=str(out / "target"),
            CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS="1",
        )
        if os.environ.get("RUSTUP_HOME"):
            child_environment["RUSTUP_HOME"] = os.environ["RUSTUP_HOME"]
        write(artifacts / "CHILD_ENVIRONMENT_POLICY.json", encoded({
            "passed_environment_keys": sorted(child_environment),
            "no_other_inherited_environment_variables": True,
            "fresh_CARGO_HOME_and_no_ancestor_Cargo_config": True,
            "compiler_wrappers_and_RUSTFLAGS_not_passed": True,
            "GitHub_provider_or_user_tokens_not_passed": True,
            "system": platform.system(), "machine": platform.machine(),
        }))
        phase("01_toolchain", ["rustup", "toolchain", "install", TOOLCHAIN, "--profile", "minimal"],
              180, 60, SETUP_SINGLE_FILE)
        phase("02_rustc", ["rustc", "+" + TOOLCHAIN, "--version", "--verbose"], 10, 5)
        phase("03_cargo", ["cargo", "+" + TOOLCHAIN, "--version"], 10, 5)
        phase("03_rustc_path", ["rustup", "which", "--toolchain", TOOLCHAIN, "rustc"], 10, 5)
        compiler_path = Path(read_regular(artifacts / "logs/03_rustc_path.stdout", 1 << 20).decode().strip())
        compiler_raw = read_regular(compiler_path, 64 << 20)
        compiler_text = read_regular(artifacts / "logs/02_rustc.stdout", 1 << 20).decode()
        if not compiler_path.is_absolute() or not compiler_raw.startswith(b"\x7fELF") \
                or not compiler_text.startswith("rustc " + TOOLCHAIN + " ") \
                or "\nhost: x86_64-unknown-linux-gnu\n" not in compiler_text:
            raise ValueError("actual fixed compiler executable/version/host identity")
        write(artifacts / "TOOLCHAIN_OBSERVATION.json", encoded({
            "rustc": pin(compiler_raw), "rustc_verbose": compiler_text,
            "cargo_version": read_regular(artifacts / "logs/03_cargo.stdout", 1 << 20).decode(),
            "whole_toolchain_dependency_closure_certified": False,
        }))
        phase("04_build", [
            "cargo", "+" + TOOLCHAIN, "test", "--locked", "--release", "--lib",
            "--no-run", "--message-format=json",
        ], 180, 90)
        candidates = []
        for line in read_regular(artifacts / "logs/04_build.stdout", MAX_ARCHIVE).decode().splitlines():
            message = json.loads(line)
            if message.get("reason") == "compiler-artifact" \
                    and message.get("profile", {}).get("test") is True \
                    and message.get("executable") is not None:
                if message.get("target", {}).get("name") != "hepta_homogeneous_roundoff_public":
                    raise ValueError("unexpected dependency or other test executable")
                candidates.append(Path(message["executable"]))
        if len(candidates) != 1 or (out / "target").resolve() not in candidates[0].resolve().parents:
            raise ValueError("one root-package test ELF under the private target directory")
        raw_elf = read_regular(candidates[0], 8 << 20)
        if not raw_elf.startswith(b"\x7fELF"):
            raise ValueError("actual native test ELF")
        binary = pin(raw_elf)
        write(artifacts / "CONTROL_TEST.elf", raw_elf)
        (artifacts / "CONTROL_TEST.elf").chmod(0o700)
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
            "schema": "hepta-homogeneous-roundoff-native-control-result-v1",
            "controls_complete": complete, "failure": failure,
            "test_ELF": binary, "phases": phases, "controls_returned_and_parsed": control_results,
            "cost_prefix": cost(), "cost_includes_setup_build_controls": True,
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
            "schema": "hepta-homogeneous-roundoff-native-final-acceptance-v1",
            "controls_complete": complete, "observed_budget_passed": final_budget_passed,
            "archive_cap_passed": len(raw_archive) <= MAX_ARCHIVE,
            "controlled_run_accepted": final_accepted, "archive": archive_pin,
            "members": len(members), "cost_after_archive_read_and_hash": final_cost,
            "observed_cost_covers": "source admission, setup, build, controls, member hashes, compression, full ZIP read and SHA256",
            "original_RESULT_and_archive_unchanged": True,
            "final_receipt_write_stdout_upload_job_exit_tail": "UNKNOWN",
            "official_terminal_and_independent_archive_readback_still_required": True,
        }
        write(out / "FINAL_ACCEPTANCE.json", encoded(final_acceptance))
        print(json.dumps(final_acceptance, sort_keys=True))
    return 0 if final_accepted else (2 if not final_budget_passed else 1)


if __name__ == "__main__":
    raise SystemExit(main())
