"""One fixed official pandas-wheel qualification; no model import or installation."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import time
import traceback

p = argparse.ArgumentParser()
p.add_argument("--source", required=True)
p.add_argument("--output", required=True)
args = p.parse_args()
source = Path(args.source).read_bytes()
spec = importlib.util.spec_from_file_location("record_window_candidate", args.source)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
out = Path(args.output)
out.mkdir(parents=True, exist_ok=False)
events = []
obj = m.OfficialWheels(out / "official", time.monotonic() + 120, events.append)
class Pandas:
    metadata = {"Name": "pandas"}
    version = "2.2.3"
    def read_text(self, leaf):
        assert leaf == "WHEEL"
        return "Wheel-Version: 1.0\nTag: cp313-cp313-manylinux_2_17_x86_64\nTag: cp313-cp313-manylinux2014_x86_64\n"
result = {"schema": "hepta.official-record-window.fixed-pandas.v1", "passed": False,
          "source_sha256": hashlib.sha256(source).hexdigest(), "model_calls": 0, "package_installations": 0}
started, cpu = time.monotonic_ns(), time.process_time_ns()
try:
    value = obj.record(Pandas())
    receipt = value["receipt"]
    assert receipt["filename"] == "pandas-2.2.3-cp313-cp313-manylinux_2_17_x86_64.manylinux2014_x86_64.whl"
    assert receipt["bytes"] == 12711809
    assert "pandas/compat/_constants.py" in value["rows"]
    windows = [x for x in events if x["event"] == "official_record_window_verified"]
    assert len(windows) == 1 and len(obj.requests) == 3
    result.update(passed=True, receipt=receipt, fixed_member=value["rows"]["pandas/compat/_constants.py"], window=windows[0])
except BaseException as error:
    result.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
finally:
    result.update(events=events, http_requests=obj.requests, wire_bytes=obj.wire_bytes,
                  wall_ns=time.monotonic_ns()-started, cpu_ns=time.process_time_ns()-cpu,
                  source_unchanged=Path(args.source).read_bytes() == source)
    (out / "RESULT.json").write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
print(json.dumps({k: result.get(k) for k in ("passed", "wire_bytes", "wall_ns", "cpu_ns", "error")}))
raise SystemExit(0 if result["passed"] else 1)
