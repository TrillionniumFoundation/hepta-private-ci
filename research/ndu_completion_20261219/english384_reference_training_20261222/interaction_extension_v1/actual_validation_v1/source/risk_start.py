"""One fixed single-cross acceptance: original typed export and extended combiner.
No fit, teacher, encoder, graph flow, oracle solve, policy rollout or network.
Only complete all-key matching plus final IO/runtime/H acceptance permits transfer.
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
import warnings

ROOT = Path("/dev/shm/ndu-fit64-single-cross-parameter-acceptance-282018167c22-v1")
ORIGINAL = Path("/dev/shm/ndu-english384-common-clock-joint-282018167c22-v1/run_v1")
SOURCE, OUTPUT, AUTH = ROOT / "source_v1", ROOT / "run_v1", ROOT / "transport_v1/AUTH.parameters.json"
PYTHON = "/usr/bin/python3.14"
WORK_SECONDS, FINAL_SECONDS = 90, 110
READ_LIMIT, WRITE_LIMIT = 512 << 20, 32 << 20
CALL_LIMIT, OPEN_LIMIT, FILE_LIMIT = 8192, 4096, 32
FREE_FLOOR = 2 << 30
IO = dict(read_requested_bytes=0, read_returned_bytes=0, read_calls=0,
          write_bytes=0, write_calls=0, opens=0, closes=0, fsync_calls=0)
CLEANUP, CREATED = [], {}
STARTED = time.monotonic()
WORK, FINAL = STARTED + WORK_SECONDS, STARTED + FINAL_SECONDS
RECORD = {"schema": "hepta.fit64.single-cross-parameter-run-result.v1", "passed": False,
    "first_error": None, "errors": [], "late_output_error": None,
    "source_before": {}, "source_after": {}, "authority_before": None,
    "authority_after": None, "free_observations": [],
    "saved_inputs_before": {}, "saved_inputs_after": {},
    "original_evidence_before": {}, "original_evidence_after": {},
    "parent_sidecars_before": {}, "parent_sidecars_after": {},
    "runtime_before": None, "runtime_after": None, "runtime_changed": None,
    "science": {"attempts": 0, "returns": 0, "complete": False,
                "first_error": None, "adapter": {}, "outputs": {}},
    "constructor_calls": 0, "encoder_calls": 0, "fits": 0, "teacher_calls": 0,
    "neural_rollouts": 0, "new_labels": 0, "CALTEST_rows": 0,
    "qualification_replayed": False, "production_adopted": False,
    "network_requests": 0, "subprocesses": 0, "installs": 0, "retries": 0,
    "original_negative_quality_preserved": True,
    "old_additive_obstruction_preserved": True, "new_cross_reader": True,
    "new_oracle_solves": 0,
    "all_flow_calls": 0, "constraint_projection_calls": 0,
    "cross_parameter_acceptance": False, "raw_query_score_identity_claimed": False,
    "critic_value_calibration_claimed": False, "old_P_estimator_steps": 0,
    "imports_internal_IO_fully_metered": False,
    "same_stdlib_execution_lineage_is_not_old_MiniLM_numeric_epoch": True,
    "hard_kill_preserves_only_already_written_prefix": True,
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
             and type(expected_pin["bytes"]) is int
             and 0 <= expected_pin["bytes"] <=
                 ((1 << 20) if name == "ROOT_OLD_POLICY_VALIDATION_INPUTS.json"
                  else (512 << 10))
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
            cap = ((1 << 20) if relative == "ROOT_OLD_POLICY_VALIDATION_INPUTS.json"
                   else (512 << 10))
            _, rows[relative] = read_file(SOURCE / relative, deadline, cap,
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


SETUP_TOKEN = object()


def launch():
    try:
        need(len(sys.argv) == 5 and sys.argv[1] == "--source-freeze-sha"
             and sys.argv[3] == "--authority-sha" and hex64(sys.argv[2]) and hex64(sys.argv[4]),
             "two_exact_explicit_digest_arguments")
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
             and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1
             and sys.byteorder == "little" and sys.executable == PYTHON
             and Path(__file__) == SOURCE / "risk_start.py",
             "fixed_observed_interpreter_and_isolated_flags")
        need(ROOT.resolve(strict=True) == ROOT and SOURCE.resolve(strict=True) == SOURCE
             and AUTH.parent.resolve(strict=True) == AUTH.parent
             and not any(p.is_symlink() for p in (ROOT, *ROOT.parents))
             and not os.path.lexists(OUTPUT), "fresh_independent_recursive_root")
        need(sys.pycache_prefix == str(OUTPUT / "pycache"), "declared_never_created_bytecode_prefix")
        need(sys.version_info[:2] == (3, 14)
             and os.getpriority(os.PRIO_PROCESS, 0) == 10,
             "same installed qualification interpreter and nice10")
        freeze_raw, freeze_row = read_file(SOURCE / "SOURCE_FREEZE.json", WORK, 128 << 10)
        freeze_pin = freeze_row["pin"]
        need(freeze_pin["sha256"] == sys.argv[2], "explicit_frozen_source_digest")
        freeze = decode(freeze_raw)
        need(set(freeze) == {"schema", "source", "files"}
             and freeze["schema"] == "hepta.fit64.single-cross-parameter-source-freeze.v1"
             and freeze["source"] == str(SOURCE), "fixed_freeze_schema_and_root")
        RECORD["source_before"] = source_snapshot(freeze, freeze_pin, WORK)
        setup = {"token": SETUP_TOKEN, "freeze": freeze, "freeze_pin": freeze_pin}
        # No local helper is loaded before source_snapshot admits its full bytes.
        sys.path[:] = [str(SOURCE), "/usr/lib/python314.zip", "/usr/lib/python3.14",
                       "/usr/lib/python3.14/lib-dynload"]
        from risk_entry import main
        return main(setup)
    except BaseException as exc:
        error(exc)
        print(json.dumps({"schema": "hepta.fit64.single-cross-parameter-terminal-summary.v1",
            "passed": False, "first_error": RECORD["first_error"],
            "late_output_error": RECORD["late_output_error"], "output": str(OUTPUT),
            "complete_outputs": sum(r["complete"] for r in CREATED.values()),
            "constructor_returns": 0, "actual_forward_attempts": 0,
            "actual_forward_returns": 0, "cleanup_errors": list(CLEANUP),
            "entry_exception_after_delegation_possible": True},
            sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(launch())
