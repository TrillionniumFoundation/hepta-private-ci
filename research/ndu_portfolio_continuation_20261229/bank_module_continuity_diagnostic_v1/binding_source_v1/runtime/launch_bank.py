"""One pinned bank process under the unchanged reviewed Linux subreaper."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

START = time.monotonic()
END = START + 420


def bootstrap_read(path, cap):
    fd, first, data = None, None, bytearray()
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError("BOOTSTRAP_FILE_CAP")
        while len(data) <= before.st_size:
            block = os.read(fd, min(65536, before.st_size + 1 - len(data)))
            if not block:
                break
            data.extend(block)
        after = os.fstat(fd)
        attrs = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(data) != before.st_size or any(getattr(before, k) != getattr(after, k) for k in attrs):
            raise ValueError("BOOTSTRAP_FILE_CHANGED")
    except BaseException as error:
        first = (error, error.__traceback__)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if first is None:
                    first = (error, error.__traceback__)
    if first is not None:
        raise first[0].with_traceback(first[1])
    return bytes(data)


def expired(*args):
    raise TimeoutError("BANK_OUTER_420_SECOND_BOUND")


def bootstrap():
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(.001, END - time.monotonic()))
    run_bytes = bootstrap_read(sys.argv[1], 1 << 20)
    auth_bytes = bootstrap_read(sys.argv[3], 65536)
    if (hashlib.sha256(run_bytes).hexdigest() != sys.argv[2]
            or hashlib.sha256(auth_bytes).hexdigest() != sys.argv[4]):
        raise ValueError("RUN_OR_AUTH_EXACT_BYTES")
    run, auth = json.loads(run_bytes), json.loads(auth_bytes)
    if not (auth.get("authorized") is True and auth.get("purpose") == "BANK_COMPOSITION_ONCE"
            and auth.get("run_sha256") == sys.argv[2]
            and auth.get("request_id") == run["request_id"]
            and auth.get("source_generation") == run["source_generation"]
            and auth.get("bank_generation") == run["bank_generation"]
            and auth.get("scope_sha256") == run["scope_sha256"]
            and auth.get("maximum_all_route_compose_calls") == 1):
        raise ValueError("POSITIVE_EXACT_COMPOSITION_AUTHORITY")
    transport = Path(run["transport_root"])
    if transport.resolve(strict=True) != transport or transport != Path(__file__).resolve().parent:
        raise ValueError("EXACT_TRANSPORT_ROOT")
    for pin in run["transport_files"]:
        path = transport / pin["path"]
        if path.resolve(strict=True) != path:
            raise ValueError("TRANSPORT_CANONICAL_PATH")
        data = bootstrap_read(path, pin["bytes"])
        if len(data) != pin["bytes"] or hashlib.sha256(data).hexdigest() != pin["sha256"]:
            raise ValueError("TRANSPORT_IDENTITY")
    sys.path.insert(0, str(transport))
    return run, run_bytes, auth_bytes


def main():
    run, run_bytes, auth_bytes = bootstrap()
    from completion_supervisor import FirstError, supervise
    from bank_retention_io import (need, raw, read, put, identity, snapshot, own_cgroup, clock)
    from bank_archive import complete_archive
    os.umask(0o077)
    os.sched_setaffinity(0, {0})
    resource.setrlimit(resource.RLIMIT_AS, (16 << 30, 16 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (400, 400))
    resource.setrlimit(resource.RLIMIT_FSIZE, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    actual, host = Path(run["actual_root"]), Path(run["host_root"])
    source, transport = Path(run["source_root"]), Path(run["transport_root"])
    need(not actual.exists() and not host.exists(), "SINGLE_USE_OUTPUT_ROOTS")
    need(actual.parent.resolve(strict=True) == actual.parent
         and host.parent.resolve(strict=True) == host.parent, "CANONICAL_OWNED_PARENT")
    info = os.statvfs(actual.parent)
    need(info.f_bavail * info.f_frsize >= 1 << 30, "ONE_GIB_FREE")
    current = {"path": str(Path(sys.executable).resolve()), **identity(Path(sys.executable).resolve(), 16 << 20)}
    need(current == run["python_identity"] and sys.version == run["python_version"],
         "FRESH_PINNED_PYTHON")
    cgroup = own_cgroup()
    before = {"source": snapshot(source, run["source_files"], END),
              "transport": snapshot(transport, run["transport_files"], END),
              "private_inputs": [], "selected_environment_files": []}
    for pin in run["private_inputs"]:
        path = Path(run["private_inputs_root"]) / pin["name"]
        row = identity(path, pin["bytes"], END)
        need(row == {k: pin[k] for k in ("bytes", "sha256")}, "PRIVATE_INPUT_PIN")
        before["private_inputs"].append(dict(row, name=pin["name"]))
    for pin in run["environment_files"]:
        row = identity(Path(pin["path"]), pin["bytes"], END)
        need(row == {k: pin[k] for k in ("bytes", "sha256")}, "SELECTED_ENVIRONMENT_PIN")
        before["selected_environment_files"].append(dict(row, path=pin["path"]))
    clock(END)
    actual.mkdir(mode=0o700)
    host.mkdir(mode=0o700)
    failure, result, observed, after = FirstError(), None, None, None
    try:
        put(actual / "RUN_ORIGINAL.json", run_bytes, 1 << 20, END)
        put(actual / "AUTH_ORIGINAL.json", auth_bytes, 65536, END)
        put(actual / "SOURCE_INPUT_ENV_BEFORE.json", raw(before), 2 << 20, END)
        put(actual / "OUTER_ENVIRONMENT.json", raw({
            "python": current, "version": sys.version, "own_cgroup": cgroup,
            "affinity": sorted(os.sched_getaffinity(0)),
            "AS": resource.getrlimit(resource.RLIMIT_AS),
            "CPU": resource.getrlimit(resource.RLIMIT_CPU),
            "FSIZE": resource.getrlimit(resource.RLIMIT_FSIZE),
            "selected_environment_hashes_are_not_all_dynamic_library_fingerprints": True}), 1 << 20, END)
        command = {"schema": "hepta.completion-supervisor-command.v1",
                   "argv": [run["python_identity"]["path"], "-B", "-I",
                            str(transport / "bank_once.py"), sys.argv[1], sys.argv[2]],
                   "deadline_seconds": 360,
                   "stdout": str(actual / "bank.stdout.log"),
                   "stderr": str(actual / "bank.stderr.log")}
        put(actual / "SUPERVISOR_COMMAND.json", raw(command), 65536, END)
        result = supervise(command)
        put(actual / "SUPERVISION.json", raw(result), 1 << 20, END)
        need(result["complete_tree_quiescent"], "ECHILD_BEFORE_ARCHIVE")
        # Logs and mutable owner files are inspected only after the child is quiescent.
        read(actual / "bank.stdout.log", 512 << 10, END)
        read(actual / "bank.stderr.log", 512 << 10, END)
        observed = json.loads(read(actual / "CALL_OBSERVATION.json", 1 << 20, END))
        need(result["passed"] and observed["compose_attempts"] == 1
             and observed["compose_returned"] is True
             and observed["source_trace_returned"] is True
             and observed["outer_result_is_source_provisional"] is True
             and observed["first_error"] is None
             and observed["complete_export_before_final_clock"] is True,
             "ORIGINAL_COMPOSITION_AND_RETENTION_RETURN")
        clock(END)
    except BaseException as error:
        failure.remember("bank_call_or_validation", error)
    if result and result.get("complete_tree_quiescent"):
        try:
            after = {"source": snapshot(source, run["source_files"], END),
                     "transport": snapshot(transport, run["transport_files"], END),
                     "private_inputs": [], "selected_environment_files": []}
            for pin in run["private_inputs"]:
                row = identity(Path(run["private_inputs_root"]) / pin["name"], pin["bytes"], END)
                after["private_inputs"].append(dict(row, name=pin["name"]))
            for pin in run["environment_files"]:
                row = identity(Path(pin["path"]), pin["bytes"], END)
                after["selected_environment_files"].append(dict(row, path=pin["path"]))
            put(actual / "SOURCE_INPUT_ENV_AFTER.json", raw(after), 2 << 20, END)
            need(after == before, "SOURCE_INPUT_ENV_UNCHANGED")
        except BaseException as error:
            failure.remember("source_input_environment_after", error)
    try:
        put(actual / "TERMINAL.json", raw({
            "schema": "hepta.bank-composition.prearchive-terminal.v1",
            "passed_before_archive": failure.primary is None, "archive_pending": True,
            "supervision": result, "failure": failure.record(),
            "observed_compose_attempts": observed.get("compose_attempts") if observed else None,
            "observed_compose_returned": observed.get("compose_returned") if observed else None,
            "child_created": (True if result and result.get("scientific_leader_pid") else None),
            "automatic_retries": 0, "live_owner_admission": "REFUSED",
            "full_monetary_fee": None, "physical_joint_law": None,
            "whole_tree_memory_bytes": 2147483648,
            "source_input_after_available": after is not None}), 1 << 20, END)
    except BaseException as error:
        failure.remember("terminal_write", error)
    archive = None
    if result and result.get("complete_tree_quiescent"):
        try:
            archive = complete_archive(run, host, END)
        except BaseException as error:
            failure.remember("archive", error)
    else:
        failure.remember("no_archive_without_ECHILD", RuntimeError("NO_ECHILD"))
    carrier = {"schema": "hepta.bank-composition.original-host-carrier.v1",
        "request_id": run["request_id"], "passed_before_final_clock": failure.primary is None,
        "archive": archive, "supervision": result, "failure": failure.record(),
        "elapsed_seconds": time.monotonic() - START,
        "authoritative_exit_zero_and_complete_durable_stdout_required": True,
        "additional_bank_or_model_calls_by_retention": 0}
    try:
        encoded = raw(carrier)
        need(len(encoded) <= 65536, "CARRIER_64K")
        put(host / "ORIGINAL_HOST_RECEIPT.json", encoded, 65536, END)
        sys.stdout.write(encoded.decode("ascii"))
        sys.stdout.flush()
        clock(END)
    except BaseException as error:
        failure.remember("carrier_or_final_clock", error)
    if failure.primary is not None:
        raise failure.primary.with_traceback(failure.tb)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
