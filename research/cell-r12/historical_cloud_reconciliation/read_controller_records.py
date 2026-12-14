"""Read seven existing controller records with SQLite mode=ro; no provider calls."""
import datetime
import hashlib
import json
from pathlib import Path
import re
import sqlite3

REQUESTS = (
    "cells9-aws-kaggle-92276e",
    "cells-r3-protect-43ddd4",
    "cells-r3-exactclock-43ddd4",
    "cells-r3-kaggleclock-43ddd4",
    "cells7-kaggle-f4ef9-92276e",
    "cells10-interval-kaggle-92276e",
    "cell11-credit-kaggle-b7480e",
)
DATABASE = Path("/home/qian-qi/.local/state/hepta-compute/router.sqlite3")
SAFE = {
    "schema", "request_id", "provider_request_id", "provider", "router_version",
    "state", "status", "phase", "created_at", "updated_at", "at", "event", "stage",
    "last_error", "observation_error", "error_code", "code", "exit_code",
    "job_id", "remote_state", "submission_state", "remote_submission_state",
    "identity_verified", "remote_effect_unknown", "compute_succeeded",
    "resource_released", "cloud_execution_stopped", "owned_runtime", "owned_kernel",
    "allocation_reconciliation", "current_allocation_absence_verified",
    "historical_allocation_outcome", "original_request_must_not_be_replayed",
    "never_dispatched", "submit_attempts", "kernel_submit_attempts", "runtime_submit_attempts",
    "allocation_attempts", "refusal_http_status", "refusal_source", "released",
    "release", "allocate", "bind", "collect", "cleanup", "released_at",
    "currency", "amount", "cost", "cost_usd", "billing", "charges", "usage",
    "estimated_cost", "estimated_cost_usd", "actual_cost", "actual_cost_usd",
    "seconds", "duration_seconds", "cpu_seconds", "gpu_seconds",
}
SECRET = re.compile(r"(?i)(?:Bearer\s+|(?:token|password|secret|signature)=|gh[pousr]_[A-Za-z0-9]{20})")
ACCOUNTING = re.compile(r"(?i)(?:cost|billing|charge|price|credit|quota|usage|invoice|spent|expense)")
def safe(value):
    if isinstance(value, dict):
        return {k: safe(v) for k, v in value.items() if k in SAFE}
    if isinstance(value, list):
        return [safe(v) for v in value[:100]]
    if isinstance(value, str) and (SECRET.search(value) or len(value) > 1000):
        return {"value_omitted": True, "sha256": hashlib.sha256(value.encode()).hexdigest()}
    return value

def accounting_fields(value, path=""):
    found = []
    if isinstance(value, dict):
        for key, child in value.items():
            here = path + "/" + key
            if ACCOUNTING.search(key):
                found.append({"path": here, "value": safe(child)})
            if isinstance(child, (dict, list)):
                found.extend(accounting_fields(child, here))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(accounting_fields(child, path + "/" + str(index)))
    return found

def shape(value, depth=0):
    if isinstance(value, dict):
        return {k: shape(v, depth + 1) for k, v in value.items()} if depth < 5 else {"type":"dict","keys":sorted(value)}
    if isinstance(value, list):
        return {"type": "list", "length": len(value), "item_shapes": [shape(v, depth+1) for v in value[:3]]}
    return type(value).__name__

def main():
    connection = sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True, timeout=15)
    connection.execute("PRAGMA query_only=ON")
    connection.execute("BEGIN")
    for request_id in REQUESTS:
        row = connection.execute("SELECT data FROM jobs WHERE request_id=?", (request_id,)).fetchone()
        out = {"schema": "cell-r12-historical-controller-read-v1", "host": "rog",
               "database": str(DATABASE), "database_mode": "ro", "query_only": True,
               "request_id": request_id, "observed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
               "provider_calls": 0, "found": row is not None}
        if row is not None:
            raw = row[0].encode()
            record = json.loads(row[0])
            if record.get("request_id") != request_id:
                raise ValueError("record request identity mismatch")
            receipts = record.get("receipts", {})
            out.update(record_bytes=len(raw), record_sha256=hashlib.sha256(raw).hexdigest(),
                       record=safe(record), effects=safe(record.get("effects", {})),
                       receipts={name: safe(value) for name, value in receipts.items()},
                       receipts_shape=shape(receipts),
                       accounting_fields=accounting_fields(record),
                       event_count=len(record.get("events", [])),
                       last_events=[safe(v) for v in record.get("events", [])[-10:]])
        print(json.dumps(out, sort_keys=True), flush=True)
    connection.rollback()
    connection.close()

if __name__ == "__main__":
    main()
