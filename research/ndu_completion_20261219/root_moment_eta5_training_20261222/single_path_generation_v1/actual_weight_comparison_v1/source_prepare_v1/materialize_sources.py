"""Materialize only the frozen40 UTF8 sources; no candidate parse/import/execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1")
PREP = ROOT / "source_prepare_actual_comparison_v1"
SELF, BUNDLE = PREP / "materialize_sources.py", PREP / "SOURCE_BUNDLE.json"
TARGET, OUTPUT = ROOT / "actual_comparison_source_v1", ROOT / "source_prepare_actual_comparison_result_v1"
PYTHON = Path("/usr/bin/python3.14")
PYTHON_PIN = dict(bytes=7477160, sha256="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")
BUNDLE_PIN = dict(bytes=469756, sha256="25e86fbc78805f18611910959b38e38d22d6b4695953311b22be0386656a232b")
MAP_PIN = dict(bytes=15985, sha256="5a210e88248375145652031985f4178f2f24d9c641f5917f9be92bc530e5e306")
NAMES = ["law_full_metrics.py","capture_internal_law.py","saved_internal_law.py","saved_law_catalog.py","law_snapshot_decode.py","law_cases.py","law_format_cases.py","evaluate_saved_law.py","exact_law.py","positive_midpoint.py","INPUT_PLAN.json","CORE_SOURCE_MANIFEST.json","CORE_SOURCE_FREEZE.json","model.py","train.py","common.py","selected_metrics.py","training_shape.py","rescore_arrays.py","bootstrap.py","recovered_runtime.py","rescore_runtime.py","RUNTIME.json","EPOCH_BINDINGS.json","CURRENT_PROFILE_1.json","CURRENT_RUNTIME_ROOT_REVIEW.json","law_capture_study.py","law_run_checks.py","run_actual_paths.py","EXECUTION_PLAN.json","single_path_support.py","single_path_generate.py","single_path_cases.py","SINGLE_PATH_PLAN.json","path_comparison_reference.py","path_comparison_study.py","path_comparison_admission.py","FIXED_COMPARISON_PLAN.json","SOURCE_FREEZE.json","SOURCE_MANIFEST.json"]
IO = dict(opens=0, read_calls=0, reserved_bytes=0, returned_bytes=0, write_attempts=0, write_calls=0,
          write_reserved=0, write_returned=0, directory_syncs=0, reads=[], writes=[], cleanup_errors=[])
START = time.monotonic()
WORK, FINAL = START + 45, START + 55


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def stamp(s):
    return {n: getattr(s, n) for n in ("st_dev", "st_ino", "st_mode", "st_nlink",
            "st_uid", "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns")}


def close(fd, primary):
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as error:
            IO["cleanup_errors"].append(dict(type=type(error).__name__, message=str(error)))
            if primary is None:
                primary = error
    return primary


def read(path, expected):
    need(time.monotonic() < FINAL and path.is_absolute() and path.resolve(strict=True) == path,
         "fixed_canonical_file_and_deadline")
    row = dict(path=str(path), expected=expected, before=None, after=None, returned=None, error=None)
    IO["reads"].append(row)
    fd, primary, raw, chunks = None, None, None, []
    try:
        before = path.lstat(); row["before"] = stamp(before)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and type(expected["bytes"]) is int and 0 <= expected["bytes"] <= 8 << 20
             and before.st_size == expected["bytes"], "ordinary_single_link_exact_size")
        need(IO["opens"] < 88 and IO["reserved_bytes"] + expected["bytes"] + 1 <= 32 << 20,
             "whole_read_before_open_cap")
        IO["opens"] += 1; IO["reserved_bytes"] += expected["bytes"] + 1
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        need(stamp(os.fstat(fd)) == row["before"], "same_open_file")
        remaining = expected["bytes"] + 1
        while remaining:
            need(time.monotonic() < FINAL and IO["read_calls"] < 256, "bounded_read_request")
            IO["read_calls"] += 1
            block = os.read(fd, remaining)
            IO["returned_bytes"] += len(block)
            chunks.append(block); remaining -= len(block)
            if not block:
                break
        raw = b"".join(chunks); row["returned"] = pin(raw)
        row["after"] = stamp(path.lstat())
        need(row["before"] == row["after"] == stamp(os.fstat(fd))
             and row["returned"] == expected, "whole_stable_exact_file")
    except BaseException as error:
        primary = error; row["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
        if chunks:
            row["returned"] = pin(b"".join(chunks))
    primary = close(fd, primary)
    if primary is not None:
        raise primary
    return raw, dict(pin=row["returned"], metadata=row["after"])


def directory(path):
    need(path.resolve(strict=True) == path, "no_directory_symlink")
    s = path.lstat()
    need(stat.S_ISDIR(s.st_mode), "ordinary_directory")
    return stamp(s)


def sync_directory(path):
    need(path in (ROOT, TARGET, OUTPUT) and IO["directory_syncs"] < 8
         and time.monotonic() < FINAL, "bounded_directory_sync")
    before = directory(path)
    IO["directory_syncs"] += 1
    fd, primary = None, None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        need(stamp(os.fstat(fd)) == before, "same_sync_directory")
        os.fsync(fd)
    except BaseException as error:
        primary = error
    primary = close(fd, primary)
    if primary is not None:
        raise primary


def write(path, raw, report=False, emergency=False):
    need(path.parent == (OUTPUT if report else TARGET)
         and path.name in (("RESULT.json", "MANIFEST.json", "FINALIZATION_FAILED.json") if report else NAMES),
         "only_exact_fixed_destinations")
    need(not emergency or (report and path.name == "FINALIZATION_FAILED.json"), "emergency_report_only")
    file_cap = (512 << 10) if emergency else ((1 << 20) if report else 65536)
    total_cap = (2 << 20) if emergency else ((2 << 20) - (512 << 10))
    need(time.monotonic() < (FINAL if report else WORK) and len(raw) <= file_cap
         and IO["write_attempts"] < 43 and IO["write_reserved"] + len(raw) <= total_cap,
         "write_reservation_cap")
    directory(path.parent)
    IO["write_attempts"] += 1; IO["write_reserved"] += len(raw)
    row = dict(path=str(path), expected=pin(raw), returned=0, verified=False, error=None)
    IO["writes"].append(row)
    fd, primary = None, None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        need(stat.S_ISREG(os.fstat(fd).st_mode) and os.fstat(fd).st_nlink == 1, "new_ordinary_file")
        while row["returned"] < len(raw):
            need(time.monotonic() < (FINAL if report else WORK) and IO["write_calls"] < 128, "bounded_write_request")
            IO["write_calls"] += 1
            n = os.write(fd, raw[row["returned"]:])
            need(n > 0, "write_progress")
            row["returned"] += n; IO["write_returned"] += n
        os.fsync(fd)
    except BaseException as error:
        primary = error; row["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
    primary = close(fd, primary)
    if primary is not None:
        raise primary
    if emergency:
        row["readback"] = "not_attempted_emergency_write_only"
        return dict(expected=row["expected"], verified=False, metadata=None)
    back, observed = read(path, row["expected"])
    need(back == raw, "complete_created_bytes_readback")
    row["verified"] = True
    return observed


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--source-bytes", required=True, type=int)
    parser.add_argument("--source-sha256", required=True)
    args = parser.parse_args()
    need(Path(__file__) == SELF and sys.executable == str(PYTHON)
         and sys.version_info[:2] == (3, 14) and __debug__
         and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
         "fixed_stdlib_interpreter_entry")
    need(0 < args.source_bytes <= 65536 and len(args.source_sha256) == 64
         and all(c in "0123456789abcdef" for c in args.source_sha256), "fixed_source_pin_argument")
    directory(ROOT); directory(PREP)
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    record = dict(schema="hepta.single-path.actual-comparison-materialization-result.v1", passed=False,
        target=str(TARGET), bundle=BUNDLE_PIN, original_map=MAP_PIN, first_error=None,
        final_errors=[], input_before={}, input_after={}, target_created=False,
        attempts=[], files_before={}, files_after={}, inventory=[], source_executed=False,
        model_calls=0, candidate_imports=0, candidate_parses=0, target_directory_after=None)
    inputs = [(SELF, dict(bytes=args.source_bytes, sha256=args.source_sha256)),
              (BUNDLE, BUNDLE_PIN), (PYTHON, PYTHON_PIN)]
    payloads = []
    try:
        raw_inputs = {}
        for path, expected in inputs:
            raw, observed = read(path, expected)
            raw_inputs[path.name] = raw
            record["input_before"][str(path)] = observed
        bundle = json.loads(raw_inputs[BUNDLE.name])
        need(bundle["schema"] == "hepta.single-path.actual-comparison-fixed-source-bundle.v1"
             and bundle["target"] == str(TARGET) and bundle["total_files"] == 40
             and bundle["total_bytes"] == 421739, "fixed_bundle")
        need(pin(bundle["map"]["text"].encode("utf-8")) == MAP_PIN, "original_map_complete_bytes")
        mapping = json.loads(bundle["map"]["text"])
        need(mapping["schema"] == "hepta.single-path.actual-comparison-materialization.v1"
             and mapping["source_root"] == str(TARGET)
             and mapping["count"] == 40 and mapping["total_bytes"] == 421739
             and len(mapping["files"]) == len(bundle["files"]) == 40, "fixed_original_map")
        for item, row in zip(bundle["files"], mapping["files"]):
            name = item["relative"]
            need(name in NAMES and "/" not in name and "\\" not in name and name not in (".", "..")
                 and name == row["name"] and row["mode"] == "create_only"
                 and {k: item[k] for k in ("bytes", "sha256", "blob_sha")}
                     == {k: row[k] for k in ("bytes", "sha256", "blob_sha")}
                 and row["destination"] == str(TARGET / name), "exact_original_member_projection")
            raw = item["text"].encode("utf-8")
            need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "UTF8_payload_pin")
            payloads.append((name, raw))
        need([n for n, _ in payloads] == NAMES and sum(len(v) for _, v in payloads) == 421739,
             "all40_ordered_original_texts")
        need(time.monotonic() < WORK, "before_materialization_deadline")
        TARGET.mkdir(mode=0o700, exist_ok=False)
        record["target_created"] = True
        for name, raw in payloads:
            need(time.monotonic() < WORK, "materialization_work_deadline")
            record["attempts"].append(name)
            record["files_before"][name] = write(TARGET / name, raw)
        sync_directory(TARGET); sync_directory(ROOT)
        record["target_directory_after"] = directory(TARGET)
    except BaseException:
        record["first_error"] = traceback.format_exc()
    def final(function):
        try:
            function()
        except BaseException:
            record["final_errors"].append(traceback.format_exc())
    if record["target_created"]:
        def inventory():
            with os.scandir(TARGET) as entries:
                for entry in entries:
                    need(len(record["inventory"]) < 40, "bounded_target_inventory")
                    record["inventory"].append(entry.name)
                    s = entry.stat(follow_symlinks=False)
                    need(entry.name in NAMES and stat.S_ISREG(s.st_mode) and s.st_nlink == 1,
                         "inventory_only_frozen_ordinary_members")
            need(sorted(record["inventory"]) == sorted(NAMES), "complete40_inventory")
        final(inventory)
        for name, raw in payloads:
            if name in record["files_before"]:
                final(lambda n=name, r=raw: record["files_after"].__setitem__(n, read(TARGET / n, pin(r))[1]))
        final(lambda: need(record["target_directory_after"] == directory(TARGET), "stable_final_directory"))
    for path, expected in inputs:
        final(lambda p=path, e=expected: record["input_after"].__setitem__(str(p), read(p, e)[1]))
    record["passed"] = (record["first_error"] is None and not record["final_errors"]
        and len(record["files_before"]) == 40 and record["files_before"] == record["files_after"]
        and record["input_before"] == record["input_after"] and not IO["cleanup_errors"])
    record["IO_before_RESULT"] = json.loads(json.dumps(IO))
    record["wall_before_RESULT"] = time.monotonic() - START
    if time.monotonic() >= FINAL:
        record["passed"] = False; record["final_errors"].append("final_deadline")
    try:
        raw = (json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode()
        write(OUTPUT / "RESULT.json", raw, True)
        manifest = (json.dumps({"RESULT.json": pin(raw)}, sort_keys=True) + "\n").encode()
        need(len(manifest) <= 256, "fixed_manifest_size")
        write(OUTPUT / "MANIFEST.json", manifest, True)
        sync_directory(OUTPUT); sync_directory(ROOT)
        need(time.monotonic() < FINAL, "post_output_deadline")
        print(json.dumps(dict(passed=record["passed"], files=len(record["files_after"]),
              bytes=sum(r["pin"]["bytes"] for r in record["files_after"].values()),
              RESULT=pin(raw), MANIFEST=pin(manifest), reads=IO["opens"],
              read_bytes=IO["returned_bytes"], write_bytes=IO["write_returned"])), flush=True)
        need(time.monotonic() < FINAL, "post_stdout_deadline")
        return 0 if record["passed"] else 1
    except BaseException:
        failure = dict(first_error=record["first_error"], final_errors=record["final_errors"],
            late_error=traceback.format_exc(), files=record["files_after"],
            IO_before_FAILURE=json.loads(json.dumps(IO)),
            failure_file_verified=False, failure_file_readback="not_attempted_emergency_write_only")
        try:
            write(OUTPUT / "FINALIZATION_FAILED.json",
                  (json.dumps(failure, sort_keys=True, allow_nan=False) + "\n").encode(), True, True)
            sync_directory(OUTPUT); sync_directory(ROOT)
        except BaseException:
            failure["failure_output_error"] = traceback.format_exc()
        failure["terminal_io"] = {k: v for k, v in IO.items() if type(v) is int}
        failure["terminal_cleanup_errors"] = IO["cleanup_errors"]
        print(json.dumps(failure, allow_nan=False), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
