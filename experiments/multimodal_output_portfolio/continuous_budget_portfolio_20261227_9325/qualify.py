"""Compare breakpoint allocation to exhaustive independent face solves."""
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import random
import time
from allocator import Problem, solve, check_kkt


HERE = Path(__file__).resolve().parent


def gaussian(matrix, rhs):
    n = len(rhs)
    if n == 0:
        return ()
    rows = [list(a) + [b] for a, b in zip(matrix, rhs)]
    for column in range(n):
        pivot = next((i for i in range(column, n) if rows[i][column]), None)
        if pivot is None:
            return None
        rows[column], rows[pivot] = rows[pivot], rows[column]
        scale = rows[column][column]
        rows[column] = [v / scale for v in rows[column]]
        for i in range(n):
            if i != column:
                scale = rows[i][column]
                rows[i] = [a - scale * b for a, b in zip(rows[i], rows[column])]
    return tuple(row[-1] for row in rows)


def face_oracle(p):
    n = len(p.marginal)
    best = None
    examined = feasible = 0
    for states in itertools.product((0, 1, 2), repeat=n):
        free = [i for i, state in enumerate(states) if state == 1]
        fixed = {i: p.upper[i] if state == 2 else F(0)
                 for i, state in enumerate(states) if state != 1}
        fixed_use = sum((p.resource[i] * r for i, r in fixed.items()), F(0))
        for budget_active in (False, True):
            examined += 1
            count = len(free) + int(budget_active)
            matrix = [[F(0) for _ in range(count)] for _ in range(count)]
            rhs = [F(0) for _ in range(count)]
            for j, i in enumerate(free):
                matrix[j][j] = p.curvature[i]
                rhs[j] = p.marginal[i]
                if budget_active:
                    matrix[j][-1] = p.resource[i]
                    matrix[-1][j] = p.resource[i]
            if budget_active:
                rhs[-1] = p.budget - fixed_use
                if not free:
                    if fixed_use != p.budget:
                        continue
                    vector = ()
                else:
                    vector = gaussian(matrix, rhs)
            else:
                vector = gaussian(matrix, rhs)
            if vector is None:
                continue
            rates = [F(0) for _ in range(n)]
            for i, r in fixed.items():
                rates[i] = r
            for j, i in enumerate(free):
                rates[i] = vector[j]
            used = sum((k * r for k, r in zip(p.resource, rates)), F(0))
            if used > p.budget or any(not 0 <= r <= u for r, u in zip(rates, p.upper)):
                continue
            if budget_active and used != p.budget:
                continue
            feasible += 1
            objective = sum((a * r - d * r * r / 2 for a, d, r in
                             zip(p.marginal, p.curvature, rates)), F(0))
            if best is None or objective > best[0]:
                best = (objective, tuple(rates))
    if best is None:
        raise ArithmeticError("No feasible oracle point although idle is feasible")
    return best, examined, feasible


def encoded(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, (tuple, list)):
        return [encoded(x) for x in value]
    if isinstance(value, dict):
        return {k: encoded(v) for k, v in value.items()}
    return value


def main():
    start = time.perf_counter()
    rng = random.Random(93254713)
    fixtures = [
        Problem((F(4, 5), F(7, 10), F(3, 5), F(1, 2)), (F(1),) * 4,
                (F(1),) * 4, (F(1),) * 4, F(1), F(1, 20)),
        Problem((F(-1), F(-2)), (F(1), F(2)), (F(1), F(3)), (F(1), F(2)), F(3)),
        Problem((F(1), F(2)), (F(1), F(2)), (F(1), F(3)), (F(0), F(2)), F(0)),
        Problem((F(1), F(2)), (F(1), F(2)), (F(1), F(3)), (F(1), F(2)), F(20)),
    ]
    for _ in range(32):
        n = rng.randint(1, 4)
        fixtures.append(Problem(
            tuple(F(rng.randint(-6, 12), 7) for _ in range(n)),
            tuple(F(rng.randint(1, 9), 5) for _ in range(n)),
            tuple(F(rng.randint(1, 7), 3) for _ in range(n)),
            tuple(F(rng.randint(0, 7), 4) for _ in range(n)),
            F(rng.randint(0, 20), 6), F(rng.randint(0, 4), 10),
        ))
    cases = []
    faces = feasible = activation_variants = 0
    for index, p in enumerate(fixtures):
        answer = solve(p)
        oracle, count, admissible = face_oracle(p)
        faces += count
        feasible += admissible
        assert answer["continuous_gross_value"] == oracle[0]
        assert answer["continuous_rates"] == oracle[1]
        assert answer["net_improvement_over_idle"] == max(F(0), oracle[0] - p.activation_fee)
        for fee in (F(0), oracle[0], oracle[0] + F(1, 1000)):
            variant = Problem(p.marginal, p.curvature, p.resource, p.upper, p.budget, fee)
            other = solve(variant)
            assert other["net_improvement_over_idle"] == max(F(0), oracle[0] - fee)
            assert other["activate"] == (oracle[0] > fee)
            activation_variants += 1
        cases.append({"index": index, "problem": p.__dict__, "result": answer,
                      "oracle_value": oracle[0], "oracle_rates": oracle[1],
                      "faces_examined": count, "feasible_points": admissible})
    assert cases[0]["result"]["chosen_rates"] == (F(2, 5), F(3, 10), F(1, 5), F(1, 10))
    assert cases[0]["result"]["resource_shadow_price"] == F(2, 5)
    assert cases[0]["result"]["net_improvement_over_idle"] == F(1, 2)
    rejected = 0
    for invalid in (
        Problem((0.1,), (F(1),), (F(1),), (F(1),), F(1)),
        Problem((F(1),), (F(0),), (F(1),), (F(1),), F(1)),
        Problem((F(1),), (F(1),), (F(0),), (F(1),), F(1)),
        Problem((F(1),), (F(1),), (F(1),), (F(1),), F(-1)),
        Problem((F(1),) * 5, (F(1),) * 5, (F(1),) * 5, (F(1),) * 5, F(1)),
    ):
        try:
            solve(invalid)
        except (ValueError, TypeError):
            rejected += 1
        else:
            raise AssertionError("Invalid profile accepted")
    assert rejected == 5
    try:
        check_kkt(fixtures[0], (F(1), F(0), F(0), F(0)), F(0))
    except ValueError:
        bad_kkt_rejected = True
    else:
        raise AssertionError("Nonoptimal feasible vector accepted by KKT checks")
    result = {
        "schema": "ndu.exact-local-budget-allocator-qualification.v1", "passed": True,
        "fixtures": len(fixtures), "independent_faces_examined": faces,
        "independent_feasible_points": feasible, "activation_variants": activation_variants,
        "invalid_inputs_rejected": rejected, "incorrect_kkt_rejected": bad_kkt_rejected,
        "seed": 93254713, "arithmetic": "exact rational",
        "wall_seconds": time.perf_counter() - start,
        "new_model_native_codec_target_calls": 0,
        "HIA_execution_or_hardware_cost_calibration": False,
        "N7_or_existing_candidate_changed": False,
        "value_function_learned_or_global_NDU_optimality_claim": False,
        "source_sha256": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
                          for name in ("allocator.py", "qualify.py")},
        "cases": cases,
    }
    (HERE / "RESULT.json").write_text(json.dumps(encoded(result), indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: encoded(v) for k, v in result.items() if k != "cases"}))


if __name__ == "__main__":
    main()
