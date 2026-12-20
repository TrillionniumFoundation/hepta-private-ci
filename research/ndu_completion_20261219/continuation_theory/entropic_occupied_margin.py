"""Exact finite checks of cost-weighted occupied Bellman margins, without model calls."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import random
import time

HERE = Path(__file__).resolve().parent


def action(model, t, s, a, value):
    return sum(model["p"][t][s][a][y] * model["cost_factor"][t][s][a][y] * value[y]
               for y in range(2))


def backward(model, frozen=False):
    value = [None] * 4
    value[3] = model["terminal"]
    policy = []
    for t in range(2, -1, -1):
        choices = [min(range(1 if frozen else 2),
                       key=lambda a: action(model, t, s, a, value[t+1])) for s in range(2)]
        value[t] = [action(model, t, s, choices[s], value[t+1]) for s in range(2)]
        policy.insert(0, choices)
    return value, policy


def path_value(model, policy):
    """Independent complete state-path evaluation: no Bellman helper is called."""
    total = F(0)
    for path in itertools.product(range(2), repeat=4):
        weight = F(1, 2)
        for t, (s, y) in enumerate(zip(path[:-1], path[1:], strict=True)):
            a = policy[t][s]
            weight *= model["p"][t][s][a][y]
            weight *= model["cost_factor"][t][s][a][y]
        total += weight * model["terminal"][path[-1]]
    return total


def occupation(model, policy, weighted):
    rows = [[F(1, 2), F(1, 2)]]
    for t in range(3):
        row = [F(0), F(0)]
        for s, y in itertools.product(range(2), repeat=2):
            a = policy[t][s]
            factor = model["cost_factor"][t][s][a][y] if weighted else F(1)
            row[y] += rows[-1][s] * model["p"][t][s][a][y] * factor
        rows.append(row)
    return rows


def make_model(rng, plan):
    probabilities, costs = [], []
    factors = list(map(F, plan["nonnegative_cost_exponential_factors"]))
    for _ in range(3):
        layer_p, layer_c = [], []
        for _ in range(2):
            state_p, state_c = [], []
            for _ in range(2):
                p = F(rng.randrange(9), 8)
                state_p.append([p, 1-p])
                state_c.append([rng.choice(factors), rng.choice(factors)])
            layer_p.append(state_p)
            layer_c.append(state_c)
        probabilities.append(layer_p)
        costs.append(layer_c)
    return {"p": probabilities, "cost_factor": costs,
            "terminal": [F(rng.choice(plan["terminal_exponential_values"])) for _ in range(2)]}


def main(out):
    started = time.perf_counter()
    plan_raw = (HERE / "ENTROPIC_MARGIN_PLAN.json").read_bytes()
    plan = json.loads(plan_raw)
    assert (plan["states"], plan["horizon"], plan["actions"], plan["frozen_action"]) == (2, 3, 2, 0)
    assert not out.exists()
    rng = random.Random(plan["seed"])
    results, enumerated = [], 0
    for index in range(plan["models"]):
        model = make_model(rng, plan)
        vf, pf = backward(model, frozen=True)
        vo, po = backward(model)
        greedy = [[min(range(2), key=lambda a: action(model, t, s, a, vf[t+1]))
                   for s in range(2)] for t in range(3)]
        margins = [[vf[t][s] - action(model, t, s, greedy[t][s], vf[t+1])
                    for s in range(2)] for t in range(3)]
        assert all(x >= 0 for row in margins for x in row)
        frozen, improved, optimal = (path_value(model, p) for p in (pf, greedy, po))
        enumerated_values = []
        for bits in itertools.product(range(2), repeat=6):
            enumerated_values.append(path_value(model, [list(bits[2*t:2*t+2]) for t in range(3)]))
        enumerated += len(enumerated_values)
        assert optimal == min(enumerated_values) == sum(vo[0], F(0)) / 2
        assert frozen == sum(vf[0], F(0)) / 2
        occupied = occupation(model, greedy, weighted=True)
        greedy_margin = sum(occupied[t][s] * margins[t][s] for t in range(3) for s in range(2))
        assert frozen - improved == greedy_margin >= 0
        frozen_occupied = occupation(model, pf, weighted=True)
        single_time = []
        for t in range(3):
            hybrid = [row[:] for row in pf]
            hybrid[t] = greedy[t]
            value = path_value(model, hybrid)
            margin = sum(frozen_occupied[t][s] * margins[t][s] for s in range(2))
            assert frozen - value == margin >= 0 and optimal <= value
            single_time.append(margin)
        physical = occupation(model, greedy, weighted=False)
        unweighted = sum(physical[t][s] * margins[t][s] for t in range(3) for s in range(2))
        results.append({"model": index, "frozen_exponential_value": str(frozen),
                        "full_exponential_value": str(optimal), "greedy_improved_value": str(improved),
                        "greedy_cost_weighted_margin": str(greedy_margin),
                        "unweighted_physical_margin": str(unweighted),
                        "single_time_frozen_margins": list(map(str, single_time)),
                        "wrong_frozen_sum_exceeds_full_improvement": sum(single_time) > frozen-optimal,
                        "cost_weight_required_for_this_identity": unweighted != greedy_margin})
    # Two substantive steps plus one identity step, evaluated through complete paths.
    half, bad, good = [F(1, 2), F(1, 2)], [F(1), F(0)], [F(0), F(1)]
    counter_model = {"p": [[ [half, good], [half, good] ],
                            [ [bad, good], [good, good] ],
                            [ [bad, bad], [good, good] ]],
                     "cost_factor": [[[[F(1), F(1)] for _ in range(2)] for _ in range(2)] for _ in range(3)],
                     "terminal": [F(1), F(1, 2)]}
    cvf, cpf = backward(counter_model, frozen=True)
    _, cpo = backward(counter_model)
    cfrozen, cfull = path_value(counter_model, cpf), path_value(counter_model, cpo)
    root_margin = cvf[0][0] - min(action(counter_model, 0, 0, a, cvf[1]) for a in range(2))
    later_margin = F(1, 2)*(cvf[1][0]-min(action(counter_model, 1, 0, a, cvf[2]) for a in range(2)))
    counter = {"frozen_value": cfrozen, "full_value": cfull,
               "root_margin": root_margin, "frozen_later_margin": later_margin}
    assert counter["frozen_value"]-counter["full_value"] == F(1, 4)
    assert counter["root_margin"]+counter["frozen_later_margin"] == F(1, 2)
    result = {"schema": "hepta.ndu.entropic-occupied-margin-exact-result.v1", "passed": True,
              "plan_sha256": hashlib.sha256(plan_raw).hexdigest(),
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "models": len(results), "enumerated_policy_values": enumerated,
              "single_time_hybrids": 3*len(results), "all_exact_fraction_checks_passed": True,
              "cost_weight_required_models": sum(x["cost_weight_required_for_this_identity"] for x in results),
              "wrong_frozen_sum_overshoot_models": sum(x["wrong_frozen_sum_exceeds_full_improvement"] for x in results),
              "explicit_counterexample": {k: str(v) for k, v in counter.items()},
              "rows": results, "actual_wall_seconds": time.perf_counter()-started,
              "model_calls": 0, "sealed_targets_read": False}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    main(parser.parse_args().out)
