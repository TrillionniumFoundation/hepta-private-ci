"""Freeze source and original input identities without decoding tensor words."""
from pathlib import Path
from fractions import Fraction
import ast
import hashlib
import json
import sys

R = Path(__file__).resolve().parent


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False) + "\n").encode()
    with (R / name).open("xb") as stream:
        stream.write(raw)
    return pin(raw)


recovery = json.loads((R / "INPUT_RECOVERY.json").read_bytes())
assert recovery["complete"] and recovery["new_F32_decode_or_model_or_solver_or_training_calls"] == 0
assert len(recovery["input_files"]) == 14
for name, identity in recovery["input_files"].items():
    assert pin((R / "inputs" / name).read_bytes()) == identity
source = (R / "exact_act40_radius_v1.py").read_bytes()
ast.parse(source)
scale = Fraction.from_float(.005)
python = Path(sys.executable).resolve()
protocol = {"schema": "wsp.ACT40.exact-radius-frozen.v1", "source": pin(source),
            "method": pin((R / "METHOD_AND_PREFROZEN_SCOPE_ZH.md").read_bytes()),
            "freezer": pin(Path(__file__).read_bytes()),
            "byte_recovery": pin((R / "INPUT_RECOVERY.json").read_bytes()),
            "python_path": str(python), "python": pin(python.read_bytes()),
            "inputs": recovery["input_files"], "ordinals": list(range(32, 72)),
            "supports": [64, 256],
            "relative_radius_exact": {"numerator": str(scale.numerator),
                                      "denominator": str(scale.denominator), "display": float(scale)},
            "limits": {"CPU_soft_hard": [4, 5], "internal_wall_seconds": 10,
                       "outer_timeout_seconds": 12, "memory_bytes": 134217728,
                       "single_CPU": True, "nice": 15, "file_size_bytes": 1048576},
            "new_model_optimizer_gradient_candidate_calls": 0,
            "input_selection": "All original40 ACT protection rows, already exposed; no numeric selection.",
            "center": "Original actual parent effective ACT2 anchor, byte-equal to base; saved latest hidden fixed.",
            "scope": "Exact ideal-real single-row radius necessary conditions only; no machine-F32 or joint-feasibility claim."}
p = save("PROTOCOL_FROZEN.json", protocol)
request = {"executable": "/usr/bin/timeout", "timeout_pin": pin(Path('/usr/bin/timeout').read_bytes()),
           "args": ["--signal=TERM", "--kill-after=2s", "12s", str(python), "-B",
                    str(R / "exact_act40_radius_v1.py"), p["sha256"]],
           "cwd": str(R), "protocol": p, "status": "FROZEN_BEFORE_NUMERIC_DIAGNOSTIC"}
q = save("EXECUTION_REQUEST.json", request)
print(json.dumps({"protocol": p, "request": q, "python": str(python),
                  "source": protocol["source"], "new_tensor_numeric_calls": 0}))
