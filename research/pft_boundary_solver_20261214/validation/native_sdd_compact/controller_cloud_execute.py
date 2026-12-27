from pathlib import Path
import hashlib
import json
import subprocess
import time

BASE = Path("/run/user/1000/pft-sdd-compact-elf-20261214-v1/cloud")
RID = "pft-sdd-compact-elf-kaggle-cpu-20261214-27970-v1"
CLI = "/home/qian-qi/.local/bin/hepta-compute"


def run(stage, args, timeout):
    started = time.perf_counter()
    print(json.dumps({"phase": "start", "stage": stage, "argv": args}), flush=True)
    try:
        result = subprocess.run(args, capture_output=True, timeout=timeout)
        returncode, stdout, stderr = result.returncode, result.stdout, result.stderr
        timed_out = False
    except subprocess.TimeoutExpired as error:
        returncode, stdout, stderr = None, error.stdout or b"", error.stderr or b""
        timed_out = True
    for suffix, data in (("stdout.json", stdout), ("stderr.txt", stderr)):
        with (BASE / (stage + "." + suffix)).open("xb") as handle:
            handle.write(data)
    observation = {
        "stage": stage, "argv": args, "returncode": returncode, "timed_out": timed_out,
        "elapsed_seconds": time.perf_counter() - started,
        "stdout_bytes": len(stdout), "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
        "stderr_bytes": len(stderr), "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
    }
    with (BASE / (stage + ".observation.json")).open("x") as handle:
        json.dump(observation, handle, indent=2)
    try:
        parsed = json.loads(stdout)
    except (ValueError, UnicodeError):
        parsed = None
    print(json.dumps({"observation": observation, "result": parsed,
                      "stderr": stderr.decode("utf-8", "replace")}), flush=True)
    return parsed


before = run("inspect_before_first_execution", [CLI, "inspect", "--request-id", RID], 180)
assert isinstance(before, dict) and before.get("ok") is True
record = before["result"]
assert record["request_id"] == RID and record["provider"] == "kaggle"
assert record["account"] == "qiqian"
assert record["account_identity_sha256"] == "4fcb4f97b7d29803f8581df82e872f7673990776ba71a151fff8a0a6897c6325"
assert record["intent"]["source_sha256"] == "e8935be7a1cd146b1113178f670b37f22d6ad701749fd891bd8f8894aecd4a16"
assert not record["intent"].get("private_input_manifest_sha256")
if record["state"] != "PLANNED" or record["effects"] != {}:
    print(json.dumps({"state": record["state"], "next_step": "Observe original request; first execution is not proved."}))
    raise SystemExit(1)
run("execute", [CLI, "execute", "--request-id", RID], 900)
after = run("inspect", [CLI, "inspect", "--request-id", RID], 180)
state = after.get("result", {}).get("state") if isinstance(after, dict) else None
if isinstance(after, dict) and after.get("ok") is True and state == "REMOTE_TERMINAL":
    run("collect", [CLI, "collect", "--request-id", RID, "--max-bytes", "16777216"], 600)
else:
    print(json.dumps({"state": state, "next_step": "Observe original request; no new scientific dispatch identity."}))
