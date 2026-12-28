"""Two finite rational illustrations of the proved Reset tail bound.

No model, solver, data fitting, probability sampling or network access.
The search is for a verification length, not for any model parameter.
"""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import resource
import sys
import time


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def main():
    start_wall = time.monotonic()
    start_cpu = time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
    alpha = Fraction(19, 20)
    kappa = Fraction(1)
    epsilon = Fraction(1, 1000)
    multiplier = 1 + kappa / (1 - alpha)
    results = []
    for beta in (Fraction(3, 4), Fraction(99, 100)):
        horizon = 0
        bound = multiplier / (1 - beta)
        previous = None
        while bound > epsilon:
            if horizon >= 6000:
                raise RuntimeError("DECLARED_INTEGER_SEARCH_BOUND")
            previous = bound
            bound *= beta
            horizon += 1
        assert previous is not None and previous > epsilon >= bound
        assert bound == multiplier * beta**horizon / (1 - beta)
        results.append({
            "beta": rational(beta),
            "minimum_integer_horizon_for_this_bound": horizon,
            "bound_at_horizon": rational(bound),
            "bound_at_previous_horizon": rational(previous),
            "bound_float_display_only": float(bound),
            "previous_float_display_only": float(previous),
            "exact_adjacent_inequalities_passed": True,
        })
    result = {
        "schema": "wsp-reset-verification-horizon-exact-examples-v1",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "alpha": rational(alpha), "kappa": rational(kappa),
        "epsilon": rational(epsilon), "reward_bound_M": 1, "initial_mu_w": 1,
        "results": results,
        "new_model_or_optimizer_or_solver_calls": 0,
        "scope": "Exact arithmetic illustrations, not real-checkpoint measurements.",
        "cpu_seconds": time.process_time() - start_cpu,
        "wall_seconds": time.monotonic() - start_wall,
    }
    output = Path(sys.argv[1])
    with output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
    print(json.dumps({"output": str(output), "bytes": output.stat().st_size,
                      "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                      "horizons": [x["minimum_integer_horizon_for_this_bound"] for x in results]}))


if __name__ == "__main__":
    main()
