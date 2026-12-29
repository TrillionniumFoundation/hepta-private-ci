"""Frozen I/O-only child used by hardening controls; no model/native imports."""
import json
from pathlib import Path
import sys

mode, output = sys.argv[1], Path(sys.argv[2])
with (output / "PROBE_ENTERED.json").open("x") as stream:
    json.dump({"mode": mode, "kind": "python-io-probe", "model_calls": 0}, stream)
    stream.write("\n")
if mode == "terminal-collision":
    (output / "FINISH.json").mkdir()
passed = mode != "false-result"
print(json.dumps({
    "schema": "hepta.hcsn.io-hardening-probe.v2",
    "passed": passed, "checks": [{"name": "fixed-probe", "passed": passed}], "rows": [],
}), flush=True)
sys.stderr.write("frozen Python I/O probe; no model or native execution\n")
raise SystemExit(3 if mode == "nonzero-result" else 0)
