"""One immutable complete-program fit-only audit, with saved-input I/O and a fresh epoch.
The frozen core has no internal clock callback. Only this outer and the original
external H enforce deadlines; a killed call cannot promise its in-memory prefix.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys
import time

ROOT = Path("/dev/shm/ndu-english384-fit-cost-audit-282018167c22-v1")
FITTED = Path("/dev/shm/ndu-english384-conditioned-critic-282018167c22-v1/run_v1")
ORIGINAL = Path("/dev/shm/ndu-english384-reference-282018167c22-v2/run_v1")
SOURCE, OUTPUT, AUTH = ROOT / "source_v1", ROOT / "run_v1", ROOT / "transport_v1/AUTH.audit.json"
PYTHON = "/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2/venv_v1/bin/python"
WORK_SECONDS, FINAL_SECONDS = 540, 580
READ_LIMIT, WRITE_LIMIT = 1 << 30, 256 << 20
CALL_LIMIT, OPEN_LIMIT, FILE_LIMIT = 32768, 16384, 4096
FREE_FLOOR = 2 << 30
CAPTURE_LIMIT = 64 << 20
IO = dict(read_requested_bytes=0, read_returned_bytes=0, read_calls=0,
          write_bytes=0, write_calls=0, opens=0, closes=0, fsync_calls=0)
CLEANUP, CREATED = [], {}
STARTED = time.monotonic()
WORK, FINAL = STARTED + WORK_SECONDS, STARTED + FINAL_SECONDS
RECORD = {"schema": "hepta.english384.fit-cost-run.v1", "passed": False,
    "first_error": None, "errors": [], "late_output_error": None,
    "source_before": {}, "source_after": {}, "model_before": {}, "model_after": {},
    "authority_before": None, "authority_after": None, "free_observations": [],
    "model_load_attempts": 0, "model_load_returns": 0, "encode_calls_attempted": 0,
    "actual_forward_attempts": 0, "actual_forward_returns": 0,
    "tokenizer_attempts": 0, "tokenizer_returns": 0,
    "normalization_returns": 0, "pooled_returns": 0, "returned_packets": 0,
    "duplicate_word_comparisons": 0, "labels_opened": [], "runtime": None,
    "cleanup_errors": [], "science": {}, "fit_acceptance": {},
    "audit_attempts": 0, "audit_returns": 0, "program_commit": None,
    "late_outcome_reads": 0, "scientific_input_count": 275,
    "scientific_input_bytes": 4436744, "core_has_clock_callback": False,
    "fitted_inputs_before": {}, "fitted_inputs_after": {},
    "fitted_evidence_before": {}, "fitted_evidence_after": {},
    "saved_inputs_before": {}, "saved_inputs_after": {},
    "original_evidence_before": {}, "original_evidence_after": {},
    "Rust_or_Cell_executed": False, "qualification13_executed": False,
    "production_adopted": False, "cold_installs": 0, "subprocesses": 0,
    "network_requests": 0, "existing_failed_copies_written": False,
    "constructor_read_upper_bytes_outside_application_meter": 0,
    "imports_internal_IO_not_certified_by_application_meter": True,
    "terminal_acceptance_requires_H_and_summary_and_manifest": True}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def error(exc, late=False):
    item = {"type": type(exc).__name__, "message": str(exc)[:3000]}
    if RECORD["first_error"] is None:
        RECORD["first_error"] = item
    if len(RECORD["errors"]) < 64:
        RECORD["errors"].append(item)
    if late and RECORD["late_output_error"] is None:
        RECORD["late_output_error"] = item


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def hex64(value):
    return type(value) is str and len(value) == 64 and set(value) <= set("0123456789abcdef")


def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def clock(deadline):
    need(time.monotonic() < deadline, "absolute_reference_deadline")


def opened(path, flags, mode=0o600):
    need(IO["opens"] < OPEN_LIMIT, "explicit_open_cap")
    IO["opens"] += 1
    return os.open(path, flags | os.O_CLOEXEC | os.O_NOFOLLOW, mode)


def closed(fd, primary):
    if fd is None:
        return primary
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append({"type": type(exc).__name__, "message": str(exc)[:1000]})
        return primary if primary is not None else exc
    return primary


def synced(fd):
    need(IO["fsync_calls"] < 2 * FILE_LIMIT + 4, "explicit_fsync_cap")
    IO["fsync_calls"] += 1
    os.fsync(fd)


def read_file(path, deadline, cap, expected=None, keep=True):
    clock(deadline)
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_regular_read")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= cap, "bounded_single_link_read")
    fd = None
    primary = None
    digest, chunks, total = hashlib.sha256(), [], 0
    try:
        fd = opened(path, os.O_RDONLY)
        need(stamp(os.fstat(fd)) == stamp(before), "opened_regular_identity")
        while True:
            clock(deadline)
            amount = min(1 << 20, before.st_size - total + 1)
            need(amount > 0 and IO["read_calls"] < CALL_LIMIT
                 and IO["read_requested_bytes"] + amount <= READ_LIMIT, "reserved_read_cap")
            IO["read_calls"] += 1
            IO["read_requested_bytes"] += amount
            raw = os.read(fd, amount)
            IO["read_returned_bytes"] += len(raw)
            total += len(raw)
            need(total <= before.st_size, "no_growing_read")
            if not raw:
                break
            digest.update(raw)
            if keep:
                chunks.append(raw)
        actual = {"bytes": total, "sha256": digest.hexdigest()}
        need(total == before.st_size and stamp(os.fstat(fd)) == stamp(before)
             and stamp(path.lstat()) == stamp(before)
             and (expected is None or actual == expected), "full_stable_pinned_read")
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    return b"".join(chunks), {"pin": actual, "metadata": stamp(before)}


def fsync_directory(path):
    fd, primary = None, None
    try:
        fd = opened(path, os.O_RDONLY | os.O_DIRECTORY)
        synced(fd)
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary


def put(name, raw, deadline=WORK, cap=16 << 20):
    clock(deadline)
    need(type(name) is str and 1 <= len(name) <= 120
         and set(name) <= set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-")
         and ".." not in name and name not in CREATED, "fresh_fixed_flat_output_name")
    need(type(raw) is bytes and len(raw) <= cap and len(CREATED) < FILE_LIMIT
         and IO["write_bytes"] + len(raw) <= WRITE_LIMIT, "whole_output_write_reservation")
    row = {"intended": pin(raw), "created": False, "complete": False, "actual": None}
    CREATED[name] = row
    fd, primary, cursor = None, None, 0
    cleanup_before = len(CLEANUP)
    try:
        need(OUTPUT.resolve(strict=True) == OUTPUT, "canonical_owned_output")
        fd = opened(OUTPUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        row["created"] = True
        while cursor < len(raw):
            clock(deadline)
            need(IO["write_calls"] < CALL_LIMIT, "write_call_cap")
            IO["write_calls"] += 1
            count = os.write(fd, raw[cursor:cursor + (1 << 20)])
            need(0 < count <= min(1 << 20, len(raw) - cursor), "write_progress")
            cursor += count
            IO["write_bytes"] += count
        synced(fd)
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    fsync_directory(OUTPUT)
    _, observed = read_file(OUTPUT / name, deadline, cap, row["intended"], False)
    row["actual"] = observed
    need(len(CLEANUP) == cleanup_before, "late_output_close_error")
    row["complete"] = True
    return dict(row["intended"], name=name)


def persist(name, value, deadline=WORK, cap=16 << 20):
    raw = value if type(value) is bytes else canonical(value) + b"\n"
    return put(name, raw, deadline, cap)


def source_snapshot(freeze, freeze_pin, deadline):
    rows = {}
    need(type(freeze["files"]) is dict and 1 <= len(freeze["files"]) <= 47,
         "bounded_frozen_member_map")
    expected = dict(freeze["files"])
    expected["SOURCE_FREEZE.json"] = freeze_pin
    allowed_dirs = {SOURCE}
    for name, expected_pin in expected.items():
        need(type(name) is str and not Path(name).is_absolute()
             and all(part not in ("", ".", "..") for part in name.split("/"))
             and len(name) <= 192 and type(expected_pin) is dict
             and set(expected_pin) == {"bytes", "sha256"}
             and type(expected_pin["bytes"]) is int and 0 <= expected_pin["bytes"] <= 512 << 10
             and hex64(expected_pin["sha256"]), "exact_relative_source_pin")
        path = (SOURCE / name).parent
        while path != SOURCE:
            allowed_dirs.add(path)
            path = path.parent
    need(len(allowed_dirs) <= 12, "fixed_small_source_directory_set")
    found, found_dirs = set(), set()
    for directory, dirs, files in os.walk(SOURCE, followlinks=False):
        clock(deadline)
        need(Path(directory) in allowed_dirs and Path(directory) not in found_dirs,
             "only_declared_source_directories")
        found_dirs.add(Path(directory))
        need(len(dirs) + len(files) <= 64, "source_directory_entry_cap")
        for name in dirs:
            path = Path(directory) / name
            need(path in allowed_dirs and path.resolve(strict=True) == path
                 and path.is_dir() and not path.is_symlink(), "ordinary_frozen_directory")
        for name in files:
            relative = str((Path(directory) / name).relative_to(SOURCE))
            need(relative in expected and relative not in found, "exact_frozen_member_set")
            found.add(relative)
            _, rows[relative] = read_file(SOURCE / relative, deadline, 512 << 10,
                                          expected[relative], False)
    need(found == set(expected) and found_dirs == allowed_dirs, "complete_frozen_source")
    return rows


def free_observe(initial=False):
    now = time.monotonic()
    info = os.statvfs(ROOT)
    available = info.f_bavail * info.f_frsize
    required = FREE_FLOOR + (WRITE_LIMIT - IO["write_bytes"] if initial else 0)
    row = {"elapsed_ns": int((now - STARTED) * 1000000000),
           "available_bytes": available, "required_bytes": required}
    observations = RECORD["free_observations"]
    if observations:
        row["observation_gap_ns"] = row["elapsed_ns"] - observations[-1]["elapsed_ns"]
    need(len(observations) < 2048, "bounded_free_samples")
    observations.append(row)
    need(available >= required, "reference_free_floor_with_initial_write_headroom")


def tick():
    clock(WORK)
    if not RECORD["free_observations"] or time.monotonic() - STARTED - (
            RECORD["free_observations"][-1]["elapsed_ns"] / 1000000000) >= 1:
        free_observe()


def cpu_observation(binding, deadline):
    fd, primary, raw = None, None, None
    try:
        clock(deadline)
        fd = opened("/proc/cpuinfo", os.O_RDONLY)
        amount = (1 << 20) + 1
        # /proc may return short records. Reserve every individual request;
        # neither the total file cap nor a short read is treated as EOF.
        pieces, total, calls = [], 0, 0
        while total < amount:
            clock(deadline)
            request = min(65536, amount - total)
            need(calls < 256 and IO["read_calls"] < CALL_LIMIT
                 and IO["read_requested_bytes"] + request <= READ_LIMIT,
                 "bounded_proc_read_reservation")
            calls += 1
            IO["read_calls"] += 1
            IO["read_requested_bytes"] += request
            piece = os.read(fd, request)
            IO["read_returned_bytes"] += len(piece)
            if not piece:
                break
            pieces.append(piece)
            total += len(piece)
        raw = b"".join(pieces)
        need(len(raw) <= 1 << 20, "complete_cpuinfo_cap")
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    groups = []
    for block in raw.decode("ascii").strip().split("\n\n"):
        row = {}
        for line in block.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            if key.strip() in ("vendor_id", "cpu family", "model", "stepping", "flags"):
                row[key.strip()] = value.strip()
        if row:
            need(set(row) == {"vendor_id", "cpu family", "model", "stepping", "flags"},
                 "complete_cpu_capabilities")
            row["flags"] = sorted(set(row["flags"].split()))
            need("avx2" in row["flags"], "pinned_AVX2_model_requirement")
            if row not in groups:
                groups.append(row)
    need(groups == binding["cpu_capabilities"] and 1 <= len(groups) <= 8,
         "unchanged_observed_cpu_capabilities")
    return {"pin": pin(raw), "capabilities": groups}


def check_authority(auth, template, freeze_pin):
    need(type(auth) is dict and set(auth) == set(template), "exact_reference_authority_fields")
    commit, expires = auth["source_publication"], auth["expires_at_ms"]
    need(type(commit) is str and len(commit) == 40 and set(commit) <= set("0123456789abcdef"),
         "actual_normal_source_publication")
    now = time.time_ns() // 1000000
    need(type(expires) is int and now + 600000 < expires <= now + 86400000,
         "fixed_bounded_reference_authority_lifetime")
    expected = dict(template)
    expected.update(approved=True, source_publication=commit, source_freeze=freeze_pin,
                    expires_at_ms=expires)
    need(auth == expected, "only_declared_Root_approval_fields")


def check_observer(binding, review):
    need(review["schema"] == "hepta.root.actual-minilm-runtime-observation.v4"
         and review["accepted"] is True and review["actual_constructor_calls"] == 1
         and review["actual_forward_calls"] == 0 and review["scientific13_completed"] is False
         and review["numeric_epoch_admitted"] is False
         and review["candidate_runtime_files"] == len(binding["runtime"]["files"]) == 182
         and review["candidate_full_projection_matches_observed_epoch"] is True,
         "accepted_observation_is_not_numeric_qualification")
    h = review["H"]
    need(h["job_id"] == binding["observation_H"]["job_id"]
         and h["request_digest"] == binding["observation_H"]["request_digest"]
         and h["exit_code"] == 0 and all(h[k] is True for k in
             ("complete", "durable", "terminal", "stdout_eof", "stderr_eof")),
         "original_observer_H_full_identity")
    need(binding["observation_record_pin"] == review["result_pin"]
         and binding["observation_H"]["exit_code"] == 0
         and all(binding["observation_H"][k] is True for k in
             ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof"))
         and binding["actual"] is True
         and binding["schema"] == "hepta.minilm.inputs-and-current-epoch.v1",
         "original_observation_record_binding")



