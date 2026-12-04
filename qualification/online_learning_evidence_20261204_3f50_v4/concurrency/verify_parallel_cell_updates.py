"""Exact finite counterexamples; not a native Cell or model benchmark."""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import time


def objective(w):
    return (sum(w) - 1) ** 2 / 2 + sum(x * x for x in w) / 8


def gradient(w):
    return [sum(w) - 1 + x / 4 for x in w]


def step(w, eta):
    return [x - eta * g / F(5, 4) for x, g in zip(w, gradient(w))]


def encoded(x):
    if isinstance(x, F):
        return {"numerator": x.numerator, "denominator": x.denominator}
    if isinstance(x, list):
        return [encoded(y) for y in x]
    if isinstance(x, dict):
        return {k: encoded(v) for k, v in x.items()}
    return x


def main():
    start_wall = time.monotonic()
    start_cpu = time.process_time()
    zero = [F(0)] * 3
    optimum = [F(4, 13)] * 3
    assert gradient(optimum) == [F(0)] * 3
    assert objective(optimum) == F(1, 26)
    single = [[F(4, 5) if j == i else F(0) for j in range(3)] for i in range(3)]
    assert all(objective(w) == F(1, 10) for w in single)
    parallel = step(zero, F(1))
    damped = step(zero, F(1, 2))
    assert objective(zero) == F(1, 2)
    assert objective(parallel) == F(61, 50)
    assert objective(damped) == F(2, 25)
    paths = {}
    for label, eta in [("undamped", F(1)), ("damped", F(1, 2))]:
        w = zero
        records = []
        for iteration in range(13):
            records.append({"iteration": iteration, "weights": w, "objective": objective(w)})
            nxt = step(w, eta)
            ratio = F(-8, 5) if eta == 1 else F(-3, 10)
            assert all(nxt[i] - optimum[i] == ratio * (w[i] - optimum[i]) for i in range(3))
            if eta == F(1, 2):
                assert objective(nxt) < objective(w)
            else:
                assert objective(nxt) > objective(w)
            w = nxt
        paths[label] = records

    # Verify the exact quadratic descent identity and a valid upper bound on
    # an asymmetric finite grid. The general result is proved in the report.
    identity_checks = 0
    for a in [F(-1), F(0), F(2)]:
        for b in [F(-2), F(1, 3), F(1)]:
            for c in [F(-1, 2), F(0), F(3)]:
                w = [a, b, c]
                g = gradient(w)
                eta = F(1, 2)
                direction = [-eta * x / F(5, 4) for x in g]
                exact = sum(x * y for x, y in zip(g, direction)) + sum(direction) ** 2 / 2 + sum(x * x for x in direction) / 8
                difference = objective(step(w, eta)) - objective(w)
                assert difference == exact
                bound = -eta * (1 - eta * F(13, 5) / 2) * sum(x * x / F(5, 4) for x in g)
                assert difference <= bound
                identity_checks += 1

    # One scalar gradient delayed by exactly one generation. The characteristic
    # polynomial z^2-z+3/2 has conjugate roots of squared modulus 3/2 > 1.
    alpha = F(3, 2)
    old = F(1)
    current = F(1)
    delayed = [{"iteration": -1, "error": old}, {"iteration": 0, "error": current}]
    for iteration in range(1, 13):
        old, current = current, current - alpha * old
        delayed.append({"iteration": iteration, "error": current})
    synchronous = [(1 - alpha) ** iteration for iteration in range(13)]
    assert 1 - 4 * alpha == -5
    assert alpha > 1

    result = {
        "schema": "parallel-cell-update-exact-boundaries-v1",
        "scope": "Three scalar additive linear Cells; frozen features/target, exact real-rational arithmetic, lambda=1/4. No nonlinear/Q24/native/runtime model claim.",
        "single_cell_optima_objective": [objective(w) for w in single],
        "zero_objective": objective(zero),
        "joint_optimum": optimum,
        "joint_optimum_objective": objective(optimum),
        "parallel_first_objective": objective(parallel),
        "damped_first_objective": objective(damped),
        "normalized_hessian_eigenvalues": [F(13, 5), F(1, 5), F(1, 5)],
        "undamped_error_eigenvalues": [F(-8, 5), F(4, 5), F(4, 5)],
        "damped_error_eigenvalues": [F(-3, 10), F(9, 10), F(9, 10)],
        "paths": paths,
        "quadratic_identity_and_bound_checks": identity_checks,
        "one_generation_delay": {"alpha": alpha, "characteristic_discriminant": F(-5), "root_modulus_squared": F(3, 2), "errors": delayed, "no_delay_errors": synchronous},
        "model_calls": 0,
        "gpu_calls": 0,
        "native_cell_calls": 0,
        "wall_seconds": time.monotonic() - start_wall,
        "cpu_seconds": time.process_time() - start_cpu,
        "max_rss_linux_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    destination = Path(__file__).with_name("EXACT_PARALLEL_UPDATE_RESULTS.json")
    with destination.open("x") as output:
        json.dump(encoded(result), output, ensure_ascii=False, indent=2)
        output.write("\n")
    raw = destination.read_bytes()
    print(json.dumps({"path": str(destination), "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "wall_seconds": result["wall_seconds"], "cpu_seconds": result["cpu_seconds"], "max_rss_linux_kib": result["max_rss_linux_kib"]}))


if __name__ == "__main__":
    main()
