"""One saved-point exact audit; reuse the qualified single-child owner unchanged."""
import time
START_CPU, START_WALL = time.process_time(), time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import traceback
import types
from fractions import Fraction

MIB = 1 << 20
DATA_CAP, FINAL_RESERVE = 11 * MIB, MIB


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_bytes(path, cap, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if before.st_size > cap:
            raise ValueError("bounded whole file")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if identity(before) != identity(after) or len(raw) != before.st_size or len(raw) > cap:
        raise ValueError("file changed during whole read")
    if expected is not None and pin(raw) != expected:
        raise ValueError("whole-file identity mismatch")
    return raw


def rational_json(value):
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    raise TypeError("unexpected non-JSON result type: " + type(value).__name__)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False, default=rational_json) + "\n").encode()


def main():
    protocol_path, protocol_sha, inputs_path, output_path = sys.argv[1:]
    out = Path(output_path)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    result = {"schema": "hepta.saved-inner-primal.actual.v1", "status": "FAILED",
              "stage": "SOURCE_ADMISSION", "error": None, "component": None,
              "original_calculation_returned": False, "new_model_or_DP_calls": 0,
              "new_optimizer_calls": 0, "input_files": {}, "artifact_pins": {}}
    audit, source_bytes = {}, {}
    checkpoint = 0
    last_checkpoint_rows = -1

    def write(name, raw, final=False, replace=False):
        nonlocal checkpoint
        if Path(name).name != name or not isinstance(raw, bytes):
            raise ValueError("owned flat output only")
        current = list(out.iterdir())
        if any(not p.is_file() or p.is_symlink() for p in current):
            raise ValueError("unexpected owned writer/type")
        used = sum(p.stat().st_size for p in current)
        cap = DATA_CAP + FINAL_RESERVE if final else DATA_CAP
        if used + len(raw) > cap:
            raise ValueError("bounded total output including temporary copy")
        path = out / name
        if replace:
            checkpoint += 1
            target = out / ("PREFIX_TEMP_%04d.json" % checkpoint)
        else:
            target = path
        with target.open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        if replace:
            os.replace(target, path)
        fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return pin(raw)

    def prefix():
        record = {"schema": "hepta.saved-inner-primal.prefix.v1",
                  "stage": result["stage"], "input_files": result["input_files"],
                  "exact_audit": audit, "calculation_returned": result["original_calculation_returned"],
                  "self_cpu_seconds": time.process_time() - START_CPU,
                  "wall_seconds": time.monotonic() - START_WALL}
        write("PREFIX.json", canonical(record), replace=True)

    try:
        raw = read_bytes(protocol_path, MIB)
        if hashlib.sha256(raw).hexdigest() != protocol_sha:
            raise ValueError("actual protocol SHA")
        p = json.loads(raw)
        if p["schema"] != "hepta.saved-inner-primal.actual-protocol.v1" or p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
            raise ValueError("unfrozen actual entry")
        if (p["body_budget"] != {"cpu_seconds": 20, "wall_seconds": 45}
                or p["entry_cpu_rlimit"] != [25, 30]
                or p["minimum_free_bytes"] != 40 * MIB
                or p["maximum_scientific_output_bytes"] != DATA_CAP + FINAL_RESERVE):
            raise ValueError("fixed actual budget contract")
        if platform.python_implementation() != "CPython" or tuple(sys.version_info[:3]) != (3, 12, 14):
            raise ValueError("qualified actual Python family/version")
        if not sys.dont_write_bytecode or any(k == "numpy" or k.startswith("numpy.") for k in sys.modules):
            raise ValueError("fresh -B standard-library-only entry")
        free = os.statvfs(out)
        if free.f_bavail * free.f_frsize < p["minimum_free_bytes"]:
            raise ValueError("fixed disk reserve")
        resource.setrlimit(resource.RLIMIT_CPU, tuple(p["entry_cpu_rlimit"]))
        root = Path(protocol_path).parent
        for name, expected in p["source_files"].items():
            if Path(name).name != name:
                raise ValueError("flat immutable source closure")
            source_bytes[name] = read_bytes(root / name, MIB, expected)
        checker_raw = source_bytes["CHECKER_PROTOCOL.json"]
        if pin(checker_raw) != p["checker_protocol"]:
            raise ValueError("qualified pure checker contract")
        checker = json.loads(checker_raw)
        for name, expected in checker["source_files"].items():
            if name not in source_bytes or pin(source_bytes[name]) != expected:
                raise ValueError("complete unchanged pure-source closure")
        modules = {}
        for name in ("input_binding", "inner_primal"):
            if name in sys.modules:
                raise ValueError("foreign preloaded audit module")
            mod = types.ModuleType(name)
            mod.__file__ = str(root / (name + ".py"))
            exec(compile(source_bytes[name + ".py"], mod.__file__, "exec"), mod.__dict__)
            modules[name] = mod
        config_raw = read_bytes(inputs_path, 65536, p["input_manifest"])
        config = json.loads(config_raw)
        if set(config) != set(checker["input_files"]) or any(type(x) is not str for x in config.values()):
            raise ValueError("five original complete input paths")
        result["stage"] = "ORIGINAL_BYTE_ADMISSION"
        prefix()
        blobs = {}
        for name, expected in checker["input_files"].items():
            blobs[name] = read_bytes(config[name], 2 * MIB, expected)
            result["input_files"][name] = pin(blobs[name])
            prefix()
        admitted = modules["input_binding"].authenticate(blobs, checker)
        result["source_closure_authenticated"] = True
        result["original_inputs_authenticated"] = True
        result["stage"] = "EXACT_TWO_SYSTEM_AUDIT"

        def budget():
            nonlocal last_checkpoint_rows
            if time.process_time() - START_CPU > 20 or time.monotonic() - START_WALL > 45:
                raise TimeoutError("cooperative whole-child body budget")
            rows = audit.get("rows_completed", 0)
            if rows // 64 > last_checkpoint_rows // 64:
                prefix()
                last_checkpoint_rows = rows

        component = modules["inner_primal"].certify(
            admitted["matrix"], admitted["inner"], admitted["parent_q"],
            admitted["point"], admitted["rows"], budget=budget, audit=audit)
        result["original_calculation_returned"] = True
        private = component.pop("private")
        represented = private.pop("represented_Q_f64")
        if len(represented) != 147 * 8:
            raise ValueError("complete represented word count")
        result["artifact_pins"]["REPRESENTED_Q.f64"] = write("REPRESENTED_Q.f64", represented)
        result["artifact_pins"]["WITNESS.json"] = write("WITNESS.json", canonical(private))
        result["component"] = component
        result["stage"] = "PERSISTING_COMPLETE_CALCULATION"
        prefix()
        budget()
        result["stage"] = "COMPLETE"
        result["status"] = "COMPLETE"
    except BaseException as error:
        result["status"] = "FAILED"
        result["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
        try:
            prefix()
        except BaseException:
            result["failure_prefix_write_error"] = traceback.format_exc()
    result["work_prefix"] = {k: audit.get(k, 0) for k in
        ("rows_completed", "exact_products", "exact_product_attempts",
         "represented_additions_attempted", "represented_additions_completed")}
    result["runtime"] = {"python": sys.version, "implementation": platform.python_implementation(),
                         "numpy_imported": any(k == "numpy" or k.startswith("numpy.") for k in sys.modules)}
    result["body_cost_before_final_write"] = {
        "self_cpu_seconds": time.process_time() - START_CPU,
        "wall_seconds": time.monotonic() - START_WALL,
        "initial_time_import_and_final_persistence_excluded": True}
    result["scope"] = {"source_numeric_conditions_requalified": False,
                       "actual_model_serialized_or_loaded": False,
                       "actual_actions_or_values_evaluated": False,
                       "point_modified_scaled_or_repaired": False,
                       "global_feasibility_or_infeasibility_claim": False}
    write("RESULT.json", canonical(result), final=True)
    print(json.dumps({"status": result["status"], "stage": result["stage"],
                      "work_prefix": result["work_prefix"]}, sort_keys=True))
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
