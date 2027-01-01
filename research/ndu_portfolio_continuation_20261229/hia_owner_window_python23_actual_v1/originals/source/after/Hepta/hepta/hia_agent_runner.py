"""A disposable scalar / owned-byte-snapshot native runner.

HIA tools pass only reverified retained images and server-derived signatures.
Every child has an address-space/CPU limit, a wall deadline, its own process
group, and Linux parent-death SIGKILL. No native program runs in the worker.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import ctypes
from hashlib import sha256
import json
import math
import mmap
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import tempfile
import time

from .hia_agent_store import AgentRejected, reject, stable_read, wire
from .hia_agent_buffers import (PROFILE as BUFFER_PROFILE, buffer_bytes,
                               buffer_observation, validate_cases)
from .hia_native_byte_abi import LOANS
from .hia_evaluation_progress import EntryProgress, inherited_progress
from .hia_evaluation_window import MAX_NS, secondary

_CTYPES = {"i8": ctypes.c_int8, "u8": ctypes.c_uint8, "i16": ctypes.c_int16,
    "u16": ctypes.c_uint16, "i32": ctypes.c_int32, "u32": ctypes.c_uint32,
    "i64": ctypes.c_int64, "u64": ctypes.c_uint64, "isize": ctypes.c_int64,
    "usize": ctypes.c_uint64, "bool": ctypes.c_uint8}


def _child_setup(parent_pid, memory_bytes, cpu_seconds, *, observe_own_memory=False):
    # Runs after exec, never in a fork preexec hook: consumer threads cannot
    # deadlock on a lock inherited from another thread. Checking PPID after
    # prctl also closes parent death before this fixed runner's initialization.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent_pid:
        os._exit(125)
    resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    # Capture only our own read-only memory observation descriptor before
    # nondumpable procfs permissions become root-owned. No dump protection is
    # relaxed, and ordinary native/reference modes do not retain this handle.
    memory_fd = (os.open("/proc/self/mem", os.O_RDONLY | os.O_CLOEXEC)
                 if observe_own_memory else None)
    # RLIMIT_CORE=0 alone does not suppress a piped Linux core_pattern handler.
    # Real UD2 traps must be observed within the existing deadline, without a
    # crash collector retaining native input/output mappings after termination.
    try:
        if libc.prctl(4, 0, 0, 0, 0) != 0 or libc.prctl(3, 0, 0, 0, 0) != 0:
            os._exit(125)
        resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024, 8 * 1024 * 1024))
    except BaseException:
        if memory_fd is not None:
            os.close(memory_fd)
        raise
    return memory_fd


def _execution_module(mode):
    """Select only the two administrator-enabled finite execution owners."""
    from . import hia_agent_selfhost_execution as scalar
    if mode == scalar.MODE:
        return scalar
    if mode == "scalar-call-loaded-execution":
        from . import hia_agent_scalar_call_execution as calls
        return calls
    if mode == "selfhost-scalar-leaf-execution":
        from . import hia_agent_leaf_execution as leaf
        return leaf
    return None


def _execution_temporary_root(root):
    """Accept only an explicit administrator-owned canonical directory."""
    if root is None:
        return None
    try:
        supplied = Path(root)
        info = supplied.lstat()
        if (not supplied.is_absolute() or not stat.S_ISDIR(info.st_mode)
                or supplied.resolve(strict=True) != supplied
                or info.st_uid != os.geteuid() or info.st_mode & 0o022):
            raise ValueError("unsafe execution scratch parent")
    except (OSError, TypeError, ValueError, RuntimeError):
        reject("E_HIA_EXECUTION_STORAGE",
               "execution scratch parent must be canonical, owned and not writable by other users",
               "execution")
    return supplied


def run_native_batch(artifact_bytes, signatures, cases, *, warmup=0, repetitions=1,
                     timeout_ms=30000, memory_bytes=256 * 1024 * 1024, _mode="native",
                     foreign_buffer_exports=(), capture_buffers=False, _execution_inputs=None,
                     _temporary_root=None, _deadline_ns=None, _progress=None):
    if (_deadline_ns is not None or _progress is not None) and _mode not in ("native", "reference"):
        reject("E_HIA_EXECUTION_PROFILE", "evaluation window v1 covers ordinary Linux native/reference batches only")
    if _deadline_ns is not None and (type(_deadline_ns) is not int or not 1 <= _deadline_ns <= MAX_NS):
        reject("E_HIA_EVALUATION_CLOCK", "invalid absolute subprocess cap")
    if _mode == "macos-arm64-scalar-executable":
        from .hia_macos_scalar_execution import run_macos_scalar_batch
        return run_macos_scalar_batch(artifact_bytes, signatures, cases,
            image=_execution_inputs, warmup=warmup, repetitions=repetitions,
            timeout_ms=timeout_ms, memory_bytes=memory_bytes,
            foreign_buffer_exports=foreign_buffer_exports, capture_buffers=capture_buffers,
            scratch_parent=_temporary_root)
    if sys.platform != "linux" or not 64 * 1024 * 1024 <= memory_bytes <= 4 * 1024 * 1024 * 1024:
        reject("E_HIA_EXECUTION_PROFILE", "native execution requires Linux and 64 MiB..4 GiB address-space budget")
    if timeout_ms <= 0:
        return {"status": "budget_exceeded", "termination_confirmed": True,
                "started": False, "wall_ns": "0", "returncode": None, "report": None}
    started = time.monotonic_ns()
    deadline = started + timeout_ms * 1_000_000
    if _deadline_ns is not None:
        deadline = min(deadline, _deadline_ns)
        if time.monotonic_ns() >= deadline:
            return {"status": "budget_exceeded", "termination_confirmed": True,
                    "started": False, "wall_ns": str(time.monotonic_ns() - started),
                    "returncode": None, "report": None}
    from .hia_agent_selfhost_execution import ExecutionResultRejected
    execution = _execution_module(_mode)
    if _mode == "native" or execution is not None:
        validate_cases(signatures, cases)
    if (execution is not None) != (_execution_inputs is not None):
        reject("E_HIA_EXECUTION_PROFILE", "the selected selfhost mode requires its exact immutable execution inputs")
    if _execution_inputs is not None:
        _execution_inputs = json.loads(wire(_execution_inputs))
        execution_program, execution_object = execution.admit_inputs(_execution_inputs, artifact_bytes, signatures)
    if capture_buffers and len(cases) != 1:
        reject("E_HIA_BUFFER_CAPTURE", "buffer capture requires one owned synchronous invocation")
    artifact_hash = sha256(artifact_bytes).hexdigest()
    with inherited_progress(_progress, deadline) as progress_wire, tempfile.TemporaryDirectory(
            prefix="hia-agent-run-", dir=_execution_temporary_root(_temporary_root)) as directory:
        artifact = Path(directory) / "program.so"
        with artifact.open("xb") as stream:
            stream.write(artifact_bytes)
        artifact.chmod(0o400)
        snapshot_files = []
        for index, case in enumerate(cases):
            files = []
            if _mode == "native":
                for argument, (typ, value) in enumerate(zip(signatures[case["function"]]["params"], case["arguments"])):
                    if typ not in LOANS:
                        continue
                    data = buffer_bytes(value)
                    path = Path(directory) / ("buffer-" + str(index) + "-" + str(argument))
                    with path.open("xb") as stream:
                        stream.write(data if data else b"\0")
                    path.chmod(0o600)
                    files.append({"argument": argument, "kind": typ, "byte_length": len(data), "path": str(path)})
            snapshot_files.append(files)
        request = {"artifact": str(artifact), "artifact_sha256": artifact_hash,
                   "signatures": signatures, "cases": cases,
                   "warmup": warmup, "repetitions": repetitions, "mode": _mode,
                   "foreign_buffer_exports": [list(pair) for pair in foreign_buffer_exports],
                   "snapshot_files": snapshot_files}
        execution_queries = []
        if _execution_inputs is not None:
            request.update(execution_inputs=_execution_inputs,
                execution_query_directory=str(Path(directory) / "execution-queries"),
                execution_deadline_ns=str(deadline))
        if progress_wire is not None:
            request["entry_progress"] = progress_wire
        payload = wire(request)
        if time.monotonic_ns() >= deadline:
            # Serialization and snapshot preparation consume the same budget
            # as execution. Never start a child after that budget is spent.
            return {"status": "budget_exceeded", "termination_confirmed": True,
                    "started": False, "wall_ns": str(time.monotonic_ns() - started),
                    "returncode": None, "report": None}
        parent_pid = os.getpid()
        proc = subprocess.Popen([sys.executable, "-B", "-E", "-s", "-m", "hepta.hia_agent_runner",
            str(parent_pid), str(memory_bytes), str(max(1, math.ceil(timeout_ms / 1000))),
            *([_mode] if _execution_inputs is not None else [])],
            cwd=Path(__file__).resolve().parent.parent, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
            pass_fds=() if progress_wire is None else (progress_wire["fd"],))
        timed_out = False
        try:
            remaining = (deadline - time.monotonic_ns()) / 1_000_000_000
            if remaining <= 0:
                raise subprocess.TimeoutExpired(proc.args, 0)
            stdout, stderr = proc.communicate(payload, timeout=remaining)
            timed_out = time.monotonic_ns() >= deadline
        except subprocess.TimeoutExpired as primary:
            timed_out = True
            try:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                stdout, stderr = proc.communicate(timeout=5)
            except BaseException as failure:
                secondary(primary, failure)
                raise primary
        except BaseException as primary:
            try:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.communicate(timeout=5)
            except BaseException as failure:
                secondary(primary, failure)
            raise
        # A direct Core image has no fork/exec operation. Still require the
        # owned process group to be absent before claiming terminal completion.
        try:
            os.killpg(proc.pid, 0)
        except ProcessLookupError:
            group_absent = True
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            group_absent = False
        if not group_absent:
            reject("E_HIA_TERMINATION_UNKNOWN", "native process-group termination is not confirmed",
                   "execution", retry_action="observe_original")
        # Read parent-created backing files only after terminal ownership is
        # confirmed. A trap must not hide writes that happened before it.
        snapshots, captured = [], []
        for index, files in enumerate(snapshot_files):
            observed = []
            for record in files:
                size = record["byte_length"]
                data = stable_read(record["path"], max(1, size))
                if len(data) != max(1, size):
                    reject("E_HIA_NATIVE_REPORT", "owned external buffer extent changed")
                data = data[:size]
                observation = buffer_observation(record["argument"], record["kind"], data)
                observed.append(observation)
                if capture_buffers:
                    captured.append({**observation, "data": data})
            snapshots.append({"case": index, "buffers": observed})
        if _execution_inputs is not None:
            from .hia_safe_core import ARTIFACT_OBLIGATIONS
            names = (execution.query_names() if _mode == "scalar-call-loaded-execution" else
                     tuple(f"{index:02d}-{name}.smt2" for index, (name, _expected) in enumerate(ARTIFACT_OBLIGATIONS)))
            for name in names:
                path = Path(request["execution_query_directory"]) / name
                if path.exists():
                    data = stable_read(path, 16 * 1024 * 1024)
                    execution_queries.append({"name": name, "sha256": sha256(data).hexdigest(), "data": data})
    report = None
    if len(stdout) > 2 * 1024 * 1024 or len(stderr) > 65536:
        status = "invalid_report"
    elif timed_out or proc.returncode == -signal.SIGXCPU:
        status = "budget_exceeded"
    elif proc.returncode == -signal.SIGABRT:
        status = "trapped"
    elif proc.returncode != 0:
        status = "faulted"
    else:
        try:
            report = json.loads(stdout)
            if (type(report) is not dict or report.get("schema") != "hepta.hia.agent." + _mode + "-observation.v1"
                    or report.get("artifact_sha256") != artifact_hash
                    or report.get("planned_cases") != len(cases)
                    or report.get("repetitions") != repetitions
                    or report.get("warmup") != warmup
                    or type(report.get("complete")) is not bool
                    or _mode == "native" and report.get("complete") is not True):
                raise ValueError("native report identity differs")
            if (_mode == "native" or execution is not None) and report.get("complete"):
                rows = report.get("observations")
                if type(rows) is not list or len(rows) != len(cases):
                    raise ValueError("native observation count differs")
                for row, snapshot in zip(rows, snapshots):
                    if snapshot["buffers"] and row.get("buffers") != snapshot["buffers"]:
                        raise ValueError("native external byte report differs from owned post-exit snapshot")
            admitted = True
            if _execution_inputs is not None:
                if report.get("worker_pid") != proc.pid:
                    raise ValueError("execution report belongs to a different owned child")
                admitted = execution.check_report(report, _execution_inputs, execution_object, artifact_bytes,
                    execution_program, cases, execution_queries, deadline_met=time.monotonic_ns() < deadline)
        except ExecutionResultRejected:
            status = "abi_rejected"
        except (ValueError, UnicodeError, KeyError, TypeError, OverflowError):
            status, report = "invalid_report", None
        else:
            status = "returned" if admitted else "unproved"
    if _execution_inputs is not None and time.monotonic_ns() >= deadline:
        status = "budget_exceeded"
    result = {"status": status, "termination_confirmed": True, "started": True,
            "wall_ns": str(time.monotonic_ns() - started), "returncode": proc.returncode,
            "stdout_sha256": sha256(stdout).hexdigest(), "stderr_sha256": sha256(stderr).hexdigest(),
            "report": report}
    if any(snapshot["buffers"] for snapshot in snapshots):
        result["buffer_snapshots"] = snapshots
    if capture_buffers:
        result["captured_buffers"] = captured
    if _execution_inputs is not None:
        result["_execution_queries"] = execution_queries
    if _mode == "scalar-call-loaded-execution":
        result["_execution_process_output"] = {"stdout": stdout, "stderr": stderr}
    if _deadline_ns is not None:
        finished = time.monotonic_ns()
        result["wall_ns"] = str(finished - started)
        if finished >= deadline:
            result["status"] = "budget_exceeded"
    return result


def run_reference_batch(program, cases, *, timeout_ms, memory_bytes, foreign_buffer_exports=(),
                        _temporary_root=None, _deadline_ns=None, _progress=None):
    """Run the existing VM under the same disposable process/deadline owner."""
    return run_native_batch(program.canonical_bytes, {}, cases, timeout_ms=timeout_ms,
                            memory_bytes=memory_bytes, _mode="reference", foreign_buffer_exports=foreign_buffer_exports,
                            _temporary_root=_temporary_root, _deadline_ns=_deadline_ns, _progress=_progress)


@contextmanager
def _sealed_native_functions(data, signatures):
    """Keep the checked bytes and their actual loader entries under one owner."""
    import _ctypes

    from .hia_program_selfhost import _sealed_executable
    from .native_mapping_identity import NativeMappingRejected, verify_loaded_symbols

    with ExitStack() as custody:
        fd, _seals = _sealed_executable(data)
        custody.callback(os.close, fd)
        if os.pread(fd, len(data) + 1, 0) != data:
            raise NativeMappingRejected("E_NATIVE_MAPPING: sealed runner image bytes differ")
        library = ctypes.CDLL("/proc/self/fd/" + str(fd), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        # Release the loader reference before its numeric descriptor can be
        # reused. ExitStack also closes the descriptor if dlclose itself fails.
        custody.callback(_ctypes.dlclose, library._handle)
        functions = {}
        try:
            for name, sig in signatures.items():
                fn = getattr(library, name)
                fn.argtypes = [ctype for typ in sig["params"] for ctype in
                               ([ctypes.c_void_p, ctypes.c_uint64] if typ in LOANS else [_CTYPES[typ]])]
                fn.restype = (ctypes.c_uint64 if sig.get("abi") == BUFFER_PROFILE else
                              _CTYPES[sig["returns"][0]] if sig["returns"] and sig["returns"] != ["unit"] else None)
                functions[name] = fn
            # A new /proc/self/fd/N pathname may resolve through an old dlopen
            # cache entry. Bind the actual functions to this sealed inode and
            # its nonwritable executable mapping before the first invocation.
            verify_loaded_symbols(fd, functions)
            yield functions
        finally:
            functions.clear()
            for name in signatures:
                if isinstance(vars(library).get(name), ctypes._CFuncPtr):
                    delattr(library, name)


def main():
    expected_mode = sys.argv[4] if len(sys.argv) == 5 else None
    selected = len(sys.argv) == 5 and _execution_module(expected_mode) is not None
    if len(sys.argv) != 4 and not selected:
        return 2
    memory_fd = _child_setup(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]),
                             observe_own_memory=selected)
    try:
        return _run_request(memory_fd, expected_mode=expected_mode)
    finally:
        if memory_fd is not None:
            os.close(memory_fd)


def _run_request(memory_fd=None, *, expected_mode=None):
    raw = sys.stdin.buffer.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        return 2
    request = json.loads(raw)
    execution = _execution_module(request.get("mode"))
    if (execution is not None) != (memory_fd is not None):
        return 2
    if expected_mode is not None and request.get("mode") != expected_mode:
        return 2
    artifact = request["artifact"]
    data = stable_read(artifact, 64 * 1024 * 1024)
    if sha256(data).hexdigest() != request["artifact_sha256"]:
        return 3
    progress = None
    if "entry_progress" in request:
        if request.get("mode") not in ("reference", "native"):
            return 2
        progress = EntryProgress(request["entry_progress"], len(request["cases"]),
                                 request["warmup"], request["repetitions"])
    if request.get("mode") == "reference":
        from .hia_agent_service import _vm_observation
        from .hia_program import verify_program
        from .hia_program_tools import decode_json
        program = verify_program(decode_json(data))
        observations = []
        for case_index, case in enumerate(request["cases"]):
            if progress is not None:
                progress.begin(case_index, 0)
            observation = _vm_observation(program, case,
                foreign_buffer_exports=tuple(map(tuple, request["foreign_buffer_exports"])))
            if progress is not None:
                progress.returned()
            observations.append(observation)
            if observation["status"] == "budget_exceeded":
                break
        result = {"schema": "hepta.hia.agent.reference-observation.v1",
            "artifact_sha256": request["artifact_sha256"],
            "complete": len(observations) == len(request["cases"]) and
                all(row["status"] != "budget_exceeded" for row in observations),
            "planned_cases": len(request["cases"]), "completed_cases": len(observations),
            "warmup": request["warmup"], "repetitions": request["repetitions"],
            "observations": observations, "native_code_executed": False}
        sys.stdout.buffer.write(wire(result) + b"\n")
        return 0
    if execution is not None:
        result = execution.execute(request, data, memory_fd=memory_fd)
        sys.stdout.buffer.write(wire(result) + b"\n")
        return 0
    if request.get("mode") != "native":
        return 2
    validate_cases(request["signatures"], request["cases"])
    # An open ordinary inode can still be overwritten after its last hash.
    # Seal the already checked data; never reopen the publication path to run it.
    with _sealed_native_functions(data, request["signatures"]) as functions:
        observations, total_ns, calls = [], 0, 0
        for case_index, case in enumerate(request["cases"]):
            fn = functions[case["function"]]
            signature = request["signatures"][case["function"]]
            returns = signature["returns"]
            borrowed = signature.get("abi") == BUFFER_PROFILE
            mappings, arguments = [], []
            file_map = {row["argument"]: row for row in request["snapshot_files"][case_index]}
            for index, (typ, argument) in enumerate(zip(signature["params"], case["arguments"])):
                if typ not in LOANS:
                    arguments.append(argument)
                    continue
                initial = buffer_bytes(argument)
                record = file_map[index]
                if record["kind"] != typ or record["byte_length"] != len(initial):
                    return 3
                fd = os.open(record["path"], os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
                try:
                    if os.fstat(fd).st_size != max(1, len(initial)):
                        return 3
                    mapping = mmap.mmap(fd, max(1, len(initial)), flags=mmap.MAP_SHARED,
                                        prot=mmap.PROT_READ | mmap.PROT_WRITE)
                finally:
                    os.close(fd)
                address = ctypes.addressof(ctypes.c_ubyte.from_buffer(mapping))
                mappings.append((index, typ, initial, mapping))
                arguments.extend((address, len(initial)))
            observation = None
            mismatch = False
            elapsed = 0
            for iteration in range(request["warmup"] + request["repetitions"]):
                for _index, _typ, initial, mapping in mappings:
                    mapping[:len(initial)] = initial
                if progress is not None:
                    progress.begin(case_index, iteration)
                start = time.perf_counter_ns()
                value = fn(*arguments)
                end = time.perf_counter_ns()
                if progress is not None:
                    progress.returned()
                abi_status = value >> 32 if borrowed else 0
                if borrowed:
                    value &= 0xffffffff
                elif returns == ["bool"]:
                    value = bool(value)
                values = [value] if returns else []
                observation = ({"status": "abi_rejected", "abi_status": abi_status} if abi_status else
                               {"status": "returned", "values": values})
                if borrowed:
                    observation["buffers"] = [buffer_observation(index, typ, mapping[:len(initial)])
                        for index, typ, initial, mapping in mappings]
                    if any(typ == "readbuf" and mapping[:len(initial)] != initial
                           for _index, typ, initial, mapping in mappings):
                        mismatch = True
                if "expected" in case and observation != case["expected"]:
                    mismatch = True
                if iteration >= request["warmup"]:
                    elapsed += end - start
                    calls += 1
            total_ns += elapsed
            observations.append({**observation, "mismatch": mismatch,
                                 "elapsed_ns": str(elapsed)})
            for _index, _typ, _initial, mapping in mappings:
                mapping.close()
        result = {"schema": "hepta.hia.agent.native-observation.v1",
            "artifact_sha256": request["artifact_sha256"], "complete": True,
            "planned_cases": len(request["cases"]), "completed_cases": len(observations),
            "warmup": request["warmup"], "repetitions": request["repetitions"],
            "measured_calls": calls, "total_native_ns": str(total_ns),
            "observations": observations, "timing_scope": "ctypes call including FFI overhead; snapshot reset and complete-byte hashing outside call timing, inside subprocess wall cost"}
        sys.stdout.buffer.write(wire(result) + b"\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
