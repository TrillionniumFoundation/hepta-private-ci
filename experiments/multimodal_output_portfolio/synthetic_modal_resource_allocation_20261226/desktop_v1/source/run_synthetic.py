"""Single synthetic qualification child. No dataset arguments and no retries."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
import traceback

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
from synthetic_files import write_bytes, write_json, file_manifest, verify_source, digest


def main():
    started = time.monotonic()
    started_cpu = time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--publication", required=True)
    parser.add_argument("--publication-sha256", required=True)
    args = parser.parse_args()
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "INTENT.json", {"argv": sys.argv, "source": str(SOURCE),
        "output": str(root), "commit": args.commit, "source_manifest": args.source_manifest,
        "role": "synthetic_two_context_qualification", "retry": 0})
    meter = store = None
    result = None
    errors = []
    complete = False

    def failed(stage, error):
        errors.append({"stage": stage, "type": type(error).__name__,
                       "message": str(error), "traceback": traceback.format_exc()})
        try:
            write_json(root / ("FAILURE_" + str(len(errors)) + ".json"), errors[-1])
        except BaseException as retention:
            errors.append({"stage": "failure_marker", "type": type(retention).__name__,
                           "message": str(retention)})

    try:
        if re.fullmatch("[0-9a-f]{40}", args.commit) is None:
            raise ValueError("actual published commit required")
        manifest = verify_source(SOURCE, args.source_manifest)
        publication_path = Path(args.publication)
        if digest(publication_path) != args.publication_sha256:
            raise ValueError("actual publication bytes")
        publication = json.loads(publication_path.read_bytes())
        if (publication.get("schema") != "ndu.synthetic-allocation.publication.v1"
                or publication.get("commit") != args.commit
                or publication.get("source_manifest_sha256") != args.source_manifest
                or publication.get("source_full_readback_passed") is not True
                or publication.get("authorize_once") != "synthetic_two_context_qualification"):
            raise ValueError("root publication/role gate")
        from synthetic_identity import environment, check_limits
        actual_limits = check_limits()
        before = environment(SOURCE)
        write_json(root / "ENVIRONMENT.before.json", before)
        write_json(root / "ADMISSION.json", {
            "source_manifest": args.source_manifest, "commit": args.commit,
            "publication_sha256": args.publication_sha256, "limits": actual_limits,
            "target_source": "manufactured literal fixture only",
            "physical_model_calls_authorized": 0, "bank_reads_authorized": 0})
        from n4_retention import Store
        from n4_meter import Meter
        from n4_return_pack import compact, scan_log, FILE
        from synthetic_instrument import Observe
        from synthetic_study import run
        from synthetic_success import verify
        remaining = 45.0 - (time.monotonic() - started)
        if remaining <= 0:
            raise TimeoutError("cooperative budget exhausted before study")
        store = Store(root / "retained", seconds=remaining, raw_cap=64 << 20)
        meter = Meter(store)
        binding = {"source_manifest": args.source_manifest, "commit": args.commit,
                   "output": str(root), "fixture": "two_contexts_A_B_v1"}
        def study_call(actual_binding):
            if actual_binding != binding:
                raise ValueError("study input binding")
            return run(meter, root)
        with Observe(meter):
            result = meter.call("study", study_call, binding)
        gate = verify(meter, result)
        if time.monotonic() - started > 45.0:
            raise TimeoutError("cooperative completion boundary after retained returns")
        if any(name in sys.modules for name in (
            "qvi_batch", "natural400_core", "natural400_heads", "natural400_bank",
            "natural400_adjoint", "ndu_weighted_driver")):
            raise AssertionError("unrequested physical/model/target module imported")
        result = {**result, "status": "PASSED", "success_gate": gate}
        write_bytes(root / "RESULT.json", compact(result))
        complete = True
    except BaseException as error:
        failed("study_or_admission", error)

    if meter is not None:
        try:
            meter.finish()
        except BaseException as error:
            failed("meter_finish", error)
    if store is not None:
        try:
            store.close()
        except BaseException as error:
            failed("store_close", error)
        try:
            from n4_return_pack import scan_log, FILE
            index = scan_log(store.root / FILE)
            readback = {"bytes": index["bytes"], "sha256": digest(store.root / FILE),
                        "frame_count": index["frame_count"],
                        "capture_count": len(index["captures"]),
                        "event_count": len(index["events"]),
                        "last_frame_sha256": index["last_frame_sha256"],
                        "content_records": len(index["records"])}
            write_json(root / "FRAME_READBACK.json", readback)
            if complete and (readback["frame_count"] != 1978 or
                    readback["capture_count"] != 1337 or readback["event_count"] != 641):
                raise AssertionError("fixed complete frame/capture/event counts")
        except BaseException as error:
            failed("original_frame_readback", error)
    try:
        if "environment" in locals():
            write_json(root / "ENVIRONMENT.after.json", environment(SOURCE))
    except BaseException as error:
        failed("environment_after", error)
    if meter is not None:
        try:
            write_json(root / "COUNTERS.json", meter.record())
        except BaseException as error:
            failed("counter_file", error)
    status = 0 if complete and not errors else 1
    try:
        print(json.dumps({"schema": "ndu.synthetic.child-terminal.v1",
                          "complete_scientific_return": complete,
                          "errors": len(errors), "status_before_final_metadata": status,
                          "output": str(root)}, sort_keys=True), flush=True)
    except BaseException as error:
        status = 1
        failed("stdout", error)
    process = {"schema": "ndu.synthetic.child-process.v1",
               "status": "PASSED" if status == 0 else "FAILED",
               "complete_scientific_return": complete, "errors": errors,
               "exit_code": status, "elapsed_entry_seconds": time.monotonic() - started,
               "elapsed_process_cpu_seconds": time.process_time() - started_cpu,
               "actual_exit_required": True,
               "scope": "real normal-h/outer exit0 and full archive are additional success gates"}
    try:
        write_json(root / "PROCESS.json", process)
    except BaseException as error:
        status = 1
        failed("process_file", error)
    try:
        manifest = file_manifest(root, ("FILE_MANIFEST.json",))
        write_json(root / "FILE_MANIFEST.json", manifest)
    except BaseException as error:
        status = 1
        failed("file_manifest", error)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
