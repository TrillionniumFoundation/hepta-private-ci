"""Finite exact checks for persistent-memory/fast-state composition."""

import argparse
from fractions import Fraction as Q
import gzip
import hashlib
import json
from pathlib import Path
import platform
import random
import time


def pair(value):
    return [value.numerator, value.denominator]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter_ns()
    rho, c, b = Q(3, 4), Q(1, 2), Q(1, 8)
    eta, umax, residual_max = Q(1, 32), Q(1, 16), Q(1, 128)
    cases, rows = [], []
    for seed in range(16):
        rng = random.Random(2026122100 + seed)
        m, mh, x, xh = Q(0), Q(0), Q(0), Q(1, 8)
        error0, unfolded = abs(xh - x), abs(xh - x)
        filled = False
        for index in range(96):
            # MEM at event k is the explicit input to the fast update.
            u = Q(rng.randint(-32, 32), 32)
            du = Q(rng.randint(-2, 2), 32)
            residual = Q(rng.randint(-1, 1), 128)
            em = abs(mh - m)
            x, xh = rho * x + c * m + b * u, (
                rho * xh + c * mh + b * (u + du) + residual
            )
            unfolded = rho * unfolded + c * em + b * abs(du) + abs(residual)
            uniform = rho ** (index + 1) * error0 + (
                (1 - rho ** (index + 1)) / (1 - rho)
                * (c * eta + b * umax + residual_max)
            )
            assert em <= eta and abs(xh - x) <= unfolded <= uniform
            if index % 17 == 0:
                m, mh, filled, operation = Q(0), Q(0), False, "reset"
            elif not filled:
                m = Q(rng.randint(-32, 32), 32)
                mh, filled, operation = m + Q(rng.randint(-1, 1), 32), True, "write"
            else:
                operation = "hold" if index % 2 else "read"
            assert abs(mh - m) <= eta
            rows.append({"seed": seed, "step": index + 1, "operation": operation,
                         "memory_error_after": pair(abs(mh - m)),
                         "state_error": pair(abs(xh - x)),
                         "unfolded_bound": pair(unfolded), "uniform_bound": pair(uniform)})
        cases.append({"seed": seed, "steps": 96, "final_error": pair(abs(xh - x))})

    error0, error = Q(1, 8), Q(1, 8)
    tight = []
    forcing = c * eta + b * umax + residual_max
    for n in range(1, 97):
        error = rho * error + forcing
        closed = rho ** n * error0 + (1 - rho ** n) * forcing / (1 - rho)
        assert error == closed
        tight.append({"step": n, "error_equals_bound": pair(error)})

    gate = []
    for k in range(1, 17):
        epsilon = Q(1, 2 ** k)
        before, after = 2 * epsilon, Q(2)
        ratio = after / before
        assert ratio == 2 ** k
        gate.append({"epsilon": pair(epsilon), "state_difference": pair(before),
                     "memory_difference": pair(after), "amplification": pair(ratio)})

    evidence = {"schema": "hepta.persistent-memory-composition.finite-checks.v1",
                "status": "PASS", "proof_claim": "finite exact instances only",
                "parameters": {"rho": pair(rho), "c": pair(c), "b": pair(b),
                               "write_error": pair(eta), "input_error": pair(umax),
                               "residual": pair(residual_max)},
                "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "python": platform.python_version(), "platform": platform.platform(),
                "cases": cases, "checked_steps": len(rows),
                "tight_bound_steps": len(tight), "gate_counterexamples": gate,
                "model_or_native_calls": 0, "training_fits": 0,
                "wall_ns": time.perf_counter_ns() - start,
                "completed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    for name, value in [("RESULT.json", evidence), ("TRACE.json.gz", rows),
                        ("TIGHT_BOUND_TRACE.json", tight)]:
        raw = (json.dumps(value, separators=(",", ":")) + "\n").encode()
        (args.output / name).write_bytes(gzip.compress(raw, mtime=0) if name.endswith(".gz") else raw)
    print(json.dumps({k: evidence[k] for k in
                      ("status", "checked_steps", "tight_bound_steps", "wall_ns")}))


if __name__ == "__main__":
    main()
