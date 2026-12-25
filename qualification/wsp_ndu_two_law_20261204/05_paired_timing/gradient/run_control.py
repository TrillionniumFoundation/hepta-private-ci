"""A separately frozen first-order solver control on the same retention task."""
import base64
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import sys

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np

root = Path(__file__).resolve().parent
plan_raw = (root / "PLAN.json").read_bytes()
plan = json.loads(plan_raw)
sha = lambda x: hashlib.sha256(x).hexdigest()
assert sha(plan_raw) == sys.argv[1]
source = root / "gradient_train.py"
assert sha(source.read_bytes()) == plan["algorithm_source_sha256"]
spec = importlib.util.spec_from_file_location("retention_gradient", source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
for key, value in plan["overrides"].items():
    setattr(module, key, value)
primary = json.loads((root.parent / "PLAN.json").read_text())
pin = primary["inputs"]["joint_model"]
raw_parent = Path(pin["path"]).read_bytes()
assert sha(raw_parent) == pin["sha256"]
model = json.loads(raw_parent)
raw_constraints = (root.parent / "output/CONSTRAINTS.json.gz").read_bytes()
assert sha(raw_constraints) == plan["constraints_sha256"]
constraints = json.loads(gzip.decompress(raw_constraints))
assert constraints["action_count"] == 651
A = np.zeros((651, 147), dtype=np.float64)
for i, row in enumerate(constraints["rows"][:651]):
    for col, value in row.items():
        j = int(col)
        assert 0 <= j < 147
        exact = F(value)
        A[i, j] = float(exact)
        assert F(float(A[i, j])) == exact
b = []
for raw in constraints["internal_rhs"][:651]:
    exact = F(raw)
    value = float(exact)
    if F(value) > exact:
        value = math.nextafter(value, -math.inf)
    b.append(value)
initial = np.array([x for a in range(3)
                    for x in model["network"]["w2"][a] + [model["network"]["b2"][a]]])
buffer = io.BytesIO()
np.savez_compressed(buffer, A=A, b=np.array(b), original_head=initial,
                    final_rhs=np.array(constraints["final_rhs"][:651]))
inputs = buffer.getvalue()
(root / "TRAINING_INPUT.npz").write_bytes(inputs)
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
result = module.run(base64.b64encode(inputs).decode(), sha(inputs), sha(plan_raw), root / "output")
if result["final_delta_constraints_pass"] and result["exact_budgets_pass"]:
    import struct
    head = struct.unpack("<147d", (root / "output/gradient-head.f64le").read_bytes())
    for a in range(3):
        model["network"]["w2"][a] = list(head[49*a:49*a+48])
        model["network"]["b2"][a] = head[49*a+48]
    raw = (json.dumps(model, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    (root / "output/CANDIDATE.json").write_bytes(raw)
    print(json.dumps({"candidate_sha256": sha(raw), "bytes": len(raw)}))
