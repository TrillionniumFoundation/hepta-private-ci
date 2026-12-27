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



def check_original_h(status, read, manifest):
    need(status["job_id"] == read["job_id"] == "1a2b44c649a-d253-34b2d"
         and status["exit_code"] == 0 and status["state"] == "succeeded"
         and all(status[k] is True for k in
                 ("output_complete", "output_durable", "terminal_publication_confirmed"))
         and all(status[k] is False for k in ("timed_out", "cancelled", "automatic_retry")),
         "original_f0_complete_H0_identity")
    streams = {}
    for name in ("stdout", "stderr"):
        row = read[name]
        raw = bytes.fromhex(row["bytes_hex"])
        need(row["offset"] == 0 and row["eof"] is True
             and row["size"] == row["next_offset"] == len(raw)
             and row["text"].encode("utf-8") == raw
             and status["log_bytes"][name]["seen"] == status["log_bytes"][name]["stored"] == len(raw)
             and status["log_errors"][name] is None and status["log_synced"][name] is True
             and status["log_truncated"][name] is False, "original_full_stream:" + name)
        streams[name] = raw
    need(streams["stderr"] == b"" and len(streams["stdout"]) == 799, "original_full_stream_sizes")
    summary = decode(streams["stdout"])
    need(summary["schema"] == "hepta.english384.reference-summary.v1"
         and summary["passed"] is True and summary["reference_complete"] is True
         and summary["first_error"] is None and summary["late_output_error"] is None
         and summary["cleanup_errors"] == [] and summary["constructor_returns"] == 1
         and summary["actual_forward_attempts"] == summary["actual_forward_returns"] == 640
         and summary["output"] == str(ORIGINAL)
         and summary["complete_outputs"] == len(manifest["members"]) + 1 == 1980
         and summary["qualification13_executed"] is False
         and summary["Rust_or_Cell_executed"] is False,
         "retained_original_technical_success_not_quality")
    return {"job_id": status["job_id"], "normal_publication": "c245b5465242fccd7151642a743280fd7be4c3b5",
            "exit_code": 0, "complete": True, "durable": True, "terminal": True,
            "stdout_eof": True, "stderr_eof": True, "original_forwards": 640,
            "original_fit_quality_improvement": False}


def original_evidence_snapshot(expected, deadline):
    need(ORIGINAL.resolve(strict=True) == ORIGINAL
         and not any(p.is_symlink() for p in (ORIGINAL, *ORIGINAL.parents)),
         "exact_readonly_original_run")
    directory = ORIGINAL.lstat()
    need(stat.S_ISDIR(directory.st_mode), "original_output_directory")
    rows = {}
    for name in ("OUTPUT_MANIFEST.json", "RESULT.json"):
        _, rows[name] = read_file(ORIGINAL / name, deadline, 2 << 20, expected[name]["pin"], False)
        need([str(x) for x in rows[name]["metadata"]] == expected[name]["metadata_decimals"],
             "original_evidence_transport_metadata:" + name)
    need(stamp(ORIGINAL.lstat()) == stamp(directory), "stable_original_directory_during_hash")
    return {"directory_metadata": stamp(directory), "files": rows,
            "RESULT_parsed": False, "calibration_test_scope": "whole original RESULT hash only; no CAL/TEST object parsed"}


def fitted_evidence_snapshot(actual, names, deadline):
    need(FITTED.resolve(strict=True) == FITTED
         and not any(p.is_symlink() for p in (FITTED, *FITTED.parents)),
         "exact_readonly_completed_fit_run")
    directory = FITTED.lstat()
    need(stat.S_ISDIR(directory.st_mode), "fitted_output_directory")
    entries = list(FITTED.iterdir())
    need(len(entries) == 34 and {p.name for p in entries} == set(names)
         and all(not p.is_symlink() and p.is_file() for p in entries),
         "exact34 completed fit outputs; Root review remains embedded authority")
    rows = {}
    for name, key, cap in (("OUTPUT_MANIFEST.json", "manifest_pin", 2 << 20),
                            ("RESULT.json", "result_pin", 16 << 20)):
        _, rows[name] = read_file(FITTED / name, deadline, cap, actual[key], False)
    need(stamp(FITTED.lstat()) == stamp(directory), "stable_fitted_directory_during_hash")
    return {"directory_metadata": stamp(directory), "files": rows}


def main():
    made = False
    freeze = binding = auth = epoch = None
    freeze_pin = auth_pin = input_binding = evidence_pins = None
    fitted_actual = fit_names = None
    success = False
    try:
        need(len(sys.argv) == 5 and sys.argv[1] == "--source-freeze-sha"
             and sys.argv[3] == "--authority-sha" and hex64(sys.argv[2]) and hex64(sys.argv[4]),
             "two_exact_explicit_digest_arguments")
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
             and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1
             and sys.byteorder == "little" and sys.executable == PYTHON
             and Path(__file__) == SOURCE / "minilm_start.py",
             "fixed_observed_interpreter_and_isolated_flags")
        need(ROOT.resolve(strict=True) == ROOT and SOURCE.resolve(strict=True) == SOURCE
             and AUTH.parent.resolve(strict=True) == AUTH.parent
             and not any(p.is_symlink() for p in (ROOT, *ROOT.parents))
             and not os.path.lexists(OUTPUT), "fresh_independent_fit_cost_root")
        need(sys.pycache_prefix == str(OUTPUT / "pycache"), "declared_never_created_bytecode_prefix")
        for name, value in {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                "TOKENIZERS_PARALLELISM": "false"}.items():
            need(os.environ.get(name) == value, "fixed_thread_environment:" + name)
        freeze_raw, freeze_row = read_file(SOURCE / "SOURCE_FREEZE.json", WORK, 128 << 10)
        freeze_pin = freeze_row["pin"]
        need(freeze_pin["sha256"] == sys.argv[2], "explicit_frozen_source_digest")
        freeze = decode(freeze_raw)
        need(set(freeze) == {"schema", "source", "files"}
             and freeze["schema"] == "hepta.english384.fit-cost-source-freeze.v1"
             and freeze["source"] == str(SOURCE), "fixed_freeze_schema_and_root")
        RECORD["source_before"] = source_snapshot(freeze, freeze_pin, WORK)
        auth_raw, RECORD["authority_before"] = read_file(AUTH, WORK, 65536)
        auth_pin = RECORD["authority_before"]["pin"]
        need(auth_pin["sha256"] == sys.argv[4], "explicit_current_authority_digest")
        auth = decode(auth_raw)
        template_raw, _ = read_file(SOURCE / "AUTH.template.json", WORK, 65536)
        check_authority(auth, decode(template_raw), freeze_pin)
        binding_raw, binding_row = read_file(SOURCE / "NUMERIC_BINDING.json", WORK, 65536)
        binding = decode(binding_raw)
        review_raw, _ = read_file(SOURCE / "OBSERVER_ROOT_REVIEW.json", WORK, 16384)
        check_observer(binding, decode(review_raw))
        RECORD["binding_pin"] = binding_row["pin"]
        RECORD["accepted_observation_publication"] = "40511cb32d802a6a75a6e167335cfbb5f6286c4b"
        RECORD["source_publication"] = auth["source_publication"]
        RECORD["cpu_before"] = cpu_observation(binding, WORK)
        mf_raw, mf_row = read_file(SOURCE / "ORIGINAL_OUTPUT_MANIFEST.json", WORK, 2 << 20)
        original_manifest = decode(mf_raw)
        need(mf_row["pin"] == auth["original_manifest"]
             and original_manifest["schema"] == "hepta.english384.reference-outputs.v1"
             and original_manifest["incomplete_names"] == original_manifest["unobserved_names"] == []
             and original_manifest["result_requires_terminal_H0_and_stdout"] is True
             and len(original_manifest["members"]) == 1979, "original_complete_fixed_output_manifest")
        h_raw, _ = read_file(SOURCE / "ORIGINAL_H_STATUS.json", WORK, 16384)
        r_raw, _ = read_file(SOURCE / "ORIGINAL_H_READ.json", WORK, 16384)
        RECORD["original_H"] = check_original_h(decode(h_raw), decode(r_raw), original_manifest)
        selected_raw, selected_row = read_file(SOURCE / "SAVED_INPUTS.json", WORK, 256 << 10)
        input_binding = decode(selected_raw)
        expected_names = input_binding["original_pins"]
        need(input_binding["schema"] == "hepta.english384.fit-cost-saved-inputs.v1"
             and selected_row["pin"] == auth["saved_inputs"]
             and input_binding["original_output"] == str(ORIGINAL)
             and input_binding["original_manifest"] == mf_row["pin"]
             and len(expected_names) == 270
             and all(original_manifest["members"][name] == row
                     for name, row in expected_names.items())
             and sum(row["bytes"] for row in expected_names.values()) == 3385870,
             "all270 fixed fit member pins including late outcomes")
        need(set(input_binding["original_metadata_decimals"]) == set(expected_names)
             and input_binding["evidence"]["OUTPUT_MANIFEST.json"]["pin"] == mf_row["pin"]
             and input_binding["evidence"]["RESULT.json"]["pin"] == original_manifest["members"]["RESULT.json"]
             and input_binding["original_H"]["id"] == RECORD["original_H"]["job_id"]
             and input_binding["original_H"]["request_digest"] ==
                 "073e5da834e34efaf3d86a80cb2de2a2512ca78cf8e531b8ba040961db6ec36e",
             "original_archive_and_full_H_join")
        RECORD["original_H"]["request_digest"] = input_binding["original_H"]["request_digest"]
        RECORD["accepted_archive_publication"] = input_binding["archive"]["publication"]
        evidence_pins = input_binding["evidence"]
        RECORD["original_evidence_before"] = original_evidence_snapshot(evidence_pins, WORK)
        free_observe(initial=True)
        OUTPUT.mkdir(mode=0o700)
        made = True
        fsync_directory(ROOT)
        # Every application source was fully hashed before any local helper import.
        sys.path[:] = [str(SOURCE), "/usr/lib/python314.zip", "/usr/lib/python3.14",
                       "/usr/lib/python3.14/lib-dynload"]
        from minilm_epoch import MiniLmEpoch
        from diagnostic_fit_admission import FIT_NAMES, FIT_FREEZE_PIN, admit_actual, admit_manifest
        from english_fit_cost_gap import run_fit_audit, STABLE_PINS, SPEC_PIN, LABEL_PIN, CAPS
        import english_pair_reference  # Close the frozen core's later local import before epoch.before.
        actual_raw, actual_row = read_file(SOURCE / "FITTED_ACTUAL.json", WORK, 32768)
        need(actual_row["pin"] == auth["fitted_actual"], "fixed_original_completed_fit_provenance")
        fitted_actual = decode(actual_raw)
        fit_names = FIT_NAMES
        RECORD["fit_acceptance"] = admit_actual(fitted_actual)
        fit_freeze_raw, _ = read_file(SOURCE / "CONDITIONED_SOURCE_FREEZE.json", WORK, 65536, FIT_FREEZE_PIN)
        expected_fit_freeze = decode(fit_freeze_raw)
        fit_mf_raw, fit_mf_row = read_file(SOURCE / "STABLE_OUTPUT_MANIFEST.json", WORK, 65536)
        need(fit_mf_row["pin"] == fitted_actual["manifest_pin"], "retained_original_stable_manifest")
        admitted_fit_pins = admit_manifest(decode(fit_mf_raw), fitted_actual)
        RECORD["fitted_evidence_before"] = fitted_evidence_snapshot(fitted_actual, fit_names, WORK)
        fit_result_raw, fit_result_row = read_file(FITTED / "RESULT.json", WORK, 2 << 20,
                                                  fitted_actual["result_pin"])
        fr = decode(fit_result_raw)
        expected_fit_sources = dict(expected_fit_freeze["files"], **{"SOURCE_FREEZE.json": FIT_FREEZE_PIN})
        need(fr["schema"] == "hepta.english384.conditioned-fit-run.v1"
             and fr["passed"] is True and fr["first_error"] is fr["late_output_error"] is None
             and fr["errors"] == fr["cleanup_errors"] == []
             and fr["source_publication"] == fitted_actual["source_publication"]
             and fr["source_before"] == fr["source_after"]
             and set(fr["source_before"]) == set(expected_fit_sources)
             and all(fr["source_before"][n]["pin"] == p for n, p in expected_fit_sources.items())
             and fr["authority_before"] == fr["authority_after"]
             and fr["authority_before"]["pin"] == fitted_actual["authority_pin"]
             and fr["phases"] == {"operator": "completed", "fit": "completed", "typed_export": "completed"}
             and fr["saved_inputs_before"] == fr["saved_inputs_after"]
             and len(fr["saved_inputs_before"]) == 268
             and fr["original_evidence_before"] == fr["original_evidence_after"]
             and fr["science"]["complete"] is True and fr["science"]["first_error"] is None
             and fr["science"]["fits"]["critic"]["completed_updates"] == 200
             and sum(n.endswith("_HEAD.json") for n in fr["science"]["trained_artifacts"]) == 8,
             "accepted_original_fit_full_result_and_source_join")
        review = decode(fitted_actual["ROOT_REVIEW"]["utf8"].encode("utf-8"))
        need(review["all34_original_outputs_full_bytes_verified"] is True
             and review["H"]["id"] == fitted_actual["job_id"]
             and review["H"]["request_digest"] == fitted_actual["request_digest"]
             and review["manifest"] == fitted_actual["manifest_pin"],
             "Root_full_original_fit_retention_review")
        RECORD["fit_acceptance"]["current_read_scope"] = "full MF/RESULT plus four fixed scientific inputs; no fit/export replay"
        del fr, fit_result_raw
        original_runtime = binding["runtime"]
        runtime = dict(original_runtime)
        expected_old_roots = [str(Path(PYTHON).parent.parent), "/usr/lib", "/usr/bin",
            "/home/qian-qi/.cache/ndu-mm384-282018-v2/source_v1",
            "/home/qian-qi/.cache/ndu-mm384-282018-v2/checkout_v1"]
        need(original_runtime["allowed_roots"] == expected_old_roots,
             "only_known_future_qualification_source_roots_replaced")
        runtime["allowed_roots"] = expected_old_roots[:3] + [str(SOURCE)]
        RECORD["runtime_root_policy_delta"] = {
            "removed_source_policy_roots": expected_old_roots[3:],
            "added_source_policy_roots": [str(SOURCE)],
            "numeric_files_versions_aliases_changed": False}
        local = {str(SOURCE / name): item for name, item in freeze["files"].items()}
        local[str(SOURCE / "SOURCE_FREEZE.json")] = freeze_pin
        epoch = MiniLmEpoch(SOURCE, OUTPUT, runtime, local, WORK, FINAL)
        RECORD["runtime"] = epoch.obs
        epoch.preflight()
        site = Path(runtime["site"])
        need(site.resolve(strict=True) == site and site.is_relative_to(Path(PYTHON).parent.parent),
             "only_observed_venv_site")
        sys.path.insert(0, str(site))
        import numpy
        import numpy.linalg
        import onnxruntime
        import tokenizers
        # Library import/provider inventory is retained for the existing epoch.
        # No InferenceSession, Tokenizer instance or encoder is constructed.
        epoch.imports_complete(numpy, onnxruntime, tokenizers)
        before = epoch.snapshot("before")
        before_pin = persist("EPOCH_BEFORE.json", before, cap=2 << 20)
        objective_raw, objective_row = read_file(SOURCE / "REFERENCE_OBJECTIVE.json", WORK, 16384)
        need(auth["objective"] == objective_row["pin"], "unchanged_reference_objective_pin")
        RECORD["phases"] = {"audit": "not_run", "output_commit": "not_run", "late_fit_labels": "not_run"}
        spec_raw, spec_row = read_file(SOURCE / "FIT_INPUT_SPEC.json", WORK, 256 << 10)
        need(spec_row["pin"] == dict(bytes=SPEC_PIN[0], sha256=SPEC_PIN[1])
             and auth["fit_input_spec"] == spec_row["pin"], "frozen_original268_fit_input_spec")
        spec = decode(spec_raw)
        early_names = set(spec["original_pins"]) | {"FIT_TASK_SCORES.json"}
        need(len(early_names) == 269 and set(expected_names) == early_names | {"fit.outcomes.jsonl"}
             and all(expected_names[n] == p for n, p in spec["original_pins"].items())
             and expected_names["fit.outcomes.jsonl"] == dict(bytes=LABEL_PIN[0], sha256=LABEL_PIN[1]),
             "exact269_early_inputs_and_one_late_outcome")
        def read_original(name, *, after):
            need(name in expected_names, "only_declared270_fit_objects")
            if name == "fit.outcomes.jsonl":
                need(RECORD["program_commit"] is not None
                     and CREATED["FIT_COMPLETE_PROGRAM_OUTPUTS.json"]["complete"] is True,
                     "late_fit_outcomes_require_real_durable_output_commit")
            deadline = FINAL if after else WORK
            raw, row = read_file(ORIGINAL / name, deadline, 1 << 20, expected_names[name])
            need([str(x) for x in row["metadata"]] == input_binding["original_metadata_decimals"][name],
                 "exact_retained_transport_metadata:" + name)
            table = RECORD["saved_inputs_after" if after else "saved_inputs_before"]
            need(name not in table, "one_original_read_each_phase")
            table[name] = row
            if after:
                need(row == RECORD["saved_inputs_before"][name], "original_source_metadata_stable:" + name)
            return raw
        original_raw = {name: read_original(name, after=False) for name in sorted(early_names)}
        stable_raw = {}
        for name, value in STABLE_PINS.items():
            expected = dict(bytes=value[0], sha256=value[1])
            need(admitted_fit_pins[name] == expected, "four_frozen_stable_analysis_input_pins")
            raw, row = read_file(FITTED / name, WORK, 1 << 20, expected)
            stable_raw[name], RECORD["fitted_inputs_before"][name] = raw, row
        need(len(stable_raw) == 4
             and len(spec_raw) + sum(map(len, original_raw.values()))
                 + sum(map(len, stable_raw.values())) + LABEL_PIN[0] == 4436744,
             "275_exact_scientific_input_bytes_including_map_and_late_label")
        tick()
        persist("AUDIT_START.json", {
            "schema": "hepta.english384.fit-cost-call-start.v1", "attempt": 1,
            "source_freeze": freeze_pin, "authority": auth_pin,
            "science_core": freeze["files"]["english_fit_cost_gap.py"],
            "early_original_members": {n: r["pin"] for n, r in RECORD["saved_inputs_before"].items()},
            "stable_members": {n: r["pin"] for n, r in RECORD["fitted_inputs_before"].items()},
            "spec": spec_row["pin"], "late_outcomes_not_read": True,
            "core_internal_clock": False, "mid_call_in_memory_prefix_not_durable": True,
            "completed": False}, cap=1 << 20)
        def commit_outputs(name, raw):
            need(name == "FIT_COMPLETE_PROGRAM_OUTPUTS.json" and RECORD["program_commit"] is None,
                 "one_exact_complete_program_commit")
            RECORD["phases"]["output_commit"] = "running"
            receipt = put(name, raw, WORK, CAPS["output_bytes"])
            RECORD["program_commit"] = receipt
            RECORD["phases"]["output_commit"] = "completed"
            return receipt
        def read_fit_outcomes(name):
            need(name == "fit.outcomes.jsonl" and RECORD["late_outcome_reads"] == 0
                 and RECORD["phases"]["output_commit"] == "completed",
                 "one_late_fit_outcome_callback_after_commit")
            RECORD["phases"]["late_fit_labels"] = "running"
            RECORD["late_outcome_reads"] += 1
            raw = read_original(name, after=False)
            RECORD["labels_opened"].append(name)
            RECORD["phases"]["late_fit_labels"] = "completed"
            return raw
        RECORD["audit_attempts"] += 1
        RECORD["phases"]["audit"] = "running"
        RECORD["science"] = run_fit_audit(spec_raw, original_raw, stable_raw, read_fit_outcomes, commit_outputs)
        RECORD["audit_returns"] += 1
        # Preserve the returned prefix even if the outer deadline has just expired.
        if RECORD["science"].get("first_error") is not None:
            item = RECORD["science"]["first_error"]
            if RECORD["first_error"] is None:
                RECORD["first_error"] = dict(item)
            RECORD["errors"].append(dict(item))
        need(RECORD["science"].get("complete") is True
             and RECORD["science"].get("first_error") is None, "frozen_fit_audit_complete")
        clock(WORK)
        need(RECORD["audit_attempts"] == RECORD["audit_returns"] == 1
             and all(RECORD["science"][k] == 0 for k in
                 ("calibration_reads", "test_reads", "fit_calls", "teacher_rebuilds", "encoder_calls"))
             and RECORD["science"]["adoption"] is RECORD["science"]["parameter_changes"] is False
             and RECORD["science"]["program_attempts"] == RECORD["science"]["program_returns"] == 128
             and RECORD["science"]["commit_attempts"] == RECORD["science"]["commit_returns"] ==
                 RECORD["science"]["outcome_attempts"] == RECORD["science"]["outcome_returns"] == 1
             and RECORD["science"]["complete_program_connection"]["complete"] is True,
             "one_original_fit_audit_without_new_training_or_adoption")
        RECORD["phases"]["audit"] = "completed"
    except BaseException as exc:
        error(exc)
    finally:
        # Recheck only inputs actually opened. Failure before commit must not open labels.
        if input_binding is not None:
            for name, first in list(RECORD["saved_inputs_before"].items()):
                try:
                    _, last = read_file(ORIGINAL / name, FINAL, 1 << 20, first["pin"], False)
                    RECORD["saved_inputs_after"][name] = last
                    need(last == first, "original_fit_input_first_last:" + name)
                except BaseException as exc:
                    error(exc)
        for name, first in list(RECORD["fitted_inputs_before"].items()):
            try:
                _, last = read_file(FITTED / name, FINAL, 1 << 20, first["pin"], False)
                RECORD["fitted_inputs_after"][name] = last
                need(last == first, "stable_analysis_input_first_last:" + name)
            except BaseException as exc:
                error(exc)
        if epoch is not None and epoch.obs["snapshots"].get("before", {}).get("complete") is True:
            try:
                epoch.snapshot("after")
            except BaseException as exc:
                error(exc)
        if binding is not None:
            try:
                RECORD["cpu_after"] = cpu_observation(binding, FINAL)
                need(RECORD.get("cpu_before", {}).get("capabilities") ==
                     RECORD["cpu_after"]["capabilities"], "unchanged_CPU_capabilities")
            except BaseException as exc:
                error(exc)
        if evidence_pins is not None:
            try:
                RECORD["original_evidence_after"] = original_evidence_snapshot(evidence_pins, FINAL)
                need(RECORD["original_evidence_before"] == RECORD["original_evidence_after"],
                     "original_evidence_bytes_and_directory_unchanged")
            except BaseException as exc:
                error(exc)
        if fitted_actual is not None and fit_names is not None:
            try:
                RECORD["fitted_evidence_after"] = fitted_evidence_snapshot(fitted_actual, fit_names, FINAL)
                need(RECORD["fitted_evidence_before"] == RECORD["fitted_evidence_after"],
                     "fitted_evidence_bytes_and_directory_unchanged")
            except BaseException as exc:
                error(exc)
        if freeze is not None:
            try:
                RECORD["source_after"] = source_snapshot(freeze, freeze_pin, FINAL)
                need(RECORD["source_before"] == RECORD["source_after"], "complete_source_before_after")
            except BaseException as exc:
                error(exc)
        if auth_pin is not None:
            try:
                _, RECORD["authority_after"] = read_file(AUTH, FINAL, 65536, auth_pin, False)
                need(RECORD["authority_before"] == RECORD["authority_after"], "same_authority_after")
            except BaseException as exc:
                error(exc)
        try:
            if made:
                free_observe()
            need(not CLEANUP, "all_explicit_file_cleanup")
        except BaseException as exc:
            error(exc)
        success = (RECORD["first_error"] is None and RECORD["science"].get("complete") is True
            and epoch is not None and epoch.obs["snapshots"].get("after", {}).get("complete") is True
            and RECORD["model_load_attempts"] == RECORD["model_load_returns"] == 0
            and RECORD["actual_forward_attempts"] == RECORD["actual_forward_returns"] == 0
            and RECORD["saved_inputs_before"] == RECORD["saved_inputs_after"]
            and RECORD["fitted_inputs_before"] == RECORD["fitted_inputs_after"]
            and len(RECORD["saved_inputs_before"]) == 270
            and len(RECORD["fitted_inputs_before"]) == 4
            and RECORD["audit_attempts"] == RECORD["audit_returns"] == 1
            and RECORD["late_outcome_reads"] == 1 and not CLEANUP)
        RECORD["passed"] = success
        if made:
            try:
                science_saved = persist("SCIENCE_STATE.json", RECORD["science"], FINAL, CAPTURE_LIMIT)
                persist("EPOCH_OBSERVATIONS.json", None if epoch is None else epoch.obs, FINAL, 4 << 20)
                # Keep partial files and the first error. A failed write is not
                # relabelled complete, and does not intentionally suppress RESULT.
                for name, row in list(CREATED.items()):
                    try:
                        if row["complete"]:
                            _, last = read_file(OUTPUT / name, FINAL, CAPTURE_LIMIT, row["intended"], False)
                            row["final_observation"] = last
                            need(last == row["actual"], "output_full_bytes_and_metadata_unchanged")
                        elif row["created"]:
                            _, last = read_file(OUTPUT / name, FINAL, CAPTURE_LIMIT, None, False)
                            row["final_observation"] = last
                            raise ValueError("incomplete_output_prefix_retained")
                        else:
                            raise ValueError("output_creation_failed_prefix_retained")
                    except BaseException as exc:
                        error(exc, late=True)
                        success = False
                RECORD["passed"] = success
                RECORD["output_prefix"] = {name: dict(row) for name, row in CREATED.items()}
                RECORD["cleanup_errors"] = list(CLEANUP)
                RECORD["io_before_terminal_outputs"] = dict(IO)
                RECORD["elapsed_seconds_before_terminal_outputs"] = time.monotonic() - STARTED
                report = dict(RECORD)
                omitted = {"states", "programs", "program_state", "complete_program_connection"}
                report["science"] = {k: v for k, v in RECORD["science"].items() if k not in omitted}
                connection = RECORD["science"].get("complete_program_connection")
                report["science"]["complete_program_connection"] = (None if connection is None else
                    {k: v for k, v in connection.items() if k != "rows"})
                report["science_is_projection"] = True
                report["full_science_state"] = science_saved
                result = persist("RESULT.json", report, FINAL, 4 << 20)
                members = {name: (row.get("final_observation") or row.get("actual"))["pin"]
                    for name, row in CREATED.items()
                    if row.get("final_observation") is not None or row.get("actual") is not None}
                need(members.get("RESULT.json") == {k: result[k] for k in ("bytes", "sha256")},
                     "terminal_result_full_pin")
                if success:
                    need(len(members) == len(CREATED) and all(row["complete"] for row in CREATED.values()),
                         "complete_successful_terminal_member_set")
                persist("OUTPUT_MANIFEST.json", {"schema": "hepta.english384.fit-cost-outputs.v1",
                    "members": members, "incomplete_names": [name for name, row in CREATED.items()
                        if not row["complete"]],
                    "unobserved_names": [name for name in CREATED if name not in members],
                    "result_requires_terminal_H0_and_stdout": True}, FINAL, 2 << 20)
                need(not CLEANUP and IO["opens"] == IO["closes"], "no_late_close_or_open_fd")
                clock(FINAL)
                free_observe()
            except BaseException as exc:
                error(exc, late=True)
                success = False
        else:
            success = False
        RECORD["passed"] = success
        science = RECORD["science"]
        summary = {"schema": "hepta.english384.fit-cost-summary.v1", "passed": success,
            "first_error": RECORD["first_error"], "late_output_error": RECORD["late_output_error"],
            "output": str(OUTPUT), "complete_outputs": sum(r["complete"] for r in CREATED.values()),
            "audit_attempts": RECORD["audit_attempts"], "audit_returns": RECORD["audit_returns"],
            "reference_complete": science.get("complete") is True,
            "audit_phase": science.get("phase"), "late_outcome_reads": RECORD["late_outcome_reads"],
            "program_attempts": science.get("program_attempts"), "program_returns": science.get("program_returns"),
            "work": science.get("work", {}), "reference_work": science.get("reference_work", {}),
            "program_work": science.get("program_work", {}),
            "fit_gate": (science.get("comparison") or {}).get("finite_fit_gate_passes"),
            "fit_gate_is_not_host_feasibility_or_production_adoption": True,
            "actual_forward_attempts": 0, "actual_forward_returns": 0, "constructors": 0,
            "fits": 0, "teacher_rebuilds": 0, "calibration_reads": 0, "test_reads": 0,
            "Rust_or_Cell_executed": False, "qualification13_executed": False,
            "production_adopted": False, "new_IID_evidence": False,
            "io_after_all_output_readbacks": dict(IO), "cleanup_errors": list(CLEANUP),
            "final_free_observation": RECORD["free_observations"][-1] if RECORD["free_observations"] else None,
            "elapsed_seconds": time.monotonic() - STARTED}
        print(json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
