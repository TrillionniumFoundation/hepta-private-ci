"""Train-only public path selection, fixed-path evaluation and signed gap accounting."""
import math

from .binding import require
from .config import SNAPSHOTS, PATHS, DEPTHS, KAPPA, FEE, VALUE_ATOL
from .math_profile import solve_tree, analytic_semigroup_diagnostic
from .validate import public_policy, validate_observation, validate_baseline


def policy_actions(path_index):
    """All five public-history nodes are specified; unreachable nodes use STOP."""
    actions = [0] * 5
    path = PATHS[path_index]
    if path:
        actions[0] = path[0] + 1
    if len(path) == 2:
        actions[path[0] + 1] = path[1] + 1
    return actions


def gaps(tree, actor, baseline, comparisons):
    optimum = tree["optimum"]
    control, generator = optimum - actor, baseline - optimum
    total = baseline - actor
    residual = total - (generator + control)
    comparisons.close("signed_generator_plus_control_decomposition", total, generator + control)
    return {"original_actor_value": actor, "fixed_generator_tree_optimum": optimum,
        "train_mean_STOP_value": baseline, "control_gap_signed": control,
        "generator_gap_signed": generator, "baseline_minus_actor": total,
        "decomposition_residual": residual,
        "negative_control_gap_preserved": control < 0.0,
        "negative_generator_gap_preserved": generator < 0.0,
        "control_upper_bound_within_numeric_atol": control >= -VALUE_ATOL,
        "gain_required_for_success": False, "interval_certificate": False}


def aggregate(cues, comparisons):
    result = {}
    for objective in ("ndu", "risk_neutral"):
        rows = [cue["objectives"][objective] for cue in cues]
        fields = ("original_actor_value", "fixed_generator_tree_optimum", "train_mean_STOP_value",
                  "control_gap_signed", "generator_gap_signed", "baseline_minus_actor", "decomposition_residual")
        summary = {name: math.fsum(row["gaps"][name] for row in rows) / 4.0 for name in fields}
        comparisons.close("public_root_signed_gap_decomposition", summary["baseline_minus_actor"],
                          summary["generator_gap_signed"] + summary["control_gap_signed"])
        if all("fixed_train_policy_evaluation" in row for row in rows):
            names = ("value", "selected_minus_original_actor", "baseline_minus_selected",
                     "posthoc_optimum_minus_train_selected", "three_term_residual")
            summary["fixed_train_policy_evaluation"] = {
                name: math.fsum(row["fixed_train_policy_evaluation"][name] for row in rows) / 4.0 for name in names}
        result[objective] = summary
    return result


def analyze(documents, law, bindings, budget, writer, comparisons, state):
    growth = math.exp(KAPPA)
    growth_by_depth = (1.0, growth, math.exp(2.0 * KAPPA))
    baseline = validate_baseline(documents["MEAN_FEATURE_BASELINE.json"], law, comparisons)
    final = {"snapshots": [], "baseline": baseline,
        "flow": {"kappa": KAPPA, "one_edge_growth": growth, "one_edge_growth_hex": growth.hex(),
            "two_depth_analytic_growth": growth_by_depth[2], "two_depth_analytic_growth_hex": growth_by_depth[2].hex(),
            "original_edge_order_primary": True, "analytic_single_flow_only_diagnostic": True,
            "binary64_semigroup_identity_claim": False},
        "fees_by_path": [FEE * depth for depth in DEPTHS],
        "selection_information": "public cue plus fixed train-law path table only",
        "eval_used_for_selection": False, "new_feedback_or_belief_update": False,
        "finite_logit_exact_attainment_claim": False,
        "cohort_ndu_control_gap_for_every_arm": True,
        "no_global_parameter_optimum_or_derivative_claim": True,
        "ordinary_checkpoint_weight_coordinates_loaded": False,
        "fresh_holdout": False, "independent_observations_claim": False,
        "negative_gaps_clipped_or_omitted": False}
    state["analysis_prefix"] = final
    for snapshot_index, (seed, phase, arm, label) in enumerate(SNAPSHOTS):
        budget.add("snapshots")
        state["snapshot"] = label
        state["current"] = {"phase": "snapshot_binding", "label": label}
        attempt, summary = documents[label + "-attempt.json"], documents[label + "-evaluation.json"]
        policy = public_policy(attempt, label, arm, comparisons)
        report = {"seed": seed, "phase": phase, "trained_arm": arm, "label": label,
            "source_binding": bindings["snapshot_references"][snapshot_index],
            "public_policy": {k: v for k, v in policy.items() if k != "logs"},
            "train": {"cues": []}, "eval": {"cues": []}, "complete": False}
        state["snapshot_report"] = report
        train = validate_observation(attempt["observations"]["train"], summary, "train", policy,
                                     law, growth, budget, comparisons, state)
        report["train"]["reconstruction"] = train
        selected = {"ndu": [], "risk_neutral": []}
        for cue, observation in enumerate(train["cues"]):
            state["current"] = {"phase": "train_tree", "cue": cue}
            row = {"cue": cue, "objectives": {}}
            report["train"]["cues"].append(row)
            for objective, actor_key in (("ndu", "stored_actor_cohort_ndu"),
                                          ("risk_neutral", "stored_actor_risk_neutral")):
                trace = {}
                row["objectives"][objective] = {"computation_prefix": trace}
                tree = solve_tree(observation["cohort_terminal"], growth, objective, budget, comparisons, trace)
                choice = tree["selected"]
                selected[objective].append(choice)
                row["objectives"][objective].update({"tree": tree,
                    "gaps": gaps(tree, observation[actor_key], baseline["train"]["cues"][cue], comparisons),
                    "train_selected_path": choice, "train_selected_actions": policy_actions(choice),
                    "selection_law": "train", "selection_used_eval": False})
                require(row["objectives"][objective]["gaps"]["control_upper_bound_within_numeric_atol"],
                        "control_upper_bound_beyond_numeric_atol")
            row["analytic_semigroup_diagnostic"] = analytic_semigroup_diagnostic(
                observation["cohort_terminal"], row["objectives"]["ndu"]["tree"]["path_scores"],
                growth_by_depth, budget, comparisons)
        # Freeze this table before any eval-world numeric valuation in this snapshot.
        fixed_train_policy = {name: tuple(values) for name, values in selected.items()}
        train_policy_document = {"schema": "ndu.public-tree.train-policy.v1", "label": label,
            "seed": seed, "trained_arm": arm, "selection_law": "train",
            "source_attempt": bindings["snapshot_references"][snapshot_index]["attempt_file"],
            "public_roots": policy["public_roots"], "policy_path_indices": fixed_train_policy,
            "policy_actions": {name: [policy_actions(i) for i in choices] for name, choices in fixed_train_policy.items()},
            "tie_break": "minimum index among exactly equal edge-order binary64 path scores",
            "eval_used_for_selection": False, "new_model_execution": False,
            "unreachable_histories": "STOP", "finite_logit_exact_attainment_claim": False}
        report["train_policy_file"] = writer.json(label + "-TRAIN_POLICY.json", train_policy_document, maximum=65536)
        report["train"]["root_summary"] = aggregate(report["train"]["cues"], comparisons)
        evaluation = validate_observation(attempt["observations"]["eval"], summary, "eval", policy,
                                          law, growth, budget, comparisons, state)
        report["eval"]["reconstruction"] = evaluation
        for cue, observation in enumerate(evaluation["cues"]):
            state["current"] = {"phase": "fixed_train_policy_eval", "cue": cue}
            row = {"cue": cue, "objectives": {}}
            report["eval"]["cues"].append(row)
            for objective, actor_key in (("ndu", "stored_actor_cohort_ndu"),
                                          ("risk_neutral", "stored_actor_risk_neutral")):
                trace = {}
                row["objectives"][objective] = {"computation_prefix": trace}
                tree = solve_tree(observation["cohort_terminal"], growth, objective, budget, comparisons, trace)
                train_choice = fixed_train_policy[objective][cue]
                selected_value = tree["path_scores"][train_choice]
                actor_value = observation[actor_key]
                baseline_value = baseline["eval"]["cues"][cue]
                posthoc_gap = tree["optimum"] - selected_value
                require(posthoc_gap >= -VALUE_ATOL, "eval_posthoc_ceiling_numeric_bound")
                ceiling_gaps = gaps(tree, actor_value, baseline_value, comparisons)
                baseline_to_selected = baseline_value - selected_value
                control_remaining = selected_value - actor_value
                residual = (baseline_value - actor_value) - (
                    ceiling_gaps["generator_gap_signed"] + posthoc_gap + control_remaining)
                comparisons.close("eval_three_term_gap_accounting", baseline_value - actor_value,
                    ceiling_gaps["generator_gap_signed"] + posthoc_gap + control_remaining)
                posthoc_best_index = tree.pop("selected")
                tree["posthoc_best_index_diagnostic"] = posthoc_best_index
                tree["used_for_policy_selection"] = False
                row["objectives"][objective].update({"posthoc_tree": tree,
                    "posthoc_upper_bound_only": True, "gaps": ceiling_gaps,
                    "fixed_train_policy_evaluation": {"path_index": train_choice,
                        "actions": policy_actions(train_choice), "value": selected_value,
                        "selected_minus_original_actor": control_remaining,
                        "baseline_minus_selected": baseline_to_selected,
                        "posthoc_optimum_minus_train_selected": posthoc_gap,
                        "three_term_residual": residual, "eval_used_for_selection": False,
                        "negative_actor_advantage_preserved": control_remaining < 0.0,
                        "negative_baseline_difference_preserved": baseline_to_selected < 0.0}})
                require(ceiling_gaps["control_upper_bound_within_numeric_atol"],
                        "control_upper_bound_beyond_numeric_atol")
            row["analytic_semigroup_diagnostic"] = analytic_semigroup_diagnostic(
                observation["cohort_terminal"], row["objectives"]["ndu"]["posthoc_tree"]["path_scores"],
                growth_by_depth, budget, comparisons)
        report["eval"]["root_summary"] = aggregate(report["eval"]["cues"], comparisons)
        report["complete"] = True
        saved = writer.json(label + "-ANALYSIS.json", report, maximum=2 * 1024**2)
        final["snapshots"].append({"seed": seed, "phase": phase, "arm": arm, "label": label,
            "analysis_file": saved, "train_policy_file": report["train_policy_file"],
            "fixed_train_policy": fixed_train_policy,
            "train_root_summary": report["train"]["root_summary"],
            "eval_root_summary": report["eval"]["root_summary"],
            "training_objective_metadata_only": policy["training_objective"],
            "control_objective_is_cohort_ndu_for_all_arms": True})
        state["completed_snapshots"].append(label)
        state["snapshot_report"] = None
        state["current_reconstruction"] = None
        state["current_recursion_prefix"] = None
        state["current_Jensen_prefix"] = None
        state["observation_prefix"] = None
    final["complete"] = True
    return final
