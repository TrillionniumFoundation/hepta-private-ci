"""Finite CE profiles versus the frozen independent full-path enumerator."""
import mpmath as mp
from path_reference import evaluate, exact
from known_profiles import (profiles, build_tree, policies, solve, admission,
                            beta, operator_with_constant, groups)


def run_profile(spec, recorder):
    tree, roster = build_tree(spec), tuple(policies())
    law, count = admission(spec, tree)
    recorder.emit("joint_law", str(spec["id"]), {"law": law},
                  exact_checks={"eleven_complete_laws": count == 11})
    reference = {}
    for index, policy in enumerate(roster):
        expected = evaluate(spec, tree, policy)
        reference[policy] = expected
        raw, changed = solve(spec, tree, policy), solve(spec, tree, policy, shifted=True)
        eta = exact(spec["eta"])
        recorder.emit("policy_global", f'{spec["id"]}:{index}',
                      {"policy": policy, "raw": raw, "shifted": changed,
                       "paths": expected["paths"]},
                      {"original_ce": (raw["ce"], expected["ce"]),
                       "shifted_ce": (changed["ce"], expected["shifted_ce"]),
                       "original_logmoment": (raw["log_moment"], -eta*expected["ce"]),
                       "shifted_logmoment": (changed["log_moment"], -eta*expected["shifted_ce"]),
                       "ce_translation": (changed["ce"]-raw["ce"], expected["potential"])},
                      {"transformed_return_nonnegative":
                       expected["minimum_shifted"] >= -recorder.tolerance,
                       "transformed_return_bounded":
                       expected["maximum_shifted"] <= expected["potential"]+1+recorder.tolerance})
    best = max(roster, key=lambda policy: reference[policy]["ce"])
    raw, changed = solve(spec, tree), solve(spec, tree, shifted=True)
    recorder.emit("optimal_policy", str(spec["id"]),
                  {"reference_policy": best, "raw": raw, "shifted": changed,
                   "raw_policy_reference_ce": str(reference[raw["policy"]]["ce"]),
                   "shifted_policy_reference_ce": str(reference[changed["policy"]]["ce"])},
                  {"optimal_original_ce": (raw["ce"], reference[best]["ce"]),
                   "optimal_shifted_ce": (changed["ce"], reference[best]["shifted_ce"]),
                   "raw_policy_regret": (reference[best]["ce"]-
                                         reference[raw["policy"]]["ce"], mp.mpf(0)),
                   "shifted_policy_regret": (reference[best]["ce"]-
                                             reference[changed["policy"]]["ce"], mp.mpf(0))},
                  {"raw_complete_policy": raw["policy"] in reference,
                   "shifted_complete_policy": changed["policy"] in reference})
    contraction(spec, tree, recorder)
    approximation(spec, tree, reference, best, recorder)


def contraction(spec, tree, recorder):
    before = operator_with_constant(spec, tree, 0.0)
    after = operator_with_constant(spec, tree, 0.125)
    gain = exact(beta(spec, tree))
    distance = exact(after)-exact(before)
    raw_weight = max(exact(e.discount)*mp.exp(-exact(spec["eta"])*exact(e.reward))
                     for _, edges in groups(spec, tree) for e in edges)
    recorder.emit("lipschitz", str(spec["id"]),
                  {"input_supnorm": "0.125", "output_difference": str(distance),
                   "beta": str(gain), "max_original_u_weight": str(raw_weight)},
                  exact_checks={"monotonicity": distance >= -recorder.tolerance,
                                "ce_beta_bound": distance <= gain/8+recorder.tolerance,
                                "beta_at_most_one": 0 <= gain <= 1})


def approximation(spec, tree, reference, best, recorder):
    approximate = solve(spec, tree, biases=True)
    gain = exact(beta(spec, tree))
    bound = mp.mpf(1)/16+gain/32
    true_value = reference[best]["ce"]
    policy_value = reference[approximate["policy"]]["ce"]
    fitted = exact(approximate["ce"])
    recorder.emit("finite_horizon_error", str(spec["id"]),
                  {"approximate": approximate, "true_optimum": str(true_value),
                   "greedy_policy_true_ce": str(policy_value), "delta_child": "1/32",
                   "delta_root": "1/16", "terminal_error": "0", "S_2": str(bound),
                   "optimal_value_error": str(abs(fitted-true_value)),
                   "policy_value_error": str(abs(fitted-policy_value)),
                   "policy_regret": str(true_value-policy_value)},
                  exact_checks={"optimal_value_bound":
                                abs(fitted-true_value) <= bound+recorder.tolerance,
                                "policy_value_bound":
                                abs(fitted-policy_value) <= bound+recorder.tolerance,
                                "policy_regret_bound":
                                0 <= true_value-policy_value <= 2*bound+recorder.tolerance})


def run_profiles(recorder):
    with mp.workdps(70):
        for spec in profiles():
            run_profile(spec, recorder)
