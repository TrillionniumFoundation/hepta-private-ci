"""Execute the frozen finite suite; JSONL retains progress on interruption."""
import argparse
from fractions import Fraction
import gc
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import time

from finite_control import (
    Bellman, Model, State, best_committed, best_fixed_priority, policy_ablation,
    policy_statistics,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("results/finite.json"))
    args = parser.parse_args()
    protocol_path = Path(__file__).with_name("PROTOCOL.json")
    protocol = json.loads(protocol_path.read_text())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    partial = args.output.with_suffix(".jsonl")
    rows = []
    started = time.perf_counter()
    with partial.open("w") as stream:
        cases = product(protocol["budgets"], protocol["prior_regime_one"], protocol["risk_aversion"], protocol["alignment_bonus"])
        for index, (budget, prior, risk, alignment) in enumerate(cases):
            model = Model(costs=tuple(protocol["action_costs"]), risk_aversion=risk,
                          alignment_bonus=alignment, cost_price=protocol["cost_price"],
                          observation_accuracy=Fraction(protocol["observation_accuracy"]))
            initial = State((0, 0, 0, 0), Fraction(prior), budget)
            solver = Bellman(model)
            clock = time.perf_counter()
            optimum = solver.value(initial)
            solve_seconds = time.perf_counter() - clock
            metrics = {"exact_dynamic": policy_statistics(model, initial, solver.choose),
                       "greedy": policy_statistics(model, initial, solver.greedy),
                       "best_prepaid_committed": best_committed(model, initial),
                       "best_fixed_priority": best_fixed_priority(model, initial)}
            for name in ("no_alignment", "frozen_belief"):
                metrics[name] = policy_statistics(model, initial, policy_ablation(model, initial, name))
            if set(metrics) != set(protocol["baselines"]):
                raise ValueError("implemented baselines differ from the frozen protocol")
            gaps = {name: optimum - values["recursive_utility"] for name, values in metrics.items()}
            row = {"case": index, "budget": budget, "prior": prior, "risk_aversion": risk,
                   "alignment_bonus": alignment, "solve_seconds": solve_seconds,
                   "total_case_seconds": time.perf_counter() - clock,
                   "cached_states": solver.value.cache_info().currsize,
                   "first_action": solver.choose(initial), "metrics": metrics,
                   "dynamic_minus_comparator": gaps,
                   "dominance_pass": min(gaps.values()) >= -protocol["tolerance"]}
            rows.append(row)
            stream.write(json.dumps(row, sort_keys=True) + "\n")
            stream.flush()
            print(json.dumps({"case": index, "budget": budget, "states": row["cached_states"],
                              "dynamic_minus_prepaid": gaps["best_prepaid_committed"],
                              "dynamic_minus_fixed_priority": gaps["best_fixed_priority"],
                              "pass": row["dominance_pass"]}), flush=True)
            solver.value.cache_clear()
            del solver
            gc.collect()
    result = {"schema": protocol["schema"], "protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
              "python": platform.python_version(), "execution_device": "local_cpu", "cases": rows,
              "elapsed_seconds": time.perf_counter() - started,
              "all_dominance_checks_pass": all(r["dominance_pass"] for r in rows),
              "claims": {"finite_control_only": True, "real_multimodal_llm": False, "physical_compute_advantage": False}}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    if not result["all_dominance_checks_pass"]:
        raise SystemExit("finite dominance check failed; full results retained")


if __name__ == "__main__":
    main()
