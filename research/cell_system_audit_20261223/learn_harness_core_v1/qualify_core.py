"""One frozen artificial qualification; no retries, production imports or task data."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback

def require(value, message):
    if not value:
        raise ValueError(message)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def serial(value):
    if isinstance(value, Fraction):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(x) for x in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float_repr": repr(value)}
    return value

WRITTEN_BYTES = 0

def put(path, value):
    global WRITTEN_BYTES
    data = (json.dumps(serial(value), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(data) <= 4 * 1024 * 1024, "single artificial evidence limit")
    require(WRITTEN_BYTES + len(data) <= 16 * 1024 * 1024, "total artificial evidence limit before write")
    with path.open("xb") as fp:
        fp.write(data)
        fp.flush()
        os.fsync(fp.fileno())
    WRITTEN_BYTES += len(data)
    return {"path": path.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def main():
    start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--go", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    require(sys.flags.isolated == 1 and sys.flags.optimize == 0, "isolated nonoptimized Python")
    sys.dont_write_bytecode = True
    root = Path(__file__).resolve().parent
    manifest_path = root / "SOURCE_MANIFEST_V1.json"
    manifest = json.loads(manifest_path.read_bytes())
    go = json.loads(Path(args.go).read_bytes())
    require(go["schema"] == "hepta.learn.har.core-qualification-go.v1" and go["decision"] == "GO",
            "explicit artificial qualification GO")
    require(go["source_manifest_sha256"] == sha(manifest_path), "source freeze")
    require(go["planned_cases"] == 15 and go["uci_reads"] == go["model_calls"] == go["native_calls"] == 0,
            "fixed qualification scope")
    for row in manifest["files"]:
        path = root / row["path"]
        require(path.parent == root and path.stat().st_size == row["bytes"] and sha(path) == row["sha256"],
                "exact original source")
    dependency = root / "NUMPY_INSTALLED_LOCK_V1.json"
    require(sha(dependency) == go["numpy_lock_sha256"], "dependency lock identity")
    lock = json.loads(dependency.read_bytes())
    require(Path(sys.executable).resolve() == Path(lock["python_executable"]), "same interpreter")
    require(sha(Path(lock["python_executable"])) == lock["python_sha256"], "interpreter bytes")
    for row in lock["files"]:
        path = Path(row["path"])
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "NumPy installed bytes")
    output = Path(args.output)
    require(go["source_root"] == str(root) and go["output_root"] == str(output), "concrete approved paths")
    output.mkdir(exist_ok=False)
    put(output / "BEGIN.json", {
        "source_manifest_sha256": sha(manifest_path), "go_sha256": sha(Path(args.go)),
        "numpy_lock_sha256": sha(dependency), "planned_cases": 15,
        "task_data_reads": 0, "model_calls": 0, "native_calls": 0,
        "artificial_inputs_only": True, "automatic_retry": False,
    })
    sys.path.insert(0, str(root))
    passed, artifacts, error = 0, [], None
    try:
        import qualification_cases
        require(len(qualification_cases.CASES) == 15, "declared case count")
        for number, (name, fn) in enumerate(qualification_cases.CASES, 1):
            print(json.dumps({"event": "CASE_BEGIN", "number": number, "name": name}), flush=True)
            try:
                value = fn()
            except Exception as exc:
                error = {"number": number, "name": name, "error_type": type(exc).__name__,
                         "error": str(exc), "traceback": traceback.format_exc(),
                         "input_reproduction": "Original frozen qualification_cases.py constructors; no changed seeds or data"}
                artifacts.append(put(output / ("case_%02d_FAIL.json" % number), error))
                raise
            artifacts.append(put(output / ("case_%02d_%s.json" % (number, name)),
                                 {"status": "PASS", "name": name, "evidence": value}))
            passed += 1
            print(json.dumps({"event": "CASE_PASS", "number": number, "name": name}), flush=True)
    except Exception as exc:
        if error is None:
            error = {"error_type": type(exc).__name__, "error": str(exc), "traceback": traceback.format_exc()}
    for row in manifest["files"]:
        require(sha(root / row["path"]) == row["sha256"], "source unchanged after qualification")
    result = {
        "schema": "hepta.learn.har.core-qualification-result.v1",
        "status": "PASS" if passed == 15 and error is None else "FAIL",
        "planned_cases": 15, "passed": passed, "error": error, "artifacts": artifacts,
        "wall_ns_after_script_imports": time.monotonic_ns() - start_wall,
        "process_cpu_ns": time.process_time_ns() - start_cpu,
        "self_peak_rss_bytes_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "task_data_reads": 0, "real_reader_calls": 0, "native_calls": 0, "training_runs": 0,
        "source_manifest_sha256": sha(manifest_path), "numpy_lock_sha256": sha(dependency),
        "no_optimization_success_or_RSI_claim": True,
    }
    put(output / "RESULT.json", result)
    print(json.dumps({"status": result["status"], "passed": passed, "planned": 15}), flush=True)
    return 0 if result["status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
