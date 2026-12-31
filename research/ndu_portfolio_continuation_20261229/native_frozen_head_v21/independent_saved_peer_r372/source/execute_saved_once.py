"""Local saved-only owner: launches the frozen audit once, never scientific code."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    root = Path(__file__).resolve().parents[1]
    request = json.loads((root / "REQUEST.json").read_bytes())
    freeze = (root / "SOURCE_FREEZE.json").read_bytes()
    if pin(freeze) != request["source_freeze"]:
        raise ValueError("frozen saved-audit source")
    owner = root / "execution_v1"
    owner.mkdir(mode=0o700)
    receipt = {"schema": "ndu.r372.native-head.saved-audit.owner.v1",
               "argv": [sys.executable, "-I", "-B", str(root / "source/run_saved_audit.py"),
                        "--freeze-sha256", pin(freeze)["sha256"], "--output", str(root / "actual_v1")],
               "started": False, "returncode": None, "errors": [], "timeout_seconds": 90,
               "new_scientific_calls": 0}
    out = err = None
    start = time.monotonic()
    try:
        out = (owner / "stdout.bin").open("xb")
        err = (owner / "stderr.bin").open("xb")
        receipt["started"] = True
        run = subprocess.run(receipt["argv"], stdout=out, stderr=err, timeout=90, check=False)
        receipt["returncode"] = run.returncode
    except BaseException as error:
        receipt["errors"].append({"stage": "run", "type": type(error).__name__})
    finally:
        for name, stream in (("stdout", out), ("stderr", err)):
            if stream is not None:
                try:
                    stream.close()
                except BaseException as error:
                    receipt["errors"].append({"stage": name + "-close", "type": type(error).__name__})
    receipt["elapsed_seconds"] = time.monotonic() - start
    for name in ("stdout", "stderr"):
        try:
            receipt[name] = pin((owner / (name + ".bin")).read_bytes())
        except BaseException as error:
            receipt["errors"].append({"stage": name + "-read", "type": type(error).__name__})
    raw = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
    with (owner / "OWNER_RESULT.json").open("xb") as f:
        f.write(raw)
    print(json.dumps({"returncode": receipt["returncode"], "errors": receipt["errors"],
                      "owner": pin(raw)}, sort_keys=True), flush=True)
    return 0 if receipt["returncode"] == 0 and not receipt["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
