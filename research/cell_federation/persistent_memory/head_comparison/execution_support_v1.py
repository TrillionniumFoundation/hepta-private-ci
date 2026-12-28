#!/usr/bin/env python3
"""Evidence support for one predeclared, sequential fixed-feature experiment."""

import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import sys
import traceback
import xml.etree.ElementTree as ET


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_record(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"expected regular file: {path}")
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": sha256(data)}


def write_bytes_new(path, data):
    path = Path(path)
    with path.open("xb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_json_new(path, value):
    write_bytes_new(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def checked_file(path, expected):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"expected regular file: {path}")
    data = path.read_bytes()
    if len(data) != expected["bytes"] or sha256(data) != expected["sha256"]:
        raise ValueError(f"frozen file changed: {path}")
    return data


def read_freeze(path, expected_sha256):
    path = Path(path)
    data = path.read_bytes()
    if sha256(data) != expected_sha256:
        raise ValueError("source freeze digest mismatch")
    freeze = json.loads(data)
    work = Path(freeze["worktree"])
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=work).decode().strip()
    if head != freeze["worktree_head"]:
        raise ValueError("frozen worktree commit changed")
    for row in freeze["crate_files"] + freeze["bound_files"]:
        checked_file(work / row["path"], row)
    return freeze


def verify_leaf(freeze, leaf):
    leaf = Path(leaf)
    for row in freeze["crate_files"]:
        checked_file(leaf / row["path"], row)
    for row in freeze["leaf_config_files"]:
        checked_file(leaf / row["destination"], row)


def run_owned(argv, cwd, env_overrides, directory, timeout_seconds):
    """Retain exceptions and reap the returned owned child, or report unresolved."""
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    environment = os.environ.copy()
    environment.update(env_overrides)
    start = {
        "argv": list(argv),
        "cwd": str(cwd),
        "env_overrides": env_overrides,
        "started_unix_ns": time.time_ns(),
        "timeout_seconds": timeout_seconds,
        "automatic_retry": False,
        "usage_scope": "kernel wait4 result for the complete owned child command",
    }
    process = None
    handles = []
    launch_attempted = False
    child_identity_saved = False
    reaped = False
    usage = None
    raw_wait_status = None
    errors = []
    signals = []
    monotonic_start = None
    observed_end = None
    observed_end_unix_ns = None
    timed_out = False
    phase = "start_record"

    def record_error(where, error):
        item = {
            "phase": where,
            "type": type(error).__name__,
            "message": str(error),
            "traceback": "".join(traceback.format_exception(error)),
        }
        errors.append(item)
        # The outer durable runtime also retains this original exception/PID if
        # writing the local receipt itself has failed. Never claim that it synced.
        try:
            print(json.dumps({"owned_command_exception": item,
                              "pid": process.pid if process is not None else None}),
                  file=sys.stderr, flush=True)
        except BaseException:
            pass

    def reap_once():
        nonlocal reaped, usage, raw_wait_status
        waited, status, observed_usage = os.wait4(process.pid, os.WNOHANG)
        if waited == process.pid:
            # Once wait4 returned this PID it must never be signalled again,
            # even if later conversion, logging or publication raises.
            reaped = True
            usage = observed_usage
            raw_wait_status = status
            process.returncode = os.waitstatus_to_exitcode(status)
        elif waited != 0:
            raise RuntimeError("wait4 returned a different child identity")
        return reaped

    def signal_owned(sig):
        # Called only after wait4 reported this still-unreaped child as live.
        # Its PID cannot be reused before we reap it. Popen created this session.
        event = {"signal": int(sig), "pid": process.pid, "sent": False}
        signals.append(event)
        os.killpg(process.pid, sig)
        event["sent"] = True

    def cleanup_after_exception():
        if process is None or reaped:
            return
        deadline = time.monotonic_ns() + 5_000_000_000
        term_attempted = False
        kill_attempted = False
        while time.monotonic_ns() < deadline:
            try:
                if reap_once():
                    return
            except BaseException as error:
                record_error("cleanup_wait4", error)
                # Without a successful own-child waitability check, do not
                # signal an arbitrary/reused PID. The terminal stays unresolved.
                return
            sig = signal.SIGTERM if not term_attempted else signal.SIGKILL
            if not term_attempted or not kill_attempted:
                if not term_attempted:
                    term_attempted = True
                else:
                    kill_attempted = True
                try:
                    signal_owned(sig)
                except BaseException as error:
                    record_error("cleanup_signal", error)
            time.sleep(0.01)
        record_error("cleanup_deadline", TimeoutError("owned child terminal remains unresolved"))

    try:
        write_json_new(directory / "command.start.json", start)
        monotonic_start = time.monotonic_ns()
        phase = "stdout_open"
        stdout = (directory / "stdout.log").open("xb")
        handles.append(stdout)
        phase = "stderr_open"
        stderr = (directory / "stderr.log").open("xb")
        handles.append(stderr)
        phase = "popen"
        launch_attempted = True
        process = subprocess.Popen(
            argv, cwd=cwd, env=environment, stdout=stdout, stderr=stderr,
            start_new_session=True,
        )
        phase = "child_identity"
        write_json_new(directory / "child.json", {"pid": process.pid})
        child_identity_saved = True
        term_at = None
        kill_at = None
        while True:
            phase = "wait4"
            if reap_once():
                break
            now = time.monotonic_ns()
            if now - monotonic_start > timeout_seconds * 1_000_000_000:
                timed_out = True
                phase = "timeout_signal"
                if term_at is None:
                    term_at = now
                    signal_owned(signal.SIGTERM)
                elif now - term_at > 5_000_000_000 and kill_at is None:
                    kill_at = now
                    signal_owned(signal.SIGKILL)
                elif kill_at is not None and now - kill_at > 5_000_000_000:
                    raise TimeoutError("owned child not reaped after forced deadline")
            time.sleep(0.01)
        observed_end = time.monotonic_ns()
        observed_end_unix_ns = time.time_ns()
    except BaseException as error:
        record_error(phase, error)
    finally:
        if process is not None and not reaped:
            try:
                cleanup_after_exception()
            except BaseException as error:
                record_error("cleanup_unresolved", error)
        if observed_end is None:
            observed_end = time.monotonic_ns()
            observed_end_unix_ns = time.time_ns()
        for handle in handles:
            try:
                handle.flush()
                os.fsync(handle.fileno())
            except BaseException as error:
                record_error("output_sync", error)
            finally:
                try:
                    handle.close()
                except BaseException as error:
                    record_error("output_close", error)
    logs = {}
    for name in ("stdout", "stderr"):
        try:
            path = directory / (name + ".log")
            logs[name] = file_record(path) if path.is_file() else None
        except BaseException as error:
            record_error("output_binding", error)
            logs[name] = None
    result = {
        **start,
        "pid": process.pid if process is not None else None,
        "launch_attempted": launch_attempted,
        "child_identity_saved": child_identity_saved,
        "terminal_confirmed": reaped,
        "termination_state": (
            "reaped_owned_child" if reaped else
            "owned_child_unresolved" if process is not None else
            "launch_unresolved_without_returned_handle" if launch_attempted else
            "not_started"
        ),
        "raw_wait_status": raw_wait_status,
        "ended_unix_ns": observed_end_unix_ns,
        "collection_ended_unix_ns": time.time_ns(),
        "elapsed_wall_ns": observed_end - monotonic_start if monotonic_start is not None else None,
        "exit_code": process.returncode if process is not None and reaped else None,
        "timed_out": timed_out,
        "child_user_cpu_seconds": usage.ru_utime if usage is not None else None,
        "child_system_cpu_seconds": usage.ru_stime if usage is not None else None,
        "child_maxrss_kernel_raw": usage.ru_maxrss if usage is not None else None,
        "maxrss_units": "raw host wait4 units; not normalized or subtracted",
        "child_inblock": usage.ru_inblock if usage is not None else None,
        "child_oublock": usage.ru_oublock if usage is not None else None,
        "infrastructure_errors": errors,
        "signals": signals,
        **logs,
    }
    try:
        write_json_new(directory / "command.finish.json", result)
    except BaseException as error:
        record_error("terminal_publication", error)
        result["terminal_receipt_saved"] = False
    else:
        # This is an acknowledgement returned after sync, not a promise written
        # into a potentially partial or unsynced finish file.
        result["terminal_receipt_saved"] = True
    return result


def junit_path(junit_store):
    return Path(junit_store) / "nextest/local/junit.xml"


def read_junit_bytes(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("expected regular JUnit file")
    before = path.stat()
    data = path.read_bytes()
    after = path.stat()
    identity = lambda value: (
        value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns
    )
    if identity(before) != identity(after) or len(data) != after.st_size:
        raise ValueError("JUnit changed while reading original bytes")
    return data, {
        "path": str(path), "bytes": len(data), "sha256": sha256(data),
        "device": after.st_dev, "inode": after.st_ino,
        "mtime_ns": after.st_mtime_ns, "ctime_ns": after.st_ctime_ns,
    }


def retain_prior_junit(junit_store, directory, require_absent):
    path = junit_path(junit_store)
    prior = None
    if path.exists():
        data, prior = read_junit_bytes(path)
        write_bytes_new(Path(directory) / "PREVIOUS_JUNIT.xml", data)
    write_json_new(Path(directory) / "PREVIOUS_JUNIT_BINDING.json", {
        "source_path": str(path), "require_absent": require_absent, "prior": prior,
    })
    if require_absent and prior is not None:
        raise ValueError("first conformance gate requires no old JUnit; original retained")
    if not require_absent and prior is None:
        raise ValueError("previous actual JUnit missing; no new trial started")
    return prior


def retain_fresh_junit(junit_store, directory, started_unix_ns, prior):
    path = junit_path(junit_store)
    data, current = read_junit_bytes(path)
    # Retain and parse the exact same read, even when freshness later refuses.
    write_bytes_new(Path(directory) / "junit.xml", data)
    write_json_new(Path(directory) / "JUNIT_BINDING.json", {
        "current": current, "previous": prior, "command_started_unix_ns": started_unix_ns,
    })
    if current["mtime_ns"] < started_unix_ns or (prior is not None and current == prior):
        raise ValueError("JUnit does not identify a fresh run; original bytes retained")
    cases = ET.fromstring(data).findall(".//testcase")
    rows = []
    for item in cases:
        rows.append(
            {
                "name": item.attrib["name"],
                "classname": item.attrib.get("classname"),
                "skipped": item.find("skipped") is not None,
                "failed": item.find("failure") is not None or item.find("error") is not None,
            }
        )
    write_json_new(Path(directory) / "JUNIT_CASES.json", rows)
    return rows


def actual_neuron_test_executable(target):
    candidates = [
        path
        for path in (Path(target) / "release/deps").glob("codex_hepta_neuron-*")
        if path.is_file() and not path.is_symlink() and os.access(path, os.X_OK)
    ]
    if len(candidates) != 1:
        raise ValueError(f"expected one actual neuron test executable, found {len(candidates)}")
    return file_record(candidates[0])


def read_published_trial(directory, expected, executable, case_sha256):
    directory = Path(directory)
    path = directory / "result.json"
    data = path.read_bytes()
    report = json.loads(data)
    for name, value in expected.items():
        if report.get(name) != value:
            raise ValueError(f"trial identity mismatch: {name}")
    if report.get("test_executable") != executable["path"]:
        raise ValueError("trial executable path mismatch")
    checked_file(executable["path"], executable)
    if report.get("cases_content_id") != case_sha256:
        raise ValueError("literal case bytes mismatch")
    publications = []
    marker = "HEPTA_HEAD_COMPARISON_PUBLICATION_V1 "
    for line in (directory / "command/stdout.log").read_text().splitlines():
        if not line.startswith(marker):
            continue
        item = json.loads(line[len(marker):])
        if isinstance(item, dict) and item.get("publication_complete") is True:
            publications.append(item)
    if len(publications) != 1:
        raise ValueError("expected exactly one actual terminal publication")
    publication = publications[0]
    if (
        publication.get("report_path") != str(path)
        or publication.get("report_content_id") != sha256(data)
        or publication.get("report_bytes") != len(data)
    ):
        raise ValueError("published original report byte identity mismatch")
    if report.get("terminal") not in ("accepted_by_full_common_gate", "refused"):
        raise ValueError("unknown method terminal")
    if report.get("accepted") != (report["terminal"] == "accepted_by_full_common_gate"):
        raise ValueError("inconsistent method terminal")
    return report, publication
