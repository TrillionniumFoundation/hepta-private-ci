"""Bounded read-only numerical tool used by the observed agent.

Input is a JSON array in one command-line argument. Each result is a separate
public line. This tool does not read task labels, credentials or other files.
"""
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

ACTIONS = ("sum", "product", "range", "mean", "median", "count_positive",
           "count_unique", "sorted")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def execute(request):
    if set(request) != {"task_id", "action", "values"}:
        raise ValueError("unknown or missing request fields")
    task_id, action, values = (request[k] for k in ("task_id", "action", "values"))
    if (not isinstance(task_id, str) or not 1 <= len(task_id) <= 96
            or action not in ACTIONS or not isinstance(values, list)
            or not 1 <= len(values) <= 32
            or any(type(v) is not int or abs(v) > 1000 for v in values)):
        raise ValueError("invalid bounded tool request")
    if action == "sum":
        result = sum(values)
    elif action == "product":
        result = math.prod(values)
    elif action == "range":
        result = max(values) - min(values)
    elif action == "mean":
        result = {"numerator": sum(values), "denominator": len(values)}
    elif action == "median":
        result = statistics.median(values)
    elif action == "count_positive":
        result = sum(v > 0 for v in values)
    elif action == "count_unique":
        result = len(set(values))
    else:
        result = sorted(values)
    return {"profile": "hepta.controlled-tool.result.v1", "task_id": task_id,
            "action": action, "values": values, "result": result,
            "request_sha256": hashlib.sha256(canonical(request)).hexdigest(),
            "tool_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def main():
    if len(sys.argv) != 2 or len(sys.argv[1]) > 131072:
        raise ValueError("one bounded JSON array argument is required")
    requests = json.loads(sys.argv[1])
    if not isinstance(requests, list) or not 1 <= len(requests) <= 128:
        raise ValueError("expected 1..128 requests")
    identities = [r.get("task_id") for r in requests if isinstance(r, dict)]
    if len(identities) != len(requests) or len(set(identities)) != len(identities):
        raise ValueError("duplicate or malformed tasks")
    results = [execute(request) for request in requests]
    for result in results:
        print("HEPTA_TOOL_RESULT " + canonical(result).decode(), flush=True)


if __name__ == "__main__":
    main()
