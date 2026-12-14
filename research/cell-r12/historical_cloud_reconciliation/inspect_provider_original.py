"""Observe the six original Kaggle bindings; no plan/execute/resume/collect."""
import concurrent.futures
import datetime
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import time

CLI = Path("/home/qian-qi/.local/bin/hepta-kaggle-account")
DATABASE = Path("/home/qian-qi/.local/state/hepta-compute/router.sqlite3")
REQUESTS = (
    "cells9-aws-kaggle-92276e",
    "cells-r3-protect-43ddd4",
    "cells-r3-kaggleclock-43ddd4",
    "cells7-kaggle-f4ef9-92276e",
    "cells10-interval-kaggle-92276e",
    "cell11-credit-kaggle-b7480e",
)
SAFE = {
    "schema", "code", "error_code", "status", "status_code", "http_status",
    "http_status_code", "request_id", "provider_request_id", "state", "remote_state",
    "submission_state", "remote_submission_state", "identity_verified",
    "remote_effect_unknown", "submit_attempts", "compute_succeeded", "released",
    "resource_released", "cloud_execution_stopped", "created_at", "updated_at",
    "currency", "amount", "cost", "cost_usd", "billing", "charges", "usage",
    "cost_estimate", "actual_cost", "actual_cost_usd", "details", "error",
}
def safe(value):
    if isinstance(value, dict):
        return {k: safe(v) for k,v in value.items() if k in SAFE}
    if isinstance(value, list):
        return [safe(v) for v in value[:100]]
    if isinstance(value, str):
        if len(value) > 1000 or re.search(r"(?i)(?:Bearer\s+|(?:token|password|secret|signature)=|gh[pousr]_[A-Za-z0-9]{20})",value):
            return {"value_omitted": True, "sha256": hashlib.sha256(value.encode()).hexdigest()}
    return value
def shape(value):
    if isinstance(value, dict):
        return {k:shape(v) for k,v in value.items()}
    if isinstance(value, list):
        return {"type":"list", "length":len(value)}
    return type(value).__name__
def observe(record):
    request_id=record["request_id"]
    provider_id=record["provider_request_id"]
    start=time.monotonic()
    result={"schema":"cell-r12-historical-provider-status-v1","host":"rog",
            "request_id":request_id,"provider":"kaggle","provider_request_id":provider_id,
            "account_binding":"original controller record; account value not exported",
            "operation":"batch status","started_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        response=subprocess.run([str(CLI),record["account"],"batch","status","--request-id",provider_id],
                                capture_output=True,timeout=90)
        result.update(exit_code=response.returncode,stdout_bytes=len(response.stdout),
                      stdout_sha256=hashlib.sha256(response.stdout).hexdigest(),
                      stderr_bytes=len(response.stderr),stderr_sha256=hashlib.sha256(response.stderr).hexdigest())
        try:
            obj=json.loads(response.stdout)
        except (ValueError,UnicodeDecodeError):
            result["response_parse_error"]=True
        else:
            result["ok"]=obj.get("ok")
            result["error"]=safe(obj.get("error",{}))
            result["error_shape"]=shape(obj.get("error",{}))
            result["result"]=safe(obj.get("result",{}))
            result["result_keys"]=sorted(obj.get("result",{})) if isinstance(obj.get("result",{}),dict) else []
    except subprocess.TimeoutExpired:
        result["observation_timeout_seconds"]=90
    result.update(ended_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  wall_seconds=round(time.monotonic()-start,6))
    return result
def main():
    connection=sqlite3.connect(DATABASE.as_uri()+"?mode=ro",uri=True,timeout=15)
    connection.execute("PRAGMA query_only=ON")
    records=[]
    for request_id in REQUESTS:
        row=connection.execute("SELECT data FROM jobs WHERE request_id=?",(request_id,)).fetchone()
        if row is None:
            raise ValueError("historical controller record unavailable")
        record=json.loads(row[0])
        if record.get("request_id")!=request_id or record.get("provider")!="kaggle":
            raise ValueError("historical binding mismatch")
        records.append(record)
    connection.close()
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for future in concurrent.futures.as_completed([pool.submit(observe,r) for r in records]):
            print(json.dumps(future.result(),sort_keys=True),flush=True)
if __name__=="__main__":
    main()
