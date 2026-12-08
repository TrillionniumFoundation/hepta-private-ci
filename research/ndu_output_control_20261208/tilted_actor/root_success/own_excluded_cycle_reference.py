"""One proper-pair law: exact own-excluded stopped-cycle moments, no sampling."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def exact(value):
    if isinstance(value, F):
        return {"fraction": str(value), "decimal": float(value)}
    if isinstance(value, dict):
        return {key: exact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [exact(item) for item in value]
    return value


def main(output):
    lam, n = F(1, 100), 8
    rows = []
    for y1 in (1, -1):
        for y2 in (1, -1):
            a1, a2, b = 1-lam*(y1 != 1), 1-lam*(y2 != 1), 1-lam*(y1 != y2)
            s1, s2 = F(y1, 2), F(y2, 2)
            x = (5-a1-a2+b)/6
            d = ((b-a1)*s1+(b-a2)*s2)/6
            center = (x-F(2, 3))*(s1+s2)
            assert -d == -center+((1-a2)*s1+(1-a1)*s2)/6
            rows.append((F(1, 4), x, d))
    q = sum(p*x for p, x, _ in rows)
    derivative = sum(p*d for p, _, d in rows)
    v = sum(p*d*d for p, _, d in rows)
    a = sum(p*(1-x)*d for p, x, d in rows)
    assert derivative == -lam/12 and v == lam*lam/96 and a == -lam*(2-lam)/72
    mean = second = cost = F(0)
    for _ in range(n):
        mnext = snext = cnext = F(0)
        for p, x, d in rows:
            for accepted, probability in ((0, 1-x), (1, x)):
                cont, weight = 1-accepted, p*probability
                mnext += weight*(-d+cont*mean)
                snext += weight*(d*d-2*d*cont*mean+cont*second)
                cnext += weight*(1+cont*cost)
        mean, second, cost = mnext, snext, cnext
    r, h = 1-q, (1-(1-q)**n)/q
    coefficient = (h-n*r**(n-1))/q
    assert mean == -h*derivative and cost == h
    assert second == h*v+2*coefficient*a*derivative
    uncapped_variance = v/q+(2*a*derivative-derivative**2)/q**2
    assert uncapped_variance == lam*lam*(16-5*lam)/(3456*q*q)
    assert 0 <= second <= F(15, 4)*v
    assert 0 <= v/q+2*a*derivative/q**2 <= F(15, 4)*v
    result = {"schema": "hepta.own-excluded-cycle.single-law-exact-reference.v1", "status": "passed",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "lambda": lam, "q": q, "q_derivative": derivative, "root_D_second_moment": v,
        "failed_root_cross_moment": a, "cap": n, "cap_mean": mean, "cap_second_moment": second,
        "cap_variance": second-mean*mean, "cap_cost": cost,
        "uncapped_variance": uncapped_variance, "uncapped_cost": 1/q,
        "exact_per_root_centered_to_own_identity": True,
        "new_work": "existing_own_excluded_root_gradient_composed_with_stopped_cycle",
        "random_draws": 0, "neural_calls": 0, "provider_calls": 0, "optimizer_updates": 0}
    with Path(output).open("x") as stream:
        json.dump(exact(result), stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")
    print(json.dumps({"status": "passed", "output": str(Path(output).resolve())}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    main(parser.parse_args().output)
