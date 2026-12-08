"""Read-only recovery of the already executed original temporal-v2 step 000.

The original driver failure and owner are immutable. This file corrects the
observed provider receipt schema: code is bound by the top-level job; the
cloud receipt binds the corresponding payload and the same three runtime IDs.
No execute, submit, run, allocate, or release command is issued here.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import time
import traceback

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/temporal-fitting-v2-colab-plan-recovery-v1")
PLAN_PIN = "8848c245c73360c1ad6ebe5a3389e5d137ab91dc98de5979a48f41fb7132d1aa"
CODE_PIN = "0a88938c68804187f38f7d01269cb87b03eba45e47632fa3f0e483443c7464e0"
JOB_ID = "e6ba56d6-6746-452b-bff1-6f43e5b5fe25"
PINS = {
    "serial_driver_v1.py": "83548cf833e47bcd45023f6769e1398994c777427ada8179d2a9853a3e35bde7",
    "cloud_transport_v1.py": "34db241823bad42dce08e68d33a88d61a8ed9952beeae52126771c29a8e70455",
    "FROZEN_PIPELINE.json": PLAN_PIN,
    "BUNDLE.tar.xz": "10ce55d090621614fde90c5691f90301fe92a188a4682b1292cb0486868bb073",
    "FAILED_OR_UNKNOWN.json": "d944b128b8f928e4528e7dc3261187a3c1e561930ff9f7f319bee2efd10827e3",
    "OWNED_RUNTIME.json": "e298ce725b380718cbdc43a9f61a9986ce99ba2466fe9b8e61a66bc50d997134",
    "step-000/compute-plan/STDOUT.json": "ea31bf7b9f1b677e9c1f15683ebbeccadefe1a8c4962b9048bd2d77addf0c194",
    "step-000/compute-execute-once/STDOUT.json": "3a5efa698f91d32e079c6f6ad8b361bd6fb6ca1448f63052773d30d3612afa93",
    "step-000/observe-original-attempt-0/STDOUT.json": "218ec1b7909b40312903732df486d3c80f17aa3a6d344e8bc74b4a502c0f41a9",
    "step-000/entry.py": CODE_PIN,
}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_provider(job, code_pin, owned):
    require(job["code_sha256"] == code_pin and type(job["submit_attempts"]) is int
            and job["submit_attempts"] == 1, "Provider code or execution-attempt binding changed")
    require(isinstance(job["payload_sha256"], str)
            and re.fullmatch("[a-f0-9]{64}", job["payload_sha256"]), "Invalid provider payload pin")
    for key in ("endpoint", "kernel_id", "session_id"):
        require(job[key] == owned[key], "Owned runtime identity changed")
    require(job["state"] in {"succeeded", "failed", "timed_out", "cancelled"}
            and job["cloud_execution_stopped"] is True,
            "Original job is not a proven terminal execution; inspect only")
    receipt = job["cloud_receipt"]
    require(receipt["job_id"] == job["job_id"]
            and receipt["payload_sha256"] == job["payload_sha256"]
            and receipt["state"] == job["state"] and receipt["cloud_execution_stopped"] is True
            and receipt["execution_started"] is True and receipt["cloud_process_group_alive"] is False,
            "Original cloud terminal receipt identity differs")
    for key in ("endpoint", "kernel_id", "session_id"):
        require(receipt[key] == job[key] == owned[key], "Cloud receipt owned identity changed")
    if job["state"] == "succeeded":
        require(type(receipt["exit_code"]) is int and receipt["exit_code"] == 0,
                "Succeeded provider receipt has a nonzero exit")


def load_original():
    for name, pin in PINS.items():
        path = ROOT / name
        require(path.is_file() and not path.is_symlink() and sha(path) == pin, "Original pinned evidence changed: " + name)
    spec = importlib.util.spec_from_file_location("temporal_original_driver", ROOT / "serial_driver_v1.py")
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    plan = json.loads((ROOT / "FROZEN_PIPELINE.json").read_bytes())
    require(plan["source_sha256"] == driver.transport.SOURCE and len(plan["steps"]) == 273,
            "Original scientific source or population changed")
    compare = dict(plan)
    compare.pop("pipeline_identity")
    require(driver.transport.identity(compare) == plan["pipeline_identity"], "Original plan identity changed")
    owned = json.loads((ROOT / "OWNED_RUNTIME.json").read_bytes())
    require(owned["request_id"] == driver.REQUEST and owned["account"] == driver.ACCOUNT
            and owned["account_identity_sha256"] == driver.ACCOUNT_IDENTITY
            and owned["initial_adapter_job_id"] == JOB_ID, "Original owned identity changed")
    status = json.loads((ROOT / "step-000/observe-original-attempt-0/STDOUT.json").read_bytes())
    require(status["job_id"] == JOB_ID, "Wrong original job")
    verify_provider(status, CODE_PIN, owned)
    driver.validate_plan(json.loads((ROOT / "step-000/compute-plan/STDOUT.json").read_bytes()), CODE_PIN)
    return driver, plan, owned


def claim(driver, directory, self_pin, role):
    try:
        directory.mkdir()
    except FileExistsError:
        return False
    driver.transport.sync_dir(directory.parent)
    driver.transport.write(directory / "CLAIM.json", {"role": role, "helper_sha256": self_pin,
        "pipeline_sha256": PLAN_PIN, "original_adapter_job_id": JOB_ID,
        "original_owner_never_removed": True, "pid": os.getpid(), "time": time.time(),
        "at_most_once_entry": True, "claim_never_removed": True})
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-sha256", required=True)
    args = parser.parse_args()
    require(sha(__file__) == args.self_sha256, "Recovery helper changed")
    driver, plan, owned = load_original()
    old_owner = json.loads((ROOT / "OWNER_CLAIM/CLAIM.json").read_bytes())
    require(not Path("/proc", str(old_owner["pid"])).exists(), "Original driver process still exists")
    require(not (ROOT / "step-001").exists(), "A later scientific step may already have started")
    directory = ROOT / "original-step000-retention-recovery-v1"
    if not claim(driver, directory, args.self_sha256, "original_step000_read_only_retention"):
        return 75
    try:
        job = driver.read_only_call(directory, "normal-status-original-job", driver.account_prefix(owned["provision_key"])
                                   + ["status", "--job-id", JOB_ID], 180)
        require(job["job_id"] == JOB_ID, "Normal status returned another job")
        verify_provider(job, CODE_PIN, owned)
        original = json.loads((ROOT / "step-000/observe-original-attempt-0/STDOUT.json").read_bytes())
        require(job["artifacts"] == original["artifacts"] and job["remote_dir"] == original["remote_dir"]
                and job["payload_sha256"] == original["payload_sha256"], "Original artifact population changed")
        step = ROOT / "step-000"
        artifacts = driver.fetch_all(step, owned["provision_key"], job)
        config = json.loads((step / "CONFIG.json").read_bytes())
        require(config == driver.base_config(plan, 0), "Original step configuration changed")
        envelope, verified = driver.verify_archive(step, config, artifacts, (ROOT / "BUNDLE.tar.xz").read_bytes())
        require(all(sha(ROOT / p) == pin for p, pin in PINS.items()), "Historical failure evidence changed")
        driver.transport.write(ROOT / "PROGRESS-000.json", {"complete_tasks": 1, "of": 273,
            "latest_step": plan["steps"][0], "verified_sha256": sha(step / "VERIFIED.json"),
            "scientific_success": True, "byte_retention_success": True, "same_owned_runtime": owned,
            "original_step000_reexecuted": False})
        result = {"schema": "hepta.temporal-v2.original-step000-reconciliation.v1", "source_sha256": driver.transport.SOURCE,
            "pipeline_sha256": PLAN_PIN, "original_job_id": JOB_ID, "original_status_sha256": PINS["step-000/observe-original-attempt-0/STDOUT.json"],
            "original_failure_sha256": PINS["FAILED_OR_UNKNOWN.json"], "helper_sha256": args.self_sha256,
            "verified_sha256": sha(step / "VERIFIED.json"), "envelope_sha256": verified["envelope_sha256"],
            "archive_sha256": verified["archive_sha256"], "scientific_result_sha256": verified["scientific_result_sha256"],
            "scientific_status": "complete", "original_step000_reexecuted": False,
            "new_scientific_requests": 0, "new_optimizer_steps": 0, "runtime_released": False}
        driver.transport.write(directory / "RECONCILED.json", result)
        print(json.dumps(result, sort_keys=True), flush=True)
        return 0
    except BaseException as error:
        driver.transport.write(directory / "FAILED_OR_UNKNOWN.json", {"exception": type(error).__name__,
            "message": str(error), "traceback": traceback.format_exc(), "original_job_id": JOB_ID,
            "scientific_reexecution": False, "runtime_released": False})
        raise


if __name__ == "__main__":
    raise SystemExit(main())
