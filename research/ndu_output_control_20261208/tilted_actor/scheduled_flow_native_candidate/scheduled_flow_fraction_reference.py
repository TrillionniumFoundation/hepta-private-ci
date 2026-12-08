"""One finite law, three schedules, exact value and actor-gradient checks."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


WEIGHTS = (F(2, 5), F(3, 5))
POLICIES = ((F(1, 3), (F(2, 5), F(3, 5))), (F(2, 3), (F(1, 4), F(3, 4))))
TERMINAL = ((F(1), F(2)), (F(3, 2), F(4, 3)))


def factory(beta, q):
    # Sum the original failed-child/retry renewal, not a capped approximation.
    return q / (1 - (1-q)*(1-beta))


def returned_edges(beta, probabilities, child_c):
    """Solve the two transient race/alive states for each returned edge."""
    q = sum((p*c for p, c in zip(probabilities, child_c, strict=True)), F(0))
    alive = [p*c/q for p, c in zip(probabilities, child_c, strict=True)]
    race = [(beta*p*c + beta*(1-q)*a)/(1-(1-beta)*(1-q))
            for p, c, a in zip(probabilities, child_c, alive, strict=True)]
    assert sum(race) == beta/(beta+(1-beta)*q)
    return race


def declared(schedule, policy):
    beta0, beta1 = schedule
    p, rs = policy
    child_c, child_dc = [], []
    for r, utilities in zip(rs, TERMINAL, strict=True):
        q = (1-r)/utilities[0] + r/utilities[1]
        dq = r*(1-r)*(1/utilities[1]-1/utilities[0])
        u = 1-beta1+beta1/q
        du = -beta1*dq/q**2
        child_c.append(1/u)
        child_dc.append(-du/u**2)
    q = (1-p)*child_c[0]+p*child_c[1]
    dq = (p*(1-p)*(child_c[1]-child_c[0]), (1-p)*child_dc[0]+p*child_dc[1])
    u = 1-beta0+beta0/q
    du = tuple(-beta0*d/q**2 for d in dq)
    return 1/u, tuple(-d/u**2 for d in du)


def auxiliary(schedule, policy):
    beta0, beta1 = schedule
    p, rs = policy
    child_c, child_gradient = [], []
    for r, utilities in zip(rs, TERMINAL, strict=True):
        boundary = tuple(1/u for u in utilities)
        q = (1-r)*boundary[0]+r*boundary[1]
        child_c.append(factory(beta1, q))
        edges = returned_edges(beta1, (1-r, r), boundary)
        child_gradient.append(-sum((mass*(F(b)-r) for b, mass in enumerate(edges)), F(0)))
    c = factory(beta0, (1-p)*child_c[0]+p*child_c[1])
    edges = returned_edges(beta0, (1-p, p), child_c)
    gradient = (-sum((mass*(F(a)-p) for a, mass in enumerate(edges)), F(0)),
                sum((mass*g for mass, g in zip(edges, child_gradient, strict=True)), F(0)))
    return c, gradient


def encode(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    return value


def main(output):
    rows = []
    for schedule in ((F(1,2), F(1,2)), (F(1), F(1)), (F(1,4), F(3,4))):
        direct = [declared(schedule, policy) for policy in POLICIES]
        sampled = [auxiliary(schedule, policy) for policy in POLICIES]
        assert [c for c, _ in direct] == [c for c, _ in sampled]
        q = sum((w*c for w, (c, _) in zip(WEIGHTS, direct, strict=True)), F(0))
        gradient = tuple(-sum((w*dc[d] for w, (_, dc) in zip(WEIGHTS, direct, strict=True)), F(0))/q
                         for d in range(2))
        expected = tuple(sum((w*c*g[d]/q for w, (c, g) in zip(WEIGHTS, sampled, strict=True)), F(0))
                         for d in range(2))
        assert expected == gradient
        if schedule == (F(1), F(1)):
            flat_q, flat_score = F(0), [F(0), F(0)]
            for weight, (p, rs) in zip(WEIGHTS, POLICIES, strict=True):
                for a, pa in enumerate((1-p, p)):
                    r = rs[a]
                    for b, pb in enumerate((1-r, r)):
                        mass = weight*pa*pb/TERMINAL[a][b]
                        flat_q += mass
                        flat_score[0] -= mass*(F(a)-p)
                        flat_score[1] -= mass*(F(b)-r)
            assert flat_q == q and tuple(g/q for g in flat_score) == gradient
        rows.append({"schedule": schedule, "public_class_C": [c for c, _ in direct],
                     "global_q": q, "accepted_class_masses": [w*c/q for w, (c, _) in zip(WEIGHTS, direct, strict=True)],
                     "direct_global_logU_gradient": gradient, "two_phase_absorption_expected_gradient": expected})
    result = {"status": "passed", "complete_finite_laws": 1, "public_classes": 2,
              "actor_directions": 2, "schedules": 3, "rows": rows,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "scope": "exact Fraction only; zero RNG/Torch/native/provider/optimizer calls"}
    with Path(output).open("x") as stream:
        json.dump(encode(result), stream, sort_keys=True, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    main(parser.parse_args().output)
