"""Complete source-paired online evaluation; no fitting or arm selection."""

import math

import numpy as np

from .online_portfolio_policy_v4 import ARMS
from .online_portfolio_study_v4 import validate_online_rows
from .sampled_branch_dataset_v3 import ANCESTORS


RETURNS = ("full_invocation_return", "net_with_audit_close", "net_return", "service_only_return", "observed_utility")
COMPONENTS = ("full_invocation_cost", "service_cost", "invocation_cpu_seconds", "invocation_wall_seconds",
              "query_cpu_seconds", "query_wall_seconds", "query_count")
PAIRS = (("paid_prefix_innovation_q5", "initial_public_q41"),
         ("paid_prefix_innovation_q5", "paid_prefix_input_history_q5"),
         ("paid_prefix_innovation_q5", "global_fixed"), ("paid_prefix_innovation_q5", "stop0"),
         ("initial_public_q41", "global_fixed"), ("initial_public_q41", "stop0"),
         ("paid_prefix_input_history_q5", "initial_public_q41"),
         ("paid_prefix_input_history_q5", "global_fixed"), ("paid_prefix_input_history_q5", "stop0"),
         ("global_fixed", "stop0"))


def source_moments(values):
    risk = np.exp(-2 * values)
    if not np.isfinite(risk).all() or not (risk > 0).all():
        raise ValueError("Every actual request must enter a finite risk moment; no clipping/deletion")
    return risk.mean(axis=(1, 2))


def certainty_equivalent(moments):
    return -math.log(math.fsum(float(x) for x in moments) / len(moments)) / 2


def analyze_online(rows, plan):
    validate_online_rows(rows, plan.cases())
    shape = (plan.sources, plan.prefix_draws, plan.future_draws)
    indices = np.random.default_rng(9700503).integers(0, plan.sources,
        size=(plan.declaration()["bootstrap_replicates"], plan.sources))
    models = {}
    for ancestor, _ in ANCESTORS:
        policies = {}
        for arm in ARMS:
            arrays = {key: np.empty(shape, dtype=np.float64) for key in RETURNS + COMPONENTS}
            failures = np.empty(shape, dtype=np.bool_)
            seen = set()
            for row in rows:
                case = row["case"]
                if case["ancestor"] != ancestor or case["arm"] != arm:
                    continue
                key = (case["source_id"], case["prefix_draw"], case["future_draw"])
                if key in seen or any(type(v) is not int or not 0 <= v < n for v, n in zip(key, shape)):
                    raise ValueError("The online policy contains a duplicate or invalid requested cell")
                seen.add(key)
                for metric in arrays:
                    value = row[metric]
                    if not math.isfinite(value):
                        raise ValueError("Nonfinite online observation retained; complete analysis unavailable")
                    arrays[metric][key] = value
                failures[key] = row["failure"] is not None
            if len(seen) != math.prod(shape):
                raise ValueError("A failed or successful policy cell was omitted")
            policies[arm] = {"CE": {key: certainty_equivalent(source_moments(arrays[key])) for key in RETURNS},
                "means": {key: float(value.mean()) for key, value in arrays.items()},
                "source_primary_moments": source_moments(arrays[RETURNS[0]]).tolist(),
                "failure_count": int(failures.sum()), "request_count": int(failures.size),
                "failure_rate": float(failures.mean()),
                "every_query_is_inside_its_own_actual_request": True}
        contrasts = {}
        for left, right in PAIRS:
            lm = np.asarray(policies[left]["source_primary_moments"])
            rm = np.asarray(policies[right]["source_primary_moments"])
            values = -.5 * np.log(lm[indices].mean(axis=1)) + .5 * np.log(rm[indices].mean(axis=1))
            contrasts[left + "_minus_" + right] = {
                "CE_difference": certainty_equivalent(lm) - certainty_equivalent(rm),
                "nominal_source_bootstrap_CI95": np.quantile(values, [.025, .975]).tolist()}
        models[ancestor] = {"policies": policies, "contrasts": contrasts}
    return {"schema": "hepta.sampled-online-portfolio.complete-analysis.v4", "population": plan.declaration(),
        "models": models, "primary_contrast": PAIRS[0][0] + "_minus_" + PAIRS[0][1],
        "actual_requests": len(rows), "failed_requests_retained": sum(row["failure"] is not None for row in rows),
        "actual_media_files": sum(len(row["artifact_sha256"]) for row in rows),
        "deployed_feature_query_cost_included": True, "primary_return": RETURNS[0],
        "query_diagnostic_cost_added_twice": False, "bootstrap_unit": "complete_source_cluster",
        "paired_source_indices_shared_across_all_models_and_arms": True,
        "nominal_CI_only": True, "multiplicity_correction_claimed": False,
        "physical_cross_request_independence_certified": False, "population_optimality_claimed": False,
        "semantic_or_foundation_model_qualification_claimed": False}

