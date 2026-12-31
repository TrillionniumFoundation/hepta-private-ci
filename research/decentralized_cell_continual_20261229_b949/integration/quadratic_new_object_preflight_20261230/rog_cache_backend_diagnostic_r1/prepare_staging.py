"""Create one exact diagnostic staging directory; zero numerical imports."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-cache-backend-diagnostic-20261230-r1")
NAMES = {"SOURCE_INPUTS.json", "cache_capture.py", "cache_compare.py", "cache_contract.py",
         "cache_coordinator.py", "cache_stage.py", "cache_trace.py", "rog_process_guard.py",
         "rog_runtime_common.py", "test_cache_controls.py", "RUN_DRAFT.json"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    started = time.monotonic()
    require(len(sys.argv) == 2, "one fixed stdin payload SHA required")
    raw = sys.stdin.buffer.read((1 << 20) + 1)
    require(len(raw) <= 1 << 20 and hashlib.sha256(raw).hexdigest() == sys.argv[1],
            "staging payload differs")
    payload = json.loads(raw)
    require(payload["schema"] == "hepta.cache-backend-stage-payload.v1"
            and payload["root"] == str(ROOT), "staging namespace differs")
    rows = payload["files"]
    require(len(rows) == len(NAMES) and {row["name"] for row in rows} == NAMES,
            "exact stage file roster")
    decoded = {}
    for row in rows:
        name = row["name"]
        body = base64.b64decode(row["base64"], validate=True)
        require(len(body) == row["bytes"] <= 256 << 10
                and hashlib.sha256(body).hexdigest() == row["sha256"], "staging bytes differ")
        decoded[name] = body
    run = json.loads(decoded["RUN_DRAFT.json"])
    require(run["run_admitted"] is False and set(run["sources"]) == NAMES - {"RUN_DRAFT.json"},
            "this staging payload does not admit execution")
    for name, pin in run["sources"].items():
        body = decoded[name]
        require(pin == {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()},
                "draft/source binding differs")
    require(ROOT.parent.resolve() == ROOT.parent and ROOT.parent.is_dir(),
            "known unredirected project parent required")
    ROOT.mkdir(mode=0o700, exist_ok=False)
    staging = ROOT / "staging"
    staging.mkdir(mode=0o700)
    written = []
    try:
        for name in sorted(decoded):
            require(time.monotonic() - started < 20, "staging deadline")
            body = decoded[name]
            fd = os.open(staging / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(body)
                stream.flush()
                os.fsync(stream.fileno())
            observed = (staging / name).read_bytes()
            require(observed == body, "staging readback differs")
            written.append({"path": name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()})
        result = {"status": "SOURCE_STAGED", "payload_sha256": sys.argv[1], "files": written,
                  "model_forward_calls": 0, "fit_calls": 0, "science_admitted": False}
        with (ROOT / "SOURCE_STAGING_RECEIPT.json").open("x") as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps(result, sort_keys=True))
        return 0
    except BaseException as error:
        with (ROOT / "SOURCE_STAGING_FAILURE.json").open("x") as stream:
            json.dump({"error_type": type(error).__name__, "error": str(error), "written": written,
                       "model_forward_calls": 0, "fit_calls": 0}, stream, sort_keys=True, indent=2)
            stream.write("\n")
        raise


if __name__ == "__main__":
    raise SystemExit(main())

