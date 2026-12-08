"""Independent complete raw-row audit of the new media-CV TEST.

Decimal-50 arithmetic rebuilds source moments, means, and certainty equivalents.
The declared NumPy generator is used only to reconstruct the frozen bootstrap
indices. Weighted cluster sums and linear percentiles are independently coded.
No sealed plan/analyzer, Torch, codec, model, or optimizer is imported or run.
"""

import argparse
import csv
from decimal import Decimal, localcontext
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import resource
import sys
import time
import traceback

import numpy as np


HELPER = "9c34b1668bfcaba4869332ed016f572185af50c967f77c181ea7a7263ea30d19"
ROWS = "e300dfa5157ce8e71b3d6b5e04e394bd750f9f746d91a016986fcef423fd7e89"
TEST = "1e935d2964affc3d31a8ba50ea60e36162eac383b6b0988684071add1908d986"
EXECUTION = "6b0bc0af1d3984b76299b1d234a35b2e08f67a4daceb6d1691524b9b42c93817"
COLLECTION = "5fd37723fa9eaae8df3dbec824deb5f60c305b9463540932b1560e9d2b1ced5c"
ASSIGNMENT = "7975a9c4b33724a46f030f87d3d2a08bc2d6e00b82356e4ae581f49fb6948e67"
CASE_POPULATION = "2c99f76aae159c1dc458ca6146facc991b922237acc737239576d219f95a3343"
ARCHIVE_REVIEW = "5349e7992a032eddd87eb26639d50491b8088841295ffc420c6f48fa6adc1939"
SELECTION_REVIEW = "4dd1a51b242513778e935f3fd8c9bf02797e69c4b2d422b51648c509b36c5d95"
INDEPENDENT_CHOICES = "4efe72129c1ca4061903f678da7aa786c5ad26698612680baf48d88ae1a1647c"
POLICIES = ("dynamic", "greedy", "train_selected_fixed", "stop0")
COMPARE_ARMS = ("joint_text_rb_anchor", "joint_score_anchor", "anchor_only")
BOOTSTRAP_SEED = 202612080503
BOOTSTRAP_REPLICATES = 2000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            value.update(block)
    return value.hexdigest()


def identity(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def read(path, expected):
    require(sha(path) == expected, "Pinned input changed: " + str(path))
    return json.loads(Path(path).read_bytes())


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def write_csv(path, rows):
    require(bool(rows), "An audit table cannot silently be empty")
    with Path(path).open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_independent_helper():
    path = Path(__file__).with_name("review_selection_v1.py")
    require(
        sha(path) == HELPER,
        "The previously independent population reconstruction changed",
    )
    spec = importlib.util.spec_from_file_location(
        "independent_selection_population", path
    )
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper


def independent_cases(helper, models, choices):
    cases = []
    for source_id, draw, budget in itertools.product(
        range(16), range(4), helper.BUDGETS
    ):
        seed = int(
            identity(
                {
                    "schema": helper.PLAN_SCHEMA,
                    "role": "TEST",
                    "qualification": False,
                    "source_id": source_id,
                    "draw": draw,
                    "budget": budget,
                    "stream": "runtime",
                }
            )[:15],
            16,
        )
        block = []
        for model in models:
            for policy in POLICIES:
                block.append(
                    {
                        "role": "TEST",
                        "qualification": False,
                        "model_id": model["model_id"],
                        "source_id": source_id,
                        "draw": draw,
                        "budget": budget,
                        "policy": policy,
                        "candidate_index": choices[model["model_id"]][str(budget)]
                        if policy == "train_selected_fixed"
                        else None,
                        "namespace": "ndu-media-cv-training-20261208-456586-v1/test",
                        "seed": seed,
                    }
                )
        block.sort(
            key=lambda case: (
                identity({"schema": helper.PLAN_SCHEMA, "order": case}),
                identity(case),
            )
        )
        cases.extend(block)
    require(
        len(cases) == 56320 and identity(cases) == CASE_POPULATION,
        "Independent whole TEST case population differs",
    )
    return cases


class Comparisons:
    def __init__(self):
        self.count = 0
        self.max_scaled_error = 0.0

    def check(self, actual, reported, context):
        a, b = float(actual), float(reported)
        require(
            math.isfinite(a) and math.isfinite(b),
            "Nonfinite audit arithmetic: " + context,
        )
        scaled = abs(a - b) / max(1.0, abs(a), abs(b))
        self.count += 1
        self.max_scaled_error = max(self.max_scaled_error, scaled)
        require(scaled <= 2e-12, "Independent arithmetic differs: " + context)


def nominal_interval(values):
    ordered = sorted(values)
    require(len(ordered) == 2000, "Incomplete bootstrap population")
    # NumPy's frozen default linear percentile at 1/40 and 39/40, coded here
    # by exact integer ranks instead of invoking the candidate's quantile path.
    result = []
    for numerator in (1, 39):
        quotient, remainder = divmod(1999 * numerator, 40)
        lower = ordered[quotient]
        upper = ordered[min(quotient + 1, 1999)]
        result.append(lower + (upper - lower) * (remainder / 40))
    return result


def recompute(rows, models, saved, helper, output):
    checked = Comparisons()
    source_sum, policy_sum, budget_sum = {}, {}, {}
    policy_count, source_count, budget_count = {}, {}, {}
    policy_failures, budget_failures = {}, {}
    with localcontext() as context:
        context.prec = 50
        for row in rows:
            case = row["case"]
            key = (case["model_id"], case["policy"])
            source_key = (*key, case["source_id"])
            budget_key = (*key, case["budget"])
            policy_count[key] = policy_count.get(key, 0) + 1
            source_count[source_key] = source_count.get(source_key, 0) + 1
            budget_count[budget_key] = budget_count.get(budget_key, 0) + 1
            failure = int(row["failure"] is not None)
            policy_failures[key] = policy_failures.get(key, 0) + failure
            budget_failures[budget_key] = budget_failures.get(budget_key, 0) + failure
            for metric in helper.METRICS:
                value = Decimal.from_float(float(row[metric]))
                term = (-Decimal(2) * value).exp()
                source_sum[(*source_key, metric)] = (
                    source_sum.get((*source_key, metric), Decimal(0)) + term
                )
                policy_sum[(*key, metric)] = (
                    policy_sum.get((*key, metric), Decimal(0)) + value
                )
                budget_sum[(*budget_key, metric)] = (
                    budget_sum.get((*budget_key, metric), Decimal(0)) + term
                )
        require(
            set(policy_count.values()) == {320}
            and set(source_count.values()) == {20}
            and set(budget_count.values()) == {64},
            "Policy/source/budget denominator changed",
        )
        moments, certainty, summaries, budgets = {}, {}, [], []
        for model in models:
            mid = model["model_id"]
            require(
                saved["models"][mid]["model"] == model,
                "Saved endpoint metadata changed",
            )
            require(
                set(saved["models"][mid]["policies"]) == set(POLICIES),
                "Saved policy population differs",
            )
            for policy in POLICIES:
                key = (mid, policy)
                recorded = saved["models"][mid]["policies"][policy]
                require(
                    recorded["request_count"] == policy_count[key] == 320
                    and recorded["failure_count"] == policy_failures[key],
                    "Policy failures or count differ",
                )
                checked.check(
                    Decimal(policy_failures[key]) / 320,
                    recorded["failure_rate"],
                    "failure rate",
                )
                require(
                    set(recorded["by_budget"]) == set(map(str, helper.BUDGETS)),
                    "Missing saved budget",
                )
                for metric in helper.METRICS:
                    source_moments = [
                        source_sum[(mid, policy, source, metric)] / 20
                        for source in range(16)
                    ]
                    require(
                        len(recorded["source_moments"][metric]) == 16,
                        "Incomplete saved source moments",
                    )
                    for source, value in enumerate(source_moments):
                        checked.check(
                            value,
                            recorded["source_moments"][metric][source],
                            f"source moment {mid}/{policy}/{source}/{metric}",
                        )
                    ce = -(sum(source_moments, Decimal(0)) / 16).ln() / 2
                    mean = policy_sum[(*key, metric)] / 320
                    checked.check(ce, recorded["CE"][metric], "policy CE")
                    checked.check(mean, recorded["means"][metric], "policy mean")
                    moments[(mid, policy, metric)] = tuple(
                        float(v) for v in source_moments
                    )
                    certainty[(mid, policy, metric)] = ce
                    summaries.append(
                        {
                            "model_id": mid,
                            "ancestor": model["ancestor"],
                            "arm": model["arm"],
                            "replicate": model["replicate"],
                            "kind": model["kind"],
                            "policy": policy,
                            "metric": metric,
                            "CE_decimal50": str(ce),
                            "mean_decimal50": str(mean),
                            "requests": 320,
                            "failures": policy_failures[key],
                        }
                    )
                    for budget in helper.BUDGETS:
                        observed = recorded["by_budget"][str(budget)]
                        require(
                            observed["request_count"] == 64
                            and observed["failure_count"]
                            == budget_failures[(*key, budget)]
                            and observed["descriptive_only"] is True,
                            "Budget failure or scope differs",
                        )
                        budget_ce = (
                            -(budget_sum[(mid, policy, budget, metric)] / 64).ln() / 2
                        )
                        checked.check(budget_ce, observed["CE"][metric], "budget CE")
                        budgets.append(
                            {
                                "model_id": mid,
                                "policy": policy,
                                "metric": metric,
                                "budget": budget,
                                "CE_decimal50": str(budget_ce),
                                "requests": 64,
                                "failures": budget_failures[(*key, budget)],
                                "descriptive_only": True,
                            }
                        )
    write_csv(output / "POLICY_SUMMARIES.csv", summaries)
    write_csv(output / "BUDGET_SUMMARIES.csv", budgets)
    return moments, certainty, checked


def compare_bootstrap(moments, certainty, saved, models, helper, output):
    checked = Comparisons()
    indices = (
        np.random.default_rng(BOOTSTRAP_SEED)
        .integers(0, 16, size=(BOOTSTRAP_REPLICATES, 16))
        .tolist()
    )
    require(
        saved["bootstrap_seed"] == BOOTSTRAP_SEED
        and saved["bootstrap_replicates"] == 2000
        and saved["bootstrap_sources"] == 16
        and saved["bootstrap_indices_sha256"] == identity(indices),
        "Frozen paired source resampling differs",
    )
    counts = [tuple(sample.count(source) for source in range(16)) for sample in indices]
    boots = {
        key: tuple(
            -0.5
            * math.log(
                math.fsum(
                    weight * value
                    for weight, value in zip(weights, values, strict=True)
                )
                / 16
            )
            for weights in counts
        )
        for key, values in moments.items()
    }
    expected = []
    for model in models:
        mid = model["model_id"]
        require(
            set(saved["policy_contrasts"][mid])
            == {"dynamic_minus_train_selected_fixed", "dynamic_minus_stop0"},
            "Registered policy contrast population differs",
        )
        for baseline in ("train_selected_fixed", "stop0"):
            expected.append(
                (
                    "policy",
                    model["ancestor"],
                    model["replicate"],
                    "dynamic_minus_" + baseline,
                    mid,
                    "dynamic",
                    mid,
                    baseline,
                    saved["policy_contrasts"][mid]["dynamic_minus_" + baseline],
                )
            )
    arm_index = 0
    require(
        len(saved["arm_contrasts"]) == 24,
        "Complete eight by three arm contrasts required",
    )
    for ancestor, seed, arm in itertools.product(
        helper.ANCESTORS, helper.REPLICATES, COMPARE_ARMS
    ):
        left, right = (
            f"{ancestor}--r{seed}--{helper.CV_ARM}",
            f"{ancestor}--r{seed}--{arm}",
        )
        row = saved["arm_contrasts"][arm_index]
        require(
            row["ancestor"] == ancestor
            and row["replicate"] == seed
            and row["comparison"] == helper.CV_ARM + "_minus_" + arm,
            "Arm contrast pairing/order differs",
        )
        expected.append(
            (
                "arm",
                ancestor,
                seed,
                row["comparison"],
                left,
                "dynamic",
                right,
                "dynamic",
                row,
            )
        )
        arm_index += 1
    contrasts, records = [], {}
    with localcontext() as context:
        context.prec = 50
        for kind, ancestor, replicate, comparison, lm, lp, rm, rp, observed in expected:
            require(
                (
                    observed["left_model"],
                    observed["left_policy"],
                    observed["right_model"],
                    observed["right_policy"],
                )
                == (lm, lp, rm, rp),
                "Contrast direction changed",
            )
            for metric in helper.METRICS:
                left, right = (lm, lp, metric), (rm, rp, metric)
                difference = certainty[left] - certainty[right]
                interval = nominal_interval(
                    [a - b for a, b in zip(boots[left], boots[right], strict=True)]
                )
                checked.check(
                    difference,
                    observed["metrics"][metric]["CE_difference"],
                    "paired CE difference",
                )
                for value, given in zip(
                    interval,
                    observed["metrics"][metric]["nominal_source_bootstrap_CI95"],
                    strict=True,
                ):
                    checked.check(value, given, "paired source CI endpoint")
                row = {
                    "kind": kind,
                    "ancestor": ancestor,
                    "replicate": replicate,
                    "comparison": comparison,
                    "left_model": lm,
                    "left_policy": lp,
                    "right_model": rm,
                    "right_policy": rp,
                    "metric": metric,
                    "CE_difference_decimal50": str(difference),
                    "nominal_source_CI95_lower": interval[0],
                    "nominal_source_CI95_upper": interval[1],
                    "training_seed_coverage_claimed": False,
                    "multiplicity_adjusted": False,
                }
                contrasts.append(row)
                records[(lm, lp, rm, rp, metric)] = row
    write_csv(output / "REGISTERED_CONTRASTS.csv", contrasts)
    descriptive = []
    for model in models:
        mid = model["model_id"]
        for metric in helper.METRICS:
            descriptive.append(
                {
                    "model_id": mid,
                    "metric": metric,
                    "dynamic_minus_greedy_CE": str(
                        certainty[(mid, "dynamic", metric)]
                        - certainty[(mid, "greedy", metric)]
                    ),
                    "descriptive_only_not_a_new_preregistered_CI": True,
                }
            )
    write_csv(output / "GREEDY_COMPARISONS_DESCRIPTIVE.csv", descriptive)
    seed_table = []
    for ancestor, arm, metric in itertools.product(
        helper.ANCESTORS, COMPARE_ARMS, helper.METRICS
    ):
        rows = [
            records[
                (
                    f"{ancestor}--r{seed}--{helper.CV_ARM}",
                    "dynamic",
                    f"{ancestor}--r{seed}--{arm}",
                    "dynamic",
                    metric,
                )
            ]
            for seed in helper.REPLICATES
        ]
        differences = [Decimal(row["CE_difference_decimal50"]) for row in rows]
        seed_table.append(
            {
                "ancestor": ancestor,
                "comparison": helper.CV_ARM + "_minus_" + arm,
                "metric": metric,
                "seed_2026120701_difference": str(differences[0]),
                "seed_2026120702_difference": str(differences[1]),
                "opposite_effect_signs": (differences[0] > 0 and differences[1] < 0)
                or (differences[0] < 0 and differences[1] > 0),
                "two_seed_range_is_not_a_training_seed_CI": True,
            }
        )
    write_csv(output / "SEED_HETEROGENEITY.csv", seed_table)
    cv_table = []
    for ancestor, seed in itertools.product(helper.ANCESTORS, helper.REPLICATES):
        mid, metric = f"{ancestor}--r{seed}--{helper.CV_ARM}", "service_only_return"
        row = {"ancestor": ancestor, "replicate": seed, "model_id": mid}
        for policy in POLICIES:
            row[policy + "_CE"] = str(certainty[(mid, policy, metric)])
        for baseline in ("train_selected_fixed", "stop0"):
            value = records[(mid, "dynamic", mid, baseline, metric)]
            row["dynamic_minus_" + baseline] = value["CE_difference_decimal50"]
            row["dynamic_minus_" + baseline + "_source_CI95"] = [
                value["nominal_source_CI95_lower"],
                value["nominal_source_CI95_upper"],
            ]
        for arm in COMPARE_ARMS:
            value = records[
                (mid, "dynamic", f"{ancestor}--r{seed}--{arm}", "dynamic", metric)
            ]
            row["CV_minus_" + arm] = value["CE_difference_decimal50"]
            row["CV_minus_" + arm + "_source_CI95"] = [
                value["nominal_source_CI95_lower"],
                value["nominal_source_CI95_upper"],
            ]
        cv_table.append(row)
    write(output / "CV8_SERVICE_TABLE.json", cv_table)
    return checked, identity(indices), len(expected), cv_table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", required=True)
    parser.add_argument("--prior-selection-audit", required=True)
    parser.add_argument("--independent-choices", required=True)
    parser.add_argument("--archive-review", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output, root = Path(args.output), Path(args.study_root)
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {
        "schema": "hepta.media-cv-complete-TEST-independent-review.v1",
        "status": "failed_retained",
        "script_sha256": sha(__file__),
        "new_neural_requests": 0,
        "new_optimizer_updates": 0,
        "sealed_plan_or_analyzer_imported": False,
        "Torch_imports": 0,
        "decimal_precision": 50,
        "media_core_ledger_reopened_in_this_arithmetic_audit": False,
        "training_seed_uncertainty_covered": False,
        "multiplicity_correction_claimed": False,
        "python": sys.version,
        "numpy": str(np.__version__),
    }
    phase = "input_identity"
    try:
        helper = load_independent_helper()
        paths = {
            "registry": (root / "models44-v1/MODEL_REGISTRY.json", helper.REGISTRY),
            "selection": (root / "SELECTION-analysis/SELECTION.json", helper.SELECTION),
            "rows": (root / "TEST-analysis/COLLECTED_ROWS.json", ROWS),
            "test": (root / "TEST-analysis/TEST.json", TEST),
            "execution": (root / "TEST-analysis/RESULTS.json", EXECUTION),
            "collection": (
                root / "TEST-analysis-inputs-v1/TEST_COLLECTION.json",
                COLLECTION,
            ),
            "assignment": (root / "FROZEN_TEST_EVALUATION_ASSIGNMENT.json", ASSIGNMENT),
            "source": (root / "source/SOURCE_MANIFEST.json", helper.SOURCE),
            "prior_selection_audit": (
                Path(args.prior_selection_audit),
                SELECTION_REVIEW,
            ),
            "independent_choices": (
                Path(args.independent_choices),
                INDEPENDENT_CHOICES,
            ),
            "archive_review": (Path(args.archive_review), ARCHIVE_REVIEW),
        }
        data = {name: read(*entry) for name, entry in paths.items()}
        models, rows, saved = data["registry"]["models"], data["rows"], data["test"]
        selection, choices = data["selection"], data["independent_choices"]
        require(
            [{key: m[key] for key in helper.DESCRIPTORS} for m in models]
            == helper.descriptors(),
            "Complete endpoint order changed",
        )
        require(
            data["prior_selection_audit"]["status"] == "passed"
            and data["prior_selection_audit"]["selected_choices_checked"] == 220
            and data["prior_selection_audit"]["input_pins"]["selection"]
            == helper.SELECTION
            and choices == selection["selected_candidate_indices"],
            "The independently frozen selection differs",
        )
        require(len(data["source"]["files"]) == 110, "Source population changed")
        for name, pin in data["source"]["files"].items():
            require(
                sha(root / "source" / name) == pin,
                "Frozen scientific source changed: " + name,
            )
        expected_binding = {
            "source_sha256": helper.SOURCE,
            "registry_sha256": helper.REGISTRY,
            "rows_sha256": ROWS,
            "protocol_sha256": helper.PROTOCOL,
            "models_payload_sha256": identity(models),
            "rows_payload_sha256": identity(rows),
            "qualification": False,
        }
        require(
            all(saved["binding"].get(k) == v for k, v in expected_binding.items()),
            "TEST complete source/rows/model binding differs",
        )
        require(
            saved["schema"] == "hepta.sampled-media-cv-training-analysis.v5.TEST"
            and saved["role"] == "TEST"
            and saved["selection_receipt_payload_sha256"] == identity(selection)
            and saved["selection_result_rows_sha256"] == helper.ROWS
            and set(saved["models"]) == {m["model_id"] for m in models},
            "TEST role/selection/models differ",
        )
        execution = data["execution"]
        require(
            execution["complete_population"] is True
            and execution["actual_rows"] == 56320
            and execution["observed_failure_rows_dropped"] == 0
            and execution["rows_sha256"] == ROWS
            and execution["result_sha256"] == TEST
            and execution["collection_sha256"] == COLLECTION
            and execution["registry_sha256"] == helper.REGISTRY
            and execution["selection_sha256"] == helper.SELECTION
            and execution["source"]["manifest_sha256"] == helper.SOURCE
            and execution["qualification"] is False,
            "Strict original collector execution identity differs",
        )
        archive_review = data["archive_review"]
        require(
            archive_review["success"] is True
            and archive_review["complete_shards"] == 32
            and archive_review["actual_requests"] == 56320
            and archive_review["actual_media_hashes_verified"] == 225280
            and archive_review["assignment_sha256"] == ASSIGNMENT,
            "Full independent archive readback is not bound",
        )
        phase = "exact_complete_case_population"
        expected = independent_cases(helper, models, choices)
        require(len(rows) == 56320, "Partial actual TEST rows")
        endpoints = {m["model_id"]: m for m in models}
        failures, seen = 0, set()
        for row, case in zip(rows, expected, strict=True):
            case_id = identity(case)
            require(
                row["case"] == case
                and row["case_id"] == case_id
                and case_id not in seen,
                "Exact role/order/seed/selection cell differs",
            )
            seen.add(case_id)
            require(
                row["model_sha256"] == endpoints[case["model_id"]]["model_sha256"],
                "Actual row endpoint differs",
            )
            require(
                row["failure"] is None
                or isinstance(row["failure"], str)
                and row["failure"],
                "Failure must be explicit",
            )
            failures += row["failure"] is not None
            for metric in helper.METRICS:
                require(
                    type(row[metric]) in (int, float) and math.isfinite(row[metric]),
                    "Nonfinite retained return",
                )
        require(
            saved["actual_requests"] == len(rows)
            and saved["failed_requests_retained"] == failures,
            "Failed requests were dropped or recounted",
        )
        assignment = data["assignment"]
        require(
            assignment["TEST_population_sha256"] == CASE_POPULATION
            and assignment["selection_sha256"] == helper.SELECTION
            and len(assignment["TEST"]) == 32,
            "Frozen actual-selection TEST partition differs",
        )
        for index, shard in enumerate(assignment["TEST"]):
            require(
                shard["index"] == index
                and shard["start"] == index * 1760
                and shard["stop"] == (index + 1) * 1760
                and shard["case_population_sha256"]
                == identity(expected[shard["start"] : shard["stop"]])
                and shard["selection_sha256"] == helper.SELECTION,
                "Assigned complete shard boundary differs",
            )
        require(
            saved["gamma"] == 2.0
            and saved["budget_aggregation"]
            == "uniform_population_exponential_moment_then_one_log; not_average_budget_CE"
            and saved["bootstrap_unit"] == "complete_source_cluster"
            and saved[
                "paired_source_indices_shared_across_models_arms_policies_and_metrics"
            ]
            is True
            and saved["within_source_draws_and_budgets_retained_together"] is True
            and saved["training_seed_uncertainty_covered"] is False
            and saved["multiplicity_correction_claimed"] is False,
            "Registered objective or inference scope differs",
        )
        phase = "independent_decimal50_summaries"
        moments, certainty, summary_checks = recompute(
            rows, models, saved, helper, output
        )
        phase = "independent_paired_source_bootstrap"
        ci_checks, indices_pin, contrast_count, cv_table = compare_bootstrap(
            moments, certainty, saved, models, helper, output
        )
        require(
            all(sha(path) == pin for path, pin in paths.values())
            and "torch" not in sys.modules,
            "Input bytes or no-Torch boundary changed during audit",
        )
        result.update(
            status="passed",
            actual_rows=len(rows),
            models=44,
            policies_each=4,
            source_clusters=16,
            draws_each_source_budget=4,
            budgets_each_source=5,
            retained_failures=failures,
            complete_frozen_selected_executions=14080,
            source_files_verified=110,
            independently_rebuilt_case_population_sha256=identity(expected),
            source_moment_mean_CE_failure_rate_checks=summary_checks.count,
            max_scaled_decimal_summary_error=summary_checks.max_scaled_error,
            registered_paired_contrasts=contrast_count,
            registered_contrast_metric_rows=contrast_count * 2,
            contrast_and_CI_checks=ci_checks.count,
            max_scaled_contrast_CI_error=ci_checks.max_scaled_error,
            bootstrap_seed=BOOTSTRAP_SEED,
            bootstrap_replicates=2000,
            bootstrap_indices_sha256=indices_pin,
            independent_cluster_count_weighted_sums_and_integer_rank_percentiles=True,
            new_confirmation_samples=False,
            all_input_files_unchanged_at_end=True,
            input_pins={name: pin for name, (_, pin) in paths.items()},
            CV8_service_table=cv_table,
        )
    except BaseException as error:
        result["failure"] = {
            "phase": phase,
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    result["wall_seconds"] = time.perf_counter() - started
    result["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["output_files"] = {
        p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
        for p in sorted(output.iterdir())
        if p.is_file()
    }
    write(output / "REVIEW.json", result)
    print(
        json.dumps(
            {
                "status": result["status"],
                "review_sha256": sha(output / "REVIEW.json"),
                "actual_rows": result.get("actual_rows"),
                "failure": result.get("failure"),
            }
        ),
        flush=True,
    )
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
