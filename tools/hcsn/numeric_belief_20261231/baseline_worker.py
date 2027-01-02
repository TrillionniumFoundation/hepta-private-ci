"""Run the exact historical ClockOrgan in an isolated interpreter."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--source", required=True)
parser.add_argument("--input", required=True)
parser.add_argument("--output", required=True)
args = parser.parse_args()
source = Path(args.source).resolve()
runtime = source/"tools/hcsn/leased_stem_20261230/model.py"
if hashlib.sha256(runtime.read_bytes()).hexdigest() != "9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b":
    raise ValueError("Historical runtime source differs")
sys.path.insert(0, str(source))
import numpy as np
from tools.hcsn.clock_organ_20261230.model import ClockOrgan

with Path(args.output).open("x") as stream:
    for line in Path(args.input).read_text().splitlines():
        row = json.loads(line)
        organ = ClockOrgan()
        for sign in row["observations"]:
            event = np.zeros(32)
            event[0] = 1 if sign == "+" else -1
            organ.predict()
            organ.observe(event)
        result = organ.terminal_query()
        record = dict(input_sha256=hashlib.sha256(row["observations"].encode()).hexdigest(),
                      scores=result["scores"], core_calls=result["actual_forward_calls"])
        stream.write(json.dumps(record, separators=(",", ":"))+"\n")
