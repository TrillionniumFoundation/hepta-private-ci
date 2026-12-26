#!/usr/bin/env python3
"""One frozen artificial cost-accounting qualification, with retained original outputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    require(__debug__ and sys.dont_write_bytecode, "require nonoptimized Python -B")
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--go", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    raw = args.manifest.read_bytes()
    manifest, go = json.loads(raw), json.loads(args.go.read_bytes())
    require(manifest["schema"] == "hepta.learn.study-ledger.cost-freeze.v1", "manifest schema")
    require(go["source_manifest_sha256"] == sha(raw) and go["stage"] == "artificial_cost_qualification",
            "exact source GO")
    require(go["new_model_calls"] == go["task_data_reads"] == go["new_native_calls"] == 0,
            "artificial-only boundary")
    require(args.output.parent.resolve() == root and args.output.name == "qualification-cost-v1",
            "isolated original output")
    require(not args.output.exists(), "no retry or output overwrite")
    require(Path(sys.executable).resolve() == Path(manifest["python"]["path"]),
            "interpreter path")
    require(sha(Path(sys.executable).resolve().read_bytes()) == manifest["python"]["sha256"],
            "interpreter changed")
    require(sys.version == manifest["python"]["version"], "interpreter version")
    expected_sources = {"ledger_schema.py", "cost_ledger.py", "qualification_cost_cases.py",
                        "qualify_cost.py", "COST_CONTRACT_V1_ZH.md", "QUALIFICATION_PLAN_V1.json"}
    require(set(manifest["files"]) == expected_sources, "source scope")
    def verify():
        for name, pin in manifest["files"].items():
            p = root / name
            require(p.is_file() and not p.is_symlink(), "regular source: " + name)
            data = p.read_bytes()
            require(len(data) == pin["bytes"] and sha(data) == pin["sha256"], "source changed: " + name)
    verify()
    plan = json.loads((root / "QUALIFICATION_PLAN_V1.json").read_bytes())
    require(len(plan["cases"]) == 31 and len(set(plan["cases"])) == 31, "31 unique frozen cases")
    require(manifest["cases"] == plan["cases"], "case roster binding")
    resource.setrlimit(resource.RLIMIT_FSIZE, (16*1024**2, 16*1024**2))
    args.output.mkdir()
    count = 0
    written = 0
    def write(name, value):
        nonlocal written
        data = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
        require(written + len(data) <= 32*1024**2, "qualification total output ceiling")
        path = args.output / name
        with path.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        descriptor = os.open(args.output, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        written += len(data)
    write("BEGIN.json", {
        "source_manifest_sha256": sha(raw), "go_sha256": sha(args.go.read_bytes()),
        "started_unix_ns": time.time_ns(), "expected_cases": plan["cases"],
        "scope": "artificial ledger records only; not measured task resources",
        "new_model_calls": 0, "task_data_reads": 0, "new_native_calls": 0,
    })
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    try:
        sys.path.insert(0, str(root))
        from qualification_cost_cases import execute
        def emit(name, value):
            nonlocal count
            require(count < 31 and name == plan["cases"][count], "case order")
            write(name + ".json", value)
            count += 1
        names = execute(emit)
        require(names == plan["cases"] and count == 31, "complete frozen roster")
        verify()
        result = {
            "status": "PASS_ARTIFICIAL_COST_QUALIFICATION_ONLY",
            "passed": count, "cases": names, "source_manifest_sha256": sha(raw),
            "wall_ns": time.monotonic_ns()-start, "cpu_ns": time.process_time_ns()-cpu,
            "runner_single_process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            "result_scope": "pure offline accounting, not real end-to-end telemetry qualification",
            "python": manifest["python"], "native_calls": 0, "reader_calls": 0,
            "official_data_reads": 0, "training_runs": 0,
            "stdlib_and_OS_transitive_closure_pinned": False,
            "bytes_retained_before_result": written,
        }
        write("RESULT.json", result)
        print(json.dumps(result, sort_keys=True))
    except BaseException as exc:
        write("FAILURE.json", {
            "error": repr(exc), "traceback": traceback.format_exc(), "case_outputs_retained": count,
            "wall_ns": time.monotonic_ns()-start, "cpu_ns": time.process_time_ns()-cpu,
            "automatic_retry": False, "native_calls": 0, "reader_calls": 0,
            "official_data_reads": 0,
        })
        raise

if __name__ == "__main__":
    main()
