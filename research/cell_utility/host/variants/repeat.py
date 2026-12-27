"""Rerun the frozen local workload and compare all non-volatile aggregates."""
import json
from pathlib import Path
import subprocess
import sys

from stream_owner import require


def deterministic(obj):
    if isinstance(obj, dict):
        return {k: deterministic(v) for k, v in obj.items() if not k.endswith("_ns")}
    return obj


def check(root):
    raw = subprocess.check_output([sys.executable, "-B", "-m", __package__+".run", str(root)])
    previous = json.loads(Path(__file__).with_name("results.json").read_bytes())
    current = json.loads(raw)
    require(deterministic(previous) == deterministic(current), "not reproduced")
    return {k: current[k] for k in ("elapsed_ns", "host_cpu_ns", "children_cpu_ns")}


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), sort_keys=True, separators=(",", ":")))
