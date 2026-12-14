"""HeptaRuntime controller entry. One stable request; reconcile without resubmission."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

REQUEST = "cell12-native-traces-v2-b139"
CLI = "/home/qian-qi/.local/bin/hepta-compute"


def step(command, *arguments):
    result = subprocess.run([CLI, command, "--request-id", REQUEST, *arguments],
                            capture_output=True, text=True, timeout=400)
    if not result.stdout.strip():
        print(json.dumps(dict(command=command, state="NO_JSON_RESPONSE", exitcode=result.returncode)), flush=True)
        return "UNKNOWN"
    response = json.loads(result.stdout)
    job = response.get("result", response.get("error", {}).get("details", {}).get("job", {}))
    visible = {key: job.get(key) for key in
               ("request_id", "state", "provider", "provider_request_id", "updated_at", "outcome")
               if key in job}
    visible.update(command=command, ok=response.get("ok"), code=response.get("error", {}).get("code"))
    print(json.dumps(visible, sort_keys=True), flush=True)
    if job.get("state") == "COLLECTED":
        path = Path(job["outputs"]["directory"]) / "artifacts/result.json"
        if path.exists():
            data = path.read_bytes()
            print(json.dumps(dict(artifact_sha256=hashlib.sha256(data).hexdigest(),
                                  artifact_bytes=len(data), artifact=json.loads(data)), sort_keys=True), flush=True)
    return job.get("state", "UNKNOWN")


def main():
    if sys.argv[1:] == ["start"]:
        with tempfile.TemporaryDirectory(prefix="cell12-native-source-") as directory:
            path = Path(directory) / "native_task.py"
            data = sys.stdin.read()
            path.write_text(data)
            print(json.dumps(dict(source_sha256=hashlib.sha256(data.encode()).hexdigest(),
                                  source_bytes=len(data.encode()), request_id=REQUEST)), flush=True)
            state = step("plan", "--provider", "kaggle", "--accelerator", "cpu", "--timeout", "300",
                         "--source", str(path), "--artifact", "result.json")
            if state != "PLANNED":
                return
            state = step("execute")
    elif sys.argv[1:] == ["inspect"]:
        state = step("inspect")
    else:
        raise ValueError("use start once or inspect the same request")
    for _ in range(20):
        if state in ("REMOTE_TERMINAL", "RELEASE_PENDING"):
            state = step("collect", "--max-bytes", "1048576")
        if state in ("COLLECTED", "REJECTED", "CLEANED_NOT_EXECUTED", "RECONCILIATION_REQUIRED", "UNKNOWN"):
            return
        time.sleep(12)
        state = step("inspect")


if __name__ == "__main__":
    main()
