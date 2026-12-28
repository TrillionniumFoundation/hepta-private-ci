"""Reproduce exact F32-neighborhood repair of the observed linear regression."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from dyadic_repair import synthesize


ROOT = Path(__file__).resolve().parent


def ordered_f32_dot(row, vector):
    accumulator = np.float32(0)
    for x, y in zip(row, vector):
        accumulator = np.float32(accumulator + np.float32(np.float32(x) * y))
    return float(accumulator)


def main():
    inputs = (ROOT / "RESULT.json").read_bytes()
    upstream = json.loads(inputs)
    case = next(r for r in upstream["linear_cases"] if r["case"] == "non_axis_aligned_exact_kernel")
    initial = np.array(case["patch"][0], dtype=np.float32)
    rows = case["protected"] + case["keys"]
    rhs = [0, 0, 1]
    protocol = json.loads((ROOT / "REPAIR_PROTOCOL.json").read_text())
    started = time.perf_counter()
    outputs = [
        synthesize(initial, rows, rhs, [1, 2], 2, Fraction(269231, 250000)),
        synthesize(initial, rows, rhs, [1, 2], 2, Fraction(14, 13)),
        synthesize(initial, rows, rhs, [1, 2], 0, Fraction(269231, 250000)),
        synthesize(initial, [[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 0, 0]], [0, 0, 0, 1], [1, 2], 2),
        synthesize(np.array([0, 0, 1], dtype=np.float32), [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 1], [], 0, Fraction(1)),
    ]
    assert [r["status"] for r in outputs] == ["found", "not_found_in_declared_neighborhood", "not_found_in_declared_neighborhood", "infeasible_real_linear_equalities", "found"]
    for name, r in zip(protocol["cases"], outputs):
        r["case"] = name
        if r["candidate"] is not None:
            c = r["candidate"]
            r["candidate_f32_little_endian_sha256"] = hashlib.sha256(c.astype("<f4").tobytes()).hexdigest()
            r["candidate_words_hex"] = [f"{int(v):08x}" for v in c.view(np.uint32)]
            r["candidate"] = c.tolist()
            if name.startswith("bounded"):
                r["ordered_f32_outputs"] = [ordered_f32_dot(row, c) for row in rows]
                r["ordered_f32_outputs_before"] = [ordered_f32_dot(row, initial) for row in rows]
                r["exact_norm_excess_over_real_minimum"] = str(Fraction(r["squared_norm"]) - Fraction(14, 13))
    result = {
        "schema": "hepta.wsp.r22.dyadic_repair_result.v1",
        "upstream_result_sha256": hashlib.sha256(inputs).hexdigest(),
        "protocol_sha256": hashlib.sha256((ROOT / "REPAIR_PROTOCOL.json").read_bytes()).hexdigest(),
        "solver_sha256": hashlib.sha256((ROOT / "dyadic_repair.py").read_bytes()).hexdigest(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cases": outputs,
        "execution_seconds": time.perf_counter() - started,
        "scope": "Exact finite synthesis for a constructed small linear circuit; no nonlinear network or Hepta quality result",
        "quality_evaluation": None,
        "production_activation": False,
    }
    raw = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    out = ROOT / "REPAIR_RESULT.json"
    out.write_bytes(raw)
    print(json.dumps({"output": str(out), "sha256": hashlib.sha256(raw).hexdigest(), "cases": outputs, "execution_seconds": result["execution_seconds"]}, sort_keys=True))


if __name__ == "__main__":
    main()
