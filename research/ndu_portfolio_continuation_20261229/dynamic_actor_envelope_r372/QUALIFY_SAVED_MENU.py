"""Own one frozen saved-arithmetic qualification; never rerun original science."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types

MAX_FILE = 4 * 1024 * 1024
MAX_STDOUT = 16384
sys.dont_write_bytecode = True


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def error_record(error, phase):
    trace = traceback.format_exc()
    return {"phase": phase, "type": type(error).__name__,
            "message": str(error)[:2048], "traceback": trace[:8192],
            "traceback_truncated": len(trace) > 8192}


def read_regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_FILE:
        raise ValueError("ordinary single-link input within 4 MiB required")
    raw = path.read_bytes()
    if len(raw) != info.st_size:
        raise OSError("input changed during read")
    return raw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--saved-result", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--execute-frozen-saved-menu", action="store_true")
    args = parser.parse_args()
    root, output = Path(__file__).resolve().parent, Path(args.output).absolute()
    started = time.monotonic()
    record = {
        "schema": "ndu.dynamic-actor.saved-envelope.actual.v1",
        "computation_complete": False, "passed": False, "checks": [],
        "errors": [], "integrity_errors": [], "final_receipt_errors": [],
        "source_inputs": {}, "current_case": None, "selected_rows": [],
        "excluded_rows": [], "arithmetic_records": {}, "negative_rejections": [],
        "helper_calls": {}, "new_ndu_root_solves": 0, "new_model_calls": 0,
        "new_native_calls": 0, "new_training_calls": 0, "new_parameter_updates": 0,
        "upstream_normal_provider_qualification": False,
        "current_provider_receipt": "external receipt required; no provider claim here",
        "scope": "saved pointwise arithmetic, not whole-curve or physical-actor qualification",
    }
    tracked, output_created = {}, False

    def check(category, name, condition):
        record["checks"].append({"category": category, "name": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)

    def read(path, expected):
        key = str(path)
        tracked[key] = {"expected": expected, "before": None}
        raw = read_regular(path)
        actual = pin(raw)
        tracked[key]["before"] = actual
        check("identity", "input:" + path.name, all(actual[k] == v for k, v in expected.items()))
        return raw

    def instrument(module, prefix, names):
        for name in names:
            original = getattr(module, name)
            key = prefix + "." + name
            counter = record["helper_calls"][key] = {"started": 0, "completed": 0, "failed": 0}
            def make_wrapper(function, current):
                def wrapped(*a, **kw):
                    current["started"] += 1
                    try:
                        result = function(*a, **kw)
                    except BaseException:
                        current["failed"] += 1
                        raise
                    current["completed"] += 1
                    return result
                return wrapped
            setattr(module, name, make_wrapper(original, counter))

    try:
        check("identity", "explicit-frozen-entry", args.execute_frozen_saved_menu)
        check("identity", "isolated-python",
              sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize)
        output.mkdir(mode=0o700, exist_ok=False)
        output_created = True
        freeze_raw = read(root / "SOURCE_FREEZE.json", {"sha256": args.freeze_sha256})
        freeze = json.loads(freeze_raw)
        blobs = {}
        for name, expected in freeze["files"].items():
            if Path(name).name != name or name in (".", ".."):
                raise ValueError("flat frozen source name")
            blobs[name] = read(root / name, expected)
        menu = json.loads(blobs["MENU.json"])
        saved_raw = read(Path(args.saved_result).absolute(),
                         {k: menu["saved_result"][k] for k in ("bytes", "sha256")})
        saved = json.loads(saved_raw)
        check("identity", "saved-complete",
              saved["schema"] == menu["saved_result"]["schema"]
              and saved["complete"] and saved["passed"] and not saved["errors"])
        check("identity", "saved-declared-layout",
              len(saved["checks"]) == menu["saved_result"]["reported_checks"]
              and all(row["passed"] for row in saved["checks"])
              and len(saved["vjp_rows"]) == menu["saved_result"]["vjp_rows"]
              and len(saved["directional_rows"]) == menu["saved_result"]["directional_rows"])
        check("identity", "upstream-work-and-provenance",
              saved["provider_qualification"] is False and saved["new_ndu_root_solves"] == 0
              and saved["new_native_calls"] == 0 and saved["new_model_training_calls"] == 0)
        modules = {}
        for name in ("actor_envelope.py", "endpoint_residual.py", "menu_checks.py"):
            module = types.ModuleType("frozen_" + name[:-3])
            module.__file__ = str(root / name)
            exec(compile(blobs[name], str(root / name), "exec"), module.__dict__)
            modules[name] = module
        actor, endpoint = modules["actor_envelope.py"], modules["endpoint_residual.py"]
        instrument(actor, "actor", ["sqrt_enclosure", "law_envelope", "continue_envelope",
                                   "stop_envelope", "critic_credit_envelope", "partitioned_s23"])
        instrument(endpoint, "endpoint", ["outer_increment_lower", "endpoint_residual_gate"])
        modules["menu_checks.py"].run_checks(record, saved, menu, actor, endpoint, check)
        for category, field in [("saved_bound", "expected_saved_bound_comparisons"),
                                 ("arithmetic", "expected_arithmetic_comparisons"),
                                 ("negative", "expected_negative_rejections")]:
            count = sum(row["category"] == category for row in record["checks"])
            check("identity", "count:" + category, count == menu[field])
        square_roots = record["helper_calls"]["actor.sqrt_enclosure"]
        check("identity", "integer-sqrt-count",
              square_roots["started"] == square_roots["completed"]
              == menu["expected_integer_sqrt_enclosures"] and square_roots["failed"] == 0)
        record["computation_complete"] = True
    except BaseException as error:
        record["errors"].append(error_record(error, "main"))
    finally:
        for path, identity in tracked.items():
            try:
                after = pin(read_regular(Path(path)))
                identity["after"] = after
                if identity["before"] is None or after != identity["before"]:
                    record["integrity_errors"].append({"path": path, "error": "identity_not_preserved"})
            except BaseException as error:
                record["integrity_errors"].append({**error_record(error, "final_identity"), "path": path})
        record["source_inputs"] = tracked

    record["elapsed_seconds"] = time.monotonic() - started
    record["passed"] = (record["computation_complete"] and not record["errors"]
                        and not record["integrity_errors"] and all(row["passed"] for row in record["checks"]))
    sealed = None
    target = output / "RESULT.json"
    try:
        if not output_created:
            raise OSError("fresh output directory was not created")
        raw = (json.dumps(encode(record), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
        if len(raw) > MAX_FILE:
            raise ValueError("4 MiB final result cap; original failures remain in stdout summary")
        with target.open("xb") as stream:
            written = stream.write(raw)
            if written != len(raw):
                raise OSError("partial result write")
            stream.flush()
            os.fsync(stream.fileno())
        if read_regular(target) != raw:
            raise OSError("full final result readback mismatch")
        sealed = pin(raw)
    except BaseException as error:
        record["final_receipt_errors"].append(error_record(error, "final_receipt"))
    summary = {
        "passed": record["passed"] and sealed is not None, "result_file_sealed": sealed is not None,
        "result": sealed, "computation_complete": record["computation_complete"],
        "current_case": record["current_case"], "helper_calls": record["helper_calls"],
        "selected_rows": len(record["selected_rows"]), "excluded_rows": len(record["excluded_rows"]),
        "checks_by_category": {category: sum(row["category"] == category for row in record["checks"])
                              for category in ("identity", "saved_bound", "arithmetic", "negative")},
        "errors": record["errors"], "integrity_errors": record["integrity_errors"],
        "final_receipt_errors": record["final_receipt_errors"],
    }
    message = (json.dumps(encode(summary), ensure_ascii=False, sort_keys=True) + "\n").encode()
    if len(message) > MAX_STDOUT:
        summary["stdout_details_truncated"] = True
        for field in ("errors", "integrity_errors", "final_receipt_errors"):
            summary[field] = [{k: v for k, v in item.items() if k != "traceback"}
                              for item in summary[field]][:8]
        message = (json.dumps(encode(summary), ensure_ascii=True, sort_keys=True) + "\n").encode()
    if len(message) > MAX_STDOUT:
        def compact_error(item):
            compact = {}
            for key, limit in (("phase", 64), ("type", 128), ("message", 512)):
                value = str(item.get(key, "")).encode()
                compact[key] = value[:limit].decode(errors="ignore")
                compact[key + "_truncated"] = len(value) > limit
            return compact
        message = (json.dumps({"passed": False, "result": sealed, "stdout_details_truncated": True,
                               "original_main_failure": [compact_error(e) for e in record["errors"][:1]],
                               "final_failure": [compact_error(e) for e in record["final_receipt_errors"][:1]],
                               "integrity_failure_count": len(record["integrity_errors"])},
                              ensure_ascii=False) + "\n").encode()
    try:
        sys.stdout.buffer.write(message)
        sys.stdout.buffer.flush()
    except BaseException:
        return 2
    return 0 if record["passed"] and sealed is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
