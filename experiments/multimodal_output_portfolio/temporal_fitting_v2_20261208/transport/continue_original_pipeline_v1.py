"""Continue only unstarted steps 001..272 after original step 000 is retained.

Imports the exact reviewed driver and transport without modifying either.
The only provider-schema change is the separately reviewed payload binding in
recover_original_step000_v1. The original step 000 is never executed here.
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import traceback

READER_PIN = "fc0f32581ab75109cc4da91f1466ee260e51bb2630a518b544344fdbc2282687"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-sha256", required=True)
    parser.add_argument("--reconciliation-sha256", required=True)
    args = parser.parse_args()
    if sha(__file__) != args.self_sha256:
        raise ValueError("Continuation helper changed")
    reader_path = Path(__file__).resolve().with_name("recover_original_step000_v1.py")
    if sha(reader_path) != READER_PIN:
        raise ValueError("Reviewed schema/recovery helper changed")
    spec = importlib.util.spec_from_file_location("temporal_reviewed_receipt_recovery", reader_path)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    driver, plan, owned = reader.load_original()
    transport, root, require = driver.transport, reader.ROOT, reader.require
    reconciliation_path = root / "original-step000-retention-recovery-v1/RECONCILED.json"
    reconciliation = transport.pinned(reconciliation_path, args.reconciliation_sha256)
    require(reconciliation["schema"] == "hepta.temporal-v2.original-step000-reconciliation.v1"
            and reconciliation["pipeline_sha256"] == reader.PLAN_PIN
            and reconciliation["source_sha256"] == transport.SOURCE
            and reconciliation["helper_sha256"] == READER_PIN
            and reconciliation["original_job_id"] == reader.JOB_ID
            and reconciliation["scientific_status"] == "complete"
            and reconciliation["original_step000_reexecuted"] is False
            and reconciliation["new_scientific_requests"] == reconciliation["new_optimizer_steps"] == 0
            and reconciliation["runtime_released"] is False,
            "Original step 000 has not been completely reconciled")
    step0 = root / "step-000"
    first = transport.pinned(step0 / "VERIFIED.json", reconciliation["verified_sha256"])
    envelope0 = transport.pinned(step0 / "artifacts/NDU_RESULT.json", reconciliation["envelope_sha256"])
    require(first["scientific_status"] == "complete" and first["step_index"] == 0
            and first["source_sha256"] == transport.SOURCE and first["protocol_sha256"] == transport.PROTOCOL
            and first["archive_sha256"] == reconciliation["archive_sha256"] == sha(step0 / "complete.tar.gz")
            and first["scientific_result_sha256"] == reconciliation["scientific_result_sha256"]
            and first["envelope_sha256"] == reconciliation["envelope_sha256"]
            and envelope0["scientific_success"] is True and envelope0["fully_retained_success"] is True,
            "Verified original prefix changed")
    require(not any((root / f"step-{index:03d}").exists() for index in range(1, 273)),
            "An unreviewed later step may already have started; inspect only")
    old_owner = json.loads((root / "OWNER_CLAIM/CLAIM.json").read_bytes())
    require(not Path("/proc", str(old_owner["pid"])).exists(), "Original driver process still exists")
    directory = root / "continued-original-pipeline-v1"
    if not reader.claim(driver, directory, args.self_sha256, "continue_only_steps_001_through_272"):
        return 75
    transport.write(directory / "ADMISSION.json", {"schema": "hepta.temporal-v2.continuation-admission.v1",
        "original_plan_sha256": reader.PLAN_PIN, "original_driver_sha256": reader.PINS["serial_driver_v1.py"],
        "unchanged_transport_sha256": reader.PINS["cloud_transport_v1.py"], "new_continuation_sha256": args.self_sha256,
        "reviewed_receipt_reader_sha256": READER_PIN, "reconciliation_sha256": args.reconciliation_sha256,
        "first_new_step": 1, "last_step": 272, "original_step000_reexecuted": False,
        "source_sha256": transport.SOURCE, "pipeline_identity_unchanged": plan["pipeline_identity"],
        "original_owner_and_failed_evidence_retained": True, "owned_runtime": owned})
    payload, library = (root / "BUNDLE.tar.xz").read_bytes(), (root / "cloud_transport_v1.py").read_bytes()
    results, envelopes, capacity = [first], [envelope0], None
    provision = owned["provision_key"]
    index = 1
    try:
        for index in range(1, 273):
            step = plan["steps"][index]
            if index == 7:
                capacity = driver.capacity_admission(root, plan)
            step_root = root / f"step-{index:03d}"
            step_root.mkdir()
            config = driver.base_config(plan, index)
            previous = results[-1]
            config["previous"] = {"envelope_sha256": previous["envelope_sha256"],
                "result_sha256": previous["scientific_result_sha256"], "archive_sha256": previous["archive_sha256"],
                "independent_readback_sha256": transport.sha(root / f"step-{index-1:03d}" / "VERIFIED.json")}
            config["expected_environment"] = results[0]["actual_environment"]
            if index == 6:
                config["qualification_blocks"] = [{"envelope_sha256": r["envelope_sha256"]} for r in results]
            if index > 6:
                config["qualified"] = {"envelope_sha256": results[6]["envelope_sha256"], "result_sha256": results[6]["scientific_result_sha256"]}
            if step["role"] == "train":
                config["capacity_admission"] = capacity
                if step["start"] == 0:
                    config["ancestor"] = {"envelope_sha256": results[2 + step["ancestor_index"]]["envelope_sha256"]}
                else:
                    p = results[step["predecessor_index"]]
                    config["predecessor"] = {"envelope_sha256": p["envelope_sha256"], "result_sha256": p["scientific_result_sha256"]}
            if index == 47:
                config["training_blocks"] = [{"envelope_sha256": r["envelope_sha256"]} for r in results[7:47]]
            if index > 47:
                config["registry"] = {"envelope_sha256": results[47]["envelope_sha256"], "result_sha256": results[47]["scientific_result_sha256"]}
            if index == 272:
                config["evaluation_blocks"] = [{"envelope_sha256": r["envelope_sha256"]} for r in results[48:272]]
            transport.write(step_root / "CONFIG.json", config)
            entry = step_root / "entry.py"
            entry.write_text(driver.build_entry(config, payload, library))
            code_pin = transport.sha(entry)
            command = driver.account_prefix(provision) + ["submit", "--key", "456586-temporal-v2-7a3f-step-" + f"{index:03d}",
                      "--code-file", str(entry), "--wall-seconds", "600"]
            for name in transport.ARTIFACTS:
                command += ["--artifact", name]
            submitted = driver.call(step_root, "submit-once", command, 120)
            require(submitted["state"] == "queued" and submitted["submit_attempts"] == 0
                    and submitted["code_sha256"] == code_pin, "Fixed logical key is not a pristine queued task")
            job_id = submitted["job_id"]
            driver.call(step_root, "run-once", driver.account_prefix(provision) + ["run", "--job-id", job_id], 900)
            job = driver.read_only_call(step_root, "observe-original", driver.account_prefix(provision) + ["status", "--job-id", job_id], 180)
            reader.verify_provider(job, code_pin, owned)
            folder = driver.fetch_all(step_root, provision, job)
            envelope, verified = driver.verify_archive(step_root, config, folder, payload)
            envelopes.append(envelope)
            results.append(verified)
            transport.write(root / f"PROGRESS-{index:03d}.json", {"complete_tasks": len(results), "of": 273,
                "latest_step": step, "verified_sha256": transport.sha(step_root / "VERIFIED.json"),
                "scientific_success": True, "byte_retention_success": True, "same_owned_runtime": owned})
            print(json.dumps({"complete_tasks": len(results), "of": 273, "role": step["role"], "step_index": index,
                "archive_bytes": verified["archive_bytes"], "scientific_result_sha256": verified["scientific_result_sha256"]}), flush=True)
        require(len(results) == 273 and sum(e["step"]["role"] == "train" for e in envelopes) == 40
                and sum(e["step"]["role"] == "evaluate" for e in envelopes) == 224, "Pipeline incomplete")
        transport.write(root / "COMPLETE.json", {"schema": driver.PLAN_SCHEMA + ".complete",
            "pipeline_sha256": reader.PLAN_PIN, "verified_tasks": results, "counts": plan["exact_counts"],
            "formal_TEST_requests": 13440, "all_science_and_bytes_verified_before_release": True,
            "original_step000_reexecuted": False, "continuation_helper_sha256": args.self_sha256,
            "reconciliation_sha256": args.reconciliation_sha256})
        released = driver.call(root, "final-normal-collect-and-release", [driver.COMPUTE, "collect", "--request-id", driver.REQUEST], 600)
        transport.write(root / "FINAL_RELEASE_OBSERVATION.json", released)
        return 0
    except BaseException as error:
        transport.write(directory / "FAILED_OR_UNKNOWN.json", {"pipeline_sha256": reader.PLAN_PIN,
            "complete_tasks": len(results), "current_step_index": index, "original_provision_key": provision,
            "original_owned_runtime": owned, "exception": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc(), "scientific_reexecution_performed": False,
            "same_source_retry_allowed": False, "inspect_original_ID_only": True,
            "failed_or_unknown_task_not_reassigned": True})
        raise


if __name__ == "__main__":
    raise SystemExit(main())
