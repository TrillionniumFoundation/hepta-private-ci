"""Exact convex bounds, analytic optima, and a joint-dependence obstruction."""

from fractions import Fraction as F
import itertools
import json
from pathlib import Path

from solver import allocate, dot, risk


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check():
    q = (F(1, 2), F(3, 10), F(1, 5))
    c = tuple(1 - mass / 2 for mass in q)
    known = (F(7, 12), F(17, 60), F(2, 15))
    rho = F(7, 600)
    optimum = F(479, 600)
    require(sum(known) == 1 and risk(known, q) == rho and dot(known, c) == optimum,
            "Analytic active-risk example identity")
    # At lambda=1/2, c+2lambda(p-q) is constant on the positive support.
    require(len({cost + mass - ref for cost, mass, ref in zip(c, known, q, strict=True)}) == 1,
            "Analytic active-risk KKT relation")
    solved = allocate(c, q, rho)
    require(F(solved["global_inverse_lower_bound"]) <= optimum <= F(solved["inverse_objective"]),
            "Analytic global optimum left its reported bracket")
    require(F(solved["global_inverse_gap_upper"]) < F(1, 10**11), "Fixed precision gap too wide")

    grid = [(F(a, 12), F(b, 12), F(12 - a - b, 12))
            for a in range(13) for b in range(13 - a)]
    grid_comparisons = solved_problems = 0
    for costs in itertools.product((F(1, 2), F(3, 4), F(1)), repeat=3):
        for target in ((F(1), F(0), F(0)), (F(1, 3),) * 3, q):
            for cap in (F(0), F(1, 100), F(1, 4), F(2)):
                result = allocate(costs, target, cap, bisections=36)
                lo = F(result["global_inverse_lower_bound"])
                hi = F(result["inverse_objective"])
                for point in grid:
                    if risk(point, target) <= cap:
                        require(lo <= dot(costs, point), "Dual lower bound exceeds an explicitly feasible objective")
                        grid_comparisons += 1
                require(hi - lo == F(result["global_inverse_gap_upper"]), "Reported gap identity")
                solved_problems += 1

    # Two binary modalities: Q(00)=Q(11)=1/2. Product-law failure is analytic.
    joint_q = (F(1, 2), F(0), F(0), F(1, 2))
    product_checks = 0
    product_minimum = F(2)
    for p in (F(i, 16) for i in range(17)):
        for t in (F(i, 16) for i in range(17)):
            product = ((1-p)*(1-t), (1-p)*t, p*(1-t), p*t)
            a, b = 2*p - 1, 2*t - 1
            exact = (1 + (a-b)**2 + a*a*b*b) / 4
            require(risk(product, joint_q) == exact >= F(1, 4), "Joint product-law obstruction")
            product_minimum = min(product_minimum, exact)
            product_checks += 1
    require(product_minimum == F(1, 4) and risk(joint_q, joint_q) == 0,
            "Shared-latent exact joint match")
    return {"schema": "hepta.finite-joint-law.exact-checks.v1", "passed": True,
            "analytic_global_optimum": {"target": list(map(str, q)), "costs": list(map(str, c)),
                                         "optimum_probabilities": list(map(str, known)),
                                         "risk_cap": str(rho), "inverse_optimum": str(optimum),
                                         "target_law_inverse_value": str(dot(c, q)),
                                         "exact_optimal_multiplier": "1/2", "solver": solved},
            "solved_convex_problems": solved_problems, "exact_feasible_grid_comparisons": grid_comparisons,
            "two_binary_modality_product_law": {"exact_checks": product_checks,
                                                "minimum_joint_risk": "1/4", "shared_latent_joint_risk": "0",
                                                "not_a_lower_bound_for_the_existing_shared_latent_Hepta_model": True},
            "new_neural_forwards": 0, "new_scientific_draws": 0,
            "all_examples_are_exact_control_problems_not_neural_quality_measurements": True}


if __name__ == "__main__":
    result = check()
    output = Path(__file__).with_name("RESULT.json")
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "problems": result["solved_convex_problems"],
                      "grid_comparisons": result["exact_feasible_grid_comparisons"], "result": str(output)}))
