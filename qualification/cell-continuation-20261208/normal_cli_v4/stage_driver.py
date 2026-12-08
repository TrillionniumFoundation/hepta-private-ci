"""Create one exact native experiment driver; this stage executes no task."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def main():
    started = time.perf_counter_ns()
    packet = json.load(sys.stdin)
    root = Path(packet["directory"])
    assert str(root) == "/home/qian-qi/hepta-cell-normal-fresh-readout-ca1a-20261208-v4-driver"
    assert packet["schema"] == "hepta.create-exact-normal-cli-driver.v1"
    assert not os.path.lexists(root)
    assert set(packet["files"]) == {"run_normal.py", "validate_originals.py", "CONFIG.json"}
    originals = {}
    for name, item in packet["files"].items():
        raw = base64.b64decode(item["data_base64"], validate=True)
        assert len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"]
        originals[name] = raw
    root.mkdir(mode=0o700)
    for name, raw in originals.items():
        fd = os.open(root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            assert stream.write(raw) == len(raw)
            stream.flush()
            os.fsync(stream.fileno())
        assert (root / name).read_bytes() == raw
    report = {"schema": "hepta.normal-cli-driver-original-stage.v1", "directory": str(root),
        "files": {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} for name, raw in originals.items()},
        "actual_task_executions": 0, "native_training_calls": 0, "automatic_retry": False,
        "elapsed_before_report_ns": time.perf_counter_ns() - started}
    with (root / "STAGE-RETURN.json").open("xb") as stream:
        raw = (json.dumps(report, sort_keys=True, indent=2) + "\n").encode()
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
