"""Only six new schedule/cache groups in one bounded child; no old-suite replay."""
import argparse
from pathlib import Path
import resource
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import hcsn_io as io
from bounded_process import run_once
from run_contract import read_freeze, protocol_contract, qualification_contract, QUAL_PROFILE

ARTIFACT_CAP = 25165824

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    begin, cpu = time.perf_counter(), time.process_time()
    receipt = {"schema": "hepta.hcsn.coalesced.qualification-operator.v2", "status": "started",
        "source_freeze_sha256": args.freeze_sha256, "source_unchanged": False,
        "qualification_dispatches_attempted": 0, "process": {}, "file_io": {},
        "errors": [], "artifacts": {}, "real_graph_calls": 0, "actual_runs": 0,
        "old_test_suite_runs": 0, "automatic_retries": 0}
    created, freeze, controls = False, None, None
    try:
        args.out.mkdir(parents=False, exist_ok=False); created = True
        freeze, freeze_identity = read_freeze(BASE, args.freeze, args.freeze_sha256, receipt["file_io"])
        receipt["source_freeze"] = freeze_identity
        before, cached, errors = io.scan(BASE, freeze["files"], receipt["file_io"], "source_before",
                                        cache=("PROTOCOL_V2.json",))
        receipt.update(source_before=before, source_before_errors=errors)
        io.need(not errors and len(before) == len(freeze["files"]), "complete unchanged source before")
        protocol_contract(io.parse_json(cached["PROTOCOL_V2.json"]))
        receipt["qualification_dispatches_attempted"] += 1
        run_once([sys.executable, "-I", "-B", str(BASE / "test_cache_qualification.py"),
            "--out", str(args.out.resolve()), "--source-freeze-sha256", args.freeze_sha256],
            BASE, args.out, QUAL_PROFILE, receipt["process"])
    except BaseException as error:
        receipt["errors"].append({"stage": "qualification", "error_type": type(error).__name__,
                                   "error": str(error)})
    finally:
        if freeze is not None:
            after, unused, errors = io.scan(BASE, freeze["files"], receipt["file_io"], "source_after")
            receipt.update(source_after=after, source_after_errors=errors)
            for name, error in errors.items():
                receipt["errors"].append({"stage": "source_after", "name": name, **error})
            try:
                raw = io.read_bound(BASE, "SOURCE_FREEZE_V2.json", receipt["source_freeze"],
                                    receipt["file_io"], "source_freeze_after")
                receipt["source_freeze_after"] = io.identity(raw)
            except BaseException as error:
                receipt["errors"].append({"stage": "freeze_after", "error_type": type(error).__name__,
                                           "error": str(error)})
            receipt["source_unchanged"] = bool(not errors and
                receipt.get("source_before") == after and
                receipt.get("source_freeze") == receipt.get("source_freeze_after"))
        if created:
            remaining, progress = ARTIFACT_CAP, {}
            receipt["artifact_io"] = progress
            for name in ("CACHE_CONTROLS.json", "CHILD_STDOUT.txt", "CHILD_STDERR.txt"):
                before_bytes = progress.get("instrumented_read_bytes", 0)
                try:
                    io.need(remaining > 0, "no artifact read budget remains")
                    raw = io.read_raw(args.out / name, min(io.FILE_CAP, remaining-1), progress, name)
                    receipt["artifacts"][name] = io.identity(raw)
                    if name == "CACHE_CONTROLS.json":
                        controls = io.parse_json(raw)
                except BaseException as error:
                    receipt["errors"].append({"stage": "artifact", "name": name,
                                               "error_type": type(error).__name__, "error": str(error)})
                finally:
                    remaining -= progress.get("instrumented_read_bytes", 0) - before_bytes
            receipt["artifact_bytes_read"] = progress.get("instrumented_read_bytes", 0)
        if type(controls) is dict:
            receipt["control_summary"] = {name: controls.get(name) for name in
                ("attempted", "passed", "core_run_attempts", "stub_oracle_calls",
                 "logical_cache_requests_attempted", "cache_instances_created", "old_suite_runs",
                 "real_graph_calls", "real_numeric_library_imported")}
        receipt["status"] = "passed"
        try:
            io.need(created and receipt["qualification_dispatches_attempted"] == 1 and
                    controls is not None, "one complete declared qualification attempt")
            qualification_contract(controls, receipt, args.freeze_sha256)
        except BaseException as error:
            receipt["status"] = "failed"
            receipt["errors"].append({"stage": "final_gate", "error_type": type(error).__name__,
                                       "error": str(error)})
        receipt["operator_cost_before_receipt_write"] = {
            "self_cpu_seconds": time.process_time()-cpu, "wall_seconds": time.perf_counter()-begin,
            "self_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "scope": "separate parent cost; complete owned-child cost is in process"}
        try:
            io.need(created, "no fresh owned output; stdout fallback only")
            provisional = io.pretty(receipt)
            io.need(len(provisional) + receipt.get("artifact_bytes_read", 0) <= ARTIFACT_CAP,
                    "combined collected-artifact and receipt budget")
            io.write_json(args.out, "CACHE_OPERATOR_RECEIPT.json", receipt)
        except BaseException as error:
            receipt.update(status="failed", receipt_write_error={"error_type": type(error).__name__,
                                                               "error": str(error)})
        print(io.canonical(receipt).decode(), flush=True)
    return 0 if receipt["status"] == "passed" else 1

if __name__ == "__main__":
    raise SystemExit(main())

