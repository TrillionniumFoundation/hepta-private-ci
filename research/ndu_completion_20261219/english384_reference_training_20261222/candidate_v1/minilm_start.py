"""One bounded English384 reference run in the already observed MiniLM v4 runtime.
No subprocess, download, install, compiler, Rust/Cell call or production activation.
Accept only H0 plus final summary, complete manifest and all original output bytes.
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

ROOT = Path("/home/qian-qi/.cache/ndu-english384-reference-282018167c22-v1")
SOURCE, OUTPUT, AUTH = ROOT / "source_v1", ROOT / "run_v1", ROOT / "transport_v1/AUTH.reference.json"
PYTHON = "/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2/venv_v1/bin/python"
WORK_SECONDS, FINAL_SECONDS = 540, 580
READ_LIMIT, WRITE_LIMIT = 1 << 30, 256 << 20
CALL_LIMIT, OPEN_LIMIT, FILE_LIMIT = 32768, 16384, 4096
FREE_FLOOR = 2 << 30
IO = dict(read_requested_bytes=0, read_returned_bytes=0, read_calls=0,
          write_bytes=0, write_calls=0, opens=0, closes=0, fsync_calls=0)
CLEANUP, CREATED = [], {}
STARTED = time.monotonic()
WORK, FINAL = STARTED + WORK_SECONDS, STARTED + FINAL_SECONDS
RECORD = {"schema": "hepta.english384.reference-run.v1", "passed": False,
    "first_error": None, "errors": [], "late_output_error": None,
    "source_before": {}, "source_after": {}, "model_before": {}, "model_after": {},
    "authority_before": None, "authority_after": None, "free_observations": [],
    "model_load_attempts": 0, "model_load_returns": 0, "encode_calls_attempted": 0,
    "actual_forward_attempts": 0, "actual_forward_returns": 0,
    "tokenizer_attempts": 0, "tokenizer_returns": 0,
    "normalization_returns": 0, "pooled_returns": 0, "returned_packets": 0,
    "duplicate_word_comparisons": 0, "labels_opened": [], "runtime": None,
    "cleanup_errors": [], "science": {"complete": False},
    "Rust_or_Cell_executed": False, "qualification13_executed": False,
    "production_adopted": False, "cold_installs": 0, "subprocesses": 0,
    "network_requests": 0, "existing_failed_copies_written": False,
    "constructor_read_upper_bytes_outside_application_meter": 24 << 20,
    "imports_and_model_internal_IO_not_certified_by_application_meter": True,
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


def model_snapshot(binding, deadline):
    root = Path(binding["model_directory"])
    need(root.resolve(strict=True) == root and not any(p.is_symlink() for p in (root, *root.parents)),
         "canonical_exact_English_model_directory")
    expected_raw, _ = read_file(SOURCE / "qualification/memory-cell-v2/MODEL_SOURCE.json",
                               deadline, 65536)
    expected = decode(expected_raw)
    need(set(binding["model_files"]) == set(expected["files"]) | {"source.json"},
         "seven_original_English_model_files")
    rows, total = {}, 0
    for name, expected_pin in sorted(binding["model_files"].items()):
        need(type(name) is str and not Path(name).is_absolute()
             and all(x not in ("", ".", "..") for x in name.split("/")), "model_relative_name")
        content, rows[name] = read_file(root / name, deadline, 32 << 20,
                                        expected_pin, name == "source.json")
        if name == "source.json":
            need(decode(content) == expected, "exact_English_source_record")
        else:
            need(expected_pin == {k: expected["files"][name][k] for k in ("bytes", "sha256")},
                 "exact_original_model_member")
        total += expected_pin["bytes"]
    need(total == 23516451 and total <= 24 << 20, "original_English_base_length")
    return rows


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


def checked_output(name, expected):
    need(name in CREATED and CREATED[name]["complete"], "complete_committed_output_before_use")
    raw, row = read_file(OUTPUT / name, WORK, 16 << 20,
                         {k: expected[k] for k in ("bytes", "sha256")})
    need(row == CREATED[name]["actual"], "exact_committed_output_identity")
    return raw


def build_callbacks(frontend, auth, owners, table_pins):
    duplicate = {}
    opened_labels = set()
    def labels(split, commit):
        expected_name = {"fit": "FIT_ACQUISITION.json", "calibration": "CAL_OUTPUTS.json",
                         "test": "TEST_OUTPUTS.json"}[split]
        need(split not in opened_labels and commit["name"] == expected_name, "single_outcome_use_phase")
        committed = decode(checked_output(expected_name, commit))
        need(committed["complete"] is True, "all_original_outputs_before_labels")
        if split != "fit":
            need(set(committed["runs"]) == {"baseline", "learned", "P0"}
                 and all(len(items) == 32 and all(x["complete"] for x in items)
                         for items in committed["runs"].values()),
                 "three_complete_fixed_policy_tables")
        name = split + ".outcomes.jsonl"
        raw = checked_output(name, table_pins[name])
        rows = [decode(line) for line in raw.splitlines()]
        need(len(rows) == len(owners[split]) and
             [x["episode_id"] for x in rows] == [x["episode_id"] for x in owners[split]],
             "exact_original_outcome_rows")
        out = {x["episode_id"]: x["terminal"] for x in rows}
        need(len(out) == len(rows) and all(type(y) is list and len(y) == 2
             and all(type(v) is int and v in (0, 1) for v in y) for y in out.values()),
             "fixed_two_binary_labels")
        opened_labels.add(split)
        RECORD["labels_opened"].append({"split": split, "after_commit": commit,
                                      "table": table_pins[name],
                                      "claim": "first parsed scientific use; synthetic source labels are public"})
        return out

    def encode(split, policy, index, side, level, text):
        tick()
        need(auth["expires_at_ms"] > time.time_ns() // 1000000, "authority_live_at_each_encode")
        number = RECORD["encode_calls_attempted"]
        need(number < 768 and split in owners and 0 <= index < len(owners[split])
             and side in (0, 1) and level in (0, 1), "fixed_forward_budget_and_request")
        row = owners[split][index]
        expected_text = row["sides"][side]["full" if level else "prefix"]
        need(text == expected_text and policy in ("catalogue", "baseline", "learned", "P0"),
             "only_fixed_visible_text_for_declared_action")
        scope = {"request_id": f"english-{split}-{policy}-{index}-{side}-{level}-{number}",
            "principal_id": "subject", "purpose_id": "reader",
            "scope_id": "english-pair-reference", "generation": 1,
            "authority_epoch": 1, "expires_at_ms": auth["expires_at_ms"]}
        intent_name = f"ENCODE_{number:04d}_INTENT.json"
        persist(intent_name, {"schema": "hepta.english384.encode-intent.v1",
            "episode_id": row["episode_id"], "split": split, "policy": policy,
            "side": side, "level": level, "text_pin": pin(text.encode("utf-8")),
            "scope": scope, "actual_attempt_or_return_proven": False}, cap=16384)
        RECORD["encode_calls_attempted"] += 1
        partial, primary, packet = {}, None, None
        try:
            raw = frontend.encode_packet(text, scope, partial)
            packet = decode(raw)
            values = [struct.unpack(">d", bytes.fromhex(w))[0] for w in packet["embedding_f64_be"]]
            need(len(values) == len(packet["feature_q24"]) == 384
                 and all(math.isfinite(x) and abs(x) <= 1.0000000001 for x in values)
                 and all(type(q) is int and abs(q) <= 1 << 24 for q in packet["feature_q24"]),
                 "full384_finite_normalized_domain")
            norm_square = math.fsum(x * x for x in values)
            need(abs(norm_square - 1.0) <= 1e-10 and 1 <= len(packet["token_ids"]) < 128,
                 "observed_L2_unit_and_no_task_text_truncation")
            normalized = packet["normalized_text"]
            compared = {"tokens": packet["token_ids"], "types": packet["token_type_ids"],
                        "mask": packet["attention_mask"], "words": packet["embedding_f64_be"],
                        "q24": packet["feature_q24"]}
            if normalized in duplicate:
                need(compared == duplicate[normalized], "repeated_normalized_text_exact_word_consistency")
                RECORD["duplicate_word_comparisons"] += 1
            else:
                duplicate[normalized] = compared
            saved = persist(f"ENCODE_{number:04d}_PACKET.json", raw, cap=131072)
            packet = {"feature_q24": packet["feature_q24"], "packet_pin": saved,
                      "normalized_text": normalized, "norm_square_f64_le": struct.pack("<d", norm_square).hex()}
            RECORD["returned_packets"] += 1
        except BaseException as exc:
            primary = exc
            error(exc)
        observed = partial.get("encoder", {})
        for source, target in (("forward_attempts", "actual_forward_attempts"),
                ("forward_returns", "actual_forward_returns"),
                ("tokenizer_attempts", "tokenizer_attempts"),
                ("tokenizer_returns", "tokenizer_returns"),
                ("normalization_returns", "normalization_returns"), ("pooled_returns", "pooled_returns")):
            value = observed.get(source, 0)
            need(type(value) is int and value in (0, 1), "one_original_call_counter")
            RECORD[target] += value
        try:
            persist(f"ENCODE_{number:04d}_PARTIAL.json", {
                "original": partial, "original_error": None if primary is None else
                    {"type": type(primary).__name__, "message": str(primary)[:3000]},
                "completed_packet": None if packet is None else packet.get("packet_pin"),
                "scope": scope, "reference_check_returned": primary is None},
                deadline=WORK if primary is None else FINAL, cap=131072)
        except BaseException as exc:
            error(exc, late=True)
            if primary is None:
                primary = exc
        if primary is not None:
            raise primary
        need(packet is not None, "complete_forward_packet")
        return packet
    return labels, encode


def main():
    made = False
    freeze = binding = auth = epoch = frontend = None
    freeze_pin = auth_pin = None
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
             and not os.path.lexists(OUTPUT), "fresh_independent_reference_root")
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
             and freeze["schema"] == "hepta.english384.reference-source-freeze.v1"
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
        RECORD["model_before"] = model_snapshot(binding, WORK)
        free_observe(initial=True)
        OUTPUT.mkdir(mode=0o700)
        made = True
        fsync_directory(ROOT)
        # All application files were hashed before the first local helper import.
        sys.path[:] = [str(SOURCE), "/usr/lib/python314.zip", "/usr/lib/python3.14",
                       "/usr/lib/python3.14/lib-dynload"]
        from minilm_epoch import MiniLmEpoch
        from render_english_pair_data import render_data
        from english_pair_reference import run_experiment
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
        spec_raw, _ = read_file(SOURCE / "DATA_SPEC.json", WORK, 16384)
        tables = render_data(spec_raw)
        table_pins = {name: persist(name, content, cap=2 << 20)
                      for name, content in sorted(tables.items())}
        owners = {}
        for split, count in (("fit", 64), ("calibration", 32), ("test", 32)):
            name = split + ".owner_inputs.jsonl"
            owners[split] = [decode(line) for line in checked_output(name, table_pins[name]).splitlines()]
            need(len(owners[split]) == count and len({x["episode_id"] for x in owners[split]}) == count,
                 "fixed_complete_owner_rows")
        site = Path(runtime["site"])
        need(site.resolve(strict=True) == site and site.is_relative_to(Path(PYTHON).parent.parent),
             "only_observed_venv_site")
        sys.path.insert(0, str(site))
        sys.path.insert(0, str(SOURCE / "qualification/memory-cell-v6"))
        import numpy
        import numpy.linalg
        import onnxruntime
        import tokenizers
        from v6.minilm_text_frontend import MiniLmTextFrontendV1
        epoch.imports_complete(numpy, onnxruntime, tokenizers)
        for name in ("v6", "v6.encoder", "v6.minilm_text_frontend"):
            tail = "__init__.py" if name == "v6" else name.split(".")[-1] + ".py"
            need(Path(vars(sys.modules[name])["__file__"]).resolve(strict=True)
                 == SOURCE / "qualification/memory-cell-v6/v6" / tail,
                 "frozen_English_frontend_origins")
        encoder_pin = freeze["files"]["qualification/memory-cell-v6/v6/encoder.py"]
        frontend_pin = freeze["files"]["qualification/memory-cell-v6/v6/minilm_text_frontend.py"]
        selection = {"encoder_impl_sha256": encoder_pin["sha256"],
                     "frontend_impl_sha256": frontend_pin["sha256"],
                     "runtime_sha256": binding_row["pin"]["sha256"]}
        RECORD["model_load_attempts"] = 1
        frontend = MiniLmTextFrontendV1(binding["model_directory"], selection)
        RECORD["model_load_returns"] = 1
        need(frontend.encoder.calls == 0 and frontend.encoder.session.get_providers() == ["CPUExecutionProvider"],
             "one_fresh_CPU_constructor_before_any_forward")
        RECORD["model_constructor"] = {"source_bytes": frontend.encoder.base_bytes,
            "load_seconds": frontend.encoder.load_seconds, "calls": frontend.encoder.calls,
            "declared_intra_op_threads": 1, "declared_inter_op_threads": 1}
        before = epoch.snapshot("before")
        before_pin = persist("EPOCH_BEFORE.json", before, cap=2 << 20)
        identities_raw, _ = read_file(SOURCE / "HEAD_IDENTITIES.json", WORK, 16384)
        normalization_raw, normalization_row = read_file(SOURCE / "NORMALIZATION.json", WORK, 16384)
        objective_raw, objective_row = read_file(SOURCE / "REFERENCE_OBJECTIVE.json", WORK, 16384)
        need(auth["objective"] == objective_row["pin"], "selected_immutable_reference_objective")
        bindings = {"head_identity": decode(identities_raw),
            "provenance": {"dataset_manifest_sha256": table_pins["DATA_MANIFEST.json"]["sha256"],
                "training_source_sha256": freeze_pin["sha256"],
                "training_result_sha256": None,
                "objective_sha256": objective_row["pin"]["sha256"],
                "normalization_sha256": normalization_row["pin"]["sha256"],
                "numeric_epoch_sha256": before_pin["sha256"]}}
        # The empty training-result slot is replaced by each completed fit receipt
        # before export; a missing result cannot pass the exact exporter.
        RECORD["reference_bindings"] = {"objective": objective_row["pin"],
            "dataset_manifest": table_pins["DATA_MANIFEST.json"],
            "normalization": normalization_row["pin"], "epoch_before": before_pin}
        labels, encode = build_callbacks(frontend, auth, owners, table_pins)
        run_experiment(numpy, owners, labels, encode, persist, tick, bindings, RECORD["science"])
        counts = [RECORD[k] for k in ("encode_calls_attempted", "actual_forward_attempts",
            "actual_forward_returns", "tokenizer_attempts", "tokenizer_returns",
            "normalization_returns", "pooled_returns", "returned_packets")]
        need(len(set(counts)) == 1 and 640 <= counts[0] <= 768
             and frontend.encoder.calls == counts[0], "all_actual_original_encoder_calls_accounted")
        need([x["split"] for x in RECORD["labels_opened"]] == ["fit", "calibration", "test"],
             "three_fixed_outcome_use_boundaries")
        RECORD["reference_work_returned"] = True
    except BaseException as exc:
        error(exc)
    finally:
        if epoch is not None and epoch.obs["snapshots"].get("before", {}).get("complete") is True:
            try:
                epoch.snapshot("after")
            except BaseException as exc:
                error(exc)
        if binding is not None:
            try:
                RECORD["model_after"] = model_snapshot(binding, FINAL)
                need(RECORD["model_before"] == RECORD["model_after"], "unchanged_seven_model_files")
                RECORD["cpu_after"] = cpu_observation(binding, FINAL)
                need(RECORD.get("cpu_before", {}).get("capabilities") ==
                     RECORD["cpu_after"]["capabilities"], "unchanged_CPU_capabilities")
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
            and RECORD["model_load_attempts"] == RECORD["model_load_returns"] == 1
            and not CLEANUP)
        RECORD["passed"] = success
        if made:
            try:
                persist("SCIENCE_STATE.json", RECORD["science"], FINAL)
                persist("EPOCH_OBSERVATIONS.json", None if epoch is None else epoch.obs, FINAL, 4 << 20)
                # Keep partial files and the first error. A failed write is not
                # relabelled complete, and does not intentionally suppress RESULT.
                for name, row in list(CREATED.items()):
                    try:
                        if row["complete"]:
                            _, last = read_file(OUTPUT / name, FINAL, 16 << 20, row["intended"], False)
                            row["final_observation"] = last
                            need(last == row["actual"], "output_full_bytes_and_metadata_unchanged")
                        elif row["created"]:
                            _, last = read_file(OUTPUT / name, FINAL, 16 << 20, None, False)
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
                result = persist("RESULT.json", RECORD, FINAL)
                members = {name: (row.get("final_observation") or row.get("actual"))["pin"]
                    for name, row in CREATED.items()
                    if row.get("final_observation") is not None or row.get("actual") is not None}
                need(members.get("RESULT.json") == {k: result[k] for k in ("bytes", "sha256")},
                     "terminal_result_full_pin")
                if success:
                    need(len(members) == len(CREATED) and all(row["complete"] for row in CREATED.values()),
                         "complete_successful_terminal_member_set")
                persist("OUTPUT_MANIFEST.json", {"schema": "hepta.english384.reference-outputs.v1",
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
        summary = {"schema": "hepta.english384.reference-summary.v1", "passed": success,
            "first_error": RECORD["first_error"], "late_output_error": RECORD["late_output_error"],
            "output": str(OUTPUT), "complete_outputs": sum(r["complete"] for r in CREATED.values()),
            "actual_forward_attempts": RECORD["actual_forward_attempts"],
            "actual_forward_returns": RECORD["actual_forward_returns"],
            "constructor_returns": RECORD["model_load_returns"],
            "reference_complete": RECORD["science"].get("complete") is True,
            "Rust_or_Cell_executed": False, "qualification13_executed": False,
            "production_adopted": False, "io_after_all_output_readbacks": dict(IO),
            "cleanup_errors": list(CLEANUP),
            "final_free_observation": RECORD["free_observations"][-1] if RECORD["free_observations"] else None,
            "elapsed_seconds": time.monotonic() - STARTED}
        print(json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
