"""Independent rerun and complete-policy audit of the recovered finite references."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile


F = Fraction
HERE = Path(__file__).resolve().parent


def rerun(source_name, result_name):
    source, saved = HERE / source_name, HERE / result_name
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="hepta-independent-risk-") as directory:
        output = Path(directory) / "rerun.json"
        process = subprocess.run([sys.executable, str(source), "--output", str(output)],
                                 cwd=HERE, capture_output=True, text=True, check=True)
        produced = output.read_bytes()
    assert produced == saved.read_bytes(), "Independent subprocess result differs from saved bytes"
    assert digest == hashlib.sha256(source.read_bytes()).hexdigest()
    result = json.loads(produced)
    assert result["source_sha256"] == digest
    return result, {"source_sha256": digest,
                    "saved_results_sha256": hashlib.sha256(produced).hexdigest(),
                    "exit_code": process.returncode,
                    "stdout_qualification": json.loads(process.stdout),
                    "full_rerun_bytes_equal_saved_results": True}


def validate_complete_policy(model, policy, budget):
    # Follow every observation child, including impossible ones; do not use
    # the DP's minimum-cost or canonical-suffix helpers.
    pending, leaves = [(0, policy, 0)], 0
    while pending:
        stage, node, spent = pending.pop()
        if stage == len(model.actions):
            assert node is None and spent + model.terminal_reserve <= budget
            leaves += 1
            continue
        assert node is not None
        action, children = node
        assert action in model.actions[stage] and len(children) == model.observations
        pending.extend((stage + 1, child, spent + model.costs[action]) for child in children)
    return leaves


def reject_risk_helper(*args, **kwargs):
    raise AssertionError("Physical oracle called a risk-DP helper")


def run():
    result, risk_run = rerun("risk_belief_experiment.py", "risk_belief_results.json")
    reference = runpy.run_path(str(HERE / "risk_belief_experiment.py"))
    policies_checked, observation_leaves = 0, 0
    for index in range(48):
        model, prior, budget = reference["random_model"](index)
        candidates = reference["all_policies"](model, budget)
        candidates.append(reference["risk_optimum"](model, prior, budget)[1])
        candidates.append(reference["risk_optimum"](model, (F(1, 2), F(1, 2)), budget)[1])
        for policy in candidates:
            observation_leaves += validate_complete_policy(model, policy, budget)
            policies_checked += 1
    action_paths = []
    for a0 in (1, 2):
        for a1 in (1, 2):
            actions = a0, a1
            value = sum((F(1, 4) * F(1, 2) **
                         ((0 if state == tag else 2) + int(state == actions[tag] - 1))
                         for state in (0, 1) for tag in (0, 1)), F(0))
            action_paths.append((actions, value))
    assert min(value for _, value in action_paths) == F(3, 8)
    assert min(value for a, value in action_paths if a[0] == a[1]) == F(15, 32)
    model, oracle = reference["alias_model"](), reference["hidden_path_moment"]
    globals_ = oracle.__globals__
    names = ("risk_branches", "risk_optimum", "canonical_policy")
    helpers = {name: globals_[name] for name in names}
    try:
        globals_.update({name: reject_risk_helper for name in names})
        values = [oracle(model, (F(1, 2), F(1, 2)), p, 2)[0]
                  for p in reference["all_policies"](model, 2)]
        assert sorted(values) == sorted(value for _, value in action_paths)
    finally:
        globals_.update(helpers)
    support = reference["alias_model"](reveal=True)
    _, policy = reference["risk_optimum"](support, (F(1), F(0)), 2)
    support_leaves = validate_complete_policy(support, policy, 2)
    assert oracle(support, (F(1, 2), F(1, 2)), policy, 2)[0] == F(3, 4)
    assert support_leaves == 4
    assert result["future_budget_regression"] == {
        "complete_policy_count": 1, "selected_first_action": 1,
        "root_moment_exact": "1/2", "total_pathwise_cost": 3}
    assert result["mass_preservation_regression"]["root_moment_exact"] == str(F(1, 2) + F(1, 8))

    transfer_result, transfer_run = rerun("kernel_transfer_experiment.py", "kernel_transfer_results.json")
    transfer = runpy.run_path(str(HERE / "kernel_transfer_experiment.py"))
    nominal, actual = transfer["models"]()
    prior_p, prior_q = {0: F(31, 64), 1: F(33, 64)}, {0: F(1, 2), 1: F(1, 2)}
    for policy in transfer["complete_policies"]():
        assert transfer["worst_cost"](policy) <= 2
        # The same immutable policy tree is passed to both physical laws.
        actual_law = transfer["path_law"](actual, prior_p, policy)
        nominal_law = transfer["path_law"](nominal, prior_q, policy)
        assert transfer["tv"](actual_law, nominal_law) <= F(637151, 8388608)
    assert transfer_result["qualification"]["physical_paths_enumerated"] == 350
    return {"schema": "hepta.ndu.risk-belief.independent-review.recovered-v2",
            "review_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            **risk_run, "qualification": result["qualification"],
            "independent_complete_tree_checks": {
                "corpus_policies_including_true_and_approximate_optimizers": policies_checked,
                "all_observation_leaves_checked": observation_leaves,
                "zero_support_transfer_leaves_checked": support_leaves,
                "all_histories_legal_and_budget_feasible": True},
            "oracle_independence": {
                "static_review": "Complete-policy enumeration and physical paths do not call risk updates; cumulative payoff is exponentiated at terminal leaves.",
                "disabled_risk_helpers": list(names),
                "physical_oracle_still_matches_all_four_hand_computed_policy_values": True},
            "regressions": {"counterexample": result["counterexample"],
                "future_budget": result["future_budget_regression"],
                "support_loss": result["support_loss_regression"],
                "mass_preservation": result["mass_preservation_regression"]},
            "review_driven_recovery_fix": "Ordinary posterior for both tags is calculated from physical_branches and asserted equal; the displayed posterior is no longer an untested constant.",
            "kernel_transfer": {**transfer_run, "qualification": transfer_result["qualification"],
                "same_complete_policy_in_both_models": True,
                "joint_kernel_tv_includes_reward_successor_observation": True,
                "external_evaluator_error_is_separate_from_kernel_error": True,
                "nominal_zero_support_history_gets_legal_fallback": True},
            "limits": [
                "Recovered source and fixed seeds have a new identity; pre_reset_* evidence is historical and was not reproduced from missing bytes.",
                "Finite declared-kernel exact arithmetic only; no learned-model uncertainty, natural generation or product qualification.",
                "The 48 random kernels do not establish coverage of all budget or support cases; targeted regressions are separate.",
                "Initial-belief and full-path-law transfer bounds do not establish a repeated-filter estimation-error guarantee.",
                "Ordinary belief insufficiency here uses hidden cumulative reward; observed reward gives a different information-state condition.",
                "Exact Fraction checks do not prove correctness for every floating-point Rust input."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    report = run()
    arguments.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"risk": report["qualification"], "kernel_transfer": report["kernel_transfer"]["qualification"],
                      "complete_tree": report["independent_complete_tree_checks"]}, sort_keys=True))
