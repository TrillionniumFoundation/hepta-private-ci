"""Single-pass synthetic qualification of the frozen HAR data layer."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import argparse
import json
import os
import platform
import resource
import time
import traceback

from har_archive import put_json, sha_bytes
from har_numeric import require
from prepare_har import check_sources
from har_qualification_cases import CASES

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--execution-go", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    os.umask(0o077)
    require(sys.flags.optimize == 0 and sys.flags.isolated == 1, "isolated nonoptimized Python")
    go = json.loads(args.execution_go.read_bytes())
    require(go["schema"] == "hepta.learn.har-qualification.go.v1" and go["status"] == "GO", "qualification GO")
    require(go["public_data_reads"] == 0 and go["model_calls"] == 0, "synthetic-only GO")
    require(go["case_names"] == [name for name, _ in CASES], "exact twelve-case plan")
    require(str(args.output.resolve()) == go["output"], "fixed output directory")
    check_sources(args.source_manifest, go["source_manifest_sha256"])
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    put_json(output / "BEGIN.json", {"argv": sys.argv, "go": go,
             "python": sys.version, "platform": platform.platform(),
             "python_executable_sha256": sha_bytes(Path(sys.executable).resolve().read_bytes())})
    records = []
    failure = None
    with (output / "CASES.jsonl").open("xb") as ledger:
        for index, (name, call) in enumerate(CASES):
            entry = {"ordinal": index, "name": name, "state": "BEGIN"}
            ledger.write((json.dumps(entry, sort_keys=True) + "\n").encode())
            ledger.flush(); os.fsync(ledger.fileno())
            before, before_cpu = time.perf_counter_ns(), time.process_time_ns()
            try:
                root = output / ("case_" + str(index).zfill(2))
                root.mkdir(mode=0o700)
                evidence = call(root)
                result = {"ordinal": index, "name": name, "state": "PASS", "evidence": evidence}
            except BaseException:
                failure = traceback.format_exc()
                result = {"ordinal": index, "name": name, "state": "FAIL", "error": failure}
            result["wall_ns"] = time.perf_counter_ns() - before
            result["cpu_ns"] = time.process_time_ns() - before_cpu
            records.append(result)
            ledger.write((json.dumps(result, sort_keys=True, allow_nan=False) + "\n").encode())
            ledger.flush(); os.fsync(ledger.fileno())
            if failure is not None:
                break
    check_sources(args.source_manifest, go["source_manifest_sha256"])
    report = {"schema": "hepta.learn.har-qualification.result.v1",
              "status": "PASS_SYNTHETIC_ONLY" if failure is None else "FAIL",
              "planned_cases": len(CASES), "attempted_cases": len(records),
              "passed_cases": sum(r["state"] == "PASS" for r in records),
              "failed_cases": sum(r["state"] == "FAIL" for r in records),
              "not_run_cases": [name for name, _ in CASES[len(records):]],
              "results": records, "source_manifest_sha256": go["source_manifest_sha256"],
              "public_data_reads": 0, "training_runs": 0, "model_calls": 0,
              "native_calls": 0, "reader_forwards": 0, "automatic_retry": False,
              "wall_ns": time.perf_counter_ns() - started,
              "process_cpu_ns": time.process_time_ns() - cpu,
              "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}
    receipt = put_json(output / "QUALIFICATION_RESULT.json", report)
    print(json.dumps({"status": report["status"], "passed": report["passed_cases"],
                      "attempted": report["attempted_cases"], "result": receipt}, sort_keys=True))
    if failure is not None:
        raise RuntimeError("Synthetic HAR qualification failed; original artifacts retained")

if __name__ == "__main__":
    main()
