"""Pre-outcome finite population for the sampled service-objective pilot.

This module has no Torch import or training side effects. It specifies matched
update rules, public data roles and immutable random keys. An executable worker
must still qualify and bind its own source, actual weights and every request.
"""

from dataclasses import asdict, dataclass
import hashlib
from itertools import product
import json

from .budget_v3 import ACTIONS, FEES, MINIMUM_BUDGET, ServiceBudget


SCHEMA = "hepta.sampled-service-training-pilot-plan.v3"
NAMESPACE = "closure-v3-sampled-training-20261207"
ANCESTOR_MANIFEST_SHA256 = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
QUALIFIED_COMPONENT_SOURCE_SHA256 = "68959213af85084045f1ff0c3d23732bc50e6eda4152d6a94770a82f95d5f9bb"
ANCESTORS = (
    ("hepta-17-32", "61e71dc1f4923a6a8941592a769b857bbd2396d607c19e2f006fe3af4ea4076c"),
    ("ordinary-17-32", "7be4502a00063321358734340b85fafd87ca2e13df2eaba5341e362f0c2ab98f"),
    ("hepta-29-32", "9cb8143bce026ef0fc56cd7d5b2a1c1ab2591bf132de5aa12cf37622f885af78"),
    ("ordinary-29-32", "338c09aab1fa35370936aac53c93868ae86f6c8d0d69e3fe23d666ff89a522ac"),
)
REPLICATES = (2026120701, 2026120702)
BUDGETS = (65, 90, 115, 140, 190)
UPDATES, BATCH_SIZE, HORIZON = 32, 5, 3
TRAIN_SOURCES = tuple(range(64))
SELECTION_SOURCES = tuple(range(8))
DEV_SOURCES = tuple(range(16))
DEV_DRAWS = tuple(range(4))
ARMS = (
    "joint_score_anchor", "joint_text_rb_anchor", "anchor_only",
    "actor_risk_text_rb_anchor",
)
ARM_RULES = {
    "joint_score_anchor": {"estimator": "score", "actor_risk_weight": 1., "generator_risk_weight": 1.},
    "joint_text_rb_anchor": {"estimator": "text_rb", "actor_risk_weight": 1., "generator_risk_weight": 1.},
    "anchor_only": {"estimator": "score", "actor_risk_weight": 0., "generator_risk_weight": 0.},
    "actor_risk_text_rb_anchor": {"estimator": "text_rb", "actor_risk_weight": 1., "generator_risk_weight": 0.},
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def identity(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _seed(*parts):
    return int(identity({"schema": SCHEMA, "namespace": NAMESPACE, "key": parts})[:15], 16)


def data_namespace(role):
    if role not in {"TRAIN", "SELECTION", "DEV", "GRADIENT", "QUALIFICATION"}:
        raise ValueError("Unknown, potentially overlapping data role")
    return NAMESPACE + "-" + role.lower()


@dataclass(frozen=True, slots=True)
class TrainingCase:
    ancestor: str
    arm: str
    replicate: int
    update: int
    position: int
    source_id: int
    budget: int
    seed: int
    namespace: str

    @property
    def case_id(self):
        return identity(asdict(self))


def run_id(ancestor, arm, replicate):
    if ancestor not in dict(ANCESTORS) or arm not in ARMS or replicate not in REPLICATES:
        raise ValueError("Run is outside the complete matched population")
    return f"{ancestor}--r{replicate}--{arm}"


def update_cases(ancestor, arm, replicate, update, *, qualification=False):
    run_id(ancestor, arm, replicate)
    maximum = 2 if qualification else UPDATES
    if type(update) is not int or not 0 <= update < maximum:
        raise ValueError("Update is outside its predeclared role")
    role = "QUALIFICATION" if qualification else "TRAIN"
    source_count = 4 if qualification else len(TRAIN_SOURCES)
    # The arm and ancestor are deliberately absent: paired runs use the same
    # public sources and base innovations. Realized paths can still differ.
    ordered = sorted(BUDGETS, key=lambda b: (_seed(role, replicate, update, b, "order"), b))
    return tuple(TrainingCase(ancestor, arm, replicate, update, position,
        _seed(role, replicate, update, budget, "source") % source_count,
        budget, _seed(role, replicate, update, budget, "policy-and-runtime-streams"),
        data_namespace(role)) for position, budget in enumerate(ordered))


def all_runs():
    rows = [(ancestor, arm, replicate) for ancestor, _ in ANCESTORS
            for replicate in REPLICATES for arm in ARMS]
    return tuple(sorted(rows, key=lambda row: (identity({"role": "run_order", "row": row}), row)))


def validate_update_population(rows, ancestor, arm, replicate, update, *, qualification=False):
    """Failure-bearing rows count too; only an exact full request set passes."""
    expected = update_cases(ancestor, arm, replicate, update, qualification=qualification)
    if type(rows) not in (tuple, list) or len(rows) != BATCH_SIZE:
        raise ValueError("The batch is not its complete five-budget population")
    identities = []
    for row, case in zip(rows, expected, strict=True):
        if row.get("case") != asdict(case) or row.get("case_id") != case.case_id:
            raise ValueError("A planned request was reordered, replaced or duplicated")
        identities.append(row["case_id"])
    if len(set(identities)) != len(identities):
        raise ValueError("Duplicated request identity")
    return {"expected": BATCH_SIZE, "observed": len(rows),
            "failures": sum(row.get("failure") is not None for row in rows),
            "success_filter_used": False}


def static_library():
    """All valid <=2 actions and seven declared 3-action controls, then STOP.

    This is a bounded candidate comparator, not an oracle over all policies.
    Never compile an infeasible long candidate by replacing it after its draw.
    """
    prefixes = {()}
    for length in (1, 2):
        prefixes.update(product(ACTIONS[:-1], repeat=length))
    prefixes.update((action,) * HORIZON for action in ACTIONS[:5])
    prefixes.update((tuple(ACTIONS[:3]), tuple(reversed(ACTIONS[:5]))[:3]))
    valid = []
    for prefix in sorted(prefixes, key=lambda p: (len(p), p)):
        budget, fresh = ServiceBudget(max(BUDGETS)).charge("encode"), False
        for action in prefix:
            if action == "verify" and fresh or not budget.affordable(action):
                break
            budget = budget.charge(action)
            fresh = action == "verify"
        else:
            final = budget.charge("stop").charge("delivery")
            valid.append({"schedule": list(prefix), "required_credits": final.spent})
    return valid


def gradient_cases(snapshot_id, batch):
    if type(snapshot_id) is not str or not snapshot_id or type(batch) is not int or not 0 <= batch < 16:
        raise ValueError("Invalid frozen gradient diagnostic population")
    # Share source/noise keys across snapshots, but retain snapshot identity in
    # the row. No observer outcome enters these keys or the optimizer.
    return tuple({"snapshot_id": snapshot_id, "batch": batch, "position": position,
                  "source_id": _seed("GRADIENT", batch, budget, "source") % 64,
                  "budget": budget, "seed": _seed("GRADIENT", batch, budget, "runtime"),
                  "namespace": data_namespace("GRADIENT")}
                 for position, budget in enumerate(BUDGETS))


def protocol():
    library = static_library()
    runs = [{"ancestor": a, "arm": arm, "replicate": r, "run_id": run_id(a, arm, r),
             "training_case_sha256": identity([asdict(c) for u in range(UPDATES)
                  for c in update_cases(a, arm, r, u)])} for a, arm, r in all_runs()]
    run_count = len(runs)
    initial_models = len(ANCESTORS)
    evaluation_models = run_count + initial_models
    qualification_runs = len(ANCESTORS) * len(ARMS)
    return {
        "schema": SCHEMA, "status": "pre_outcome_design; no_training_result_or_promotion",
        "namespace": NAMESPACE,
        "ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
        "ancestors": [{"label": label, "file_sha256": pin} for label, pin in ANCESTORS],
        "ancestor_law": "explicit_generator_only_mean_to_sampled_parameter_import; CPU_float64",
        "qualified_component_source_manifest_sha256": QUALIFIED_COMPONENT_SOURCE_SHA256,
        "qualified_component_tests": {"ran": 55, "failures": 0, "errors": 0, "skipped": 0,
                                       "new_runner_qualification_still_required": True},
        "arms": [{"name": name, **ARM_RULES[name], "anchor_weight_both_groups": .05} for name in ARMS],
        "replicate_seeds": list(REPLICATES), "head_initialization_seed": 0,
        "all_arms_same_requires_grad_and_model_profile": True,
        "observation": "full_public", "resource_observation": "logical_zero",
        "runtime_strategy": "dynamic", "emission_law": "stochastic",
        "gamma": 2., "objective": "ideal_fault_free_service_return_moment_plus_0.05_pre_emission_anchor",
        "full_physical_net_is_separately_reported_not_replaced": True,
        "horizon": HORIZON, "budgets": list(BUDGETS), "updates": UPDATES, "batch_size": BATCH_SIZE,
        "budget_sampling": "exactly_one_each_per_batch; hash_order_frozen_before_outcomes",
        "source_sampling": "predeclared_hash_draws_from_64; paired_across_all_arms_and_ancestors",
        "train_source_ids": list(TRAIN_SOURCES),
        "data_namespaces": {role: data_namespace(role) for role in ("TRAIN", "SELECTION", "DEV", "GRADIENT", "QUALIFICATION")},
        "runs": runs, "run_order": "as_listed; no_seed_selection_or_optional_stopping",
        "optimizer": {"name": "Adam", "actor_lr": .001, "generator_lr": .00001,
                      "betas": [.9, .999], "epsilon": 1e-8, "weight_decay": 0.,
                      "gradient_clip_l2_each_group": 5., "combined_global_clip": False,
                      "critic_training": False, "risk_clipping_is_an_update_rule_not_unbiased_gradient": True},
        "baseline": {"class": "HistoricalResidualBaseline", "strength": 1.,
                     "first_update": 0., "commit": "all_returned_service_moment_values_after_complete_optimizer_update",
                     "information": "completed_prior_batches_only", "same_batch_LOO": False,
                     "anchor_only_history": "sampled_score_risk_values_diagnostic_only"},
        "checkpoint_updates": [0, 8, 16, 24, 32],
        "failure_rule": "returned_episode_failure_finishes_all_5_requests_then_rejects_update; uncaught_preflight_IO_exception_retains_attempts_and_missing_plan_without_replacement; stop_affected_run; never_publish_partial_as_32_step_endpoint",
        "training_requests": run_count * UPDATES * BATCH_SIZE,
        "qualification": {"namespace": data_namespace("QUALIFICATION"),
                          "ancestors": [a for a, _ in ANCESTORS], "arms": list(ARMS),
                          "replicates": [REPLICATES[0]], "updates": 2, "batch_size": BATCH_SIZE,
                          "requests": qualification_runs * 2 * BATCH_SIZE,
                          "included_in_formal_training": False},
        "gradient_diagnostic": {"initial_snapshots": initial_models, "final_snapshots": run_count,
            "independent_batches_per_snapshot": 16, "episodes_per_batch": BATCH_SIZE,
            "requests": evaluation_models * 16 * BATCH_SIZE,
            "compare_same_batch": ["score", "text_rb"], "baseline": "same_frozen_prior_mean_for_both",
            "groups": ["actor", "core", "emissions", "generator_other"],
            "store_cross_estimator_gram": True, "raw_core_gradients_each_update": True,
            "optimizer_updates": 0, "used_for_seed_or_step_selection": False,
            "scope": "finite_sample_gradient_dispersion_conditional_on_fixed_weights; not_performance_or_L2_proof"},
        "static_selection": {"source_ids": list(SELECTION_SOURCES), "draw_ids": [0, 1],
            "data_role": "SELECTION_TRAIN_only", "candidates": library,
            "candidates_per_budget": {str(b): sum(r["required_credits"] <= b for r in library) for b in BUDGETS},
            "actual_execution_budget": max(BUDGETS),
            "budget_interpretation": "budget_filtered_fixed_path_counterfactual_selection; DEV_runs_actual_each_budget",
            "selector": "minimum_sample_service_exponential_moment; ties_by_listed_candidate_order",
            "same_selected_schedule_for_service_and_actual_full_net_reporting": True,
            "selected_schedules_per_model_budget": 1,
            "requests": evaluation_models * len(SELECTION_SOURCES) * 2 * len(library)},
        "development": {"models": evaluation_models, "source_ids": list(DEV_SOURCES), "draw_ids": list(DEV_DRAWS),
            "budgets": list(BUDGETS), "policies": ["dynamic", "greedy", "train_selected_fixed", "stop0"],
            "requests": evaluation_models * len(DEV_SOURCES) * len(DEV_DRAWS) * len(BUDGETS) * 4,
            "endpoint": "all_32_update_exports_and_all_4_untrained_sampled_imports",
            "request_order": "hash_permutation_of_model_policy_within_source_draw_budget_blocks",
            "primary_policy": "dynamic_actual_categorical",
            "primary_metric": "service_only_CE_of_equal_budget_population_exponential_moment",
            "secondary_metric": "actual_net_with_audit_close_CE_on_same_population",
            "bootstrap": {"unit": "source; retain_all_draws_budgets_models_and_policies", "replicates": 2000,
                          "interval": "nominal_development_percentile_95; no_multiple_testing_or_hardware_dependence_coverage_claim"},
            "threshold_selection": False, "auto_promotion": False},
        "primary_comparisons": ["joint_text_rb_anchor_minus_joint_score_anchor",
            "joint_text_rb_anchor_minus_actor_risk_text_rb_anchor",
            "joint_text_rb_anchor_minus_anchor_only", "joint_score_anchor_minus_anchor_only",
            "each_dynamic_minus_own_train_selected_fixed", "each_dynamic_minus_own_stop0"],
        "hard_exclusions": ["full_physical_gradient_claim", "success_only_population", "same_draw_private_oracle",
            "toy_as_large_model_result", "posterior_calibration_from_NDU", "natural_semantic_qualification",
            "global_optimum_from_local_training", "infinite_horizon_or_continuous_renewal_claim"],
    }

