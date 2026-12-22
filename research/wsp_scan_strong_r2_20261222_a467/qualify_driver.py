"""Small checks for exact-value artifacts and partitioned dev selection, not model results."""
from pathlib import Path
import ast
import hashlib
import json
import math
import os
import tempfile
import numpy as np

ROOT = Path(__file__).resolve().parent


def digest(params):
    h = hashlib.sha256()
    for key in sorted(params):
        h.update(key.encode())
        h.update(params[key].tobytes())
    return h.hexdigest()


def choose(rows):
    return min([{"score": 0, "changed": 0, "index": -1}, *rows],
               key=lambda r: (-r["score"], r["changed"], r["index"]))


def main():
    source = ROOT / "cloud_support.py"
    tree = ast.parse(source.read_text())
    needed = {"clean", "encoded", "pin", "save", "save_child"}
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in needed]
    module = ast.Module(body=selected, type_ignores=[])
    with tempfile.TemporaryDirectory(prefix="scan-r2-driver-") as directory:
        scope = {"Path": Path, "json": json, "os": os, "math": math,
                 "hashlib": hashlib, "EVIDENCE": Path(directory)}
        exec(compile(module, str(source), "exec"), scope)
        base = {"sparse": np.zeros(16, dtype=np.float32), "dense": np.zeros(5, dtype=np.float32)}
        child = {k: v.copy() for k, v in base.items()}
        child["sparse"][3] = -0.0
        child["sparse"][9] = np.nextafter(np.float32(0), np.float32(1))
        child["dense"][:] = np.arange(1, 6, dtype=np.float32)
        rec = scope["save_child"]("qualification", base, child, np, digest)
        assert rec["changed"] == 7
        recovered = {k: v.copy() for k, v in base.items()}
        with np.load(Path(directory) / "candidates/qualification.npz", allow_pickle=False) as data:
            for entry in rec["entries"]:
                if entry["mode"] == "dense":
                    recovered[entry["name"]] = data[entry["values"]].copy()
                else:
                    recovered[entry["name"]].reshape(-1)[data[entry["indices"]]] = data[entry["values"]]
        assert digest(child) == digest(recovered)
        assert all(np.array_equal(child[k].view(np.uint32), recovered[k].view(np.uint32)) for k in child)
    rng = np.random.default_rng(20261222)
    for _ in range(1000):
        rows = [{"score": int(rng.integers(-5, 6)), "changed": int(rng.integers(0, 4)), "index": i}
                for i in range(8)]
        direct = choose(rows)
        local = [choose(rows[:4]), choose(rows[4:])]
        partitioned = choose([r for r in local if r["index"] >= 0])
        assert direct == partitioned
    assert choose([{"score": 0, "changed": 0, "index": 0}])["index"] == -1
    report = {"status": "passed", "exact_value_roundtrip": True,
              "signed_zero_and_subnormal_preserved": True, "selector_partition_cases": 1000,
              "unchanged_base_wins_zero_tie": True, "model_forward_calls": 0,
              "gradient_steps": 0, "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    print(json.dumps(report, sort_keys=True))
    with (ROOT / "DRIVER_QUALIFICATION.json").open("x") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
