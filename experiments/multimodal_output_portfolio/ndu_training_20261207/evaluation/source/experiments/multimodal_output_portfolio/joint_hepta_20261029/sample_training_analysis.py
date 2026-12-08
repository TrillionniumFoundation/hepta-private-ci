"""Pure, complete-population analysis for the frozen sampled service pilot.

No file I/O, model loading, fitting, runtime execution, or policy promotion occurs
here. File-byte pins are supplied by the independently verifying runner; this
module additionally hashes the exact JSON-compatible payloads it receives.
Every failed request is retained. Missing or nonfinite cells make the affected
complete analysis unavailable instead of being imputed or dropped.
"""

import hashlib
import json
import math

import numpy as np


SCHEMA = "hepta.sampled-service-training-analysis.v3"
EVALUATION_PLAN_SCHEMA = "hepta.sampled-service-training-evaluation-plan.v3"
PROTOCOL_SHA256 = "511b5c1976fa0bd0eb1a992d970176028b39db74a79b9f3ef11d740c28eceefd"
BOOTSTRAP_SEED = 2026120703
METRICS = ("service_only_return", "net_with_audit_close")
POLICIES = ("dynamic", "greedy", "train_selected_fixed", "stop0")
ARM_PAIRS = (
    ("joint_text_rb_anchor", "joint_score_anchor"),
    ("joint_text_rb_anchor", "actor_risk_text_rb_anchor"),
    ("joint_text_rb_anchor", "anchor_only"),
    ("joint_score_anchor", "anchor_only"),
)


class IncompletePopulation(ValueError):
    """The full predeclared population cannot be analyzed without changing it."""


def canonical_digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def _sha(value, label):
    if (
        not isinstance(value, str)
        or len(value) != 64
        or set(value) - set("0123456789abcdef")
    ):
        raise ValueError(f"{label} must be a lowercase SHA256")


def _protocol(protocol):
    if canonical_digest(protocol) != PROTOCOL_SHA256:
        raise ValueError("The original frozen training protocol changed")
    return protocol


def validate_registry(models, protocol):
    """Require the original four imports and every one of 32 trained endpoints.

    Additional checkpoint/source metadata is allowed and included in the payload
    hash. The runner must independently verify those weight and source files.
    Returns an ordered dictionary keyed by the exact frozen model identity.
    """
    _protocol(protocol)
    if type(models) not in (list, tuple):
        raise ValueError("Supply the complete ordered model registry")
    expected = []
    for ancestor in protocol["ancestors"]:
        expected.append(
            {
                "model_id": ancestor["label"] + "--initial",
                "ancestor": ancestor["label"],
                "kind": "initial",
                "arm": None,
                "replicate": None,
            }
        )
    for run in protocol["runs"]:
        expected.append(
            {
                "model_id": run["run_id"],
                "ancestor": run["ancestor"],
                "kind": "trained",
                "arm": run["arm"],
                "replicate": run["replicate"],
            }
        )
    if len(models) != len(expected) or len(models) != 36:
        raise IncompletePopulation(
            "All four initial and all 32 trained endpoints are required"
        )
    registry = {}
    for model, target in zip(models, expected, strict=True):
        if (
            type(model) is not dict
            or not set(target) <= set(model)
            or any(model[key] != value for key, value in target.items())
        ):
            raise IncompletePopulation(
                "Registry order, ancestor, arm, seed, or endpoint identity changed"
            )
        if model["model_id"] in registry:
            raise IncompletePopulation("A model endpoint was duplicated")
        registry[model["model_id"]] = model
    return registry


def _binding(
    rows,
    models,
    protocol,
    *,
    source_sha256,
    protocol_sha256,
    registry_sha256,
    rows_sha256,
):
    for key, value in (
        ("source_sha256", source_sha256),
        ("protocol_sha256", protocol_sha256),
        ("registry_sha256", registry_sha256),
        ("rows_sha256", rows_sha256),
    ):
        _sha(value, key)
    if (
        protocol_sha256 != canonical_digest(protocol)
        or protocol_sha256 != PROTOCOL_SHA256
    ):
        raise ValueError("Protocol payload and its declared pin differ")
    return {
        "source_sha256": source_sha256,
        "protocol_sha256": protocol_sha256,
        "registry_sha256": registry_sha256,
        "rows_sha256": rows_sha256,
        "registry_payload_sha256": canonical_digest(models),
        "rows_payload_sha256": canonical_digest(rows),
        "file_byte_verification_required_of_calling_runner": True,
        "file_bytes_reverified_by_this_pure_module": False,
    }


def _row(row, *, role, registry, protocol):
    if type(row) is not dict or type(row.get("case")) is not dict:
        raise IncompletePopulation(
            "Every actual request needs its complete case record"
        )
    case = row["case"]
    fields = {
        "role",
        "qualification",
        "model_id",
        "source_id",
        "draw",
        "budget",
        "policy",
        "candidate_index",
        "namespace",
        "seed",
    }
    if (
        set(case) != fields
        or case["qualification"] is not False
        or case["namespace"] != protocol["data_namespaces"][role]
    ):
        raise IncompletePopulation(
            "Only the exact formal evaluation role/namespace/case schema is admitted"
        )
    if case.get("role") != role or case.get("model_id") not in registry:
        raise IncompletePopulation("A row belongs to another role or model")
    for key in ("source_id", "draw", "budget", "seed"):
        if type(case.get(key)) is not int:
            raise IncompletePopulation(f"Case {key} must be an integer")
    if not 0 <= case["seed"] < 2**63:
        raise IncompletePopulation(
            "Runtime seed is outside the declared integer domain"
        )
    expected_seed = int(
        canonical_digest(
            {
                "schema": EVALUATION_PLAN_SCHEMA,
                "role": role,
                "source_id": case["source_id"],
                "draw": case["draw"],
                "budget": case["budget"],
                "stream": "runtime",
            }
        )[:15],
        16,
    )
    if case["seed"] != expected_seed:
        raise IncompletePopulation(
            "Runtime seed differs from the pre-outcome evaluation extension"
        )
    if row.get("case_id") != canonical_digest(case):
        raise IncompletePopulation(
            "Case identity differs from its exact recorded payload"
        )
    if "failure" not in row or (
        row["failure"] is not None
        and (not isinstance(row["failure"], str) or not row["failure"])
    ):
        raise IncompletePopulation("Failure status must be explicit for every request")
    for metric in METRICS:
        value = row.get(metric)
        if type(value) not in (int, float) or not math.isfinite(value):
            raise IncompletePopulation(
                "A real finite return is required even for failed requests"
            )
    return case


def _risk(values):
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        result = np.exp(-2.0 * values)
    if not np.isfinite(result).all() or not (result > 0).all():
        raise IncompletePopulation(
            "Complete risk moments exceed the supported numeric domain; no clipping"
        )
    return result


def _ce(moment):
    average = math.fsum(float(value) for value in moment) / len(moment)
    if not math.isfinite(average) or average <= 0:
        raise IncompletePopulation(
            "A complete positive finite exponential moment is required"
        )
    return -math.log(average) / 2.0


def select_static(
    rows,
    models,
    protocol,
    *,
    source_sha256,
    protocol_sha256,
    registry_sha256,
    rows_sha256,
):
    """Select each model/budget's static schedule using SELECTION alone.

    All 49 schedules execute at budget 190. Lower budgets filter by the frozen
    required-credit ledger; their selection values are fixed-path counterfactual
    comparisons, not actual lower-budget executions. DEV must execute each
    chosen schedule at its true budget. Ties use the original library order.
    """
    registry = validate_registry(models, protocol)
    if type(rows) not in (list, tuple):
        raise IncompletePopulation("Supply the entire SELECTION result population")
    plan = protocol["static_selection"]
    sources, draws, candidates = (
        plan["source_ids"],
        plan["draw_ids"],
        plan["candidates"],
    )
    if (
        sources != list(range(8))
        or draws != [0, 1]
        or len(candidates) != 49
        or plan["actual_execution_budget"] != 190
    ):
        raise ValueError("The fixed SELECTION population changed")
    expected_count = len(registry) * len(sources) * len(draws) * len(candidates)
    if len(rows) != expected_count or expected_count != plan["requests"]:
        raise IncompletePopulation(
            "SELECTION requests are missing or extra, including failed cells"
        )
    model_index = {name: index for index, name in enumerate(registry)}
    shape = (len(registry), len(sources), len(draws), len(candidates))
    values = {metric: np.empty(shape, dtype=np.float64) for metric in METRICS}
    failures = np.empty(shape, dtype=np.bool_)
    seen, identities = set(), set()
    for row in rows:
        case = _row(row, role="SELECTION", registry=registry, protocol=protocol)
        index = case.get("candidate_index")
        if (
            case.get("policy") != "fixed"
            or case["budget"] != 190
            or type(index) is not int
            or not 0 <= index < len(candidates)
            or case["source_id"] not in sources
            or case["draw"] not in draws
        ):
            raise IncompletePopulation(
                "SELECTION cell differs from the frozen candidate population"
            )
        key = (model_index[case["model_id"]], case["source_id"], case["draw"], index)
        if key in seen or row["case_id"] in identities:
            raise IncompletePopulation(
                "SELECTION contains a duplicate cell or request identity"
            )
        seen.add(key)
        identities.add(row["case_id"])
        for metric in METRICS:
            values[metric][key] = row[metric]
        failures[key] = row["failure"] is not None
    if len(seen) != expected_count:
        raise IncompletePopulation(
            "SELECTION does not retain its complete Cartesian population"
        )
    risks = {metric: _risk(value) for metric, value in values.items()}
    choices, summaries = {}, {}
    for model_id, model_i in model_index.items():
        candidate_rows = []
        for index, candidate in enumerate(candidates):
            moment = {
                metric: risks[metric][model_i, :, :, index].mean(axis=1)
                for metric in METRICS
            }
            candidate_rows.append(
                {
                    "candidate_index": index,
                    "schedule": list(candidate["schedule"]),
                    "required_credits": candidate["required_credits"],
                    "request_count": len(sources) * len(draws),
                    "failure_count": int(failures[model_i, :, :, index].sum()),
                    "mean_exponential_moment": {
                        metric: float(value.mean()) for metric, value in moment.items()
                    },
                    "CE": {metric: _ce(value) for metric, value in moment.items()},
                    "source_moments": {
                        metric: value.tolist() for metric, value in moment.items()
                    },
                }
            )
        choices[model_id] = {}
        for budget in protocol["budgets"]:
            eligible = [
                index
                for index, candidate in enumerate(candidates)
                if candidate["required_credits"] <= budget
            ]
            if (
                not eligible
                or len(eligible) != plan["candidates_per_budget"][str(budget)]
            ):
                raise ValueError(
                    "Static feasibility filtering differs from the frozen service account"
                )
            chosen = min(
                eligible,
                key=lambda index: (
                    candidate_rows[index]["mean_exponential_moment"][
                        "service_only_return"
                    ],
                    index,
                ),
            )
            choices[model_id][str(budget)] = chosen
        summaries[model_id] = candidate_rows
    binding = _binding(
        rows,
        models,
        protocol,
        source_sha256=source_sha256,
        protocol_sha256=protocol_sha256,
        registry_sha256=registry_sha256,
        rows_sha256=rows_sha256,
    )
    return {
        "schema": SCHEMA + ".selection",
        "binding": binding,
        "gamma": 2.0,
        "selected_candidate_indices": choices,
        "candidate_statistics": summaries,
        "candidate_library": candidates,
        "candidate_count": len(candidates),
        "candidate_counts_per_budget": dict(plan["candidates_per_budget"]),
        "actual_execution_budget": 190,
        "actual_requests": len(rows),
        "failed_requests_retained": int(failures.sum()),
        "source_ids": list(sources),
        "draw_ids": list(draws),
        "selector": "minimum_equal_source_equal_draw_service_exponential_moment; ties_by_library_index",
        "same_schedule_for_service_and_full_net_reporting": True,
        "lower_budget_selection_is_counterfactual_fixed_path": True,
        "DEV_accessed": False,
        "training_or_step_selection_performed": False,
        "population_optimum_claimed": False,
    }


def _selection_binding(
    selection,
    registry,
    models,
    protocol,
    source_sha256,
    protocol_sha256,
    registry_sha256,
):
    if type(selection) is not dict or selection.get("schema") != SCHEMA + ".selection":
        raise ValueError("DEV requires the frozen SELECTION receipt")
    expected = {
        "source_sha256": source_sha256,
        "protocol_sha256": protocol_sha256,
        "registry_sha256": registry_sha256,
        "registry_payload_sha256": canonical_digest(models),
    }
    if any(
        selection.get("binding", {}).get(key) != value
        for key, value in expected.items()
    ):
        raise ValueError(
            "SELECTION and DEV do not bind the same source, protocol, and model registry"
        )
    if (
        selection.get("candidate_library") != protocol["static_selection"]["candidates"]
        or set(selection.get("selected_candidate_indices", {})) != set(registry)
        or set(selection.get("candidate_statistics", {})) != set(registry)
        or selection.get("actual_requests") != protocol["static_selection"]["requests"]
        or selection.get("DEV_accessed") is not False
    ):
        raise ValueError(
            "SELECTION changed its candidate library, model family, or data role"
        )
    budgets = {str(budget) for budget in protocol["budgets"]}
    candidates = protocol["static_selection"]["candidates"]
    for model_id, choices in selection["selected_candidate_indices"].items():
        if set(choices) != budgets:
            raise ValueError("Every model/budget requires a frozen selected candidate")
        statistics = selection["candidate_statistics"][model_id]
        if type(statistics) is not list or len(statistics) != len(candidates):
            raise ValueError("SELECTION must retain every candidate, not just winners")
        for index, (row, candidate) in enumerate(
            zip(statistics, candidates, strict=True)
        ):
            if (
                row.get("candidate_index") != index
                or row.get("schedule") != candidate["schedule"]
                or row.get("required_credits") != candidate["required_credits"]
                or row.get("request_count") != 16
                or type(row.get("failure_count")) is not int
                or not 0 <= row["failure_count"] <= 16
            ):
                raise ValueError("A SELECTION candidate record changed")
            for metric in METRICS:
                moments = row.get("source_moments", {}).get(metric)
                if (
                    type(moments) is not list
                    or len(moments) != 8
                    or any(
                        type(value) not in (int, float)
                        or not math.isfinite(value)
                        or value <= 0
                        for value in moments
                    )
                ):
                    raise ValueError(
                        "SELECTION candidate source moments are incomplete"
                    )
                if not math.isclose(
                    row["mean_exponential_moment"][metric],
                    math.fsum(moments) / 8,
                    rel_tol=1e-12,
                    abs_tol=1e-15,
                ) or not math.isclose(
                    row["CE"][metric], _ce(moments), rel_tol=1e-12, abs_tol=1e-15
                ):
                    raise ValueError(
                        "SELECTION moment and CE summaries are inconsistent"
                    )
        for budget, index in choices.items():
            if (
                type(index) is not int
                or not 0 <= index < len(candidates)
                or candidates[index]["required_credits"] > int(budget)
            ):
                raise ValueError(
                    "A selected static schedule is infeasible at its DEV budget"
                )
            eligible = [
                i
                for i, candidate in enumerate(candidates)
                if candidate["required_credits"] <= int(budget)
            ]
            chosen = min(
                eligible,
                key=lambda i: (
                    statistics[i]["mean_exponential_moment"]["service_only_return"],
                    i,
                ),
            )
            if index != chosen:
                raise ValueError(
                    "A static choice differs from the frozen service-risk selector and tie rule"
                )


def analyze_development(
    rows,
    models,
    protocol,
    selection,
    *,
    source_sha256,
    protocol_sha256,
    registry_sha256,
    rows_sha256,
    bootstrap_seed,
):
    """Analyze all endpoints with paired, source-cluster nominal DEV intervals.

    Source is the only resampled unit. Every selected source retains all four
    draws, all five budgets, all models and all policies. The primary CE is the
    log of the equal-budget population moment, never the mean of budget CEs.
    No seed/arm is selected and intervals do not cover training-seed uncertainty,
    physical cross-request dependence, or the family of multiple comparisons.
    """
    registry = validate_registry(models, protocol)
    if type(rows) not in (list, tuple):
        raise IncompletePopulation("Supply the entire DEV result population")
    if type(bootstrap_seed) is not int or bootstrap_seed != BOOTSTRAP_SEED:
        raise ValueError(
            "The independent evaluation extension froze bootstrap seed 2026120703"
        )
    plan = protocol["development"]
    sources, draws, budgets = plan["source_ids"], plan["draw_ids"], plan["budgets"]
    if (
        sources != list(range(16))
        or draws != [0, 1, 2, 3]
        or budgets != [65, 90, 115, 140, 190]
        or tuple(plan["policies"]) != POLICIES
        or plan["bootstrap"]["replicates"] != 2000
    ):
        raise ValueError("The frozen DEV population changed")
    _selection_binding(
        selection,
        registry,
        models,
        protocol,
        source_sha256,
        protocol_sha256,
        registry_sha256,
    )
    expected_count = (
        len(registry) * len(sources) * len(draws) * len(budgets) * len(POLICIES)
    )
    if len(rows) != expected_count or expected_count != plan["requests"]:
        raise IncompletePopulation(
            "DEV requests are missing or extra, including failed cells"
        )
    model_index = {name: index for index, name in enumerate(registry)}
    budget_index = {budget: index for index, budget in enumerate(budgets)}
    policy_index = {policy: index for index, policy in enumerate(POLICIES)}
    shape = (len(registry), len(POLICIES), len(sources), len(draws), len(budgets))
    values = {metric: np.empty(shape, dtype=np.float64) for metric in METRICS}
    failures = np.empty(shape, dtype=np.bool_)
    seen, identities = set(), set()
    for row in rows:
        case = _row(row, role="DEV", registry=registry, protocol=protocol)
        policy = case.get("policy")
        if (
            policy not in policy_index
            or case["budget"] not in budget_index
            or case["source_id"] not in sources
            or case["draw"] not in draws
            or "candidate_index" not in case
        ):
            raise IncompletePopulation(
                "DEV cell differs from the frozen model/policy/budget population"
            )
        expected_candidate = (
            selection["selected_candidate_indices"][case["model_id"]][
                str(case["budget"])
            ]
            if policy == "train_selected_fixed"
            else None
        )
        if (
            case["candidate_index"] != expected_candidate
            or expected_candidate is not None
            and type(case["candidate_index"]) is not int
        ):
            raise IncompletePopulation(
                "DEV did not execute the frozen model/budget static choice"
            )
        key = (
            model_index[case["model_id"]],
            policy_index[policy],
            case["source_id"],
            case["draw"],
            budget_index[case["budget"]],
        )
        if key in seen or row["case_id"] in identities:
            raise IncompletePopulation(
                "DEV contains a duplicate cell or request identity"
            )
        seen.add(key)
        identities.add(row["case_id"])
        for metric in METRICS:
            values[metric][key] = row[metric]
        failures[key] = row["failure"] is not None
    if len(seen) != expected_count:
        raise IncompletePopulation(
            "DEV did not retain its complete Cartesian population"
        )
    risks = {metric: _risk(value) for metric, value in values.items()}
    moments = {metric: value.mean(axis=(3, 4)) for metric, value in risks.items()}
    indices = np.random.default_rng(bootstrap_seed).integers(
        0, len(sources), size=(plan["bootstrap"]["replicates"], len(sources))
    )
    bootstrap_ce = {
        metric: -0.5 * np.log(value[:, :, indices].mean(axis=-1))
        for metric, value in moments.items()
    }
    summaries = {}
    for model_id, model_i in model_index.items():
        policies = {}
        for policy, policy_i in policy_index.items():
            by_budget = {}
            for budget, budget_i in budget_index.items():
                by_budget[str(budget)] = {
                    "CE": {
                        metric: _ce(
                            risk[model_i, policy_i, :, :, budget_i].mean(axis=1)
                        )
                        for metric, risk in risks.items()
                    },
                    "request_count": len(sources) * len(draws),
                    "failure_count": int(
                        failures[model_i, policy_i, :, :, budget_i].sum()
                    ),
                    "descriptive_only": True,
                }
            policies[policy] = {
                "CE": {
                    metric: _ce(value[model_i, policy_i])
                    for metric, value in moments.items()
                },
                "means": {
                    metric: float(value[model_i, policy_i].mean())
                    for metric, value in values.items()
                },
                "source_moments": {
                    metric: value[model_i, policy_i].tolist()
                    for metric, value in moments.items()
                },
                "request_count": len(sources) * len(draws) * len(budgets),
                "failure_count": int(failures[model_i, policy_i].sum()),
                "failure_rate": float(failures[model_i, policy_i].mean()),
                "by_budget": by_budget,
            }
        summaries[model_id] = {"model": registry[model_id], "policies": policies}

    def contrast(left_model, left_policy, right_model, right_policy):
        left, right = model_index[left_model], model_index[right_model]
        lp, rp = policy_index[left_policy], policy_index[right_policy]
        metric_rows = {}
        for metric in METRICS:
            delta = bootstrap_ce[metric][left, lp] - bootstrap_ce[metric][right, rp]
            metric_rows[metric] = {
                "CE_difference": _ce(moments[metric][left, lp])
                - _ce(moments[metric][right, rp]),
                "nominal_source_bootstrap_CI95": np.quantile(
                    delta, [0.025, 0.975]
                ).tolist(),
            }
        return {
            "left_model": left_model,
            "left_policy": left_policy,
            "right_model": right_model,
            "right_policy": right_policy,
            "metrics": metric_rows,
        }

    policy_contrasts = {}
    for model_id in registry:
        policy_contrasts[model_id] = {
            "dynamic_minus_" + baseline: contrast(
                model_id, "dynamic", model_id, baseline
            )
            for baseline in ("train_selected_fixed", "stop0")
        }
    arm_contrasts = []
    lookup = {
        (model["ancestor"], model["replicate"], model["arm"]): model_id
        for model_id, model in registry.items()
        if model["kind"] == "trained"
    }
    for ancestor in protocol["ancestors"]:
        for replicate in protocol["replicate_seeds"]:
            for left_arm, right_arm in ARM_PAIRS:
                result = contrast(
                    lookup[(ancestor["label"], replicate, left_arm)],
                    "dynamic",
                    lookup[(ancestor["label"], replicate, right_arm)],
                    "dynamic",
                )
                result.update(
                    ancestor=ancestor["label"],
                    replicate=replicate,
                    comparison=left_arm + "_minus_" + right_arm,
                )
                arm_contrasts.append(result)
    binding = _binding(
        rows,
        models,
        protocol,
        source_sha256=source_sha256,
        protocol_sha256=protocol_sha256,
        registry_sha256=registry_sha256,
        rows_sha256=rows_sha256,
    )
    return {
        "schema": SCHEMA + ".development",
        "binding": binding,
        "selection_receipt_payload_sha256": canonical_digest(selection),
        "selection_result_rows_sha256": selection["binding"]["rows_sha256"],
        "models": summaries,
        "policy_contrasts": policy_contrasts,
        "arm_contrasts": arm_contrasts,
        "actual_requests": len(rows),
        "failed_requests_retained": int(failures.sum()),
        "primary_policy": "dynamic",
        "primary_metric": "service_only_return",
        "secondary_metric": "net_with_audit_close",
        "gamma": 2.0,
        "budget_aggregation": "uniform_population_exponential_moment_then_one_log; not_average_budget_CE",
        "bootstrap_unit": "complete_source_cluster",
        "bootstrap_sources": len(sources),
        "bootstrap_replicates": len(indices),
        "bootstrap_seed": bootstrap_seed,
        "bootstrap_indices_sha256": canonical_digest(indices.tolist()),
        "paired_source_indices_shared_across_models_arms_policies_and_metrics": True,
        "within_source_draws_and_budgets_retained_together": True,
        "training_replicates_reported_separately_no_seed_selection": True,
        "same_selected_schedule_for_both_metrics": True,
        "nominal_development_CI_only": True,
        "multiplicity_correction_claimed": False,
        "training_seed_uncertainty_covered": False,
        "physical_cross_request_independence_certified": False,
        "threshold_or_policy_selection_from_DEV": False,
        "auto_promotion": False,
        "population_optimality_claimed": False,
        "foundation_model_qualification_claimed": False,
    }
