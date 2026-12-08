"""Pure complete twenty-model paired action-CV selection and fresh TEST.

The arithmetic follows the previously audited complete source-cluster method,
with new model population, namespace, bootstrap seed and paired contrasts.
No historical trained endpoint enters this confirmation population.
"""

from collections import defaultdict
from dataclasses import asdict
import math

import numpy as np

from .sampled_action_cv_plan_v1 import (
    ANCESTORS,
    ARMS,
    BOOTSTRAP_REPLICATES,
    BOOTSTRAP_SEED,
    BUDGETS,
    POLICIES,
    REPLICATES,
    evaluation_cases,
    identity,
    model_population,
    protocol,
    run_id,
    static_library,
)


SCHEMA = "hepta.action-conditional-cv-paired-analysis.v1"
METRICS = ("service_only_return", "net_with_audit_close")
DESCRIPTORS = ("model_id", "ancestor", "arm", "replicate", "kind")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _pin(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and not set(value) - set("0123456789abcdef")
    )


def _ce(moments):
    _require(
        bool(moments) and all(math.isfinite(x) and x > 0 for x in moments),
        "Finite positive moments required",
    )
    return -math.log(math.fsum(moments) / len(moments)) / 2.0


def _moment(values):
    terms = [math.exp(-2.0 * value) for value in values]
    _require(
        bool(terms) and all(math.isfinite(x) and x > 0 for x in terms),
        "Return exponential is outside finite domain",
    )
    return math.fsum(terms) / len(terms)


def validate_models(models, *, qualification=False):
    _require(
        qualification is False,
        "This module admits only the fresh complete twenty-model formal population",
    )
    expected = model_population()
    _require(
        type(models) in (list, tuple) and len(models) == len(expected),
        "Complete twenty-model paired study population required",
    )
    for actual, descriptor in zip(models, expected, strict=True):
        _require(
            all(actual.get(k) == descriptor[k] for k in DESCRIPTORS),
            "Model order/identity differs from pre-outcome population",
        )
        _require(
            _pin(actual.get("model_sha256")) and _pin(actual.get("packet_sha256")),
            "Actual packet/tensor pins required",
        )
    return {row["model_id"]: row for row in models}


def _binding(rows, models, source_sha256, registry_sha256, rows_sha256, qualification):
    _require(
        all(_pin(value) for value in (source_sha256, registry_sha256, rows_sha256)),
        "Use complete file-byte SHA identities",
    )
    return {
        "source_sha256": source_sha256,
        "registry_sha256": registry_sha256,
        "rows_sha256": rows_sha256,
        "protocol_sha256": identity(protocol()),
        "models_payload_sha256": identity(models),
        "rows_payload_sha256": identity(rows),
        "qualification": qualification,
        "file_bytes_verification_required_from_calling_collector": True,
        "file_bytes_reverified_by_pure_module": False,
    }


def validate_selection(
    selection, models, source_sha256, registry_sha256, *, qualification=False
):
    validate_models(models, qualification=qualification)
    expected = {
        "source_sha256": source_sha256,
        "registry_sha256": registry_sha256,
        "protocol_sha256": identity(protocol()),
        "models_payload_sha256": identity(models),
        "qualification": qualification,
    }
    _require(
        selection.get("schema") == SCHEMA + ".selection"
        and selection.get("role") == "SELECTION",
        "TEST requires this study's completed SELECTION",
    )
    _require(
        all(selection.get("binding", {}).get(k) == v for k, v in expected.items()),
        "Frozen SELECTION source/model/role binding changed",
    )
    _require(
        selection.get("actual_requests") == 15680,
        "Full new SELECTION denominator required",
    )
    choices = selection.get("selected_candidate_indices")
    _require(
        type(choices) is dict and set(choices) == {m["model_id"] for m in models},
        "Missing or extra frozen selected models",
    )
    library = static_library()
    candidate_statistics = selection.get("candidate_statistics")
    _require(
        type(candidate_statistics) is dict
        and set(candidate_statistics) == set(choices),
        "Retain every actual fixed candidate statistic",
    )
    failures = 0
    for model in models:
        row = choices[model["model_id"]]
        candidates = candidate_statistics[model["model_id"]]
        _require(
            type(candidates) is list and len(candidates) == len(library),
            "Complete fixed library required",
        )
        for index, candidate in enumerate(candidates):
            _require(
                candidate["candidate_index"] == index
                and candidate["schedule"] == library[index]["schedule"]
                and candidate["required_credits"] == library[index]["required_credits"]
                and candidate["request_count"] == (1 if qualification else 16)
                and type(candidate["failure_count"]) is int
                and 0 <= candidate["failure_count"] <= candidate["request_count"],
                "Fixed candidate identity/denominator differs",
            )
            failures += candidate["failure_count"]
            for metric in METRICS:
                values = candidate["source_moments"][metric]
                _require(
                    len(values) == (1 if qualification else 8),
                    "Complete selected-source moments required",
                )
                ce = _ce(values)
                mean = math.fsum(values) / len(values)
                _require(
                    math.isclose(
                        ce, candidate["CE"][metric], rel_tol=1e-12, abs_tol=1e-12
                    )
                    and math.isclose(
                        mean,
                        candidate["mean_exponential_moment"][metric],
                        rel_tol=1e-12,
                        abs_tol=1e-12,
                    ),
                    "Fixed candidate moment/CE arithmetic differs",
                )
        _require(
            set(row) == set(map(str, BUDGETS)),
            "Every budget requires a frozen static choice",
        )
        for budget in BUDGETS:
            candidate = row[str(budget)]
            _require(
                type(candidate) is int
                and 0 <= candidate < len(library)
                and library[candidate]["required_credits"] <= budget,
                "Selected fixed schedule is invalid or unaffordable",
            )
            selected = min(
                (c for c in candidates if c["required_credits"] <= budget),
                key=lambda c: (
                    c["mean_exponential_moment"][METRICS[0]],
                    c["candidate_index"],
                ),
            )["candidate_index"]
            _require(
                candidate == selected,
                "Frozen static choice is not its complete SELECTION argmin",
            )
    _require(
        failures == selection["failed_requests_retained"],
        "Selection failure denominator changed",
    )
    return choices


def validate_rows(rows, models, role, *, selection=None, qualification=False):
    registry = validate_models(models, qualification=qualification)
    expected = [asdict(case) for case in evaluation_cases(role, choices=selection)]
    _require(
        type(rows) in (tuple, list) and len(rows) == len(expected),
        "Every planned request, including failures, is required",
    )
    seen = set()
    for row, case in zip(rows, expected, strict=True):
        _require(
            row.get("case") == case and row.get("case_id") == identity(case),
            "Actual case/order/seed/namespace/frozen choice differs",
        )
        _require(row["case_id"] not in seen, "Duplicated request identity")
        seen.add(row["case_id"])
        _require(
            row.get("model_sha256") == registry[case["model_id"]]["model_sha256"],
            "Actual row model endpoint differs",
        )
        _require(
            "failure" in row
            and (
                row["failure"] is None
                or isinstance(row["failure"], str)
                and row["failure"]
            ),
            "Every failure must be explicit",
        )
        for metric in METRICS:
            value = row.get(metric)
            _require(
                type(value) in (int, float) and math.isfinite(value),
                "Finite real returns required for every retained cell",
            )
    return expected


def select_static(
    rows, models, *, source_sha256, registry_sha256, rows_sha256, qualification=False
):
    expected = validate_rows(rows, models, "SELECTION", qualification=qualification)
    sources = (0,) if qualification else tuple(range(8))
    draws = (0,) if qualification else (0, 1)
    grouped = defaultdict(list)
    for row, case in zip(rows, expected, strict=True):
        grouped[case["model_id"], case["candidate_index"]].append(row)
    library = static_library()
    statistics, choices = {}, {}
    for model in models:
        mid = model["model_id"]
        candidates = []
        for index, schedule in enumerate(library):
            retained = grouped[mid, index]
            _require(
                len(retained) == len(sources) * len(draws),
                "Full fixed candidate draws required",
            )
            moments = {
                metric: [
                    _moment(
                        [r[metric] for r in retained if r["case"]["source_id"] == s]
                    )
                    for s in sources
                ]
                for metric in METRICS
            }
            candidates.append(
                {
                    "candidate_index": index,
                    **schedule,
                    "request_count": len(retained),
                    "failure_count": sum(r["failure"] is not None for r in retained),
                    "source_moments": moments,
                    "mean_exponential_moment": {
                        m: math.fsum(x) / len(x) for m, x in moments.items()
                    },
                    "CE": {m: _ce(x) for m, x in moments.items()},
                }
            )
        statistics[mid] = candidates
        choices[mid] = {
            str(budget): min(
                (r for r in candidates if r["required_credits"] <= budget),
                key=lambda r: (
                    r["mean_exponential_moment"][METRICS[0]],
                    r["candidate_index"],
                ),
            )["candidate_index"]
            for budget in BUDGETS
        }
    return {
        "schema": SCHEMA + ".selection",
        "role": "SELECTION",
        "binding": _binding(
            rows, models, source_sha256, registry_sha256, rows_sha256, qualification
        ),
        "actual_requests": len(rows),
        "failed_requests_retained": sum(r["failure"] is not None for r in rows),
        "models": models,
        "candidate_statistics": statistics,
        "selected_candidate_indices": choices,
        "selection_metric": "service_only_return_exponential_moment",
        "all_candidates_retained": True,
        "same_selected_schedule_for_both_metrics": True,
        "TEST_consumed": False,
        "old_selection_or_DEV_reused": False,
        "threshold_or_endpoint_promotion": False,
    }


def analyze_test(
    rows,
    models,
    selection,
    *,
    source_sha256,
    registry_sha256,
    rows_sha256,
    qualification=False,
):
    choices = validate_selection(
        selection, models, source_sha256, registry_sha256, qualification=qualification
    )
    expected = validate_rows(
        rows, models, "TEST", selection=choices, qualification=qualification
    )
    sources = (0,) if qualification else tuple(range(16))
    draws = (0,) if qualification else tuple(range(4))
    budgets = (min(BUDGETS), max(BUDGETS)) if qualification else BUDGETS
    grouped = defaultdict(list)
    for row, case in zip(rows, expected, strict=True):
        grouped[case["model_id"], case["policy"]].append(row)
    summaries, moments = {}, {}
    for model in models:
        mid = model["model_id"]
        policies = {}
        for policy in POLICIES:
            retained = grouped[mid, policy]
            _require(
                len(retained) == len(sources) * len(draws) * len(budgets),
                "Complete policy population required",
            )
            per_source = {
                metric: [
                    _moment(
                        [
                            r[metric]
                            for r in retained
                            if r["case"]["source_id"] == source
                        ]
                    )
                    for source in sources
                ]
                for metric in METRICS
            }
            for metric in METRICS:
                moments[mid, policy, metric] = per_source[metric]
            failures = sum(r["failure"] is not None for r in retained)
            policies[policy] = {
                "CE": {metric: _ce(per_source[metric]) for metric in METRICS},
                "means": {
                    metric: math.fsum(r[metric] for r in retained) / len(retained)
                    for metric in METRICS
                },
                "source_moments": per_source,
                "request_count": len(retained),
                "failure_count": failures,
                "failure_rate": failures / len(retained),
                "by_budget": {
                    str(budget): {
                        "CE": {
                            metric: _ce(
                                [
                                    math.exp(-2 * r[metric])
                                    for r in retained
                                    if r["case"]["budget"] == budget
                                ]
                            )
                            for metric in METRICS
                        },
                        "request_count": len(sources) * len(draws),
                        "failure_count": sum(
                            r["failure"] is not None
                            for r in retained
                            if r["case"]["budget"] == budget
                        ),
                        "descriptive_only": True,
                    }
                    for budget in budgets
                },
            }
        summaries[mid] = {"model": model, "policies": policies}
    result = {
        "schema": SCHEMA + ".TEST",
        "role": "TEST",
        "binding": _binding(
            rows, models, source_sha256, registry_sha256, rows_sha256, qualification
        ),
        "selection_receipt_payload_sha256": identity(selection),
        "selection_result_rows_sha256": selection["binding"]["rows_sha256"],
        "models": summaries,
        "actual_requests": len(rows),
        "failed_requests_retained": sum(r["failure"] is not None for r in rows),
        "primary_metric": METRICS[0],
        "secondary_metric": METRICS[1],
        "primary_policy": "dynamic",
        "greedy_contrasts": "descriptive, not predeclared primary arm comparison",
        "primary_paired_arm_population": 8,
        "historical_44_model_results_in_confirmation": False,
        "gamma": 2.0,
        "budget_aggregation": "uniform_population_exponential_moment_then_one_log; not_average_budget_CE",
        "qualification_is_formal_TEST": False,
        "auto_promotion": False,
        "training_seed_uncertainty_covered": False,
        "multiplicity_correction_claimed": False,
        "physical_cross_request_independence_certified": False,
        "foundation_model_qualification_claimed": False,
        "population_optimality_claimed": False,
        "old_DEV_used_for_confirmation": False,
        "TEST_used_for_threshold_or_endpoint_selection": False,
    }
    if qualification:
        result.update(
            bootstrap=None,
            arm_contrasts=[],
            policy_contrasts={},
            scope="actual qualification dispatch and complete-return arithmetic; no formal inference",
        )
        return result
    indices = np.random.default_rng(BOOTSTRAP_SEED).integers(
        0, 16, size=(BOOTSTRAP_REPLICATES, 16)
    )
    boot = {
        key: -0.5 * np.log(np.asarray(values, dtype=np.float64)[indices].mean(axis=-1))
        for key, values in moments.items()
    }

    def contrast(left_model, left_policy, right_model, right_policy):
        measures = {}
        for metric in METRICS:
            left, right = (
                (left_model, left_policy, metric),
                (right_model, right_policy, metric),
            )
            measures[metric] = {
                "CE_difference": _ce(moments[left]) - _ce(moments[right]),
                "nominal_source_bootstrap_CI95": np.quantile(
                    boot[left] - boot[right], [0.025, 0.975]
                ).tolist(),
            }
        return {
            "left_model": left_model,
            "left_policy": left_policy,
            "right_model": right_model,
            "right_policy": right_policy,
            "metrics": measures,
        }

    policy_contrasts = {
        m["model_id"]: {
            "dynamic_minus_" + baseline: contrast(
                m["model_id"], "dynamic", m["model_id"], baseline
            )
            for baseline in ("train_selected_fixed", "stop0", "greedy")
        }
        for m in models
    }
    arm_contrasts = []
    for ancestor, _ in ANCESTORS:
        for seed in REPLICATES:
            row = contrast(
                run_id(ancestor, ARMS[1], seed),
                "dynamic",
                run_id(ancestor, ARMS[0], seed),
                "dynamic",
            )
            row.update(
                ancestor=ancestor,
                replicate=seed,
                comparison=ARMS[1] + "_minus_" + ARMS[0],
            )
            arm_contrasts.append(row)
    result.update(
        arm_contrasts=arm_contrasts,
        policy_contrasts=policy_contrasts,
        bootstrap_seed=BOOTSTRAP_SEED,
        bootstrap_sources=16,
        bootstrap_replicates=BOOTSTRAP_REPLICATES,
        bootstrap_indices_sha256=identity(indices.tolist()),
        bootstrap_unit="complete_source_cluster",
        paired_source_indices_shared_across_models_arms_policies_and_metrics=True,
        within_source_draws_and_budgets_retained_together=True,
        training_replicates_reported_separately_no_seed_selection=True,
        same_selected_schedule_for_both_metrics=True,
        nominal_TEST_CI_only=True,
        scope="new untouched synthetic-mechanism TEST; predeclared complete comparisons, conditional source inference",
    )
    return result
