"""Prepare one same-request recovery after a proven pre-allocation plan refusal.

No provider command or scientific process is invoked. The original owner claim
and complete failure evidence remain in place. Reviewed driver, transport,
logical request, source, protocol and all 273 tasks are unchanged.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil

BASE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9")
OLD = BASE / "temporal-fitting-v2-colab-v1"
NEW = BASE / "temporal-fitting-v2-colab-plan-recovery-v1"
INSPECT = BASE / "temporal-v2-original-request-not-found-v1.json"
READINESS = BASE / "temporal-v2-current-readiness-v1.json"
REQUEST = "ndu-portfolio-456586-temporal-v2-colab-v1"
PINS = {
    "OWNER_CLAIM/CLAIM.json": "cdf757cb6f3223382c7e91a2e72bb896899a0b0676441ff1cb87494fd3ac8754",
    "FAILED_OR_UNKNOWN.json": "91216aefd1ca7310574d5eef824bb9d8f9c931e8ea10d917fe4631562e02fd45",
    "step-000/compute-plan/CALL_RECEIPT.json": "4f59d5fae252476136b827ec3ea8afd76620f62ac7ed1077366f3fa54314f9b7",
    "step-000/compute-plan/STDOUT.json": "3b4e255a9b8a93037c1b597718f54f161093c04020eb03eb13b767daf3d23165",
    "serial_driver_v1.py": "83548cf833e47bcd45023f6769e1398994c777427ada8179d2a9853a3e35bde7",
    "cloud_transport_v1.py": "34db241823bad42dce08e68d33a88d61a8ed9952beeae52126771c29a8e70455",
    "FROZEN_PIPELINE.json": "8848c245c73360c1ad6ebe5a3389e5d137ab91dc98de5979a48f41fb7132d1aa",
    "BUNDLE.tar.xz": "10ce55d090621614fde90c5691f90301fe92a188a4682b1292cb0486868bb073",
    "PREPARATION.json": "0c42e11b2c759c071e1d1e58e47b63d2b914dc3b7612333edadd03df90479661",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    for name, pin in PINS.items():
        path = OLD / name
        require(path.is_file() and not path.is_symlink() and sha(path) == pin, "Pinned previous evidence changed")
    failure = json.loads((OLD / "FAILED_OR_UNKNOWN.json").read_bytes())
    require(failure["complete_tasks"] == failure["current_step_index"] == 0
            and failure["original_provision_key"] is None and failure["original_owned_runtime"] is None
            and failure["message"] == "Normal CLI returned nonzero: compute-plan", "Failure is not the fixed pre-allocation refusal")
    call = json.loads((OLD / "step-000/compute-plan/CALL_RECEIPT.json").read_bytes())
    value = json.loads((OLD / "step-000/compute-plan/STDOUT.json").read_bytes())
    require(call["returncode"] == 2 and call["command"][1] == "plan"
            and call["command"][call["command"].index("--request-id") + 1] == REQUEST
            and value["ok"] is False and value["error"]["code"] == "NO_READY_ACCOUNT", "Original normal plan did not refuse before execute")
    require(not (OLD / "OWNED_RUNTIME.json").exists()
            and not (OLD / "step-000/compute-execute-once").exists()
            and not (OLD / "step-001").exists(), "Original pipeline may have submitted or advanced")
    require(sha(INSPECT) == "264af0fb324c85e3521b5cbd7c150deab501567db7a3393d982fbba0809cd0fd"
            and json.loads(INSPECT.read_bytes()) == {"error": {"code": "REQUEST_NOT_FOUND", "details": {}}, "ok": False},
            "Normal original-request absence observation changed")
    require(sha(READINESS) == '0c5ecda32596ee1ae6aa188cf0b04991a2ab7aa850fe319ecd0726898e2fc8da', "Original normal readiness observation changed")
    readiness = json.loads(READINESS.read_bytes())
    candidates = readiness["result"]["candidates"]
    account = next(c for c in candidates if c["account"] == "qiqian")
    require(readiness["ok"] is True and readiness["result"]["automatic_account_rotation"] is False
            and account["account_identity_sha256"] == "ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01"
            and account["authenticated"] is True and account["profile_binding_ready"] is True
            and account["ready"] is True and account["active_runtime_count"] == 0
            and account["resource"]["accelerator"] == "cpu", "No normally observed ready owned account")
    NEW.mkdir()
    os.chmod(NEW, 0o700)
    files = {}
    for name in ("serial_driver_v1.py", "cloud_transport_v1.py", "FROZEN_PIPELINE.json", "BUNDLE.tar.xz", "PREPARATION.json"):
        shutil.copyfile(OLD / name, NEW / name)
        require(sha(NEW / name) == PINS[name], "Prepared bytes changed")
        files[name] = PINS[name]
    report = {"schema": "hepta.temporal-v2.preallocation-refusal-recovery.v1", "old_root": str(OLD), "new_root": str(NEW),
              "logical_request_id_unchanged": REQUEST, "original_owner_claim_never_removed": True,
              "original_refusal_pins": PINS, "original_request_inspect_sha256": sha(INSPECT),
              "normal_readiness_sha256": sha(READINESS), "frozen_copied_files": files,
              "only_transport_working_directory_changes": True, "science_or_provider_execution_by_preparer": 0,
              "following_normal_plan_must_revalidate_all_fields": True, "at_most_one_new_normal_plan_attempt": True}
    with (NEW / "PREALLOCATION_RECOVERY_ADMISSION.json").open("x") as f:
        json.dump(report, f, sort_keys=True, indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
    fd = os.open(NEW, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    require(all(sha(OLD / name) == pin for name, pin in PINS.items()), "Old failure evidence changed")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
