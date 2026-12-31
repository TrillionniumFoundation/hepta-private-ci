"""Normal isolated CLI for the single approved handle-State projection instance."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import handle_actual_common as common
import handle_actual_contract as contract
import handle_actual_bindings as bindings
import handle_actual_documents as documents
import handle_actual_runtime as runtime
import handle_actual_operations as operations
import handle_actual_engine as engine
import handle_actual_freeze as freeze_gate


def active_paths():
    modules = (common, contract, bindings, documents, runtime, operations, engine, freeze_gate)
    return {str(Path(__file__).resolve())} | {str(Path(x.__file__).resolve()) for x in modules}


def public_view(result):
    answer = dict(result)
    answer["api_calls"] = []
    for row in result["api_calls"]:
        clean = {k: v for k, v in row.items() if k != "trace"}
        trace = row["trace"]
        clean["wrapper_work"] = trace.get("wrapper_work", {})
        clean["legacy_calls"] = [
            {k: v for k, v in item.items() if k in
             ("api", "status", "call_entered", "completed", "error_type", "error")}
            for item in trace.get("legacy_calls", [])]
        answer["api_calls"].append(clean)
    answer["full_API_trace_scope"] = "complete traces in HANDLE_AUDIT.private.json"
    return answer


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    os.umask(0o077)
    result = engine.initial_result()
    result["freeze_sha256"] = args.freeze_sha256
    start, cpu = time.monotonic(), time.process_time()
    freeze_record, created = None, False
    try:
        common.require(args.out.is_absolute(), "absolute exclusive output directory")
        args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
        created = True
        raw = common.read_bytes(args.freeze, common.FILE_CAP, result, "freeze_before")
        common.require(common.digest(raw) == args.freeze_sha256, "actual freeze identity")
        freeze_record = dict(path=str(args.freeze), **common.identity(raw))
        frozen = common.parse_document(raw, result, "freeze", "bootstrap")
        freeze_gate.validate_freeze(frozen)
        files = frozen["files"]
        common.require(active_paths() <= {x["path"] for x in files.values()},
                       "all active adapter sources are frozen")
        evidence = {}
        for key in freeze_gate.QUALIFICATION_KEYS:
            data = common.read_record(files[key], result, "new_evidence:" + key)
            evidence[key] = common.parse_document(data, result, key, "new_evidence")
        freeze_gate.validate_new_evidence(evidence, frozen)
        row = files["INPUT_BINDINGS_V1.json"]
        profile = common.parse_document(common.read_record(row, result, "input_profile"),
                                        result, "input_profile", "bootstrap")
        bindings.validate_profile(profile)
        extras = {"source:" + key: value for key, value in files.items()}
        extras["current_freeze"] = freeze_record
        engine.execute_profile(profile, extras, args.out, result)
    except BaseException as error:
        result.update(status="failed", error_type=type(error).__name__, error=str(error))
    finally:
        try:
            if freeze_record is not None:
                common.read_record(freeze_record, result, "freeze_after")
                result["freeze_unchanged"] = True
            else:
                result["freeze_unchanged"] = None
        except BaseException as error:
            result.update(status="failed", freeze_unchanged=False,
                          final_freeze_error_type=type(error).__name__, final_freeze_error=str(error))
        result["internal_cost"] = {
            "wall_seconds": time.monotonic() - start, "self_cpu_seconds": time.process_time() - cpu,
            "self_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "scope": "all work after CLI parsing through final binding scans; excludes startup and final audit/public/seal serialization; complete process cost is in outer operator"}
    if not created:
        print(json.dumps(public_view(result), sort_keys=True, allow_nan=False))
        return 1
    try:
        audit_raw = json.dumps(result, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
        audit = common.write_artifact(args.out, "HANDLE_AUDIT.private.json", audit_raw, result)
        public = public_view(result)
        public["private_audit_identity"] = {k: audit[k] for k in ("bytes", "sha256")}
        raw = json.dumps(public, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
        public_row = common.write_artifact(args.out, "HANDLE_PUBLIC_RESULTS.json", raw, result)
        seal = {"schema": "hepta.verified-handles.actual-seal.v1", "status": result["status"],
                "freeze_sha256": args.freeze_sha256,
                "files": [{k: row[k] for k in ("name", "bytes", "sha256")}
                          for row in result["artifacts"] if row["completed"]]}
        common.write_artifact(args.out, "HANDLE_SEAL.json",
            json.dumps(seal, sort_keys=True, indent=2).encode() + b"\n", result)
        print(json.dumps({"status": result["status"], "public": common.identity(raw)}))
    except BaseException as error:
        result.update(status="failed", output_error_type=type(error).__name__, output_error=str(error))
        print(json.dumps({"complete_public_receipt_fallback": public_view(result)},
                         sort_keys=True, allow_nan=False))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

