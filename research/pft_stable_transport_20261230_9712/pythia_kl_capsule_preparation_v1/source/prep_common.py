"""Shared bounded metadata/source handling for KL input preparation."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import time
import traceback

SOURCE_NAMES = ("prep_common.py", "prepare_capsule.py", "capsule_controls.py",
                "f32_exact.py", "npz_reader.py", "prepare_operator.py")
PREPARATION_PROTOCOL = {
    "schema": "pft.kl.preparation-protocol.v1", "capsule_npz_decodes": 4,
    "capsule_npy_decodes": 12, "target_count": 12, "protection_count": 32,
    "vocabulary": 50304, "hidden_dimension": 128, "edited_rows": [0, 2502, 4797],
    "gamma": "5001/5000", "maximum_exp_calls": 603649, "maximum_fsum_calls": 12,
    "capsule_binary_bytes": 26296, "capsule_metadata_cap_bytes": 196608,
    "new_control_groups": 8, "new_control_assertions": 48,
    "automatic_retry": False, "checkpoint_access": False, "model_or_forward": False,
}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(type(key) is str and key not in result, "JSON_DUPLICATE_KEY")
            result[key] = value
        return result
    def constant(value):
        raise ValueError("JSON_NONFINITE_CONSTANT")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def sha_form(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def pin_shape(pin):
    require(type(pin) is dict and set(pin) == {"path", "bytes", "sha256"}, "PIN_KEYS")
    require(type(pin["path"]) is str and Path(pin["path"]).is_absolute(), "ABSOLUTE_PIN_PATH")
    require(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 32 * 1024**2, "PIN_BYTES")
    require(sha_form(pin["sha256"]), "PIN_SHA")


def init_trace():
    return {"file_reads_attempted": 0, "file_reads_completed": 0,
            "file_bytes_returned": 0, "file_hashes_completed": 0,
            "outputs_attempted": 0, "outputs_completed": 0, "output_bytes_written": 0}


def read_pin(pin, trace, cap=32*1024**2):
    pin_shape(pin)
    trace["file_reads_attempted"] += 1
    path = Path(pin["path"])
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and not path.is_symlink(), "PIN_REGULAR_FILE")
    require(before.st_size == pin["bytes"] and before.st_size <= cap, "PIN_FILE_SIZE")
    chunks, total = [], 0
    with path.open("rb") as stream:
        while True:
            data = stream.read(min(1024**2, cap + 1 - total))
            trace["file_bytes_returned"] += len(data)
            total += len(data)
            require(total <= cap, "FILE_READ_CAP")
            if not data:
                break
            chunks.append(data)
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "FILE_CHANGED_DURING_READ")
    raw = b"".join(chunks)
    trace["file_hashes_completed"] += 1
    require(identity(raw) == {k: pin[k] for k in ("bytes", "sha256")}, "PIN_FILE_IDENTITY")
    trace["file_reads_completed"] += 1
    return raw


def bind_input(role, pin, expected, result, cap=32*1024**2):
    pin_shape(pin)
    require({k: pin[k] for k in ("bytes", "sha256")} == expected, "FIXED_INPUT_PIN_" + role)
    raw = read_pin(pin, result["trace"], cap)
    result["input_pins_verified"][role] = dict(pin)
    return raw


def read_json_pin(pin, trace):
    return strict_json(read_pin(pin, trace, 1024**2))


def write_bytes(path, raw, trace, cap=4*1024**2):
    require(type(raw) is bytes and len(raw) <= cap, "OUTPUT_BYTE_CAP")
    trace["outputs_attempted"] += 1
    with Path(path).open("xb") as stream:
        written = stream.write(raw)
        trace["output_bytes_written"] += written
        require(written == len(raw), "SHORT_OUTPUT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    trace["outputs_completed"] += 1
    return {"path": Path(path).name, **identity(raw)}


def write_json(path, value, trace, cap=1024**2):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False) + "\n").encode("utf-8")
    return write_bytes(path, raw, trace, cap)


def read_source_freeze(path, expected_sha, trace):
    path = Path(path)
    require(path.is_absolute() and sha_form(expected_sha), "FREEZE_LOCATOR")
    freeze = read_json_pin({"path": str(path), "bytes": path.stat().st_size,
                            "sha256": expected_sha}, trace)
    require(type(freeze) is dict and set(freeze) == {"schema", "status", "files", "protocol"}, "FREEZE_KEYS")
    require(freeze["schema"] == "pft.kl.preparation-source-freeze.v1" and
            freeze["status"] == "FROZEN_FOR_UNIQUE_QUALIFICATION_AND_PREPARATION", "FREEZE_SCHEMA")
    require(json.dumps(freeze["protocol"], sort_keys=True, allow_nan=False) ==
            json.dumps(PREPARATION_PROTOCOL, sort_keys=True), "FIXED_PREPARATION_PROTOCOL")
    require(type(freeze["files"]) is dict and set(freeze["files"]) == set(SOURCE_NAMES), "SOURCE_ROSTER")
    source_root = Path(__file__).resolve().parent
    records = {}
    for name in SOURCE_NAMES:
        record = freeze["files"][name]
        require(type(record) is dict and set(record) == {"bytes", "sha256"}, "SOURCE_PIN_KEYS")
        raw = read_pin({"path": str(source_root / name), **record}, trace, 1024**2)
        records[name] = identity(raw)
    return freeze, records


def verify_sources(freeze, trace):
    root = Path(__file__).resolve().parent
    return {name: identity(read_pin({"path": str(root / name), **freeze["files"][name]},
                                    trace, 1024**2)) for name in SOURCE_NAMES}


def install_guard(mode, state):
    forbidden = ("numpy", "torch", "transformers", "tokenizers", "safetensors") if mode == "capsule" else ()
    require(not any(name.split(".")[0] in forbidden for name in sys.modules), "FORBIDDEN_IMPORT_ALREADY_PRESENT")
    def audit(event, args):
        if event == "import" and args and str(args[0]).split(".")[0] in forbidden:
            state["forbidden_import_attempts"] += 1
            raise RuntimeError("FORBIDDEN_PREPARATION_IMPORT")
        if event.startswith("socket.") or event in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.fork"):
            state["network_or_process_attempts"] += 1
            raise RuntimeError("PREPARATION_OFFLINE_NO_SUBPROCESS")
        if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
            name = os.fsdecode(args[0]).lower()
            if name.endswith((".safetensors", ".pt", ".pth", ".ckpt")):
                state["checkpoint_open_attempts"] += 1
                raise RuntimeError("NO_CHECKPOINT_IN_PREPARATION")
    sys.addaudithook(audit)


def clock(clock_fn, errors, name):
    try:
        value = clock_fn()
        require(type(value) is float and math.isfinite(value), "CLOCK_VALUE")
        return value
    except Exception as error:
        errors.append({"point": name, "type": type(error).__name__})
        return None


def resource_record():
    import resource
    limits = {name: list(resource.getrlimit(getattr(resource, name))) for name in
              ("RLIMIT_AS", "RLIMIT_CPU", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_CORE")}
    caps = {"RLIMIT_AS": (512*1024**2, 512*1024**2), "RLIMIT_CPU": (50, 55),
            "RLIMIT_FSIZE": (4*1024**2, 4*1024**2), "RLIMIT_NOFILE": (64, 64),
            "RLIMIT_CORE": (0, 0)}
    require(all(0 <= x <= cap for key, pair in limits.items()
                for x, cap in zip(pair, caps[key])), "ACTUAL_RLIMIT_GATE")
    affinity = sorted(os.sched_getaffinity(0))
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    require(len(affinity) == 1 and nice >= 15, "ACTUAL_CPU_AFFINITY_NICE_GATE")
    return {"limits": limits, "affinity": affinity, "nice": nice,
            "address_space_is_not_rss_quota": True, "cgroup_quota_claimed": False}


def run_cli(perform, mode):
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    parser.add_argument("--request-sha256", required=True)
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    result = {"schema": "pft.kl.preparation-result.v1", "mode": mode, "status": "running",
              "completed": False, "trace": init_trace(), "cleanup_errors": [], "timing_errors": [],
              "guard": {"forbidden_import_attempts": 0, "network_or_process_attempts": 0,
                        "checkpoint_open_attempts": 0}, "input_pins_verified": {}, "control_pins_verified": {},
              "model_loads": 0, "forwards": 0,
              "receipt_write_scope": "final result write is accounted by outer supervisor, not this internal output trace"}
    start_wall = clock(time.perf_counter, result["timing_errors"], "wall_start")
    start_cpu = clock(time.process_time, result["timing_errors"], "cpu_start")
    freeze = request = None
    exit_code = 1
    try:
        require(mode == "capsule", "CAPSULE_ONLY_CLI")
        require(Path(sys.argv[0]).resolve() == Path(__file__).with_name("prepare_capsule.py").resolve(), "EXECUTING_ENTRY_PATH")
        result["actual_resources"] = resource_record()
        install_guard(mode, result["guard"])
        freeze, before = read_source_freeze(args.freeze, args.freeze_sha256, result["trace"])
        result["source_before"] = before
        result["control_pins_verified"]["freeze"] = {"path": str(Path(args.freeze)),
            "bytes": Path(args.freeze).stat().st_size, "sha256": args.freeze_sha256}
        request_path = Path(args.request)
        request = read_json_pin({"path": str(request_path), "bytes": request_path.stat().st_size,
                                 "sha256": args.request_sha256}, result["trace"])
        result["request_identity"] = {"bytes": request_path.stat().st_size, "sha256": args.request_sha256}
        result["control_pins_verified"]["request"] = {"path": str(request_path), **result["request_identity"]}
        require(request["source_freeze_sha256"] == args.freeze_sha256, "REQUEST_FREEZE_BINDING")
        result["outputs"] = perform(request, freeze["protocol"], out, result)
        result["completed"] = True
        result["status"] = "completed"
        exit_code = 0
    except Exception as error:
        result["status"] = "failed"
        result["exception"] = {"type": type(error).__name__, "message": str(error),
                               "traceback": traceback.format_exc()}
    finally:
        if freeze is not None:
            try:
                result["source_after"] = verify_sources(freeze, result["trace"])
                require(result["source_after"] == result["source_before"], "SOURCE_CHANGED")
            except Exception as error:
                result["cleanup_errors"].append({"phase": "source_after", "type": type(error).__name__,
                                                  "message": str(error)})
        try:
            for pin in tuple(result["input_pins_verified"].values()) + tuple(result["control_pins_verified"].values()):
                read_pin(pin, result["trace"])
            result["all_successfully_read_input_pins_after_matched"] = True
        except Exception as error:
            result["cleanup_errors"].append({"phase": "inputs_after", "type": type(error).__name__,
                                              "message": str(error)})
        for name, begin, fn in (("wall_seconds", start_wall, time.perf_counter),
                                ("cpu_seconds", start_cpu, time.process_time)):
            end = clock(fn, result["timing_errors"], name + "_end")
            value = None if begin is None or end is None else end - begin
            if value is not None and (not math.isfinite(value) or value < 0):
                result["timing_errors"].append({"point": name, "type": "InvalidInterval"})
                value = None
            result[name] = value
        if result["cleanup_errors"]:
            result["status"] = "failed"
            result["completed"] = False
            exit_code = 1
        write_json(out / "PREPARATION_RESULT.private.json", result, init_trace())
    print(json.dumps({"status": result["status"], "mode": mode, "completed": result["completed"]}, sort_keys=True))
    return exit_code
