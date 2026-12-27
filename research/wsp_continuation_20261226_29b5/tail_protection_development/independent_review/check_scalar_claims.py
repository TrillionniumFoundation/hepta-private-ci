"""Exact checks of supplied illustrative claims; no world or model execution."""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import time


def cvar(atoms, tau=F(1, 20)):
    assert sum(atoms.values(), F()) == 1 and all(p > 0 for p in atoms.values())
    return min(t + sum((p * max(loss - t, 0) for loss, p in atoms.items()), F()) / tau for t in atoms)


def main():
    cpu, wall = time.process_time(), time.monotonic()
    distributions = [
        {F(1): F(1, 20), F(-1): F(19, 20)}, {F(-1): F(1)},
        {F(2): F(1, 100), F(-1): F(99, 100)}, {F(2): F(1, 100), F(1): F(99, 100)},
        {F(2): F(1, 200), F(-1): F(199, 200)},
        {F(2): F(1, 200), F(1): F(19, 200), F(-1): F(9, 10)},
    ]
    values = [cvar(x) for x in distributions]
    assert values == [F(1), F(-1), F(-2, 5), F(6, 5), F(-7, 10), F(11, 10)]
    exponential_lower = sum((F(11**k, math.factorial(k)) for k in range(65)), F())
    error_bound = F(40) / exponential_lower
    assert error_bound < F(1, 1000)
    mean_linear, tail_linear = F(7 * 4 * 11, 3 * 511), F(7 * 11, 3 * 511)
    assert mean_linear == F(308, 1533) and tail_linear == F(77, 1533)
    delta = F(1, 20000)
    def rank(m):
        q = (m + 1) * (1 - delta)
        return -(-q.numerator // q.denominator)
    assert rank(19998) == 19999 and rank(19999) == 19999
    raw = Path(__file__).read_bytes()
    result = {
        "schema": "hepta.wsp.tail-guard-supplied-scalar-claims.v1", "passed": True,
        "source": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
        "counterexample_CVaRs_exact": [str(v) for v in values],
        "twenty_coordinate_family_error_bound_exact": str(error_bound),
        "twenty_coordinate_family_error_bound_float_diagnostic": float(error_bound),
        "mean_linear_penalty_exact": str(mean_linear), "tail_linear_penalty_exact": str(tail_linear),
        "minimum_calibration_count_to_avoid_forced_rank_m_plus_1": 19999,
        "rank_condition_does_not_guarantee_score_less_than_one": True,
        "new_models": 0, "new_worlds": 0, "new_PMFS": 0, "new_native_calls": 0,
        "scope": "Six explicitly supplied scalar atom distributions and rational budget/rank arithmetic only; no sampled or E6 world, policy PMF, model execution, or threshold selection.",
        "CPU_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall,
    }
    out = Path(__file__).parent / "SCALAR_CHECKS.public.json"
    assert not out.exists()
    out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"passed": True, "CPU_seconds": result["CPU_seconds"], "bytes": out.stat().st_size, "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
