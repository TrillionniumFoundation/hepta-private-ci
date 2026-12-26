"""Rebuild the exact training bundle and compare all recovered T4 and CPU results."""

import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

SOURCE = "bd995bb84631460c7191833477f7668d042b6f1c384ab746ace92fe9170329a2"
ARTIFACT = "23541b9d4030fbdee5143e20ff82314d14b4b2ffd1cdb7e196c950e417d3d79e"
HERE = Path(__file__).resolve().parent


def bundle():
    modules = {
        k.name: k.read_text()
        for k in (HERE.parent / "qvi_torch.py", HERE / "trainer.py")
    }
    s = (
        """# Generated source bundle. The output location is the invocation directory.
import tempfile, sys, runpy
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    for name, text in """
        + json.dumps(modules)
        + """.items():
        (Path(d)/name).write_text(text, encoding="utf8")
    sys.path.insert(0,d)
    runpy.run_path(str(Path(d)/'trainer.py'),run_name="__main__")
"""
    )
    if hashlib.sha256(s.encode()).hexdigest() != SOURCE:
        raise ValueError("bundle changed")
    return s


def verify():
    size = len(bundle().encode())
    data = (HERE / "train_t4_v1.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != ARTIFACT or len(data) != 7177:
        raise ValueError("different artifact")
    gpu = json.loads(data)
    cpu = json.loads((HERE / "train_cpu_v1.json").read_bytes())
    exact = json.loads((HERE / "tree_exact_v1.json").read_bytes())
    opt = [float(Fraction(t["optimal"])) for t in exact["contexts"]]
    if (
        not gpu["synthetic"]
        or gpu["device"] != "cuda"
        or gpu["hardware"] != "Tesla T4"
        or gpu["gradient"]["coordinates"] != 6912
        or not gpu["gradient"]["manual_max_abs"] < 1e-12
        or not gpu["gradient"]["directional_abs"] < 1e-8
        or len(gpu["fits"]) != 12
        or len(gpu["dp"]) != 16
        or gpu["dp"] != cpu["dp"]
        or max(abs(x - y) for x, y in zip(gpu["dp"], opt, strict=True)) > 1e-14
    ):
        raise ArithmeticError("invalid execution result")
    all_ids = {
        (k, s, t) for k in ("direct", "qvi") for s in (17, 71, 131) for t in (0, 80)
    }
    error = 0.0
    steps = 0
    for a, b in zip(gpu["fits"], cpu["fits"], strict=True):
        all_ids.remove((a["kind"], a["seed"], a["warmup"]))
        for field in (
            "kind",
            "seed",
            "warmup",
            "params",
            "updates",
            "first",
            "exact_contexts",
        ):
            if a[field] != b[field]:
                raise ArithmeticError(field)
        if len(a["first"]) != 16 or a["updates"] != 160:
            raise ArithmeticError("incomplete fit")
        for f in ("hard", "soft", "hard_gap", "worst_context_gap"):
            delta = abs(a[f] - b[f])
            if not math.isfinite(delta) or delta > 1e-12:
                raise ArithmeticError(f)
            error = max(error, delta)
        steps += a["updates"]
    if all_ids:
        raise ArithmeticError("missing run")
    return {
        "source_bytes": size,
        "updates": steps,
        "worst_error": error,
        "device": gpu["hardware"],
    }


if __name__ == "__main__":
    print(verify())
