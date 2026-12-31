#!/usr/bin/env python3
"""Fixed-SDK installed metadata and stat only. No target contents or SDK import."""
import csv
import hashlib
import io
import json
import os
import posixpath
import re
import resource
import signal
import stat
import sys
import time

SDK = "/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv"
SITE = SDK + "/lib/python3.14/site-packages"
CAPS = dict(root_entries=4096, distributions=128, metadata_file_bytes=524288,
            record_file_bytes=4194304, total_metadata_bytes=16777216,
            record_rows=65536, stat_attempts=65536, directory_open_attempts=262144,
            anomaly_details=128, scope_details=64, output_bytes=262144,
            record_path_chars=384)
WORK = {k: 0 for k in (
    "root_entries", "distribution_attempts", "distribution_completed",
    "metadata_read_attempts", "metadata_read_completed", "metadata_bytes", "record_sources_read",
    "record_row_attempts", "record_row_completed", "stat_attempts", "stat_completed",
    "directory_open_attempts", "directory_open_completed", "missing",
    "size_mismatch", "nonregular", "io_error", "invalid_metadata", "invalid_record",
    "cache_rows_skipped", "console_rows_outside_site", "other_rows_outside_site",
    "anomaly_details", "scope_details", "output_bytes", "metadata_rechecks")}
CURRENT = {"distribution": None, "record_row": None}
BASE_FLAGS = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
DIRECTORY_FLAGS = BASE_FLAGS | os.O_DIRECTORY
PINNED_METADATA = []
MUTATIONS = frozenset(("os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.link",
    "os.symlink", "os.chmod", "os.chown", "os.truncate", "os.utime",
    "os.setxattr", "os.removexattr"))

class BudgetExceeded(RuntimeError):
    pass

class PolicyRejected(RuntimeError):
    pass

def cap(key, value):
    if value > CAPS[key]:
        raise BudgetExceeded(key)

def on_alarm(signum, frame):
    raise BudgetExceeded("time_budget")

def guarded_io(event, args):
    if event.startswith(("socket.", "subprocess.")) or event == "os.system":
        raise PolicyRejected("network_or_process")
    if event.startswith(("os.exec", "os.spawn", "os.posix_spawn", "os.fork")) or event in MUTATIONS:
        raise PolicyRejected("mutation")
    if event == "open":
        path = args[0]
        flags = args[2] if len(args) > 2 and type(args[2]) is int else 0
        mode = args[1] if len(args) > 1 else None
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            raise PolicyRejected("write")
        if isinstance(mode, str) and any(c in mode for c in "wax+"):
            raise PolicyRejected("write")
        if not flags & os.O_DIRECTORY and path not in ("METADATA", "RECORD"):
            raise PolicyRejected("target_content_read")
    if event in ("os.listdir", "os.scandir") and args[0] != SITE:
        raise PolicyRejected("outside_directory_inventory")

def emit(value, final=False):
    data = (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")
    limit = CAPS["output_bytes"] if final else CAPS["output_bytes"] - 8192
    if WORK["output_bytes"] + len(data) > limit:
        raise BudgetExceeded("output_bytes")
    offset = 0
    while offset < len(data):
        count = os.write(1, data[offset:])
        if count <= 0:
            raise OSError("output_progress")
        offset += count
        WORK["output_bytes"] += count

def stamp(info):
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]

def open_directory(name, parent=None):
    WORK["directory_open_attempts"] += 1
    cap("directory_open_attempts", WORK["directory_open_attempts"])
    fd = os.open(name, DIRECTORY_FLAGS, dir_fd=parent)
    WORK["directory_open_completed"] += 1
    return fd

def lstat_leaf(name, parent):
    WORK["stat_attempts"] += 1
    cap("stat_attempts", WORK["stat_attempts"])
    info = os.stat(name, dir_fd=parent, follow_symlinks=False)
    WORK["stat_completed"] += 1
    return info

def note_anomaly(dist, relative, kind, **details):
    WORK[kind] += 1
    if WORK["anomaly_details"] < CAPS["anomaly_details"]:
        emit({"record": "anomaly", "distribution": dist,
              "relative_path": relative, "kind": kind, **details})
        WORK["anomaly_details"] += 1

def note_scope(dist, relative, kind):
    key = "console_rows_outside_site" if kind == "console_outside_site" else "other_rows_outside_site"
    WORK[key] += 1
    if WORK["scope_details"] < CAPS["scope_details"]:
        emit({"record": "outside_scope", "distribution": dist,
              "relative_path": relative if not relative.startswith("/") else "<absolute>",
              "scope": kind, "target_stat_attempted": False})
        WORK["scope_details"] += 1

def read_metadata(dist, parent, name, byte_limit):
    WORK["metadata_read_attempts"] += 1
    before = lstat_leaf(name, parent)
    if not stat.S_ISREG(before.st_mode) or before.st_size > byte_limit:
        raise PolicyRejected("metadata_type_or_size")
    cap("total_metadata_bytes", WORK["metadata_bytes"] + before.st_size)
    fd = os.open(name, BASE_FLAGS, dir_fd=parent)
    try:
        if stamp(os.fstat(fd)) != stamp(before):
            raise PolicyRejected("metadata_identity")
        chunks, size = [], 0
        while size < before.st_size:
            chunk = os.read(fd, min(65536, before.st_size - size))
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
            WORK["metadata_bytes"] += len(chunk)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    current = lstat_leaf(name, parent)
    if stamp(before) != stamp(after) or stamp(after) != stamp(current) or size != before.st_size:
        raise PolicyRejected("metadata_changed")
    data = b"".join(chunks)
    identity = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    PINNED_METADATA.append((dist, name, stamp(current)))
    WORK["metadata_read_completed"] += 1
    return data, identity

def metadata_headers(data):
    found = {}
    for line in data.splitlines():
        if not line:
            break
        for name in (b"Name", b"Version", b"Metadata-Version"):
            prefix = name + b":"
            if line.startswith(prefix):
                key = name.decode("ascii")
                value = line[len(prefix):].strip().decode("ascii")
                if key in found or not 1 <= len(value) <= 128 or any(ord(c) < 32 for c in value):
                    raise PolicyRejected("metadata_header")
                found[key] = value
    if "Name" not in found or "Version" not in found:
        raise PolicyRejected("metadata_header_missing")
    found["normalized_name"] = re.sub(r"[-_.]+", "-", found["Name"]).lower()
    return found

def observe_target(root_fd, dist, relative, expected_size):
    if (not relative or len(relative) > CAPS["record_path_chars"] or "\x00" in relative
            or "\\" in relative):
        raise PolicyRejected("record_path")
    normalized = posixpath.normpath(relative)
    if relative.startswith("/") or normalized == ".." or normalized.startswith("../"):
        candidate = posixpath.normpath(posixpath.join(SITE, relative))
        console = candidate == SDK + "/bin" or candidate.startswith(SDK + "/bin/")
        note_scope(dist, relative, "console_outside_site" if console else "outside_site")
        return
    parts = normalized.split("/")
    if any(part in ("", ".", "..") for part in parts) or len(parts) > 32:
        raise PolicyRejected("record_path_components")
    if "__pycache__" in parts or normalized.endswith((".pyc", ".pyo")):
        WORK["cache_rows_skipped"] += 1
        return
    current, opened = root_fd, []
    try:
        for part in parts[:-1]:
            current = open_directory(part, current)
            opened.append(current)
        info = lstat_leaf(parts[-1], current)
        if not stat.S_ISREG(info.st_mode):
            note_anomaly(dist, relative, "nonregular")
        elif expected_size is not None and info.st_size != expected_size:
            note_anomaly(dist, relative, "size_mismatch",
                         recorded_bytes=expected_size, observed_bytes=info.st_size)
    except FileNotFoundError:
        category = ("python" if normalized.endswith(".py") else
                    "native" if normalized.endswith((".so", ".pyd", ".dll", ".dylib")) else
                    "metadata" if any(p.endswith(".dist-info") for p in parts) else "data")
        note_anomaly(dist, relative, "missing", category=category)
    except OSError as exc:
        note_anomaly(dist, relative, "io_error", errno=exc.errno)
    finally:
        for fd in reversed(opened):
            os.close(fd)

def process_distribution(root_fd, dist):
    WORK["distribution_attempts"] += 1
    CURRENT["distribution"], CURRENT["record_row"] = dist, None
    emit({"record": "distribution_started", "directory": dist})
    fd = open_directory(dist, root_fd)
    summary = {"record": "distribution", "directory": dist, "metadata": None, "record_source": None}
    try:
        for name, bound in (("METADATA", CAPS["metadata_file_bytes"]), ("RECORD", CAPS["record_file_bytes"])):
            try:
                data, identity = read_metadata(dist, fd, name, bound)
                emit({"record": "metadata_source", "directory": dist, "member": name, **identity})
                if name == "METADATA":
                    summary["metadata"] = {**identity, **metadata_headers(data)}
                else:
                    WORK["record_sources_read"] += 1
                    summary["record_source"] = identity
                    csv.field_size_limit(8192)
                    local_row = 0
                    for row in csv.reader(io.StringIO(data.decode("utf-8"), newline=""), strict=True):
                        local_row += 1
                        CURRENT["record_row"] = local_row
                        WORK["record_row_attempts"] += 1
                        cap("record_rows", WORK["record_row_attempts"])
                        if len(row) != 3:
                            raise PolicyRejected("record_columns")
                        size = row[2]
                        if size and (not size.isascii() or not size.isdigit() or len(size) > 20):
                            raise PolicyRejected("record_size")
                        observe_target(root_fd, dist, row[0], int(size) if size else None)
                        WORK["record_row_completed"] += 1
            except FileNotFoundError:
                note_anomaly(dist, dist + "/" + name, "missing", category="metadata")
            except (OSError, UnicodeError, csv.Error, PolicyRejected) as exc:
                kind = "invalid_metadata" if name == "METADATA" else "invalid_record"
                note_anomaly(dist, dist + "/" + name, kind, exception_type=type(exc).__name__)
        emit(summary)
        WORK["distribution_completed"] += 1
    finally:
        os.close(fd)

def recheck_metadata(root_fd):
    for dist, name, expected in PINNED_METADATA:
        fd = open_directory(dist, root_fd)
        try:
            WORK["metadata_rechecks"] += 1
            if stamp(lstat_leaf(name, fd)) != expected:
                raise PolicyRejected("metadata_final_identity")
        finally:
            os.close(fd)

def main():
    started = time.monotonic()
    root_fd = None
    status, error_type = "failed", None
    traversal_finished = rechecks_finished = False
    listed_distributions = None
    try:
        if (sys.platform != "linux" or sys.version_info[:3] != (3, 14, 4) or sys.prefix != SDK
                or not sys.flags.isolated or not sys.dont_write_bytecode
                or sys._xoptions.get("pycache_prefix") != "/dev/null"):
            raise PolicyRejected("interpreter_profile")
        resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
        resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
        allowed = os.sched_getaffinity(0)
        if not allowed:
            raise PolicyRejected("affinity")
        os.sched_setaffinity(0, {min(allowed)})
        signal.signal(signal.SIGALRM, on_alarm)
        signal.signal(signal.SIGXCPU, on_alarm)
        signal.setitimer(signal.ITIMER_REAL, 30.0)
        root_fd = open_directory(SITE)
        sys.addaudithook(guarded_io)
        emit({"record": "start", "schema": "pft.sdk-record-stat.v1", "caps": CAPS,
              "third_party_imports_requested": 0, "record_target_content_reads_requested": 0,
              "normal_pycache_flag_matched": True})
        names = []
        with os.scandir(SITE) as entries:
            for entry in entries:
                WORK["root_entries"] += 1
                cap("root_entries", WORK["root_entries"])
                if entry.name.endswith(".dist-info"):
                    if not re.fullmatch(r"[A-Za-z0-9_.+-]{1,180}\.dist-info", entry.name):
                        raise PolicyRejected("distribution_name")
                    names.append(entry.name)
                    cap("distributions", len(names))
        listed_distributions = len(names)
        for dist in sorted(names):
            process_distribution(root_fd, dist)
        traversal_finished = True
        recheck_metadata(root_fd)
        rechecks_finished = True
        status = "completed"
    except BaseException as exc:
        error_type = type(exc).__name__
        status = "budget_exhausted" if isinstance(exc, BudgetExceeded) else "failed"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if root_fd is not None:
            os.close(root_fd)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        work = {k: v for k, v in WORK.items() if k != "output_bytes"}
        final = {"record": "final", "schema": "pft.sdk-record-stat.v1", "status": status,
                 "exception_type": error_type, "last_position": dict(CURRENT),
                 "listed_distributions": listed_distributions,
                 "traversal_finished": traversal_finished,
                 "metadata_final_identity_verified": rechecks_finished, "work": work,
                 "output_bytes_before_final": WORK["output_bytes"],
                 "all_record_sources_available": traversal_finished and WORK["record_sources_read"] == listed_distributions,
                 "all_record_rows_examined": traversal_finished and WORK["record_sources_read"] == listed_distributions and WORK["invalid_record"] == 0
                    and WORK["record_row_completed"] == WORK["record_row_attempts"],
                 "anomaly_details_complete": WORK["anomaly_details"] == sum(WORK[k] for k in
                    ("missing", "size_mismatch", "nonregular", "io_error", "invalid_metadata", "invalid_record")),
                 "scope_details_complete": WORK["scope_details"] == WORK["console_rows_outside_site"] + WORK["other_rows_outside_site"],
                 "elapsed_seconds": time.monotonic() - started,
                 "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
                 "peak_rss_kib_linux": usage.ru_maxrss, "target_file_content_hashes": 0,
                 "sdk_calls": 0, "auth_calls": 0, "dependency_availability_claimed": False}
        emit(final, final=True)
    return 0 if status == "completed" else 2

if __name__ == "__main__":
    raise SystemExit(main())

