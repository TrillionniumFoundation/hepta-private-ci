#!/usr/bin/env python3
"""Build and package the frozen comparison; never execute a scientific model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import signal
import subprocess
import time
import zipfile

PREFIX = "tools/hcsn/reflected_comparison_20261221/"
NATIVE = [PREFIX + name + ".rs" for name in (
    "comparison", "coordinates", "records", "batch", "preflight", "candidates",
    "training", "direct", "direct_targets", "direct_solver")]
DEPENDENCIES = [
    "codex-rs/hepta-neuron/src/hcsn_qvi.rs",
    "tools/hcsn/reflected_boundary_20261221/reflected_ops.rs",
    *["tools/hcsn/reflected_network_20261221/" + name + ".rs" for name in
      ("data", "network", "reverse", "reverse_law", "reverse_phase")],
]
SUPPORT = [PREFIX + name for name in (
    "EXECUTION_PROTOCOL.json", "API.md", "README.md", "DIRECT_METHOD.md",
    "PACKAGE_FORMAT.md", "HOST_CONTRACT_REVIEW.md", "RUN_PLAN.template.json", "run_comparison.py",
    "cloud_bootstrap.py", "build_package.py")]


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def row(path, name):
    return {"path": name, "bytes": path.stat().st_size, "sha256": digest(path)}


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def require_compiler_ownership():
    """Linux lifecycle: this caller must exclusively wait/reap the compiler PID."""
    if (not all(hasattr(os, name) for name in ("waitid", "P_PID", "WEXITED", "WNOHANG", "WNOWAIT"))
            or signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL):
        raise RuntimeError("compiler cleanup requires default SIGCHLD and exclusive child ownership")


def wait_compiler_leader(process, timeout):
    """Observe the leader's exit without releasing its PID/process-group identity."""
    deadline = time.monotonic() + timeout
    while os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is None:
        left = deadline - time.monotonic()
        if left <= 0:
            raise subprocess.TimeoutExpired(process.args, timeout)
        time.sleep(min(0.05, left))


def stop_compiler(process):
    """Send every mutating group signal while the exclusively owned leader is unreaped."""
    require_compiler_ownership()
    if process.returncode is not None:
        raise RuntimeError("compiler leader ownership already released")
    # Fail closed if another waiter has already reaped this PID. No external
    # waiter/reaper may act on this child during the entire lifecycle.
    os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    result = {"process_group_id": process.pid, "signals": [],
              "termination_confirmed": False, "leader_exit_code": None}

    def group_exists():
        try:
            os.killpg(process.pid, 0)
            return True
        except ProcessLookupError:
            return False

    for signum in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, signum)
            result["signals"].append(signal.Signals(signum).name)
        except ProcessLookupError:
            pass
        if signum == signal.SIGTERM:
            try:
                wait_compiler_leader(process, 3)
            except subprocess.TimeoutExpired:
                pass
    # SIGKILL precedes the only reap, including when SIGTERM exited the leader.
    # Subsequent signal 0 probes are read-only and never trigger another kill.
    result["leader_exit_code"] = process.wait(timeout=3)
    deadline = time.monotonic() + 3
    while group_exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    result["process_group_absent"] = not group_exists()
    result["termination_confirmed"] = (result["leader_exit_code"] is not None
                                        and result["process_group_absent"])
    return result


def compile_once(command, source, out, record):
    attempt = {"argv": command, "cwd": str(source), "kind": "compile_only",
               "status": "attempted", "started": False, "timeout_seconds": 180,
               "exit_code": None, "exit_code_known": False,
               "termination": None,
               "cpu_scope": "RUSAGE_CHILDREN delta for reaped children; unreported descendant CPU is not imputed"}
    record["commands"].append(attempt)
    save(out / "BUILD_RECEIPT.json", record)
    before, usage = time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    try:
        require_compiler_ownership()
        with (out / "BUILD_STDOUT.log").open("wb") as stdout, (out / "BUILD_STDERR.log").open("wb") as stderr:
            process = subprocess.Popen(command, cwd=source, stdout=stdout, stderr=stderr,
                                       start_new_session=True)
            attempt.update(status="running", started=True, pid=process.pid,
                           process_group_id=process.pid)
            save(out / "BUILD_RECEIPT.json", record)
            wait_compiler_leader(process, 180)
            attempt["status"] = "returned"
    except BaseException as error:
        attempt.update(status=("timed_out" if isinstance(error, subprocess.TimeoutExpired)
                               else "interrupted" if process is not None else "not_started"),
                       error_type=type(error).__name__, error=str(error))
        raise
    finally:
        if process is not None:
            try:
                attempt["termination"] = stop_compiler(process)
            except BaseException as stop_error:
                attempt["termination"] = {"termination_confirmed": False,
                    "error_type": type(stop_error).__name__, "error": str(stop_error)}
        exit_code = process.returncode if process is not None else None
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        attempt.update(exit_code=exit_code, exit_code_known=exit_code is not None,
            wall_seconds=time.monotonic()-before,
            cpu_seconds=(after.ru_utime-usage.ru_utime)+(after.ru_stime-usage.ru_stime))
        save(out / "BUILD_RECEIPT.json", record)
    if not attempt["termination"]["termination_confirmed"]:
        raise RuntimeError("native compiler cleanup unconfirmed; logs and source retained")
    if process.returncode != 0:
        raise RuntimeError("native compilation failed; logs and source retained")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--format-receipt", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        raise ValueError("source commit must be a full immutable GitHub commit")
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("this frozen build targets Linux x86_64")
    repository, out = args.repository.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = out / "source"
    source.mkdir()
    start = time.monotonic()
    record = {"schema": "hepta.hcsn.reflected-comparison.build.v1",
              "status": "started", "source_commit": args.source_commit,
              "source_identity_scope": "enumerated files; local Git checkout HEAD is not asserted",
              "scientific_model_calls": 0, "training_updates": 0,
              "host": {"machine": platform.machine(), "platform": platform.platform(),
                       "libc": platform.libc_ver()}, "commands": []}
    save(out / "BUILD_RECEIPT.json", record)
    try:
        original = []
        for name in NATIVE + DEPENDENCIES + SUPPORT:
            path = repository / name
            if path.is_symlink() or not path.is_file():
                raise ValueError("missing or linked source: " + name)
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            original.append(row(target, name))
        record["source_files"] = original
        rustc = args.rustc.resolve()
        version = subprocess.run([str(rustc), "--version", "--verbose"],
                                 capture_output=True, text=True, check=True, timeout=15)
        (out / "COMPILER_VERSION.txt").write_text(version.stdout)
        if not version.stdout.startswith("rustc 1.95.0 "):
            raise ValueError("frozen comparison compiler must be Rust 1.95.0")
        record["compiler"] = {"path": str(rustc), "sha256": digest(rustc),
                              "version": version.stdout, "scope": "compiler executable and declared version; not a complete toolchain hash"}
        affinity = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {affinity[0]})
        record["host"].update(affinity_before=affinity, affinity_after=sorted(os.sched_getaffinity(0)))
        command = [str(rustc), "--edition=2024", "-O", PREFIX + "comparison.rs", "-o", str(out / "comparison")]
        compile_once(command, source, out, record)
        binary = out / "comparison"
        record["binary"] = row(binary, "comparison")
        elf = subprocess.run(["readelf", "--version-info", str(binary)],
                             capture_output=True, text=True, check=True, timeout=15)
        (out / "ELF_VERSION_INFO.txt").write_text(elf.stdout)
        versions = sorted(set(re.findall(r"GLIBC_(\d+(?:\.\d+)+)", elf.stdout)),
                          key=lambda value: tuple(map(int, value.split("."))))
        if not versions or any(tuple(map(int, value.split("."))) > (2, 39) for value in versions):
            raise ValueError("required ELF GLIBC versions are unverified or exceed observed Colab glibc 2.39")
        record["abi"] = {"required_glibc_versions": versions,
                         "observed_metadata_glibc": "2.39",
                         "version_requirement_within_observation": True,
                         "target_cpu_native": False,
                         "scope": "ELF version requirement check; scientific executable has not been run"}
        for item in original:
            if row(source / item["path"], item["path"]) != item:
                raise ValueError("source snapshot changed during compilation")
        record["status"] = "compiled_and_abi_checked"
    except BaseException as error:
        record.update(status="build_failed", error_type=type(error).__name__, error=str(error),
                      wall_seconds_before_final_receipt=time.monotonic()-start)
        save(out / "BUILD_RECEIPT.json", record)
        raise
    record["wall_seconds_before_packaging"] = time.monotonic()-start
    save(out / "BUILD_RECEIPT.json", record)
    packaging_start, packaging_cpu = time.monotonic(), time.process_time()
    packaging = {"schema": "hepta.hcsn.reflected-comparison.packaging.v1",
                 "status": "started", "scientific_model_calls": 0,
                 "training_updates": 0, "scope": "external receipt; never mutates sealed BUILD_RECEIPT or ZIP members"}
    archive_path = out / "CLOUD_INPUTS.zip"
    try:
        save(out / "PACKAGING_RECEIPT.json", packaging)
        entries = [(source / name, name) for name in NATIVE + DEPENDENCIES + SUPPORT]
        entries += [(out / name, name) for name in ("comparison", "BUILD_RECEIPT.json",
            "BUILD_STDOUT.log", "BUILD_STDERR.log", "COMPILER_VERSION.txt", "ELF_VERSION_INFO.txt")]
        if args.format_receipt:
            shutil.copyfile(args.format_receipt, out / "FORMAT_RECEIPT.json")
            entries.append((out / "FORMAT_RECEIPT.json", "FORMAT_RECEIPT.json"))
        manifest = {"schema": "hepta.hcsn.reflected-comparison.package.v1",
                    "source_commit": args.source_commit, "binary_path": "comparison",
                    "owner_path": PREFIX + "run_comparison.py",
                    "protocol_path": PREFIX + "EXECUTION_PROTOCOL.json",
                    "build_receipt": {"path": "BUILD_RECEIPT.json"},
                    "files": [row(path, name) for path, name in entries]}
        save(out / "INPUT_MANIFEST.json", manifest)
        packaging["stage"] = "writing_archive"
        save(out / "PACKAGING_RECEIPT.json", packaging)
        archive_start = time.monotonic()
        with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path, name in entries:
                archive.write(path, name)
            archive.write(out / "INPUT_MANIFEST.json", "INPUT_MANIFEST.json")
        packaging["archive_seconds"] = time.monotonic()-archive_start
        packaging["archive"] = row(archive_path, "CLOUD_INPUTS.zip")
        if archive_path.stat().st_size > 32*1024*1024:
            raise ValueError("source package exceeds frozen download bound; no scientific execution")
        identity = {"schema": "hepta.hcsn.reflected-comparison.package-identity.v1",
                    **packaging["archive"],
                    "package_manifest_sha256": digest(out / "INPUT_MANIFEST.json"),
                    "protocol_sha256": digest(source / PREFIX / "EXECUTION_PROTOCOL.json"),
                    "source_commit": args.source_commit, "scientific_model_calls": 0,
                    "archive_seconds": packaging["archive_seconds"],
                    "builder_wall_seconds": time.monotonic()-start}
        save(out / "PACKAGE_IDENTITY.json", identity)
        packaging.update(status="completed", stage="identity_written", artifact_complete=True)
    except BaseException as error:
        packaging.update(status="packaging_failed", artifact_complete=False,
                         error_type=type(error).__name__, error=str(error))
        if archive_path.is_file():
            try:
                packaging["retained_archive"] = row(archive_path, "CLOUD_INPUTS.zip")
            except OSError as inspect_error:
                packaging["retained_archive"] = {"path": "CLOUD_INPUTS.zip", "identity_known": False,
                                                 "error": str(inspect_error)}
        raise
    finally:
        packaging.update(wall_seconds=time.monotonic()-packaging_start,
                         owner_cpu_seconds=time.process_time()-packaging_cpu,
                         builder_wall_seconds_through_packaging=time.monotonic()-start)
        save(out / "PACKAGING_RECEIPT.json", packaging)
    print(json.dumps(identity, sort_keys=True))


if __name__ == "__main__":
    main()
