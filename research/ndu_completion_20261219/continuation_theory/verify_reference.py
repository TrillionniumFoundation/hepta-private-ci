"""Independent terminal-law enumeration and exact quantizer checks."""

import hashlib
import json
import random
import sys
from decimal import Decimal, localcontext
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from quantization import direct_tv_bound, quantize, reserved_tv_bound
from quantization import total_variation, trajectory_tv_bound
from risk_frontier import Action, Branch, Decision, Terminal, choose, frontier, round_selected


def compositions(total, length):
    if length == 1:
        yield (total,)
    else:
        for head in range(total + 1):
            for tail in compositions(total - head, length - 1):
                yield (head,) + tail


def all_terminal_laws(model, node):
    """Enumerate every deterministic history policy without Bellman pruning."""
    current = model[node]
    if isinstance(current, Terminal):
        return [((F(1), current.failure, current.moment),)]
    laws = []
    for action in current.actions:
        children = [all_terminal_laws(model, b.child) for b in action.branches]
        for alternatives in product(*children):
            atoms = []
            for branch, child in zip(action.branches, alternatives):
                atoms.extend((branch.probability * p, failure, branch.factor * m)
                             for p, failure, m in child)
            laws.append(tuple(atoms))
    return laws


def stats(law):
    assert sum(p for p, _, _ in law) == 1
    return (sum(p * f for p, f, _ in law),
            sum(p * m for p, _, m in law))


def selected_law(model, node, plan):
    """Read the emitted contingent plan and propagate raw terminal atoms."""
    current = model[node]
    if isinstance(current, Terminal):
        assert plan == ("terminal", node)
        return ((F(1), current.failure, current.moment),)
    assert plan[0:2] == ("action", node)
    action, = (a for a in current.actions if a.name == plan[2])
    children = dict(plan[3])
    assert set(children) == {b.observation for b in action.branches}
    atoms = []
    for b in action.branches:
        atoms.extend((b.probability * p, f, b.factor * m)
                     for p, f, m in selected_law(model, b.child, children[b.observation]))
    return tuple(atoms)


def brute_best(raw_points, budget):
    """Intersect all one/two-plan segments with the risk half plane."""
    values = [m for risk, m in raw_points if risk <= budget]
    for i, (risk_a, moment_a) in enumerate(raw_points):
        for risk_b, moment_b in raw_points[i + 1:]:
            if min(risk_a, risk_b) < budget < max(risk_a, risk_b):
                weight_b = (budget - risk_a) / (risk_b - risk_a)
                values.append(moment_a + weight_b * (moment_b - moment_a))
    return min(values) if values else None


def model_case(seed, depth=3):
    rng, model = random.Random(seed), {}

    def grow(key, left):
        if left == 0:
            model[key] = Terminal(F(rng.randrange(5), 4), F(rng.randrange(1, 9), 4))
            return
        actions = []
        for a in range(2):
            first = F(rng.randrange(1, 4), 4)
            children = []
            for j, probability in enumerate((first, 1 - first)):
                child = f"{key}.{a}.{j}"
                grow(child, left - 1)
                children.append(Branch(f"observed-{j}", probability, child,
                                       F(rng.randrange(4, 9), 4)))
            actions.append(Action(f"action-{a}", tuple(children)))
        model[key] = Decision(tuple(actions))

    grow("root", depth)
    return model


def run():
    counts = {"quantizer_vectors": 0, "closest_integer_oracles": 0,
              "risk_models": 0, "risk_queries": 0, "terminal_laws": 0,
              "selected_plan_replays": 0, "edge_cases": 0}
    largest = {}
    for k in range(1, 6):
        legal = tuple(range(k))
        for numerators in compositions(8, k):
            p = tuple(F(n, 8) for n in numerators)
            for shares in (16, 64, 256):
                for scheme in ("direct", "reserve-one"):
                    n = quantize(p, legal, shares, scheme)
                    q = tuple(F(i, shares) for i in n)
                    tv = total_variation(p, q)
                    bound = (direct_tv_bound(k, shares) if scheme == "direct"
                             else reserved_tv_bound(p, legal, shares))
                    assert sum(n) == shares and tv <= bound
                    if scheme == "direct":
                        assert all(n[i] == 0 for i in legal if p[i] == 0)
                    counts["quantizer_vectors"] += 1
                    key = f"{scheme}:k{k}:M{shares}"
                    largest[key] = max(largest.get(key, F(0)), tv)
    for shares in range(4, 9):
        for numerators in compositions(5, 3):
            p = tuple(F(n, 5) for n in numerators)
            chosen = quantize(p, (0, 1, 2), shares)
            error = total_variation(p, tuple(F(n, shares) for n in chosen))
            optimum = min(total_variation(p, tuple(F(n, shares) for n in alternative))
                          for alternative in compositions(shares, 3))
            assert error == optimum
            counts["closest_integer_oracles"] += 1
    raw_sizes, pruned_sizes = [], []
    for seed in range(8):
        model = model_case(73419 + seed)
        points, work = frontier(model, "root")
        laws = all_terminal_laws(model, "root")
        raw = sorted(set(map(stats, laws)))
        oracle_frontier = {(r, m) for r, m in raw
                           if not any(r2 <= r and m2 <= m and (r2, m2) != (r, m)
                                      for r2, m2 in raw)}
        assert {(p.failure, p.moment) for p in points} == oracle_frontier
        raw_sizes.append(len(laws))
        pruned_sizes.append(len(points))
        counts["risk_models"] += 1
        counts["terminal_laws"] += len(laws)
        for j in range(17):
            budget = F(j, 16)
            answer = choose(points, budget)
            expected = brute_best(raw, budget)
            assert (answer.moment if answer else None) == expected
            if answer:
                atoms = []
                for weight, plan in answer.components:
                    atoms.extend((weight * p, f, m)
                                 for p, f, m in selected_law(model, "root", plan))
                assert stats(atoms) == (answer.failure, answer.moment)
                assert answer.failure <= budget and len(answer.components) <= 2
                counts["selected_plan_replays"] += 1
            counts["risk_queries"] += 1
    risk_model = {
        "root": Decision((Action("observe", (Branch("hard", F(1, 10), "hard"),
                                               Branch("easy", F(9, 10), "easy"))),)),
        "hard": Decision((Action("repair", (Branch("done", F(1), "safe"),)),
                          Action("cheap", (Branch("done", F(1), "bad"),)))),
        "safe": Terminal(F(0), F(1)), "bad": Terminal(F(1), F(1, 4)),
        "easy": Terminal(F(0), F(1, 2)),
    }
    points, _ = frontier(risk_model, "root")
    middle = choose(points, F(1, 20))
    assert middle.failure == F(1, 20) and middle.moment == F(41, 80)
    assert choose(points, F(0)).moment == F(11, 20)
    assert choose(points, F(1, 10)).moment == F(19, 40)
    assert choose(frontier({"root": Terminal(F(1, 4), F(1))}, "root")[0], F(1, 8)) is None
    assert quantize((1, 0), (0, 1), 16, "reserve-one") == (15, 1)
    assert quantize((1, 0), (0, 1), 16, "direct") == (16, 0)
    assert quantize((F(1023, 1024), F(1, 1024)), (0, 1), 16, "reserve-one") == (15, 1)
    assert quantize((F(1023, 1024), F(1, 1024)), (0, 1), 16, "direct") == (16, 0)
    assert trajectory_tv_bound((F(1, 16), F(1, 16))) == F(31, 256)
    rounded = round_selected(points, middle, 3)
    assert rounded.failure == F(1, 30) and rounded.moment == F(21, 40)
    assert rounded.failure <= middle.failure and rounded.moment >= middle.moment
    counts["edge_cases"] += 11
    invalid_models = [
        {"root": Decision((Action("loop", (Branch("seen", F(1), "root"),)),))},
        {"root": Decision((Action("hidden", (Branch("same", F(1, 2), "a"),
                                             Branch("same", F(1, 2), "b"))),)),
         "a": Terminal(F(0), F(1)), "b": Terminal(F(1), F(1))},
    ]
    for model in invalid_models:
        try:
            frontier(model, "root")
        except ValueError:
            counts["edge_cases"] += 1
        else:
            raise AssertionError("invalid history/model accepted")
    for inexact_budget in (0.5, False):
        try:
            choose(points, inexact_budget)
        except ValueError:
            counts["edge_cases"] += 1
        else:
            raise AssertionError("inexact risk budget accepted")
    with localcontext() as ctx:
        ctx.prec = 80
        ce = -(Decimal(41) / Decimal(80)).ln()
    here = Path(__file__).parent
    return {"schema": "ndu-control-reference-v1", "passed": True,
            "scope": "Exact finite known-model arithmetic; no neural or population claim",
            "counts": counts, "raw_terminal_policies_per_case": raw_sizes,
            "pruned_points_per_case": pruned_sizes,
            "grid_max_tv": {k: str(v) for k, v in sorted(largest.items())},
            "risk_allocation_example": {"failure": str(middle.failure),
                                        "moment": str(middle.moment),
                                        "ce_decimal_diagnostic": str(ce)},
            "source_sha256": {name: hashlib.sha256((here / name).read_bytes()).hexdigest()
                              for name in ("quantization.py", "risk_frontier.py", "verify_reference.py")}}


if __name__ == "__main__":
    result = run()
    target = Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).with_name("reference_results.json")
    target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": result["passed"], "counts": result["counts"],
                      "result": str(target)}, sort_keys=True))
