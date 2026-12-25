"""Materialize fixed64 sources:51 pinned v12 files and13 inline; no candidate execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13")
PREP = ROOT / "source_prepare_v1"
SELF, BUNDLE = PREP / "materialize_sources.py", PREP / "SOURCE_BUNDLE.json"
TARGET, OUTPUT = ROOT / "source_v1", ROOT / "source_prepare_result_v1"
OLD_SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v12/source_v1")
PYTHON = Path("/usr/bin/python3.14")
PYTHON_PIN = dict(bytes=7477160, sha256="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")
BUNDLE_PIN = {"bytes":302527,"sha256":"12219c608c25f7ab559de447ee76166d50420dcbfb1514e240996e4fa605dd34"}
MAP_PIN = {"bytes":43672,"sha256":"f697d40dc4cd941fa89a0fad27243dab8e15e152ff2ab201d806255e05fd6cd1"}
NAMES = ["AUDIO_LIB.patch","AUDIO_OVERLAY.json","audio_owner_driver_tests.rs","audio_owner_driver.rs","audio_owner_io.rs","audio_qualification.py","audio_text_artifact.rs","audio_text_completion_tests.rs","audio_text_completion.rs","audio_worker_lib.rs","borrow_escape_rejected.rs","borrow_mutation_rejected.rs","borrow_ok.rs","BUILD_AUTH.template.json","build_profile.py","byte_inputs.py","CACHE_LINK_PAIRS.json","CACHE_PLAN.json","cache_repair_epoch.py","cargo_disk.py","compile_resources.py","compiler_epoch.py","CONFIG_CLOSURE.json","DEPENDENCY_PLAN.json","event_write_rejected.rs","generation_execution.rs","HOST_RUNTIME_EPOCH.json","LOCK_GRAPH.json","memory_model_worker_tests.rs","memory_model_worker.rs","MEMORY_OVERLAY.json","model_worker_generation.rs","MODULES.json","ndu_profile_evaluator_tests.rs","ndu_profile_evaluator.rs","ndu_profile_owner_tests.rs","ndu_profile_owner.rs","ndu_profile_scoring.rs","observed_path_tests.rs","OBSERVED_PATH.patch","ORIGINAL_BUILD_AUTH.json","ORIGINAL_VALIDATION_PLAN.json","ORIGINAL_WRAPPER_PROTOCOL_ZH.md","owned_cache.py","owned_command.py","OWNER_REUSE.patch","prepare_cache.py","PROFILE_OVERLAY.json","PROTOCOL_ZH.md","run_stage.py","SOURCE_BINDINGS.json","SOURCE_FREEZE.json","SOURCE_SELECTION.json","TEST_ATTACH.patch","TOOL_PLAN.json","warm_state.py","worker_build.py","worker_cache_reuse.py","worker_checks.py","worker_disk.py","worker_inputs.py","worker_proc_observation.py","WRAPPER_BINDINGS.json","audio_text_completion_tests.split.rs"]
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
        need(IO["opens"] < 240 and IO["reserved_bytes"] + expected["bytes"] + 1 <= 32 << 20,
             "whole_read_before_open_cap")
        IO["opens"] += 1; IO["reserved_bytes"] += expected["bytes"] + 1
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        need(stamp(os.fstat(fd)) == row["before"], "same_open_file")
        remaining = expected["bytes"] + 1
        while remaining:
            need(time.monotonic() < FINAL and IO["read_calls"] < 512, "bounded_read_request")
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


def write(path, raw, report=False):
    need(path.parent == (OUTPUT if report else TARGET)
         and path.name in (("RESULT.json", "MANIFEST.json", "FINALIZATION_FAILED.json") if report else NAMES),
         "only_exact_fixed_destinations")
    need(time.monotonic() < (FINAL if report else WORK) and len(raw) <= 1 << 20
         and IO["write_attempts"] < 66 and IO["write_reserved"] + len(raw) <= 4 << 20,
         "write_reservation_cap")
    directory(path.parent)
    IO["write_attempts"] += 1; IO["write_reserved"] += len(raw)
    row = dict(path=str(path), expected=pin(raw), returned=0, verified=False, error=None)
    IO["writes"].append(row)
    fd, primary = None, None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                     0o600 if report else 0o644)
        need(stat.S_ISREG(os.fstat(fd).st_mode) and os.fstat(fd).st_nlink == 1, "new_ordinary_file")
        if not report:
            os.fchmod(fd, 0o644)
            need(stat.S_IMODE(os.fstat(fd).st_mode) == 0o644, "exact_map_source_mode")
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
    record = dict(schema="ndu.worker.v13.materialization-result.v1", passed=False,
        target=str(TARGET), bundle=BUNDLE_PIN, original_map=MAP_PIN, first_error=None,
        final_errors=[], input_before={}, input_after={}, target_created=False,
        attempts=[], files_before={}, files_after={}, inventory=[], source_executed=False,
        model_calls=0, candidate_imports=0, target_directory_after=None,
        reused_inputs=0, inline_inputs=0, validation_H_started=False)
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
        need(bundle["schema"] == "ndu.worker.v13.fixed-source-bundle.v1"
             and bundle["target"] == str(TARGET) and bundle["total_files"] == 64
             and bundle["total_bytes"] == 1981884
             and (bundle["readonly_files"], bundle["inline_files"]) == (51, 13)
             and (bundle["readonly_bytes"], bundle["inline_bytes"]) == (1759346, 222538),
             "fixed_bundle")
        need(pin(bundle["map"]["text"].encode("utf-8")) == MAP_PIN, "original_map_complete_bytes")
        mapping = json.loads(bundle["map"]["text"])
        need(mapping["target_root"] == str(TARGET) and mapping["create_only"] is True
             and mapping["no_links"] is True and mapping["mode"] == 0o644
             and mapping["file_count"] == 64 and mapping["total_bytes"] == 1981884
             and (mapping["reuse_file_count"], mapping["new_file_count"]) == (51, 13)
             and len(mapping["files"]) == len(bundle["files"]) == 64, "fixed_original_map")
        directory(OLD_SOURCE)
        for item, row in zip(bundle["files"], mapping["files"]):
            name = item["relative"]
            need(name in NAMES and "/" not in name and "\\" not in name and name not in (".", "..")
                 and {k: item[k] for k in ("relative", "bytes", "sha256", "blob_sha")}
                     == {k: row[k] for k in ("relative", "bytes", "sha256", "blob_sha")}
                 and row["destination"] == str(TARGET / name), "exact_original_member_projection")
            expected = {k: item[k] for k in ("bytes", "sha256")}
            if item["storage"] == "native_v12":
                origin = OLD_SOURCE / name
                need(row["source_kind"] == "unchanged_v12_payload"
                     and item["source"] == row["reuse_native_source"] == str(origin),
                     "exact_v12_readonly_origin")
                inputs.append((origin, expected))
                raw, observed = read(origin, expected)
                record["input_before"][str(origin)] = observed
                record["reused_inputs"] += 1
            else:
                need(item["storage"] == "inline_utf8" and row["source_kind"] == "new_immutable_blob",
                     "only_declared_new_inline_source")
                raw = item["text"].encode("utf-8")
                need(pin(raw) == expected, "UTF8_payload_pin")
                record["inline_inputs"] += 1
            payloads.append((name, raw))
        need([n for n, _ in payloads] == NAMES and sum(len(v) for _, v in payloads) == 1981884
             and record["reused_inputs"] == 51 and record["inline_inputs"] == 13,
             "all64_ordered_original_texts")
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
                    need(len(record["inventory"]) < 64, "bounded_target_inventory")
                    record["inventory"].append(entry.name)
                    s = entry.stat(follow_symlinks=False)
                    need(entry.name in NAMES and stat.S_ISREG(s.st_mode) and s.st_nlink == 1,
                         "inventory_only_frozen_ordinary_members")
            need(sorted(record["inventory"]) == sorted(NAMES), "complete64_inventory")
        final(inventory)
        for name, raw in payloads:
            if name in record["files_before"]:
                final(lambda n=name, r=raw: record["files_after"].__setitem__(n, read(TARGET / n, pin(r))[1]))
        final(lambda: need(record["target_directory_after"] == directory(TARGET), "stable_final_directory"))
    for path, expected in inputs:
        final(lambda p=path, e=expected: record["input_after"].__setitem__(str(p), read(p, e)[1]))
    record["passed"] = (record["first_error"] is None and not record["final_errors"]
        and len(record["files_before"]) == 64 and record["files_before"] == record["files_after"]
        and record["input_before"] == record["input_after"] and not IO["cleanup_errors"])
    record["IO_before_RESULT"] = json.loads(json.dumps(IO))
    record["wall_before_RESULT"] = time.monotonic() - START
    if time.monotonic() >= FINAL:
        record["passed"] = False; record["final_errors"].append("final_deadline")
    try:
        raw = (json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode()
        write(OUTPUT / "RESULT.json", raw, True)
        manifest = (json.dumps({"RESULT.json": pin(raw)}, sort_keys=True) + "\n").encode()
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
            late_error=traceback.format_exc(), files=record["files_after"], IO=IO)
        try:
            write(OUTPUT / "FINALIZATION_FAILED.json",
                  (json.dumps(failure, sort_keys=True, allow_nan=False) + "\n").encode(), True)
        except BaseException:
            failure["failure_output_error"] = traceback.format_exc()
        print(json.dumps(failure, allow_nan=False), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
