"""Read-only Decimal tree review of the parent implementation.

The two reachable states embed as indices 0 and 15. Four refinement actions have
the same physical law and price, so exhaustive binary stop/refine history trees
span every distinct deterministic continuation choice. Policy mass is split
nonuniformly across all four refinement slots to test action aggregation.
"""
from copy import deepcopy
from decimal import Decimal as D, localcontext
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path

import numpy as np

import verification_oracle as oracle

SOURCE = Path(__file__).resolve().with_name("joint_control.py")


def embed(fixture):
    kernel = np.zeros((1, 4, 16, 16))
    for action in range(4):
        kernel[0, action] = np.eye(16)
        for small, full in enumerate((0, 15)):
            kernel[0, action, full] = 0
            kernel[0, action, full, [0, 15]] = np.asarray(fixture["transition"][small], float)
    context = np.zeros((1, 12))
    context[:, 8:] = float(fixture["refine_fee"][0])
    utility = np.zeros(16)
    utility[[0, 15]] = np.asarray(fixture["terminal_quality"], float)
    rho, discount = np.ones((1, 3, 16)), np.ones((1, 3, 16))
    pi = np.zeros((1, 3, 16, 5))
    pi[..., 0] = 1
    for h in range(3):
        for small, full in enumerate((0, 15)):
            rho[0, h, full] = float(fixture["rho_by_remaining"][h][small])
            discount[0, h, full] = float(fixture["discount_by_remaining"][h][small])
            refine = float(fixture["refine_probability_by_remaining"][h][small])
            pi[0, h, full, 0] = 1 - refine
            pi[0, h, full, 1:] = refine * np.array([0.1, 0.2, 0.3, 0.4])
    env = {"kernel": kernel, "context": context, "utility": utility,
           "emit": float(fixture["emit_fee"]), "rho": rho, "discount": discount}
    return env, pi


def main():
    source_before = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    spec = importlib.util.spec_from_file_location("reviewed_joint_control", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fixture = deepcopy(oracle.FIXTURE)
    fixture["refine_fee"] = ["0.06", "0.06"]  # Registered parent costs depend on action, not state.
    env, pi = embed(fixture)
    p = {"initial_state": 0, "horizon": 3, "modeled_budget": 4}
    values, _ = module.evaluate(pi, env)
    best_pi = module.baselines(env, p)["exact_recursive_bellman"]
    best_values, _ = module.evaluate(best_pi, env)
    checks = []
    with localcontext() as decimal_context:
        decimal_context.prec = 80
        model = oracle.fixture_decimal(fixture)
        for h in range(1, 4):
            for small, full in enumerate((0, 15)):
                reference = oracle.policy_tree_value(model, h, small)
                evaluated = [oracle.policy_tree_value(model, h, small, decisions)
                             for decisions in itertools.product((0, 1), repeat=2**h - 1)]
                optimum = max(evaluated)
                check = {"remaining": h, "state": small, "embedded_state": full,
                         "stochastic_decimal": str(reference), "parent_stochastic": float(values[0, h, full]),
                         "stochastic_error": str(abs(reference - D(str(values[0, h, full])))),
                         "history_trees": len(evaluated), "optimal_decimal": str(optimum),
                         "parent_bellman": float(best_values[0, h, full]),
                         "optimal_error": str(abs(optimum - D(str(best_values[0, h, full]))))}
                assert max(D(check["stochastic_error"]), D(check["optimal_error"])) < D("1e-14")
                checks.append(check)
        measured = module.measure(pi, env, p, best_values[:, -1, 0])
        paths = oracle.physical_paths(model, 3, 0)
        work = sum((probability * w for probability, _, w, _ in paths), D(0))
        success = sum((probability for probability, _, _, state in paths if state == 1), D(0))
        cost = D("0.05") + D("0.06") * (work - 1)
        stopping = [sum((probability for probability, _, w, _ in paths if w == k), D(0)) for k in range(5)]
        expected = {"physical_work": work, "raw_terminal_utility": success,
                    "four_bit_success_probability": success, "undiscounted_utility_cost": cost,
                    "undiscounted_net_utility": success - cost}
        physical_errors = {key: str(abs(value - D(str(measured["means"][key])))) for key, value in expected.items()}
        physical_errors["stopping_distribution"] = str(max(abs(value - D(str(got))) for value, got in zip(stopping, measured["stopping_distribution"][0])))
        assert max(map(D, physical_errors.values())) < D("1e-14")
        counterexample = oracle.equivalence_counterexample()
        parent_joint = module.certainty_equivalent(np.array([0.4, 0.18, 0.42]), np.array([0.1, -0.44, 0.52]), 1.3)[0]
        counterexample["parent_joint_error"] = str(abs(D(counterexample["joint_value"]) - D(str(float(parent_joint)))))
        assert D(counterexample["parent_joint_error"]) < D("1e-14")
        source_after = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        assert source_before == source_after, "Reviewed implementation changed during read-only validation"
        receipt = {"schema": "hepta.ndu.joint-control.independent-decimal-review.v1", "status": "PASS",
                   "reviewed_path": SOURCE.name, "source_sha256": source_before,
                   "reviewer_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   "oracle_source_sha256": hashlib.sha256(Path(oracle.__file__).read_bytes()).hexdigest(),
                   "numpy_version": np.__version__, "decimal_precision": 80,
                   "fixture": fixture, "history_trees_enumerated": sum(check["history_trees"] for check in checks),
                   "checks": checks, "counterexample": counterexample,
                   "physical_expected": {key: str(value) for key, value in expected.items()},
                   "physical_errors": physical_errors, "measured": measured,
                   "scope": "2 reachable states; <=3 steps; repeated identical refinement laws; no training"}
    destination = Path(__file__).with_name("TREE_VERIFICATION.json")
    serialized = json.dumps(receipt, indent=2, allow_nan=False) + "\n"
    if destination.exists() and destination.read_text() != serialized:
        raise FileExistsError("Retained TREE_VERIFICATION.json differs; preserve it before an explicitly new verification")
    destination.write_text(serialized)
    print(json.dumps({"status": receipt["status"], "source_sha256": receipt["source_sha256"],
                      "history_trees": receipt["history_trees_enumerated"],
                      "maximum_value_error": str(max(D(row[key]) for row in checks for key in ("stochastic_error", "optimal_error"))),
                      "physical_errors": physical_errors, "parent_joint_error": counterexample["parent_joint_error"]}, indent=2))


if __name__ == "__main__":
    main()
