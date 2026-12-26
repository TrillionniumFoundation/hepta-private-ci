"""Original owned lifecycle with an optional sampled free-space check; close chain unchanged."""
from hashlib import sha256
from pathlib import Path
import errno
import os
import selectors
import signal
import subprocess
import time

from byte_inputs import check_time, require, write_json, write_new

DISK_INTERVAL_NS = 10_000_000_000


def group_absent(pid):
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return True
    return False


def owned_bytes(root):
    total = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        require(not any((Path(directory) / name).is_symlink() for name in dirs), "owned_directory_symlink")
        for name in files:
            path = Path(directory) / name
            try:
                st = path.lstat()
            except FileNotFoundError:
                continue
            require(not path.is_symlink(), "owned_file_symlink")
            total += st.st_size
    return total


def run(command, cwd, env, logroot, name, deadline, stdout_limit,
        stdin=b"", sink=None, disk_root=None, disk_limit=3 * 1024 ** 3,
        stderr_limit=8 * 1024 ** 2, disk_measure=None):
    check_time(deadline)
    logroot = Path(logroot)
    write_json(logroot / (name + ".argv.json"), {"argv": command, "cwd": str(cwd),
        "stdin_bytes": len(stdin), "stdin_sha256": sha256(stdin).hexdigest(),
        "environment_values_not_published": True})
    input_path = logroot / (name + ".stdin.bin")
    write_new(input_path, stdin)
    counts = {"stdout": 0, "stderr": 0}
    kept = dict(counts)
    hashes = {k: sha256() for k in counts}
    eof = {k: False for k in counts}
    limits = {"stdout": stdout_limit, "stderr": stderr_limit}
    logs, outputs = {}, {}
    first = cleanup = None
    child = None
    started = time.monotonic_ns()
    selector = selectors.DefaultSelector()
    last_disk_sample = getattr(disk_measure, "last_completed_ns", None)
    carried_source = getattr(disk_measure, "last_completed_source", None)
    free_check = getattr(disk_measure, "check_free", None)
    free_attempts_before = getattr(disk_measure, "free_attempted", None)
    disk_peak_sampled = 0
    disk_sampling = {"interval_ns": DISK_INTERVAL_NS, "clock": "monotonic_ns",
        "interval_origin": "completion_of_same_meter_full_sample",
        "carried_completed_ns": last_disk_sample, "carried_source": carried_source,
        "attempted": 0, "returned": 0, "accepted": 0, "wall_ns": 0,
        "minimum_start_gap_ns": None, "last": None,
        "skipped_calls_are_not_disk_measurements": True}
    waited = echild = absent = False

    def consume(key, chunk, deliver):
        nonlocal first
        counts[key] += len(chunk)
        hashes[key].update(chunk)
        remaining = limits[key] - kept[key]
        if key == "stdout" and sink is not None:
            if deliver and counts[key] <= limits[key]:
                sink.feed(chunk)
            kept[key] = 0
        else:
            prefix = chunk[:max(0, remaining)]
            logs[key].write(prefix)
            kept[key] += len(prefix)
        require(counts[key] <= limits[key], key + "_byte_limit")

    def drain_once(timeout, deliver):
        for item, _ in selector.select(timeout):
