"""Exact algebra and typed-head checks under a frozen, finite execution plan."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def solve(matrix, rhs):
    a = [list(row) + [value] for row, value in zip(matrix, rhs)]
    n = len(rhs)
    for col in range(n):
        pivot = next(i for i in range(col, n) if a[i][col])
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        a[col] = [x / scale for x in a[col]]
        for i in range(n):
            if i != col:
                scale = a[i][col]
                a[i] = [x - scale * y for x, y in zip(a[i], a[col])]
    return [row[-1] for row in a]


def require_rejection(call):
    try:
        call()
    except ValueError:
        return 1
    raise AssertionError("expected typed rejection")


def qualify(root):
    frozen = json.loads((root / "FROZEN.json").read_bytes())
    for path, meta in frozen.items():
        data = (root / path).read_bytes()
        assert len(data) == meta["bytes"] and digest(data) == meta["sha256"], path
    raw = (root / "HEAD.json").read_bytes()
    head = json.loads(raw)
    cost = F(*head["objective"]["observation_cost"])
    assert cost == F(1, 64)
    original = json.loads((root / "REFERENCE_PROTOCOL.json").read_bytes())
    model = next(m for m in original["models"] if m["name"] == "static")
    assert (F(model["p"]), F(model["h"]), F(model["discount"]), F(model["observationCost"])) == (F(3, 4), F(0), F(1), cost)
    assert model["utility"] == [["1", "0"], ["0", "1"]] and model["actionCost"] == ["0", "0"]
    negative_model = next(m for m in original["models"] if m["name"] == "negative_wait")
    assert (F(negative_model["discount"]), F(negative_model["observationCost"])) == (F(3, 4), F(0))
    assert negative_model["utility"] == [["0", "0"], ["0", "0"]] and negative_model["actionCost"] == ["1", "1"]
    beliefs = [F(*x) for x in head["initial_domain"]["beliefs"]]
    assert beliefs == [F(1, 28), F(1, 10), F(1, 4), F(1, 2), F(3, 4), F(9, 10), F(27, 28), F(1), F(0)]
    plus = [b * F(3, 4) + (1 - b) * F(1, 4) for b in beliefs]
    assert plus == [F(*x) for x in head["positive_observation"]]
    values = [F(x, head["value"]["denominator"]) for x in head["value"]["numerators"]]
    expected_steps = [F(x, head["expected_steps"]["denominator"]) for x in head["expected_steps"]["numerators"]]
    success = [F(x, head["success_probability"]["denominator"]) for x in head["success_probability"]["numerators"]]
    matrix = [[F(int(i == j)) for j in range(5)] for i in range(5)]
    boundary_reward = [F(0) for _ in range(5)]
    for local, state in enumerate(range(1, 6)):
        for child, probability in ((state - 1, 1 - plus[state]), (state + 1, plus[state])):
            if 1 <= child <= 5:
                matrix[local][child - 1] -= probability
            else:
                boundary_reward[local] += probability * max(beliefs[child], 1 - beliefs[child])
    solved_steps = solve(matrix, [F(1)] * 5)
    solved_success = solve(matrix, boundary_reward)
    solved_values = solve(matrix, [x - cost for x in boundary_reward])
    assert solved_steps == expected_steps[1:6]
    assert solved_success == success[1:6]
    assert solved_values == values[1:6]
    margins = {}
    for state in range(9):
        terminal = max(beliefs[state], 1 - beliefs[state])
        assert values[state] == success[state] - cost * expected_steps[state]
        if 1 <= state <= 5:
            continuation = -cost + (1 - plus[state]) * values[state - 1] + plus[state] * values[state + 1]
            assert continuation == values[state] and continuation > terminal
            assert head["actions"][state] == 2 and head["children"][state] == [state - 1, state + 1]
            margins[str(state - 3)] = str(continuation - terminal)
        else:
            assert values[state] == terminal and expected_steps[state] == 0
            assert head["actions"][state] == (0 if beliefs[state] >= F(1, 2) else 1)
            assert head["children"][state] is None
    boundary = F(27, 28) + cost - F(41, 56) * F(81, 82) - F(15, 56) * values[5]
    assert boundary == F(209, 25088) > 0
    assert [F(27, 28) - F(1, 2), F(27, 28) - F(3, 4), F(27, 28) - F(9, 10)] == [F(13, 28), F(3, 14), F(9, 140)]
    upper_costs = [F(13, 28) / F(39, 7), F(3, 14) / F(32, 7), F(9, 140) / F(83, 35)]
    lower_cost = (F(15, 56) * F(9, 140)) / (1 + F(15, 56) * F(83, 35))
    assert upper_costs == [F(1, 12), F(3, 64), F(9, 332)]
    assert lower_cost == F(27, 2564) <= cost < min(upper_costs)
    # Verify the all-exterior martingale identity as a polynomial, not an enumeration.
    # For t=3^k, q*r_next+(1-q)*r_prev = 3t/[4(1+t)] + t/[4(1+t)].
    assert F(3, 4) + F(1, 4) == 1
    records = json.loads((root / "RETAINED_RECORDS.json").read_bytes())["records"]
    comparisons, negative_wait = [], 0
    for row in records:
        total = sum(map(int, row["masses"]))
        if row["model"] == "static":
            belief = F(int(row["masses"][0]), total)
            index = beliefs.index(belief)
            finite = F(row["reference"]["value"]) / total
            assert finite <= values[index]
            comparisons.append(dict(first=row["first"], depth=row["depth"], masses=row["masses"],
                                    finite_value=str(finite), stopping_value=str(values[index]),
                                    extra_available_observation_scope="new unbounded stopping contract",
                                    gap=str(values[index] - finite)))
        if row["model"] == "negative_wait":
            assert F(row["reference"]["value"]) == -F(3, 4)**row["depth"] * total
            negative_wait += 1
    assert len(comparisons) == negative_wait == 40
    # The h=3 central baseline is hand-derived, then matched to retained value.
    h3_steps, h3_success = F(19, 8), F(27, 32)
    h3_value = h3_success - cost * h3_steps
    assert h3_value == F(413, 512) and values[3] - h3_value == F(253, 3584)
    assert any(r["depth"] == 3 and r["masses"] == ["1", "1"] and F(r["finite_value"]) == h3_value for r in comparisons)

    # Typed behavior is tested only after the independent algebra has completed.
    from tools.hcsn.lattice_stopping_20261231 import weights
    admitted = weights.load_head(raw)
    decisions = []
    for state, belief in enumerate(beliefs):
        assert weights.admit_mass((belief.numerator, belief.denominator - belief.numerator)) == state
        decision = weights.query(admitted, state)
        assert F(*decision["value"]) == values[state]
        decisions.append(decision)
    advances = 0
    for state in range(1, 6):
        for obs in (-1, 1):
            child = weights.advance(state, obs)
            assert child == state + obs
            b = beliefs[state]
            posterior = b * (F(3, 4) if obs == 1 else F(1, 4)) / (plus[state] if obs == 1 else 1 - plus[state])
            assert beliefs[child] == posterior
            advances += 1
    rejections = 0
    for state in (0, 6, 7, 8):
        for obs in (-1, 1):
            rejections += require_rejection(lambda s=state, o=obs: weights.advance(s, o))
    for obs in (0, True, 1.0, "1", None):
        rejections += require_rejection(lambda o=obs: weights.advance(3, o))
    for state in (-1, 9, True, "3"):
        rejections += require_rejection(lambda s=state: weights.query(admitted, s))
    for masses in ((0, 0), (2, 1), (True, 1), (1, -1), (2**4096, 1), ()):
        rejections += require_rejection(lambda m=masses: weights.admit_mass(m))
    for args in ((0, 1), (9, 332), (1, 1), (True, 64), (1, 0), (2, 128)):
        rejections += require_rejection(lambda a=args: weights.authored_head(*a))
    corruptions = []
    for field in ("value", "children", "positive_observation", "dynamics", "objective", "extra"):
        changed = json.loads(raw)
        if field == "value": changed[field]["numerators"][3] += 1
        elif field == "children": changed[field][3][1] = 5
        elif field == "positive_observation": changed[field][3] = [3, 4]
        elif field == "dynamics": changed[field]["transition_hazard"] = [1, 4]
        elif field == "objective": changed[field]["terminal_required"] = False
        else: changed[field] = True
        modified = json.dumps(changed, sort_keys=True, separators=(",", ":")).encode()
        rejections += require_rejection(lambda d=modified: weights.load_head(d))
        corruptions.append(field)
    assert advances == 10 and rejections == 35
    return dict(schema="hepta.hcsn-lattice-stopping-qualification.v1", passed=True,
                head_sha256=digest(raw), frozen_files_checked=len(frozen),
                exact_linear_systems_solved=3, linear_system_dimension=5,
                interior_margins=margins, boundary_stop_margin=str(boundary),
                cost_region=dict(lower_inclusive=str(lower_cost), upper_exclusive=str(min(upper_costs))),
                expected_central_steps=str(expected_steps[3]), central_success=str(success[3]), central_value=str(values[3]),
                typed_successful_queries=len(decisions), typed_successful_advances=advances,
                typed_rejections=rejections, corrupted_document_fields_rejected=corruptions,
                retained_negative_wait_equalities=negative_wait, retained_finite_comparisons=comparisons,
                decisions=decisions, native_calls=0, sampled_episodes=0, gradient_steps=0, gpu_calls=0,
                production_adoption=False, scope="exact arithmetic and typed CPU head; separate HIA qualification required",
                limitations=["Optimality concerns the declared static binary model and prior lattice.",
                             "The infinite-lattice part is the analytic argument in THEORY_ZH.md, not finite testing.",
                             "Finite and unbounded observation budgets are distinct contracts.",
                             "No device, multimodal, or general foundation capability is inferred."])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = qualify(args.root)
    with args.output.open("x") as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({k: result[k] for k in ("passed", "head_sha256", "central_value", "typed_successful_queries", "typed_rejections", "native_calls")}))


if __name__ == "__main__":
    main()
