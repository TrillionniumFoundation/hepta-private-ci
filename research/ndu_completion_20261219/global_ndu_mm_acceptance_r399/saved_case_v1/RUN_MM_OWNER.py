"""Finite, create-once owner for the saved-data MM comparison."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
KEY = "ndu-r399-mm-saved-case-282018-v1"
sys.dont_write_bytecode = True


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def encode(value):
    from fractions import Fraction
    if type(value) is Fraction:
        return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}
    if type(value) in (list, tuple):
        return [encode(x) for x in value]
    if type(value) is dict:
        return {str(k): encode(v) for k, v in value.items()}
    if value is None or type(value) in (bool, str, int, float):
        return value
    raise TypeError("unsupported retained type")


def write_new(path, value):
    data = (json.dumps(encode(value), sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    if len(data) > 1048576:
        raise ValueError("one MiB output cap")
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return pin(data)


def read_json(path, maximum):
    data = path.read_bytes()
    if len(data) > maximum:
        raise ValueError("fixed input byte cap")
    def unique(rows):
        out = {}
        for k, v in rows:
            if k in out:
                raise ValueError("duplicate JSON key")
            out[k] = v
        return out
    return json.loads(data, object_pairs_hook=unique,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))


def snapshot(manifest):
    result = {}
    for name, expected in manifest["files"].items():
        path = ROOT / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 1048576:
            raise ValueError("fixed regular input/source")
        result[name] = pin(path.read_bytes())
        if result[name] != expected:
            raise ValueError("source/input identity changed: " + name)
    return result


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def worker():
    limits()
    start = time.monotonic_ns()
    result = {"schema": "hepta.global-ndu.mm-saved-owner.v1", "operation_key": KEY,
              "status": "STARTED", "first_error": None, "secondary_errors": [],
              "candidate_imports_entered": [], "candidate_imports_returned": [],
              "task_entered": False, "task_returned": False, "saved_evaluation": {},
              "new_model_calls": 0, "optimizer_calls": 0, "provider_calls": 0,
              "policy_activation": False, "standard_library_closure_pinned": False}
    manifest = None
    try:
        manifest = read_json(ROOT / "SOURCE_FREEZE.json", 32768)
        result["freeze"] = pin((ROOT / "SOURCE_FREEZE.json").read_bytes())
        result["source_before"] = snapshot(manifest)
        result["interpreter_before"] = pin(Path(sys.executable).resolve().read_bytes())
        if result["interpreter_before"] != manifest["interpreter"]:
            raise ValueError("bound interpreter")
        result["runtime"] = {"version": sys.version, "pid": os.getpid(),
                             "limits": {str(k): resource.getrlimit(k) for k in (
                                 resource.RLIMIT_AS, resource.RLIMIT_CPU,
                                 resource.RLIMIT_FSIZE, resource.RLIMIT_NOFILE)}}
        data = {Path(name).name: read_json(ROOT / name, 1048576)
                for name in manifest["files"] if name.startswith("inputs/")}
        sys.path.insert(0, str(ROOT / "source"))
        modules = {}
        for name in ("joint_moment_state", "mm_acceptance", "mm_saved_evaluation"):
            result["candidate_imports_entered"].append(name)
            module = importlib.import_module(name)
            actual = pin(Path(module.__file__).read_bytes())
            if actual != manifest["files"]["source/" + name + ".py"]:
                raise ValueError("imported module identity")
            modules[name] = module
            result["candidate_imports_returned"].append(name)
        result["task_entered"] = True
        modules["mm_saved_evaluation"].evaluate(data, manifest, result["saved_evaluation"])
        result["task_returned"] = True
        result["status"] = "PASS"
    except BaseException as error:
        result["status"] = "FAIL"
        result["first_error"] = {"type": type(error).__name__, "message": str(error)[:2048],
                                 "traceback": traceback.format_exc()[-16384:]}
    finally:
        if manifest is not None:
            try:
                result["source_after"] = snapshot(manifest)
                result["interpreter_after"] = pin(Path(sys.executable).resolve().read_bytes())
                if result.get("interpreter_before") != result["interpreter_after"]:
                    raise ValueError("interpreter changed")
                result["freeze_after"] = pin((ROOT / "SOURCE_FREEZE.json").read_bytes())
                if result.get("freeze") != result["freeze_after"]:
                    raise ValueError("freeze changed")
            except BaseException as error:
                result["status"] = "FAIL"
                result["secondary_errors"].append({"type": type(error).__name__, "message": str(error)[:2048]})
        result["elapsed_ns"] = time.monotonic_ns() - start
        retained = write_new(ROOT / "actual_v1" / "RESULT.json", result)
        print(json.dumps({"status": result["status"], "result": retained,
                          "operation_key": KEY, "model_calls": 0}, sort_keys=True), flush=True)
    return 0 if result["status"] == "PASS" else 1


def parent():
    output = ROOT / "actual_v1"
    output.mkdir(exist_ok=False)
    started = time.monotonic_ns()
    request = {"schema": "hepta.global-ndu.mm-parent.v1", "operation_key": KEY,
               "argv": [sys.executable, "-I", "-S", str(ROOT / "RUN_MM_OWNER.py"), "--worker"],
               "timeout_seconds": 45, "automatic_retry": False}
    write_new(output / "START.json", request)
    result = {"status": "STARTED", "operation_key": KEY, "error": None}
    child = None
    try:
        with (output / "STDOUT.original").open("xb") as stdout, (output / "STDERR.original").open("xb") as stderr:
            child = subprocess.Popen(request["argv"], stdout=stdout, stderr=stderr,
                                     cwd=ROOT, stdin=subprocess.DEVNULL, start_new_session=True)
            result["pid"] = child.pid
            try:
                code = child.wait(timeout=45)
            except subprocess.TimeoutExpired:
                child.kill()
                code = child.wait(timeout=5)
                result["timed_out"] = True
            result["returncode"] = code
        for name in ("STDOUT.original", "STDERR.original"):
            result[name] = pin((output / name).read_bytes())
        if (output / "RESULT.json").is_file():
            result["result"] = pin((output / "RESULT.json").read_bytes())
        result["status"] = "COMPLETE" if code == 0 and not result.get("timed_out") else "FAILED"
    except BaseException as error:
        result["status"] = "FAILED"
        result["error"] = {"type": type(error).__name__, "message": str(error)[:2048],
                           "traceback": traceback.format_exc()[-16384:]}
        if child is not None and child.poll() is None:
            child.kill()
            child.wait(timeout=5)
    result["elapsed_ns"] = time.monotonic_ns() - started
    write_new(output / "PARENT_RESULT.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        raise SystemExit(worker())
    if sys.argv[1:]:
        raise SystemExit("unexpected arguments")
    raise SystemExit(parent())
