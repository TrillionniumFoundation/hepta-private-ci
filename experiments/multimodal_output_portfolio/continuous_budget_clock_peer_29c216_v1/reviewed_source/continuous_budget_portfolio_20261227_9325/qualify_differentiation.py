"""Independent exact face-oracle checks of rate directional derivatives."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random
import time
from allocator import Problem, solve
from differentiation import rates_directional, strict_rates_vjp
from qualify import face_oracle, encoded


HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ArithmeticError(message)


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F(0))


def perturbed(p, h, epsilon):
    return Problem(tuple(a + epsilon * v for a, v in zip(p.marginal, h)),
                   p.curvature, p.resource, p.upper, p.budget, p.activation_fee)


def main():
    start = time.perf_counter()
    original = json.loads((HERE / "RESULT.json").read_text())
    fixtures = []
    for case in original["cases"]:
        p = case["problem"]
        fixtures.append(Problem(*(tuple(F(x) for x in p[k]) for k in
            ("marginal", "curvature", "resource", "upper")), F(p["budget"]), F(p["activation_fee"])))
    fixtures.extend((
        Problem((F(0),), (F(1),), (F(1),), (F(1),), F(2)),
        Problem((F(1),), (F(1),), (F(1),), (F(1),), F(2)),
        Problem((F(1, 2),) * 2, (F(1),) * 2, (F(1),) * 2, (F(1),) * 2, F(1)),
        Problem((F(1),), (F(1),), (F(1),), (F(2),), F(3), F(1, 2)),
        Problem((F(2),) * 2, (F(1),) * 2, (F(1),) * 2, (F(1),) * 2, F(2)),
        Problem((F(1), F(-1), F(0)), (F(1),) * 3, (F(1),) * 3, (F(0),) * 3, F(1)),
    ))
    rng = random.Random(93254714)
    rows = []
    face_count = positive_checks = pullback_checks = rejected_kinks = 0
    second_order_value_checks = 0
    for i, p in enumerate(fixtures):
        n = len(p.marginal)
        base = solve(p)
        directions = [tuple(F(1) for _ in range(n)), tuple(F(-1) for _ in range(n))]
        directions += [tuple(F(rng.randint(-5, 5), 7) for _ in range(n)) for _ in range(2)]
        cotangent = tuple(F(j + 1, 3) for j in range(n))
        for h in directions:
            result = rates_directional(p, h)
            v = result["directional_rates"]
            for epsilon in (F(1, 65536), F(1, 262144)):
                oracle, faces, _ = face_oracle(perturbed(p, h, epsilon))
                face_count += faces
                expected = tuple(r + epsilon * d for r, d in zip(base["continuous_rates"], v))
                require(oracle[1] == expected, "Independent perturbed-face rates differ")
                positive_checks += 1
                second = dot(h, v) - sum((d * x * x / 2 for d, x in zip(p.curvature, v)), F(0))
                predicted = (base["continuous_gross_value"] + epsilon * result["continuous_value_directional"]
                             + epsilon * epsilon * second)
                require(oracle[0] == predicted, "Exact active-cone value expansion differs")
                second_order_value_checks += 1
            try:
                pullback = strict_rates_vjp(p, cotangent)
            except ValueError:
                rejected_kinks += 1
                classical = False
            else:
                require(dot(cotangent, v) == dot(pullback, h), "VJP/JVP adjoint identity differs")
                pullback_checks += 1
                classical = True
            rows.append({"fixture": i, "direction": h, "result": result,
                         "classical_VJP_available_under_strict_profile": classical})
    lower = fixtures[36]
    plus = rates_directional(lower, (F(1),))["directional_rates"]
    minus = rates_directional(lower, (F(-1),))["directional_rates"]
    require(plus == (F(1),) and minus == (F(0),), "Lower-bound kink must be nonlinear")
    for p in (fixtures[36], fixtures[37], fixtures[38]):
        try:
            strict_rates_vjp(p, (F(1),) * len(p.marginal))
        except ValueError:
            pass
        else:
            raise ArithmeticError("Weak face accepted as a classical VJP")
    tie = fixtures[39]
    require(solve(tie)["chosen_rates"] == (F(0),), "Activation tie rule remains idle")
    require(rates_directional(tie, (F(1),))["net_value_directional"] == F(1), "Positive activation value direction")
    require(rates_directional(tie, (F(-1),))["net_value_directional"] == F(0), "Negative activation value direction")
    require(solve(perturbed(tie, (F(1),), F(1, 262144)))["chosen_rates"][0] > F(1),
            "Nonzero-rate activation tie exposes the discontinuity")
    invalid_rejections = 0
    for fn in (rates_directional, strict_rates_vjp):
        for invalid in ((0.1,), (F(1), F(2)), (F(2 ** 257),)):
            try:
                fn(lower, invalid)
            except (ValueError, TypeError):
                invalid_rejections += 1
            else:
                raise ArithmeticError("Invalid derivative input accepted")
    result = {"schema": "ndu.exact-rate-differentiation-qualification.v1", "passed": True,
        "fixtures": len(fixtures), "directions": len(rows), "exact_perturbed_rate_checks": positive_checks,
        "exact_second_order_value_checks": second_order_value_checks,
        "independent_perturbed_faces_examined": face_count,
        "exact_VJP_JVP_adjoint_checks": pullback_checks, "strict_VJP_rejections_at_unresolved_faces": rejected_kinks,
        "invalid_inputs_rejected": invalid_rejections,
        "explicit_lower_upper_weak_budget_and_activation_ties_checked": True,
        "activation_rate_jump_preserved_not_assigned_fake_gradient": True,
        "source_sha256": {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in
            ("allocator.py", "differentiation.py", "qualify.py", "qualify_differentiation.py", "RESULT.json")},
        "seed": 93254714, "arithmetic": "exact rational", "wall_seconds": time.perf_counter() - start,
        "fixed_feasible_set_and_curvature_only": True, "new_model_native_codec_target_calls": 0,
        "N7_or_existing_candidates_changed": False, "cases": rows}
    with (HERE / "DIFFERENTIATION_RESULT.json").open("x") as stream:
        stream.write(json.dumps(encoded(result), indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: encoded(v) for k, v in result.items() if k != "cases"}))


if __name__ == "__main__":
    main()
