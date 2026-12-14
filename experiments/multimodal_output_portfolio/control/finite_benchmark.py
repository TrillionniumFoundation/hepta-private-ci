"""Small exact-model benchmark. No neural model or real modalities are used."""

from dataclasses import replace
from hashlib import sha256
from itertools import permutations, product
import json
from pathlib import Path
import platform
import time

from finite_control import Model, Solver, State, joint_completion_counterexample


def run():
    start = time.perf_counter()
    contexts = {"balanced": (0.8, 0.8, 0.8, 0.8),
                "unequal": (0.95, 0.85, 0.65, 0.55),
                "difficult_video": (0.9, 0.9, 0.9, 0.3)}
    rows = []
    for context, probabilities in contexts.items():
        model = Model(probabilities, (1, 1, 1, 1))
        for joint_weight in (0.0, 0.75):
            registered = replace(model, joint_weight=joint_weight)
            solver = Solver(registered)
            initial = State((0, 0, 0, 0), 7)
            best_plan, best_value = (), solver.model.terminal(initial)
            # Every maximum-length plan includes the opportunity to skip a
            # completed modality; all shorter plans are included explicitly.
            evaluated_plans = 0
            for length in range(7):
                for plan in product(range(4), repeat=length):
                    value = solver.fixed_plan_value(initial, plan)
                    evaluated_plans += 1
                    if value > best_value:
                        best_plan, best_value = plan, value
            optimal = solver.solve(initial)
            def priority_policy(order):
                return lambda state: next((a for a in order if a in registered.legal(state)), -1)
            priority_rows = [(order, solver.evaluate(initial, priority_policy(order)))
                             for order in permutations(range(4))]
            best_priority, priority_value = max(priority_rows, key=lambda row: row[1])
            rows.append({"context": context, "probabilities": probabilities,
                         "joint_weight": joint_weight,
                         "registered_risk_aversion": registered.risk_aversion,
                         "physical_budget_including_decode": initial.remaining,
                         "exact_bellman_utility": optimal[1],
                         "exact_bellman_first_action": optimal[0],
                         "greedy_utility": solver.evaluate(initial, solver.greedy),
                         "balanced_fixed_utility": solver.fixed_plan_value(initial, (0, 1, 2, 3, 0, 1)),
                         "best_length_bounded_plan_utility": best_value,
                         "best_length_bounded_plan": best_plan,
                         "plan_class": "length<=6, completed modalities skipped; NOT all possible precommitted schedules",
                         "length_bounded_plans_exhaustively_evaluated": evaluated_plans,
                         "best_static_priority_with_completion_feedback_utility": priority_value,
                         "best_static_priority": best_priority,
                         "static_priorities_exhaustively_evaluated": len(priority_rows),
                         "best_priority_physical_cost": solver.pathwise_summary(initial, priority_policy(best_priority)),
                         "optimal_physical_cost": solver.pathwise_summary(initial, lambda s: solver.solve(s)[0]),
                         "greedy_physical_cost": solver.pathwise_summary(initial, solver.greedy),
                         "bellman_states": solver.solve.cache_info().currsize})
    sources = {}
    for name in ("finite_control.py", "finite_benchmark.py"):
        sources[name] = sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    return {"schema": "hepta.output-control.finite-reference.v1",
            "claim": "exact_known_finite_model_only",
            "utility_profile": "nested entropic CE of terminal quality minus urgency-priced refinements; decoding is a reserved physical cost, with no separate utility price",
            "comparison": "same hard budget ceiling; actual consumption is reported separately and need not be equal",
            "uses_neural_model": False, "uses_real_multimodal_data": False,
            "source_sha256": sources, "python": platform.python_version(),
            "elapsed_seconds": time.perf_counter() - start,
            "delayed_complementarity": joint_completion_counterexample(),
            "results": rows}


if __name__ == "__main__":
    result = run()
    Path("finite_results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))
