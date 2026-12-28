#!/usr/bin/env python3
"""Evidence support for one predeclared, sequential fixed-feature experiment."""

import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time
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
    """Retain a complete owned command and kernel wait4 usage; never retry it."""
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    environment = os.environ.copy()
    environment.update(env_overrides)
    started_unix_ns = time.time_ns()
    start = {
        "argv": list(argv),
        "cwd": str(cwd),
        "env_overrides": env_overrides,
        "started_unix_ns": started_unix_ns,
        "timeout_seconds": timeout_seconds,
        "automatic_retry": False,
        "usage_scope": "kernel wait4 result for the complete owned child command",
    }
    write_json_new(directory / "command.start.json", start)
    monotonic_start = time.monotonic_ns()
    timed_out = False
    terminate_sent = None
    with (directory / "stdout.log").open("xb") as stdout, (
        directory / "stderr.log"
    ).open("xb") as stderr:
        process = subprocess.Popen(
            argv,
            cwd=cwd,
            env=environment,
            stdout=stdout,
            stderr=stderr,
            start_new_session=True,
        )
        write_json_new(directory / "child.json", {"pid": process.pid})
        while True:
            waited, status, usage = os.wait4(process.pid, os.WNOHANG)
            if waited:
                process.returncode = os.waitstatus_to_exitcode(status)
                break
            now = time.monotonic_ns()
            if now - monotonic_start > timeout_seconds * 1_000_000_000:
                timed_out = True
                if terminate_sent is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    terminate_sent = now
                elif now - terminate_sent > 5_000_000_000:
                    os.killpg(process.pid, signal.SIGKILL)
            time.sleep(0.01)
        ended_unix_ns = time.time_ns()
        elapsed_wall_ns = time.monotonic_ns() - monotonic_start
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    result = {
        **start,
        "pid": process.pid,
        "ended_unix_ns": ended_unix_ns,
        "elapsed_wall_ns": elapsed_wall_ns,
        "exit_code": process.returncode,
        "timed_out": timed_out,
        "child_user_cpu_seconds": usage.ru_utime,
        "child_system_cpu_seconds": usage.ru_stime,
        "child_maxrss_kernel_raw": usage.ru_maxrss,
        "maxrss_units": "raw host wait4 units; not normalized or subtracted",
        "child_inblock": usage.ru_inblock,
        "child_oublock": usage.ru_oublock,
        "stdout": file_record(directory / "stdout.log"),
        "stderr": file_record(directory / "stderr.log"),
    }
    write_json_new(directory / "command.finish.json", result)
    return result


def retain_fresh_junit(target, directory, started_unix_ns):
    path = Path(target) / "nextest/local/junit.xml"
    if not path.is_file() or path.stat().st_mtime_ns < started_unix_ns:
        raise ValueError("missing fresh JUnit; original command logs retained")
    data = path.read_bytes()
    write_bytes_new(Path(directory) / "junit.xml", data)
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
