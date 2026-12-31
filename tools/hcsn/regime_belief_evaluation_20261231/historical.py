"""Execute the frozen historical HCSN and ordinary baselines in their own process."""
import argparse
import hashlib
import gzip
import json
from pathlib import Path
import sys

import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("--source", required=True)
parser.add_argument("--inputs", required=True)
parser.add_argument("--output", required=True)
args = parser.parse_args()
root = Path(args.source).resolve(strict=True)
manifest = json.loads((root / "BASELINE_FILES.json").read_text())
if manifest["commit"] != "589c5815f21d8612d0dcc931cd27a98addd58649":
    raise ValueError("historical commit mismatch")
for relative, expected in manifest["files"].items():
    if hashlib.sha256((root / relative).read_bytes()).hexdigest() != expected:
        raise ValueError("historical dependency differs: " + relative)
sys.path.insert(0, str(root))
from tools.hcsn.clock_organ_20261230.model import ClockOrgan

with gzip.open(args.output, "xt", encoding="utf-8") as stream:
    for line in Path(args.inputs).read_text().splitlines():
        row = json.loads(line)
        actor, losses = ClockOrgan(), {}
        for sign in row["observations"]:
            event = np.zeros(32)
            event[0] = 1 if sign == "+" else -1
            actor.predict()
            result = actor.observe(event)
            for name, value in result["losses"].items():
                losses[name] = losses.get(name, 0.) + value
        result = actor.terminal_query()
        record = dict(input_sha256=hashlib.sha256(row["observations"].encode()).hexdigest(),
                      scores=result["scores"], prequential_log_loss=losses,
                      hcsn_core_calls=result["actual_forward_calls"])
        stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
        stream.flush()
