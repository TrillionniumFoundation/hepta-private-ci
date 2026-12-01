#!/usr/bin/env python3
"""DRAFT-gated public-only build and exactly two native controls; no model APIs."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import time
import zipfile

CPU = 150
WALL = 300
TOOLCHAIN = "1.95.0"
MAX_ARCHIVE = 32 << 20
SETUP_SINGLE_FILE = 1 << 30
BUILD_CONTROL_SINGLE_FILE = 128 << 20


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def main():
    started_cpu, started_wall = time.process_time(), time.monotonic()
    initial_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    os.umask(0o077)
    if len(sys.argv) != 4 or not sys.dont_write_bytecode:
        raise ValueError("require -B, protocol, complete protocol SHA and new output")
    protocol_path, expected_sha, output_path = sys.argv[1:]
    raw = Path(protocol_path).read_bytes()
    protocol = json.loads(raw)
    if hashlib.sha256(raw).hexdigest() != expected_sha or len(expected_sha) != 64:
        raise ValueError("protocol identity")
    if protocol.get("status") != "FROZEN_FOR_ONE_PUBLIC_NATIVE_CONTROL_RUN":
        raise ValueError("DRAFT refuses every command")
    if protocol.get("toolchain") != TOOLCHAIN or protocol.get("limits") != {
        "controlled_CPU_seconds": CPU, "controlled_wall_seconds": WALL,
        "single_process_address_space_bytes": 2 << 30,
        "setup_single_file_bytes": SETUP_SINGLE_FILE,
        "build_control_single_file_bytes": BUILD_CONTROL_SINGLE_FILE,
        "artifact_bytes": MAX_ARCHIVE,
    }:
        raise ValueError("fixed build/control scope")
    required = {"Cargo.toml", "Cargo.lock", "src/lib.rs", "src/rational.rs",
                "src/reference.rs", "src/controls.rs", "run_official.py"}
    if set(protocol.get("executable_sources", {})) != required:
        raise ValueError("exact source set")
    root = Path(__file__).resolve().parent
    sources = {}
    for name, expected in protocol["executable_sources"].items():
        p = root / name
        st = p.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_size > 1 << 20:
            raise ValueError("regular bounded source")
        sources[name] = p.read_bytes()
        if pin(sources[name]) != expected:
            raise ValueError("source whole pin")
    if sources["src/controls.rs"].count(b"#[test]") != 2:
        raise ValueError("exactly two public tests")
    out = Path(output_path)
    if not out.is_absolute() or out.is_symlink():
        raise ValueError("absolute fresh output")
    out.mkdir(mode=0o700)
    artifacts = out / "artifact"
    artifacts.mkdir()
    write(artifacts / "PROTOCOL.original.json", raw)
    for name, body in sources.items():
        write(artifacts / "source" / name, body)
    phases = []
    complete = False
    failure = None
    binary = None
    final_accepted = False
    final_budget_passed = False
    command_cleanup = "NO_COMMAND_STARTED"

    def cost():
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        child = usage.ru_utime + usage.ru_stime - initial_children.ru_utime - initial_children.ru_stime
        own = time.process_time() - started_cpu
        return {"self_CPU_seconds": own, "waited_child_CPU_seconds": child,
                "controlled_CPU_seconds": own + child,
                "wall_seconds": time.monotonic() - started_wall}

    def phase(name, argv, max_wall, max_cpu, file_limit=BUILD_CONTROL_SINGLE_FILE):
        nonlocal command_cleanup
        before = cost()
        remaining_wall = min(max_wall, WALL - before["wall_seconds"])
        remaining_cpu = min(max_cpu, CPU - before["controlled_CPU_seconds"])
        if remaining_wall <= 0 or remaining_cpu <= 0:
            raise TimeoutError("whole build/control budget")
        row = {"name": name, "argv": argv, "before": before, "exit_code": None,
               "started": False, "finished": False, "single_file_limit_bytes": file_limit}
        phases.append(row)
        write(artifacts / "logs" / (name + ".intent.json"), encoded(row))

        def limits():
            soft = max(1, math.ceil(remaining_cpu))
            resource.setrlimit(resource.RLIMIT_CPU, (soft, soft + 1))
            resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
            resource.setrlimit(resource.RLIMIT_FSIZE, (file_limit, file_limit))

        env = dict(os.environ)
        env.update(CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true",
                   CARGO_TARGET_DIR=str(out / "target"),
                   HOMOGENEOUS_EVIDENCE_DIR=str(artifacts / "controls"))
        row["started"] = True
        command_cleanup = "COMMAND_IN_PROGRESS"
        try:
            with (artifacts / "logs" / (name + ".stdout")).open("xb") as stdout, \
                 (artifacts / "logs" / (name + ".stderr")).open("xb") as stderr:
                process = subprocess.run(argv, cwd=artifacts / "source", env=env,
                                         stdout=stdout, stderr=stderr, preexec_fn=limits,
                                         timeout=remaining_wall, check=False)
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
            if name != "05_two_controls":
                command_cleanup = "UNKNOWN_ON_COMMAND_EXCEPTION_NO_TREE_CLEANUP_CLAIM"
            raise RuntimeError("public command failed: " + name)
        if row["after"]["controlled_CPU_seconds"] > CPU or row["after"]["wall_seconds"] > WALL:
            raise TimeoutError("whole budget after returned command")

    try:
        phase("01_toolchain", ["rustup", "toolchain", "install", TOOLCHAIN, "--profile", "minimal"],
              150, 60, SETUP_SINGLE_FILE)
        phase("02_rustc", ["rustc", "+" + TOOLCHAIN, "--version", "--verbose"], 10, 5)
        phase("03_cargo", ["cargo", "+" + TOOLCHAIN, "--version"], 10, 5)
        phase("03_rustc_path", ["rustup", "which", "--toolchain", TOOLCHAIN, "rustc"], 10, 5)
        compiler_path = Path((artifacts / "logs/03_rustc_path.stdout").read_text().strip())
        compiler_stat = compiler_path.stat()
        if not stat.S_ISREG(compiler_stat.st_mode) or compiler_stat.st_size > 64 << 20:
            raise ValueError("bounded actual compiler executable")
        compiler_raw = compiler_path.read_bytes()
        compiler_text = (artifacts / "logs/02_rustc.stdout").read_text()
        if not compiler_path.is_absolute() or not compiler_raw.startswith(b"\x7fELF") \
                or not compiler_text.startswith("rustc " + TOOLCHAIN + " "):
            raise ValueError("actual fixed compiler identity")
        write(artifacts / "TOOLCHAIN_OBSERVATION.json", encoded({
            "rustc": pin(compiler_raw), "rustc_verbose": compiler_text,
            "cargo_version": (artifacts / "logs/03_cargo.stdout").read_text(),
            "whole_toolchain_dependency_closure_certified": False,
        }))
        phase("04_build", ["cargo", "+" + TOOLCHAIN, "test", "--locked", "--release", "--lib",
                           "--no-run", "--message-format=json"], 120, 60)
        candidates = []
        for line in (artifacts / "logs/04_build.stdout").read_text().splitlines():
            message = json.loads(line)
            if message.get("reason") == "compiler-artifact" and message.get("profile", {}).get("test") is True \
                    and message.get("executable") is not None:
                candidates.append(Path(message["executable"]))
        if len(candidates) != 1 or (out / "target").resolve() not in candidates[0].resolve().parents:
            raise ValueError("unique actual test ELF")
        raw_elf = candidates[0].read_bytes()
        if not raw_elf.startswith(b"\x7fELF") or len(raw_elf) > 16 << 20:
            raise ValueError("bounded native ELF")
        binary = pin(raw_elf)
        write(artifacts / "CONTROL_TEST.elf", raw_elf)
        (artifacts / "CONTROL_TEST.elf").chmod(0o700)
        (artifacts / "controls").mkdir()
        phase("05_two_controls", [str(artifacts / "CONTROL_TEST.elf"), "--test-threads=1", "--nocapture"], 30, 10)
        text = (artifacts / "logs/05_two_controls.stdout").read_text()
        rows = []
        for line in text.splitlines():
            at = line.find('{"control":')
            if at >= 0:
                rows.append(json.loads(line[at:]))
        if sorted((r["control"], r["status"]) for r in rows) != [(1, "PASS"), (2, "PASS")]:
            raise ValueError("two actual public control receipts")
        if "2 passed; 0 failed" not in text:
            raise ValueError("native harness exact successful count")
        for name, original in sources.items():
            if (root / name).read_bytes() != original or (artifacts / "source" / name).read_bytes() != original:
                raise ValueError("source changed")
        complete = True
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        report = {"schema": "hepta-homogeneous-public-native-control-result-v1", "complete": complete,
                  "failure": failure, "test_ELF": binary, "phases": phases, "cost_prefix": cost(),
                  "cost_includes_toolchain_build_and_controls": True, "tail_after_report_unmeasured": True,
                  "command_cleanup_scope": command_cleanup,
                  "P_ALL_tree_cleanup_certification": False,
                  "public_mechanism_only": True, "private_checkpoint_calls": 0,
                  "model_downloads": 0, "training_calls": 0, "random_draws": 0,
                  "hardware_F32_F64_parity_claim": False,
                  "production_authority": False, "automatic_retry": False}
        write(artifacts / "RESULT.json", encoded(report))
        if command_cleanup == "UNKNOWN_ON_COMMAND_EXCEPTION_NO_TREE_CLEANUP_CLAIM":
            # Never traverse logs/targets with an unproven writer after a failed
            # build command. Keep them in place and publish only our own receipt.
            write(out / "ENVELOPE_FAILURE.json", encoded({
                "complete": False, "result": report, "archive_readback_not_attempted": True,
                "unknown_writer_directory_not_traversed": True, "prefix_deleted": False,
            }))
            return 2
        members = sorted(p for p in artifacts.rglob("*") if p.is_file())
        total = sum(p.stat().st_size for p in members)
        if total > MAX_ARCHIVE:
            write(out / "ARCHIVE_REFUSAL.json", encoded({"complete": False, "retained_bytes": total,
                                                         "reason": "artifact cap", "prefix_deleted": False}))
            return 2
        with zipfile.ZipFile(out / "RESULTS.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in members:
                archive.write(path, path.relative_to(artifacts).as_posix())
        raw_archive = (out / "RESULTS.zip").read_bytes()
        archive_pin = pin(raw_archive)
        final_cost = cost()
        final_budget_passed = (final_cost["controlled_CPU_seconds"] <= CPU
                               and final_cost["wall_seconds"] <= WALL)
        final_accepted = complete and final_budget_passed
        final_acceptance = {
            "schema": "hepta-homogeneous-public-native-final-acceptance-v1",
            "controls_complete": complete, "observed_budget_passed": final_budget_passed,
            "controlled_run_accepted": final_accepted, "archive": archive_pin,
            "members": len(members), "cost_after_archive_read_and_hash": final_cost,
            "observed_cost_covers": "source admission, setup, build, controls, archive compression, full archive read and SHA256",
            "original_RESULT_and_archive_unchanged": True,
            "final_receipt_write_stdout_upload_job_exit_tail": "UNKNOWN",
            "official_terminal_and_independent_archive_readback_still_required": True,
        }
        write(out / "FINAL_ACCEPTANCE.json", encoded(final_acceptance))
        print(json.dumps(final_acceptance, sort_keys=True))
    return 0 if final_accepted else (2 if not final_budget_passed else 1)


if __name__ == "__main__":
    raise SystemExit(main())
