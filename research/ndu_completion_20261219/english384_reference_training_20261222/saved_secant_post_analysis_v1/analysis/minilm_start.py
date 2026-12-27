"""One exact post-analysis of unchanged saved nonzero fit outputs.
No teacher, fitting, model, actor rollout, CAL/TEST or production activation.
Accept only H0 plus final summary, complete manifest and all new output bytes.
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

ROOT = Path("/dev/shm/ndu-english384-saved-secant-282018167c22-v1")
ORIGINAL = Path("/dev/shm/ndu-english384-recursive-critic-282018167c22-v1/run_v1")
FRACTION_EVIDENCE = ORIGINAL.parent / "transport_v1"
SOURCE, OUTPUT, AUTH = ROOT / "source_v1", ROOT / "run_v1", ROOT / "transport_v1/AUTH.analysis.json"
PYTHON = "/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2/venv_v1/bin/python"
WORK_SECONDS, FINAL_SECONDS = 90, 110
READ_LIMIT, WRITE_LIMIT = 128 << 20, 32 << 20
CALL_LIMIT, OPEN_LIMIT, FILE_LIMIT = 8192, 2048, 16
FREE_FLOOR = 2 << 30
IO = dict(read_requested_bytes=0, read_returned_bytes=0, read_calls=0,
          write_bytes=0, write_calls=0, opens=0, closes=0, fsync_calls=0)
CLEANUP, CREATED = [], {}
STARTED = time.monotonic()
WORK, FINAL = STARTED + WORK_SECONDS, STARTED + FINAL_SECONDS
RECORD = {"schema": "hepta.english384.saved-secant-run.v1", "passed": False,
    "first_error": None, "errors": [], "late_output_error": None,
    "source_before": {}, "source_after": {}, "model_before": {}, "model_after": {},
    "authority_before": None, "authority_after": None, "free_observations": [],
    "model_load_attempts": 0, "model_load_returns": 0, "encode_calls_attempted": 0,
    "actual_forward_attempts": 0, "actual_forward_returns": 0,
    "tokenizer_attempts": 0, "tokenizer_returns": 0,
    "normalization_returns": 0, "pooled_returns": 0, "returned_packets": 0,
    "duplicate_word_comparisons": 0, "labels_opened": [], "runtime": None,
    "cleanup_errors": [], "science": {}, "operator_checks_replayed": False,
    "fractions_inputs_before": {}, "fractions_inputs_after": {}, "fractions_extension": None,
    "saved_inputs_before": {}, "saved_inputs_after": {},
    "original_evidence_before": {}, "original_evidence_after": {},
    "Rust_or_Cell_executed": False, "qualification13_executed": False,
    "production_adopted": False, "cold_installs": 0, "subprocesses": 0,
    "network_requests": 0, "existing_failed_copies_written": False,
    "constructor_read_upper_bytes_outside_application_meter": 0,
    "imports_internal_IO_not_certified_by_application_meter": True,
    "terminal_acceptance_requires_H_and_summary_and_manifest": True,
    "analysis_attempts": 0, "analysis_returns": 0,
    "new_teacher_calls": 0, "new_fit_calls": 0, "new_actor_rollouts": 0,
    "numerical_packages_imported": False}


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
    need(type(auth) is dict and set(auth) == set(template), "exact_analysis_authority_fields")
    commit, expires = auth["source_publication"], auth["expires_at_ms"]
    need(type(commit) is str and len(commit) == 40
         and set(commit) <= set("0123456789abcdef") and commit != "0" * 40,
         "actual_normal_source_publication")
    now = time.time_ns() // 1000000
    need(type(expires) is int and now + 600000 < expires <= now + 86400000,
         "bounded_current_authority_lifetime")
    expected = dict(template)
    expected.update(approved=True, source_publication=commit,
                    source_freeze=freeze_pin, expires_at_ms=expires)
    need(auth == expected, "only_four_Root_filled_authority_fields")


def check_original(status, read, summary_raw, manifest, binding):
    h = binding["original_H"]
    need(h == {"host": "rog", "job_id": "1a2b4dae320-d253-36acf",
               "request_digest": "e6cafaa90e561d0ea3317d7688188439290d86e133ff05c246a4b6a025143ab1"},
         "same_original_nonzero_H_identity")
    need(status["job_id"] == read["job_id"] == h["job_id"]
         and status["audit_recorded"] is read["audit_recorded"] is True
         and status["exit_code"] == 0 and status["state"] == "succeeded"
         and all(status[k] is True for k in
                 ("output_complete", "output_durable", "terminal_publication_confirmed"))
         and all(status[k] is False for k in ("timed_out", "cancelled", "automatic_retry")),
         "original_nonzero_H0_complete")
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
    need(streams["stderr"] == b"" and streams["stdout"] == summary_raw
         and len(summary_raw) == 1954, "complete_original_summary_and_empty_stderr")
    summary = decode(summary_raw)
    need(summary["schema"] == "hepta.english384.recursive-summary.v1"
         and summary["passed"] is summary["reference_complete"] is True
         and summary["first_error"] is summary["late_output_error"] is None
         and summary["cleanup_errors"] == []
         and summary["output"] == str(ORIGINAL)
         and summary["complete_outputs"] == len(manifest["members"]) + 1 == 40
         and summary["critic_completed_updates"] == 200
         and summary["critic_fit_attempts"] == summary["critic_fit_returns"] == 1
         and summary["recursive_teacher_attempts"] == summary["recursive_teacher_returns"] == 1
         and summary["actual_forward_attempts"] == summary["actual_forward_returns"] == 0,
         "original_fixed_teacher_fit_completed_not_new_analysis")
    need(manifest["schema"] == "hepta.english384.recursive-outputs.v1"
         and manifest["result_requires_terminal_H0_and_stdout"] is True
         and manifest["incomplete_names"] == manifest["unobserved_names"] == [],
         "original_complete_manifest")
    return summary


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


def original_evidence_snapshot(pins, deadline):
    need(ORIGINAL.resolve(strict=True) == ORIGINAL
         and not any(p.is_symlink() for p in (ORIGINAL, *ORIGINAL.parents)),
         "canonical_readonly_original_run")
    before = ORIGINAL.lstat()
    need(stat.S_ISDIR(before.st_mode), "original_directory")
    files = {}
    for name in ("OUTPUT_MANIFEST.json", "RESULT.json"):
        _, files[name] = read_file(ORIGINAL / name, deadline, 2 << 20, pins[name], False)
    need(stamp(ORIGINAL.lstat()) == stamp(before), "original_directory_during_evidence")
    return {"directory_metadata": stamp(before), "files": files, "RESULT_parsed": False}


def main():
    made = False
    freeze = auth = binding = epoch = selected = evidence = None
    freeze_pin = auth_pin = extension_pins = None
    success = False
    try:
        need(len(sys.argv) == 5 and sys.argv[1] == "--source-freeze-sha"
             and sys.argv[3] == "--authority-sha" and hex64(sys.argv[2]) and hex64(sys.argv[4]),
             "two_exact_digest_arguments")
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
             and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1
             and sys.byteorder == "little" and sys.executable == PYTHON
             and Path(__file__) == SOURCE / "minilm_start.py",
             "same_observed_interpreter_isolated_flags")
        need(ROOT.resolve(strict=True) == ROOT and SOURCE.resolve(strict=True) == SOURCE
             and AUTH.parent.resolve(strict=True) == AUTH.parent
             and not any(p.is_symlink() for p in (ROOT, *ROOT.parents))
             and not os.path.lexists(OUTPUT), "fresh_fixed_analysis_output")
        need(sys.pycache_prefix == str(OUTPUT / "pycache"), "never_created_bytecode_path")
        freeze_raw, freeze_row = read_file(SOURCE / "SOURCE_FREEZE.json", WORK, 128 << 10)
        freeze_pin = freeze_row["pin"]
        need(freeze_pin["sha256"] == sys.argv[2], "explicit_freeze_digest")
        freeze = decode(freeze_raw)
        need(set(freeze) == {"schema", "source", "files"}
             and freeze["schema"] == "hepta.english384.saved-secant-source-freeze.v1"
             and freeze["source"] == str(SOURCE), "fixed_analysis_source_freeze")
        RECORD["source_before"] = source_snapshot(freeze, freeze_pin, WORK)
        auth_raw, RECORD["authority_before"] = read_file(AUTH, WORK, 65536)
        auth_pin = RECORD["authority_before"]["pin"]
        need(auth_pin["sha256"] == sys.argv[4], "explicit_authority_digest")
        auth = decode(auth_raw)
        template_raw, _ = read_file(SOURCE / "AUTH.template.json", WORK, 65536)
        check_authority(auth, decode(template_raw), freeze_pin)
        RECORD["source_publication"] = auth["source_publication"]
        binding_raw, binding_row = read_file(SOURCE / "NUMERIC_BINDING.json", WORK, 65536)
        binding = decode(binding_raw)
        review_raw, _ = read_file(SOURCE / "OBSERVER_ROOT_REVIEW.json", WORK, 16384)
        check_observer(binding, decode(review_raw))
        need(binding_row["pin"] == auth["numeric_binding"], "same_pinned_observed_catalog")
        RECORD["binding_pin"] = binding_row["pin"]
        RECORD["cpu_before"] = cpu_observation(binding, WORK)
        selected_raw, selected_row = read_file(SOURCE / "SAVED_INPUTS.json", WORK, 16384)
        selected = decode(selected_raw)
        mf_raw, mf_row = read_file(SOURCE / "ORIGINAL_OUTPUT_MANIFEST.json", WORK, 16384)
        mf = decode(mf_raw)
        status_raw, _ = read_file(SOURCE / "ORIGINAL_H_STATUS.json", WORK, 16384)
        read_raw, _ = read_file(SOURCE / "ORIGINAL_H_READ.json", WORK, 16384)
        summary_raw, summary_row = read_file(SOURCE / "ORIGINAL_SUMMARY.json", WORK, 16384)
        need(selected_row["pin"] == auth["saved_inputs"]
             and selected["schema"] == "hepta.english384.saved-secant-inputs.v1"
             and selected["original_output"] == str(ORIGINAL)
             and selected["manifest"] == mf_row["pin"]
             and selected["summary"] == summary_row["pin"]
             and len(selected["files"]) == 6
             and sum(p["bytes"] for p in selected["files"].values()) == 2713760
             and all(mf["members"][name] == p for name, p in selected["files"].items()),
             "six_original_files_plus_exact_stdout")
        summary = check_original(decode(status_raw), decode(read_raw), summary_raw, mf, selected)
        RECORD["original_H"] = dict(selected["original_H"])
        RECORD["original_summary_pin"] = summary_row["pin"]
        RECORD["original_input_publications"] = selected["publications"]
        evidence = {"OUTPUT_MANIFEST.json": mf_row["pin"], "RESULT.json": mf["members"]["RESULT.json"]}
        RECORD["original_evidence_before"] = original_evidence_snapshot(evidence, WORK)
        free_observe(initial=True)
        OUTPUT.mkdir(mode=0o700)
        made = True
        fsync_directory(ROOT)
        sys.path[:] = [str(SOURCE), "/usr/lib/python314.zip", "/usr/lib/python3.14",
                       "/usr/lib/python3.14/lib-dynload"]
        from minilm_epoch import MiniLmEpoch
        from recursive_runtime import FILES, admit_extension, validate_slot
        validate_slot(auth["fractions_extension"])
        extension_pins = auth["fractions_extension"]["inputs"]
        raws = {}
        for name, cap in FILES.items():
            raws[name], RECORD["fractions_inputs_before"][name] = read_file(
                FRACTION_EVIDENCE / name, WORK, cap, extension_pins[name])
        original_runtime = binding["runtime"]
        runtime, RECORD["fractions_extension"] = admit_extension(
            original_runtime, auth["fractions_extension"], raws)
        old_roots = [str(Path(PYTHON).parent.parent), "/usr/lib", "/usr/bin",
            "/home/qian-qi/.cache/ndu-mm384-282018-v2/source_v1",
            "/home/qian-qi/.cache/ndu-mm384-282018-v2/checkout_v1"]
        need(original_runtime["allowed_roots"] == old_roots, "exact_known_source_policy_roots")
        runtime["allowed_roots"] = old_roots[:3] + [str(SOURCE)]
        RECORD["runtime_root_policy_delta"] = {
            "removed_source_policy_roots": old_roots[3:], "added_source_policy_roots": [str(SOURCE)],
            "old182_files_changed": False, "approved_extra_files": auth["fractions_extension"]["approved_files"]}
        local = {str(SOURCE / n): p for n, p in freeze["files"].items()}
        local[str(SOURCE / "SOURCE_FREEZE.json")] = freeze_pin
        epoch = MiniLmEpoch(SOURCE, OUTPUT, runtime, local, WORK, FINAL)
        epoch.obs["profile"] = "stdlib exact saved-result post-analysis; observed runtime catalog is an allowlist"
        RECORD["runtime"] = epoch.obs
        epoch.preflight()
        from saved_secant_analysis import INPUT_PINS, NAMES, analyze_saved
        need(set(INPUT_PINS) == set(selected["files"]) | {"SUMMARY.json"}
             and all(INPUT_PINS[n] == p for n, p in selected["files"].items())
             and INPUT_PINS["SUMMARY.json"] == summary_row["pin"],
             "pure_core_exact_original_pin_set")
        need(not any(n == root or n.startswith(root + ".")
             for n in sys.modules for root in ("numpy", "onnxruntime", "tokenizers", "torch")),
             "no_numeric_package_or_model_import")
        before = epoch.snapshot("before")
        persist("EPOCH_BEFORE.json", before, cap=2 << 20)
        records = {"SUMMARY.json": summary}
        for name in NAMES:
            if name == "SUMMARY.json":
                continue
            tick()
            raw, RECORD["saved_inputs_before"][name] = read_file(
                ORIGINAL / name, WORK, 4 << 20, selected["files"][name])
            records[name] = decode(raw)
        RECORD["phases"] = {"saved_post_analysis": "running"}
        RECORD["analysis_attempts"] = 1
        analyze_saved(records, RECORD["science"], tick)
        RECORD["analysis_returns"] = 1
        need(RECORD["science"]["complete"] is True and RECORD["science"]["first_error"] is None,
             "all_saved_exact_analysis_identities_complete")
        need(all(RECORD["science"][k] == 0 for k in (
            "new_teacher_calls", "new_fit_calls", "new_actor_rollouts", "new_encoder_forwards",
            "new_head_calls", "new_preference_steps", "calibration_rows_read", "test_rows_read")),
            "only_new_exact_post_analysis_work")
        RECORD["phases"]["saved_post_analysis"] = "completed"
    except BaseException as exc:
        error(exc)
    finally:
        if epoch is not None and epoch.obs["snapshots"].get("before", {}).get("complete") is True:
            try:
                need(not any(n == root or n.startswith(root + ".")
                     for n in sys.modules for root in ("numpy", "onnxruntime", "tokenizers", "torch")),
                     "no_late_numeric_package_import")
                epoch.snapshot("after")
            except BaseException as exc:
                error(exc)
        if selected is not None:
            for name, first in RECORD["saved_inputs_before"].items():
                try:
                    _, last = read_file(ORIGINAL / name, FINAL, 4 << 20, selected["files"][name], False)
                    RECORD["saved_inputs_after"][name] = last
                    need(last == first, "original_input_bytes_metadata_unchanged:" + name)
                except BaseException as exc:
                    error(exc)
        if extension_pins is not None:
            for name, first in RECORD["fractions_inputs_before"].items():
                try:
                    _, last = read_file(FRACTION_EVIDENCE / name, FINAL, 8 << 20,
                                        extension_pins[name], False)
                    RECORD["fractions_inputs_after"][name] = last
                    need(last == first, "original_Fraction_evidence_unchanged:" + name)
                except BaseException as exc:
                    error(exc)
        if binding is not None:
            try:
                RECORD["cpu_after"] = cpu_observation(binding, FINAL)
                need(RECORD["cpu_before"]["capabilities"] == RECORD["cpu_after"]["capabilities"],
                     "unchanged_current_CPU_observation")
            except BaseException as exc:
                error(exc)
        if evidence is not None:
            try:
                RECORD["original_evidence_after"] = original_evidence_snapshot(evidence, FINAL)
                need(RECORD["original_evidence_before"] == RECORD["original_evidence_after"],
                     "original_MF_RESULT_and_directory_unchanged")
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
                need(RECORD["authority_before"] == RECORD["authority_after"], "unchanged_authority")
            except BaseException as exc:
                error(exc)
        try:
            if made:
                free_observe()
            need(not CLEANUP, "all_explicit_file_cleanup")
        except BaseException as exc:
            error(exc)
        success = (RECORD["first_error"] is None and RECORD["science"].get("complete") is True
            and RECORD["analysis_attempts"] == RECORD["analysis_returns"] == 1
            and epoch is not None and epoch.obs["snapshots"].get("after", {}).get("complete") is True
            and RECORD["fractions_extension"] is not None
            and RECORD["fractions_extension"]["complete"] is True
            and len(RECORD["fractions_inputs_before"]) == 3
            and RECORD["fractions_inputs_before"] == RECORD["fractions_inputs_after"]
            and RECORD["saved_inputs_before"] == RECORD["saved_inputs_after"]
            and len(RECORD["saved_inputs_before"]) == 6 and not CLEANUP)
        RECORD["passed"] = success
        if made:
            try:
                # The whole mathematical prefix is retained even when incomplete.
                detail = RECORD["science"]
                detail_pin = persist("SECANT_ANALYSIS.json", detail, FINAL)
                RECORD["analysis_full"] = detail_pin
                RECORD["science"] = {k: detail.get(k) for k in
                    ("schema", "complete", "first_error", "phases", "work", "root",
                     "new_teacher_calls", "new_fit_calls", "new_actor_rollouts",
                     "new_encoder_forwards", "new_head_calls", "new_preference_steps",
                     "calibration_rows_read", "test_rows_read", "production_adopted")}
                RECORD["science"]["full_record"] = detail_pin
                persist("EPOCH_OBSERVATIONS.json", None if epoch is None else epoch.obs,
                        FINAL, 4 << 20)
                for name, row in list(CREATED.items()):
                    try:
                        if row["complete"]:
                            _, last = read_file(OUTPUT / name, FINAL, 16 << 20,
                                                row["intended"], False)
                            row["final_observation"] = last
                            need(last == row["actual"], "output_full_pin_metadata_unchanged")
                        elif row["created"]:
                            _, row["final_observation"] = read_file(
                                OUTPUT / name, FINAL, 16 << 20, None, False)
                            raise ValueError("incomplete_output_prefix_retained")
                        else:
                            raise ValueError("output_creation_failed_prefix_retained")
                    except BaseException as exc:
                        error(exc, late=True)
                        success = False
                need(set(os.listdir(OUTPUT)) == set(CREATED), "only_declared_output_prefix")
                if success:
                    need(set(CREATED) == {"EPOCH_BEFORE.json", "SECANT_ANALYSIS.json",
                                         "EPOCH_OBSERVATIONS.json"},
                         "exact_three_successful_preterminal_outputs")
                RECORD["passed"] = success
                RECORD["output_prefix"] = {name: dict(row) for name, row in CREATED.items()}
                RECORD["cleanup_errors"] = list(CLEANUP)
                RECORD["io_before_terminal_outputs"] = dict(IO)
                RECORD["elapsed_seconds_before_terminal_outputs"] = time.monotonic() - STARTED
                result = persist("RESULT.json", RECORD, FINAL)
                members = {name: (row.get("final_observation") or row.get("actual"))["pin"]
                    for name, row in CREATED.items()
                    if row.get("final_observation") is not None or row.get("actual") is not None}
                need(members.get("RESULT.json") == {k: result[k] for k in ("bytes", "sha256")},
                     "terminal_result_full_pin")
                if success:
                    need(len(members) == len(CREATED) == 4
                         and all(row["complete"] for row in CREATED.values()),
                         "four_complete_manifest_members")
                persist("OUTPUT_MANIFEST.json", {
                    "schema": "hepta.english384.saved-secant-outputs.v1", "members": members,
                    "incomplete_names": [name for name, row in CREATED.items() if not row["complete"]],
                    "unobserved_names": [name for name in CREATED if name not in members],
                    "result_requires_terminal_H0_and_stdout": True}, FINAL, 2 << 20)
                need(not CLEANUP and IO["opens"] == IO["closes"], "no_late_close_or_open_fd")
                need(set(os.listdir(OUTPUT)) == set(CREATED), "exact_final_output_directory")
                clock(FINAL)
                free_observe()
            except BaseException as exc:
                error(exc, late=True)
                success = False
        else:
            success = False
        RECORD["passed"] = success
        summary = {"schema": "hepta.english384.saved-secant-summary.v1", "passed": success,
            "first_error": RECORD["first_error"], "late_output_error": RECORD["late_output_error"],
            "output": str(OUTPUT), "complete_outputs": sum(r["complete"] for r in CREATED.values()),
            "analysis_attempts": RECORD["analysis_attempts"],
            "analysis_returns": RECORD["analysis_returns"],
            "analysis_complete": RECORD["science"].get("complete") is True,
            "exact_root": RECORD["science"].get("root"),
            "new_teacher": 0, "new_fit": 0, "new_actor_rollout": 0, "new_head": 0,
            "new_encoder": 0, "new_P_step": 0, "CALTEST": 0, "model_constructor": 0,
            "production_adopted": False, "physical_or_population_claim": False,
            "io_after_all_output_readbacks": dict(IO), "cleanup_errors": list(CLEANUP),
            "elapsed_seconds": time.monotonic() - STARTED}
        print(json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
