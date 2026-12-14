"""Read-only historical inspection: exactly seven known IDs, no collect or dispatch."""
import concurrent.futures
import datetime
import hashlib
import json
import re
import subprocess
import time

CLI = "/home/qian-qi/.local/bin/hepta-compute"
REQUESTS = (
    "cells9-aws-kaggle-92276e",
    "cells-r3-protect-43ddd4",
    "cells-r3-exactclock-43ddd4",
    "cells-r3-kaggleclock-43ddd4",
    "cells7-kaggle-f4ef9-92276e",
    "cells10-interval-kaggle-92276e",
    "cell11-credit-kaggle-b7480e",
)
ALLOWED = {
    "request_id", "state", "provider", "provider_request_id", "provider_state",
    "created_at", "updated_at", "started_at", "completed_at", "finished_at",
    "released_at", "collected_at", "last_error", "error_code", "code",
    "outcome", "compute_succeeded", "collection_succeeded", "release_succeeded",
    "effects", "release", "collect", "execute", "allocate", "status", "attempts",
    "attempt", "remote_state", "remote_status", "runtime_state", "terminal",
    "cost", "costs", "cost_usd", "estimated_cost", "estimated_cost_usd",
    "actual_cost", "actual_cost_usd", "cost_estimate", "billing", "usage",
    "charge", "charges", "amount", "currency", "seconds", "duration_seconds",
    "elapsed_seconds", "cpu_seconds", "gpu_seconds", "memory_bytes",
    "quota", "quota_used", "resource_released", "released", "allocation_id",
    "session_id", "runtime_id", "kernel_id", "kernel_slug", "result_status",
    "exit_code", "success", "resource_cleanup", "cleanup", "cleanup_succeeded",
    "failure_phase", "failure_code", "id", "timestamp", "at", "receipt_id",
}
def project(value):
    if isinstance(value, dict):
        return {k: project(v) for k, v in value.items() if k in ALLOWED}
    if isinstance(value, list):
        return [project(v) for v in value[:100]]
    if isinstance(value, str):
        if re.search(r"(?:Bearer\\s|(?:token|password|secret|signature)=|gh[pousr]_[A-Za-z0-9]{20})", value, re.I):
            return {"redacted": True, "sha256": hashlib.sha256(value.encode()).hexdigest()}
        return value if len(value) <= 2000 else {"omitted_bytes": len(value.encode()), "sha256": hashlib.sha256(value.encode()).hexdigest()}
    return value

def inspect(request_id):
    before = datetime.datetime.now(datetime.timezone.utc).isoformat()
    start = time.monotonic()
    result = {"schema": "cell-r12-historical-inspect-v1", "request_id": request_id,
              "host": "rog", "command": [CLI, "inspect", "--request-id", request_id],
              "started_at_utc": before, "provider_mutations_requested": False}
    try:
        run = subprocess.run(result["command"], capture_output=True, timeout=180)
        result.update(exit_code=run.returncode,
                      stdout_sha256=hashlib.sha256(run.stdout).hexdigest(),
                      stdout_bytes=len(run.stdout),
                      stderr_sha256=hashlib.sha256(run.stderr).hexdigest(),
                      stderr_bytes=len(run.stderr))
        try:
            response = json.loads(run.stdout)
        except (ValueError, UnicodeDecodeError):
            result["response_parse_error"] = True
        else:
            result["ok"] = response.get("ok")
            result["response_keys"] = sorted(response)
            error = response.get("error") or {}
            result["error_code"] = error.get("code")
            job = response.get("result") or error.get("details", {}).get("job") or {}
            if isinstance(job, dict):
                result["job_keys"] = sorted(job)
                result["job"] = project(job)
                result["omitted_job_keys"] = sorted(set(job) - ALLOWED)
            result["error_detail_keys"] = sorted((error.get("details") or {}).keys())
    except subprocess.TimeoutExpired as err:
        result["inspection_timeout_seconds"] = 180
        result["stderr_bytes"] = len(err.stderr or b"")
        result["stdout_bytes"] = len(err.stdout or b"")
        result["stdout_sha256"] = hashlib.sha256(err.stdout or b"").hexdigest()
        result["stderr_sha256"] = hashlib.sha256(err.stderr or b"").hexdigest()
    result.update(ended_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  inspection_wall_seconds=round(time.monotonic()-start, 6))
    return result

if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(inspect, request_id) for request_id in REQUESTS]
        for future in concurrent.futures.as_completed(futures):
            print(json.dumps(future.result(), sort_keys=True), flush=True)
