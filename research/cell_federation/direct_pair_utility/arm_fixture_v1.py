"""Finite resettable arithmetic fixture. No expected outputs or signing keys."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def main():
    raw = Path(sys.argv[1]).read_bytes()
    artifact = json.loads(raw)
    source = sys.stdin.buffer.read(1024 * 1024 + 1)
    assert len(source) <= 1024 * 1024
    value = json.loads(source)
    assert value["schema"] == "hepta-direct-arm-input-v1"
    if artifact.get("sleep_ms", 0):
        time.sleep(artifact["sleep_ms"] / 1000)
    if artifact.get("signal_self", 0):
        os.kill(os.getpid(), artifact["signal_self"])
    if artifact.get("exit_code", 0):
        raise SystemExit(artifact["exit_code"])
    import base64
    tasks = []
    for row in value["tasks"]:
        original = base64.b64decode(row["input_b64"], validate=True)
        assert sha256(original).hexdigest() == row["input_sha256"]
        result = str(int(original) + artifact["offset"]).encode("ascii")
        tasks.append({"task_id": row["task_id"], "output_b64": base64.b64encode(result).decode("ascii")})
    if artifact.get("omit_last", False):
        tasks.pop()
    if artifact.get("duplicate_first", False):
        tasks.append(tasks[0])
    if artifact.get("extra_task", False):
        tasks.append({"task_id": "undeclared-task", "output_b64": "MA=="})
    output = {
        "schema": "hepta-direct-arm-output-v1", "plan_sha256": value["plan_sha256"],
        "artifact_sha256": sha256(raw).hexdigest(), "tasks": tasks,
    }
    sys.stdout.buffer.write(canonical(output))


if __name__ == "__main__":
    main()
