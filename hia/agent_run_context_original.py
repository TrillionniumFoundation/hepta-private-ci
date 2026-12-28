"""Admit frozen Rust bytes and compile only that original owner projection."""

import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
import resource
import signal
import stat
import subprocess
import threading
import time

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "hia/tests/fixtures/agent_run_context"
RAW_REFERENCE_SHA256 = '51b6235562290ca204586b80868a4de9ff11c0897af1a9b3cab17c2e7f38c86e'
TYPE_NAMES = ("RunPhase", "RunSnapshot", "ContextAttachment", "RunReceipt", "AgentRunError", "RunRecord")
HELPER_NAMES = ("validate_attachment", "validate_identity", "validate_digest", "require_revision",
                "require_live_deadline", "advance_revision", "receipt")
EVIDENCE_FILE_BYTES = 64 * 1024 * 1024
TOOLCHAIN_SCAN_LIMITS = {
    "entries": 4096,
    "entries_per_directory": 1024,
    "total_file_bytes": 2 * 1024 * 1024 * 1024,
    "single_file_bytes": 512 * 1024 * 1024,
    "relative_path_bytes": 1024,
    "depth": 16,
    "wall_seconds": 30,
}
QUALIFICATION_PATHS = (
    'codex-rs/Cargo.toml',
    'codex-rs/hepta-agentd/BUILD.bazel',
    'codex-rs/hepta-agentd/Cargo.toml',
    'codex-rs/hepta-agentd/src/lane_b_context_native.rs',
    'codex-rs/hepta-agentd/src/lane_b_context_native_tests.rs',
    'codex-rs/hepta-agentd/src/lane_b_context_original.rs.txt',
    'codex-rs/hepta-agentd/src/lane_b_runtime.rs',
    'codex-rs/hepta-agentd/src/lib.rs',
    'codex-rs/hepta-agentd/src/state.rs',
    'codex-rs/hepta-agentd/src/state_cognitive_boundary_tests.rs',
    'codex-rs/hepta-agentd/src/state_cognitive_owner.rs',
    'codex-rs/hepta-agentd/src/state_control.rs',
    'codex-rs/hepta-agentd/src/state_federation_control_tests.rs',
    'codex-rs/utils/hia-native/Cargo.toml',
    'codex-rs/utils/hia-native/build.rs',
    'codex-rs/utils/hia-native/src/agent_run_context.rs',
    'codex-rs/utils/hia-native/src/borrowed.rs',
    'codex-rs/utils/hia-native/src/lib.rs',
    'hia/agent_run_context.hepta',
    'hia/agent_run_context_cases.py',
    'hia/agent_run_context_original.py',
    'hia/agent_run_context_report.py',
    'hia/build.py',
    'hia/cargo_build.rs',
    'hia/consumer_manifest.py',
    'hia/fd_archive.py',
    'hia/fd_build.py',
    'hia/joint_module_roles.json',
    'hia/native_archive_backend.py',
    'hia/native_elf_naming_backend.py',
    'hia/native_elf_remainders_backend.py',
    'hia/native_elf_shared_backend.py',
    'hia/native_producer_budget.py',
    'hia/native_source_producer.py',
    'hia/tests/fixtures/agent_run_context/framing.rs',
    'hia/tests/fixtures/agent_run_context/lane_b_runtime.rs.txt',
    'hia/tests/fixtures/agent_run_context/original-reference.json',
    'hia/tests/fixtures/agent_run_context/raw-reference.json',
    'hia/tests/fixtures/agent_run_context/rust-toolchain.toml',
    'hia/tests/native_archive_admission.py',
    'hia/tests/native_elf_naming_admission.py',
    'hia/tests/native_elf_remainders_admission.py',
    'hia/tests/native_elf_shared_admission.py',
    'hia/tests/native_producer_admission.py',
    'hia/tests/test_agent_run_context_abi.py',
    'hia/tests/test_hia_bridge_feature_routes.py',
    'hia/tests/test_network_host_abi.py',
    'hia/tests/toolchain_identity.py',
    'hia/toolchain.json',
    'hia/validate.py',
)


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stable_read(path, *, keep_bytes=False, maximum=EVIDENCE_FILE_BYTES, deadline=None):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= maximum,
            "bounded ordinary file required: " + str(path))
    def stable_key(value):
        return (value.st_dev, value.st_ino, value.st_mode, value.st_size,
                value.st_mtime_ns, value.st_ctime_ns)
    hasher, size, chunks = hashlib.sha256(), 0, []
    with path.open("rb") as stream:
        require(stable_key(os.fstat(stream.fileno())) == stable_key(before), "file changed before reading")
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            require(deadline is None or time.monotonic() <= deadline, "input observation exceeded its time limit")
            size += len(chunk)
            require(size <= maximum, "input observation exceeded its byte limit")
            hasher.update(chunk)
            if keep_bytes:
                chunks.append(chunk)
        require(stable_key(os.fstat(stream.fileno())) == stable_key(before), "file changed while reading")
    require(stable_key(path.lstat()) == stable_key(before) and size == before.st_size,
            "file changed after reading")
    require(deadline is None or time.monotonic() <= deadline, "input observation exceeded its time limit")
    row = {"path": str(path.resolve(strict=True)), "bytes": size, "sha256": hasher.hexdigest()}
    return row, b"".join(chunks) if keep_bytes else None


def identity(path):
    row, _ = stable_read(path)
    return row


def bind(report, path, expected=None):
    row, raw = stable_read(path, keep_bytes=True)
    if expected is not None:
        require(row["bytes"] == expected["bytes"] and row["sha256"] == expected["sha256"],
                "bound input identity differs: " + str(path))
    inputs = report.setdefault("inputs", {})
    require(row["path"] not in inputs or inputs[row["path"]] == row["sha256"],
            "bound input changed before reuse")
    inputs[row["path"]] = row["sha256"]
    return raw


def admit_sources(report):
    contract_path = ROOT / "hia/agent_run_context.buffer_contract.json"
    contract = json.loads(bind(report, contract_path))
    require(contract["schema"] == "codex.hia.agent-run-context.buffer-contract.v2",
            "new context ABI contract required")
    rows = contract["qualification_sources"]
    require(tuple(row["path"] for row in rows) == QUALIFICATION_PATHS,
            "exact ordered context qualification source inventory required")
    kernel = None
    for row in rows:
        require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                and type(row["bytes"]) is int, "source binding fields differ")
        raw = bind(report, ROOT / row["path"], row)
        if "git_blob" in row:
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(blob == row["git_blob"], "qualification Git blob differs: " + row["path"])
        if row["path"] == "hia/agent_run_context.hepta":
            kernel = raw
    require(kernel is not None and digest(kernel) == contract["source_sha256"],
            "kernel identity differs")
    return contract


def original_source(report):
    raw_proof = bind(report, FIXTURE / "raw-reference.json")
    require(digest(raw_proof) == RAW_REFERENCE_SHA256, "frozen raw oracle reference differs")
    proof = json.loads(raw_proof)
    require(proof["schema"] == "codex.hia.agent-run-context.raw-original-reference.v1",
            "unknown original reference")
    original = json.loads(bind(report, FIXTURE / "original-reference.json", proof["original_reference"]))
    require(original["commit"] == "3f4167c505d15a06cb6a3a41d52b0ec507c6920c"
            and original["tree"] == "83692398bd88c81936e229bac234b8598f967fc5",
            "original Rust revision differs")
    raw = bind(report, FIXTURE / "lane_b_runtime.rs.txt", original["original_identity"])
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(blob == original["original_identity"]["git_blob"], "original Git blob differs")
    lines = raw.splitlines(keepends=True)
    blocks = {}
    for name, row in original["blocks"].items():
        block = b"".join(lines[row["start_line"] - 1:row["end_line"]])
        require(len(block) == row["bytes"] and digest(block) == row["sha256"],
                "exact original block differs: " + name)
        blocks[name] = block
    types = []
    for name in TYPE_NAMES:
        derive = lines[original["blocks"][name]["start_line"] - 2]
        require(derive.startswith(b"#[derive(") and derive.endswith(b")]\n"),
                "original derives missing")
        types.append(derive + blocks[name])
    types.append(blocks["RunPhase_impl"])
    type_source = b"\n".join(types)
    owner = (b"struct OriginalCoordinator {\n"
             b"    runs: std::collections::BTreeMap<String, RunRecord>,\n}\n"
             b"impl OriginalCoordinator {\n" + blocks["attach_context"] + b"}\n\n"
             + b"\n".join(blocks[name] for name in HELPER_NAMES))
    for name, data in (("types", type_source), ("owner", owner)):
        require(len(data) == proof["generated_original_fragments"][name]["bytes"]
                and digest(data) == proof["generated_original_fragments"][name]["sha256"],
                "derived original source differs: " + name)
    driver = bind(report, FIXTURE / "framing.rs", proof["framing"])
    combined = type_source + b"\n" + owner + b"\n" + driver
    require(len(combined) == proof["combined_source"]["bytes"]
            and digest(combined) == proof["combined_source"]["sha256"],
            "complete original compilation source differs")
    return combined, proof


def limits():
    return {name: list(resource.getrlimit(getattr(resource, name)))
            for name in ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_STACK")}


def command(report, directory, name, argv, stdin=None):
    """One attempt; every catchable failure uses one bounded group cleanup."""
    stdout, stderr = directory / (name + ".stdout"), directory / (name + ".stderr")
    row = {"name": name, "argv": [str(value) for value in argv], "cwd": str(directory),
           "attempts": 1, "timeout_seconds": 60, "exit_code": None, "timed_out": False,
           "environment_inherited": True, "environment_overrides": {}, "limits_before": limits(),
           "new_process_group": True, "group_cleanup_performed": False,
           "reap_timeout_seconds": 5, "reap_timed_out": False, "terminal": False,
           "log_identity_errors": {}, "operation_error": None,
           "cleanup_attempted": False, "cleanup_reasons": [],
           "process_creation_confirmed": False}
    report.setdefault("original_commands", []).append(row)
    started = time.monotonic()
    process = None
    def cleanup_once(reason):
        row["cleanup_reasons"].append(reason)
        if process is None or row["cleanup_attempted"]:
            return
        row["cleanup_attempted"] = True
        try:
            os.killpg(process.pid, signal.SIGKILL)
            row["group_cleanup_performed"] = True
        except ProcessLookupError:
            row["group_already_exited"] = True
        except BaseException as error:
            row["group_cleanup_error"] = f"{type(error).__name__}: {error}"
        try:
            row["exit_code"] = process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            row["reap_timed_out"] = True
        except BaseException as error:
            row["reap_error"] = f"{type(error).__name__}: {error}"
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            process = subprocess.Popen(row["argv"], cwd=directory, stdin=stdin,
                                       stdout=out, stderr=err, start_new_session=True)
            row["process_creation_confirmed"] = True
            row["pid"] = row["process_group"] = process.pid
            try:
                row["exit_code"] = process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                raise
    except BaseException as error:
        row["operation_error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        try:
            row["limits_after"] = limits()
        except BaseException as error:
            row["limits_after"] = None
            row["limits_after_error"] = f"{type(error).__name__}: {error}"
        if row["operation_error"] is not None or row["exit_code"] != 0 or row["timed_out"]:
            cleanup_once("command did not complete successfully")
        if row["limits_before"] != row["limits_after"]:
            cleanup_once("parent limits could not be confirmed unchanged")
        for key, path in (("stdout", stdout), ("stderr", stderr)):
            try:
                row[key] = identity(path)
            except BaseException as error:
                row["log_identity_errors"][key] = f"{type(error).__name__}: {error}"
        if row["log_identity_errors"]:
            cleanup_once("command log identity admission failed")
        if process is not None:
            try:
                row["terminal"] = process.poll() is not None
            except BaseException as error:
                row["terminal_poll_error"] = f"{type(error).__name__}: {error}"
                cleanup_once("terminal state could not be confirmed")
        row["seconds"] = time.monotonic() - started
    require(row["exit_code"] == 0 and not row["timed_out"], "original command failed: " + name)
    require(row["terminal"] and not row["cleanup_attempted"], "original command required failure cleanup")
    require(not row["log_identity_errors"], "original command logs could not be admitted")
    require(row["limits_before"] == row["limits_after"], "parent resource limits changed")
    return stdout


@contextmanager
def scan_alarm(seconds, observation):
    require(threading.current_thread() is threading.main_thread(), "bounded tool scan requires the main thread")
    require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0),
            "do not replace an existing input-observation timer")
    previous = signal.getsignal(signal.SIGALRM)
    def expired(signum, frame):
        raise TimeoutError("Rust input observation exceeded the fixed 30-second wall limit")
    signal.signal(signal.SIGALRM, expired)
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        observation["timer_and_handler_restored"] = True


def toolchain_snapshot(compiler, sysroot, observation):
    """Observe this compiler and bounded complete lib tree; not the system loader/SDK."""
    started = time.monotonic()
    deadline = started + TOOLCHAIN_SCAN_LIMITS["wall_seconds"]
    observation.update(status="running", limits=dict(TOOLCHAIN_SCAN_LIMITS),
                       observed_entries=0, observed_file_reads=0, observed_file_bytes=0,
                       timer_and_handler_restored=False)
    def checkpoint():
        require(time.monotonic() <= deadline, "Rust input observation wall limit exceeded")
    def file_record(path):
        remaining = TOOLCHAIN_SCAN_LIMITS["total_file_bytes"] - observation["observed_file_bytes"]
        row, _ = stable_read(path, maximum=min(remaining, TOOLCHAIN_SCAN_LIMITS["single_file_bytes"]),
                             deadline=deadline)
        observation["observed_file_reads"] += 1
        observation["observed_file_bytes"] += row["bytes"]
        return row
    try:
        with scan_alarm(TOOLCHAIN_SCAN_LIMITS["wall_seconds"], observation):
            root = sysroot / "lib"
            require(root.is_dir() and not root.is_symlink(), "ordinary Rust library root required")
            compiler_record = file_record(compiler)
            observation["observed_entries"] = 1
            entries, pending = [], [root]
            while pending:
                checkpoint()
                path = pending.pop()
                relative = path.relative_to(sysroot)
                require(len(relative.parts) <= TOOLCHAIN_SCAN_LIMITS["depth"]
                        and len(os.fsencode(relative)) <= TOOLCHAIN_SCAN_LIMITS["relative_path_bytes"],
                        "Rust library path exceeds the admitted shape")
                observation["observed_entries"] += 1
                require(observation["observed_entries"] <= TOOLCHAIN_SCAN_LIMITS["entries"],
                        "Rust library entry limit exceeded")
                mode = path.lstat().st_mode
                row = {"path": str(relative), "mode": stat.S_IMODE(mode)}
                if stat.S_ISLNK(mode):
                    target = path.resolve(strict=True)
                    require(target.is_relative_to(root), "Rust library symlink escapes the bounded lib tree")
                    row.update(kind="symlink", target=os.readlink(path))
                    if target.is_file():
                        row["target_file"] = file_record(target)
                    else:
                        require(target.is_dir(), "unsupported Rust library symlink target")
                elif stat.S_ISREG(mode):
                    row.update(kind="file", **{k: v for k, v in file_record(path).items() if k != "path"})
                elif stat.S_ISDIR(mode):
                    row["kind"] = "directory"
                    children = []
                    with os.scandir(path) as listing:
                        for child in listing:
                            checkpoint()
                            require(len(children) < TOOLCHAIN_SCAN_LIMITS["entries_per_directory"],
                                    "Rust library directory entry limit exceeded")
                            children.append(Path(child.path))
                            require(observation["observed_entries"] + len(pending) + len(children)
                                    <= TOOLCHAIN_SCAN_LIMITS["entries"],
                                    "Rust library pending-entry limit exceeded")
                    pending.extend(reversed(sorted(children)))
                else:
                    raise ValueError("unsupported Rust library input kind")
                entries.append(row)
            checkpoint()
            result = {"schema": "codex.hia.agent-run-context.original-toolchain.v2",
                "compiler": compiler_record, "sysroot": str(sysroot),
                "standard_library_entries": entries, "input_observation_limits": dict(TOOLCHAIN_SCAN_LIMITS),
                "system_sdk_and_linker_closure_fully_bound": False,
                "system_loader_closure_fully_bound": False}
        checkpoint()
        observation["status"] = "passed"
        return result
    except BaseException as error:
        observation.update(status="failed", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        observation["seconds"] = time.monotonic() - started


def compile_original(work, rustc, report):
    report.setdefault("original_toolchain_postcheck_status", "NOT_STARTED")
    try:
        source, proof = original_source(report)
        compiler = rustc.resolve(strict=True)
        compiler_before = identity(compiler)
        sysroot_output = command(report, work, "rust-sysroot", [compiler, "--print", "sysroot"])
        sysroot = Path(sysroot_output.read_text().strip()).resolve(strict=True)
        require((sysroot / "bin/rustc").resolve(strict=True) == compiler,
                "registered compiler must be the actual compiler in the reported sysroot")
        before_scan = report.setdefault("original_toolchain_before_scan", {})
        before = toolchain_snapshot(compiler, sysroot, before_scan)
        require(before["compiler"] == compiler_before, "compiler changed during sysroot query")
        report["original_toolchain"] = {"before_manifest": None,
            "compiler": compiler_before, "sysroot": str(sysroot), "unchanged": False,
            "system_sdk_and_linker_closure_fully_bound": False,
            "system_loader_closure_fully_bound": False,
            "observation_scope": "Registered compiler and bounded complete sysroot/lib only; system loader, SDK, linker and inherited search environment are not fully admitted"}
        before_path = work / "toolchain-before.json"
        with before_path.open("x") as stream:
            json.dump(before, stream, sort_keys=True, indent=2)
            stream.write("\n")
        report["original_toolchain"]["before_manifest"] = identity(before_path)
        path, binary = work / "agent_run_context_original.rs", work / "agent_run_context_original"
        with path.open("xb") as stream:
            stream.write(source)
        report["original_source"] = identity(path)
        require(bind(report, path, report["original_source"]) == source,
                "written original source differs from the bound original extraction")
        argv = [compiler, "--edition=2024", "--crate-name", "agent_run_context_original",
                "-C", "opt-level=2", "-C", "overflow-checks=yes", path, "-o", binary]
        command(report, work, "rust-compile", argv)
        report["original_binary"] = identity(binary)
        bind(report, binary, report["original_binary"])
        report["original_reference_sha256"] = RAW_REFERENCE_SHA256
        return binary, compiler, sysroot, before
    except BaseException as error:
        report.setdefault("original_primary_error", f"{type(error).__name__}: {error}")
        finish_available_toolchain(work, report, pending_error=error)
        raise


def finish_toolchain(work, compiler, sysroot, before, report):
    after_scan = report.setdefault("original_toolchain_after_scan", {})
    after = toolchain_snapshot(compiler, sysroot, after_scan)
    path = work / "toolchain-after.json"
    with path.open("x") as stream:
        json.dump(after, stream, sort_keys=True, indent=2)
        stream.write("\n")
    report["original_toolchain"].update(after_manifest=identity(path), unchanged=after == before,
                                     standard_library_entry_count=len(after["standard_library_entries"]))
    require(after == before, "original Rust toolchain inputs changed")


def finish_available_toolchain(work, report, pending_error=None):
    """One after observation from the fixed admitted before file; preserve failures."""
    status = report.get("original_toolchain_postcheck_status", "NOT_STARTED")
    if status != "NOT_STARTED":
        passed = status == "PASSED"
        require(passed or pending_error is not None, "original toolchain postcheck already failed or is unavailable")
        return passed
    toolchain = report.get("original_toolchain", {})
    expected = toolchain.get("before_manifest")
    if not isinstance(expected, dict):
        report["original_toolchain_postcheck_status"] = "NOT_RUN_NO_ADMITTED_BEFORE"
        require(pending_error is not None, "original toolchain has no admitted before snapshot")
        return False
    report["original_toolchain_postcheck_status"] = "RUNNING"
    report["original_toolchain_postcheck_attempts"] = 1
    try:
        path = work / "toolchain-before.json"
        require(expected.get("path") == str(path), "toolchain before record selected another path")
        actual, raw = stable_read(path, keep_bytes=True)
        require(actual == expected, "admitted toolchain before snapshot changed")
        before = json.loads(raw)
        compiler = Path(toolchain["compiler"]["path"]).resolve(strict=True)
        sysroot = compiler.parent.parent
        require(compiler.name == "rustc" and compiler.parent.name == "bin"
                and toolchain["sysroot"] == before["sysroot"] == str(sysroot)
                and before["compiler"] == toolchain["compiler"],
                "fixed original compiler/sysroot context differs")
        finish_toolchain(work, compiler, sysroot, before, report)
        report["original_toolchain_postcheck_status"] = "PASSED"
        return True
    except BaseException as error:
        toolchain["unchanged"] = False
        report["original_toolchain_postcheck_status"] = "FAILED"
        report["original_toolchain_postcheck_error"] = f"{type(error).__name__}: {error}"
        if pending_error is None:
            raise
        return False
