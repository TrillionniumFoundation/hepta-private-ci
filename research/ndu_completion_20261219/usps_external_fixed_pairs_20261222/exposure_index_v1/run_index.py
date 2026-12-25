"""One bounded byte-only index invocation; no subprocess, networking, model or noise."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-usps-train-external-candidate-source-282018167c22-v1/exposure_index_v1")
OUTPUT = ROOT / "index_run_v1"
PYTHON = Path("/usr/bin/python3.14")
PYTHON_PIN = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
OLD = Path("/home/qian-qi/.cache/ndu-e96-robust-first-feasible-runtime-282018167c22-v2/frozen_v1/source")
ORDER = (("exact_cost", OLD / "exact_cost.py"),
         ("bounded_npz", OLD / "bounded_npz.py"), ("baseline_io", OLD / "baseline_io.py"),
         ("exposure_sources", ROOT / "exposure_sources.py"),
         ("exposure_npz", ROOT / "exposure_npz.py"),
         ("known_usps_test", ROOT / "known_usps_test.py"),
         ("exposure_index", ROOT / "exposure_index.py"))
NAMES = ("exposure_npz.py", "exposure_sources.py", "known_usps_test.py",
         "exposure_index.py", "SOURCE_ORIGINS.json", "CORE_CONTRACT_ZH.md",
         "SOURCE_AVAILABILITY_ADDENDUM.json", "BATCH_A_MANIFEST.json", "run_index.py")
FIELDS = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")
START = time.monotonic()
IO = {"read_attempts": 0, "read_returns": 0, "read_bytes": 0,
      "write_attempts": 0, "write_returns": 0, "write_bytes": 0, "cleanup_errors": []}
READ_CAP, OUTPUT_CAP, FAILURE_RESERVE = 24 << 20, 8 << 20, 1 << 16


def need(ok, label):
    if not ok:
        raise ValueError(label)


def checkpoint(final=False):
    need(time.monotonic() - START <= (280 if final else 240), "index_final_deadline" if final else "index_work_deadline")


def failure(error):
    return {"type": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc()}


def close(fd, label):
    if fd is None:
        return None
    try:
        os.close(fd)
    except BaseException as error:
        IO["cleanup_errors"].append({"stage": label, "type": type(error).__name__, "message": str(error)})
        return error
    return None


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, expected=None, cap=1 << 16, final=False):
    checkpoint(final)
    path = Path(path)
    need(path.is_absolute() and type(cap) is int and 0 < cap <= OUTPUT_CAP,
         "absolute_bounded_byte_input")
    need(IO["read_attempts"] < 96 and IO["read_bytes"] + cap + 1 <= READ_CAP,
         "bootstrap_read_reservation")
    IO["read_attempts"] += 1
    fd = primary = None
    pieces, total = [], 0
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
             "single_regular_bounded_input")
        while True:
            checkpoint(final)
            block = os.read(fd, min(1 << 16, cap + 1 - total))
            total += len(block)
            IO["read_bytes"] += len(block)
            need(total <= cap and IO["read_bytes"] <= READ_CAP, "actual_read_byte_cap")
            if not block:
                break
            pieces.append(block)
        after = os.fstat(fd)
        need(all(getattr(before, name) == getattr(after, name) for name in FIELDS)
             and total == before.st_size, "stable_complete_input")
        raw = b"".join(pieces)
        if expected is not None:
            need(type(expected) is dict and set(expected) == {"bytes", "sha256"}
                 and pin(raw) == expected, "fixed_input_byte_identity")
        IO["read_returns"] += 1
        return raw
    except BaseException as error:
        primary = error
        raise
    finally:
        error = close(fd, "input:" + str(path))
        if primary is None and error is not None:
            raise error


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def write(name, value, *, emergency=False):
    if not emergency:
        checkpoint(True)
    need(type(name) is str and "/" not in name and name.endswith(".json"), "one_owned_JSON_name")
    raw = encode(value)
    need(len(raw) <= (FAILURE_RESERVE if emergency else OUTPUT_CAP - FAILURE_RESERVE)
         and IO["write_bytes"] + len(raw) <= (OUTPUT_CAP if emergency else OUTPUT_CAP - FAILURE_RESERVE),
         "all_output_bytes_including_failure")
    need(IO["write_attempts"] < 5, "bounded_create_only_output_count")
    IO["write_attempts"] += 1
    fd = primary = None
    try:
        fd = os.open(OUTPUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            need(type(count) is int and count > 0, "complete_write_progress")
            IO["write_bytes"] += count
            view = view[count:]
        os.fsync(fd)
        IO["write_returns"] += 1
    except BaseException as error:
        primary = error
        raise
    finally:
        error = close(fd, "output:" + name)
        if primary is None and error is not None:
            raise error
    if not emergency:
        need(read(OUTPUT / name, pin(raw), len(raw), True) == raw, "whole_output_readback")
    return pin(raw)


def load_module(name, path, raw):
    need(name not in sys.modules, "no_preloaded_candidate_module")
    spec = importlib.util.spec_from_file_location(name, str(path))
    need(spec is not None, "fixed_module_spec")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    need(Path(module.__file__) == path, "module_uses_verified_source")
    return module


def run():
    work, source_bytes, source_pins = {}, {}, {}
    primary, final_error, outputs, book = None, None, {}, None
    output_created = False
    result = {"schema": "ndu.known-exposure-index.actual-result.v1", "complete": False,
              "first_error": None, "errors": [], "work": work, "source_before_equal": False,
              "source_after_equal": False, "full_H_exit0_and_final_stdout_required": True,
              "model_calls": 0, "new_noise_draws": 0, "new_AD_calls": 0,
              "module_load_attempted": 0, "module_load_returned": 0}
    try:
        need(len(sys.argv) == 4, "exact_freeze_digest_locations_path_and_digest")
        freeze_sha, locations_path, locations_sha = sys.argv[1:]
        need(all(len(v) == 64 and all(c in "0123456789abcdef" for c in v)
                 for v in (freeze_sha, locations_sha)), "canonical_SHA256_arguments")
        need(sys.executable == str(PYTHON) and sys.flags.isolated == 1
             and sys.flags.no_site == 1 and sys.dont_write_bytecode is True,
             "fixed_isolated_stdlib_python")
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        output_created = True
        read(PYTHON, PYTHON_PIN, PYTHON_PIN["bytes"])
        frozen_raw = read(ROOT / "SOURCE_FREEZE.json")
        need(pin(frozen_raw)["sha256"] == freeze_sha, "actual_frozen_source_digest")
        frozen = json.loads(frozen_raw)
        expected_paths = {str(ROOT / name) for name in NAMES} | {str(path) for _, path in ORDER[:3]}
        need(frozen["schema"] == "ndu.known-exposure-index.source-freeze.v1"
             and frozen["source_root"] == str(ROOT) and set(frozen["files"]) == expected_paths
             and frozen["python"] == PYTHON_PIN, "exact_entry_and_complete_source_set")
        source_pins = frozen["files"]
        for path in sorted(source_pins):
            source_bytes[path] = read(path, source_pins[path], 1 << 16)
        need(source_bytes[str(ROOT / "run_index.py")] == read(Path(__file__), source_pins[str(ROOT / "run_index.py")]),
             "running_entry_entire_source_identity")
        locations_raw = read(Path(locations_path))
        need(pin(locations_raw)["sha256"] == locations_sha, "actual_locations_digest")
        locations = json.loads(locations_raw)
        need(type(locations) is dict and set(locations) == {"schema", "paths"}
             and locations["schema"] == "ndu.known-exposure-source-locations.v1",
             "exact_source_locations_schema")
        result["locations_identity"] = {"path": locations_path, **pin(locations_raw)}
        result["source_freeze_identity"] = pin(frozen_raw)
        result["source_before_equal"] = True
        modules = {}
        for name, path in ORDER:
            checkpoint()
            result["module_load_attempted"] += 1
            modules[name] = load_module(name, path, source_bytes[str(path)])
            result["module_load_returned"] += 1
        reads_type = modules["exposure_npz"].ExposureReads
        book = reads_type(checkpoint, modules["exposure_sources"].IO_CAPS)
        index, records = modules["exposure_index"].build_index(locations["paths"], book, checkpoint, work)
        for path in sorted(source_pins):
            need(read(path, source_pins[path]) == source_bytes[path], "entire_source_unchanged")
        need(read(ROOT / "SOURCE_FREEZE.json", pin(frozen_raw)) == frozen_raw
             and read(Path(locations_path), pin(locations_raw)) == locations_raw,
             "freeze_and_locations_unchanged")
        read(PYTHON, PYTHON_PIN, PYTHON_PIN["bytes"])
        result["source_after_equal"] = True
        checkpoint()
        outputs["KNOWN_EXPOSURE_INDEX.json"] = write("KNOWN_EXPOSURE_INDEX.json", index)
        outputs["EXPOSURE_ROWS.json"] = write("EXPOSURE_ROWS.json", records)
        result["complete"] = True
    except BaseException as error:
        primary = error
        result["first_error"] = failure(error)
    result.update(work=work, source_files=source_pins, output_files=dict(outputs),
                  bootstrap_IO=dict(IO), elapsed_before_result_seconds=time.monotonic() - START)
    if book is not None:
        result["data_IO"] = book.report()
    try:
        if not output_created:
            raise ValueError("no_owned_output_created; refusal_has_stdout_only")
        if primary is None:
            checkpoint(True)
        outputs["RESULT.json"] = write("RESULT.json", result)
        manifest = {"schema": "ndu.known-exposure-index.output-manifest.v1", "files": dict(outputs)}
        outputs["OUTPUT_MANIFEST.json"] = write("OUTPUT_MANIFEST.json", manifest)
        paths = sorted(OUTPUT.iterdir())
        need({p.name for p in paths} == set(outputs) and len(paths) <= 4
             and sum(p.stat().st_size for p in paths) == sum(p["bytes"] for p in outputs.values())
             and IO["write_bytes"] == sum(p["bytes"] for p in outputs.values())
             and IO["write_bytes"] <= OUTPUT_CAP - FAILURE_RESERVE
             and not IO["cleanup_errors"], "final_entire_output_inventory_and_cost")
        checkpoint(True)
    except BaseException as error:
        final_error = failure(error)
        if primary is None:
            primary = error
            result["first_error"] = final_error
        result["errors"].append(final_error)
        if output_created:
            try:
                write("FINAL_FAILURE.json", {"schema": result["schema"], "complete": False,
                    "first_error": result["first_error"], "errors": result["errors"],
                    "work": work, "bootstrap_IO": IO, "elapsed_seconds": time.monotonic() - START},
                    emergency=True)
            except BaseException as save_error:
                result["errors"].append({"stage": "failure_save", "type": type(save_error).__name__,
                                         "message": str(save_error)})
    message = {"complete": primary is None and result["complete"], "first_error": result["first_error"],
               "final_error": final_error, "outputs": outputs, "bootstrap_IO": IO,
               "data_IO": None if book is None else book.report(),
               "partial_work_on_failure": None if primary is None else work,
               "elapsed_seconds": time.monotonic() - START, "output_root": str(OUTPUT)}
    print(json.dumps(message, sort_keys=True, separators=(",", ":")), flush=True)
    if primary is None:
        checkpoint(True)
    return 0 if primary is None and result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(run())
