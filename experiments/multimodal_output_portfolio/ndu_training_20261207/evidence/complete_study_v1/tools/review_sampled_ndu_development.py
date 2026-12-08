"""Independent, read-only DEV receipt and arithmetic review.

This file does not import the study's analyzer, collector, case generator, or
Torch. The metadata mode reconstructs the complete paired source bootstrap
from the exported source moments. The raw mode independently checks the actual
collected request population and reconstructs those moments and means.
"""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

import numpy as np


PINS = {
    "development": "44af49691408cb39d204d9fa88f93d847c5d97ba9155208d482d12ac928ab098",
    "rows": "96b589c13d2f9f38c86d865e9ca2d38dae0606c93c795b6161da71ca13a47417",
    "registry": "44c95abc1533f09d4edf01b315823af08116c5195531078887b0e9c8ff024799",
    "selection": "258c1ad8e9104f1c2c1fc57c14f7e8d6edb5474265944964794279ad0d0e25a0",
    "selection_rows": "5689a8f1f854cab5198e1d0cd767e412b800099fbda1c55d23e9ccf165b2877b",
    "collection": "c975a4dd7f9e47d4b124b9d3d9c2819c9df288ceb404d85044f3f7272156c6d4",
    "dispatch": "aefffc437df6f2fa7f80fc3435517da9e0cb293f0a6abb7f28708622ae898a18",
    "training_source": "c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55",
    "evaluation_source": "b950bf2a35d66405110d779e305bb34aeac10f506df435ad5b49d14903ac6de8",
    "protocol": "511b5c1976fa0bd0eb1a992d970176028b39db74a79b9f3ef11d740c28eceefd",
    "declaration": "2eaa5659b07ed284b37617eb522fac105e5cf6c0e7edbafb7d5444da3a454678",
    "bootstrap_indices": "4093e942fc49055618b8f2bcf8a2eed29817becdebbefe9e4f8dbaa8f3542338",
}
METRICS = ("service_only_return", "net_with_audit_close")
POLICIES = ("dynamic", "greedy", "train_selected_fixed", "stop0")
BUDGETS = (65, 90, 115, 140, 190)
ARMS = (
    "joint_score_anchor",
    "joint_text_rb_anchor",
    "anchor_only",
    "actor_risk_text_rb_anchor",
)
ARM_PAIRS = (
    ("joint_text_rb_anchor", "joint_score_anchor"),
    ("joint_text_rb_anchor", "actor_risk_text_rb_anchor"),
    ("joint_text_rb_anchor", "anchor_only"),
    ("joint_score_anchor", "anchor_only"),
)
EVALUATION_SCHEMA = "hepta.sampled-service-training-evaluation-plan.v3"
NAMESPACE = "closure-v3-sampled-training-20261207-dev"
SEEDS = (2026120701, 2026120702)
ATOL = 2e-12


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def load(path, pin=None):
    raw = Path(path).read_bytes()
    if pin is not None:
        require(hashlib.sha256(raw).hexdigest() == pin, f"File SHA: {path}")
    return json.loads(raw)


def write(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


def ce(moments):
    require(len(moments) > 0, "Empty exponential moment")
    require(all(math.isfinite(x) and x > 0 for x in moments), "Invalid moment")
    return -math.log(math.fsum(moments) / len(moments)) / 2.0


def quantile(values, probability):
    """Independent linear interpolation over a Python-sorted finite sequence."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    left, right = math.floor(position), math.ceil(position)
    weight = position - left
    return ordered[left] * (1.0 - weight) + ordered[right] * weight


def compare(actual, expected, errors, label):
    require(math.isfinite(actual) and math.isfinite(expected), label + ": nonfinite")
    error = abs(actual - expected)
    errors[label.split(":", 1)[0]] = max(errors[label.split(":", 1)[0]], error)
    require(error <= ATOL * max(1.0, abs(actual), abs(expected)), label)


def registry_population(registry, protocol):
    require(digest(protocol) == PINS["protocol"], "Frozen protocol")
    require(registry["protocol_sha256"] == PINS["protocol"], "Registry protocol")
    require(
        registry["training_source_sha256"] == PINS["training_source"],
        "Registry training source",
    )
    expected = [
        {
            "model_id": row["label"] + "--initial",
            "ancestor": row["label"],
            "arm": None,
            "replicate": None,
            "kind": "initial",
        }
        for row in protocol["ancestors"]
    ] + [
        {
            "model_id": row["run_id"],
            "ancestor": row["ancestor"],
            "arm": row["arm"],
            "replicate": row["replicate"],
            "kind": "trained",
        }
        for row in protocol["runs"]
    ]
    require(
        len(expected) == len(registry["models"]) == 36, "Complete 36 model registry"
    )
    for actual, target in zip(registry["models"], expected, strict=True):
        require(
            all(actual[k] == v for k, v in target.items()), "Registry ordered endpoint"
        )
    return registry["models"]


def verify_bundle_manifest(root, pin, count):
    manifest = load(root / "SOURCE_MANIFEST.json", pin)
    require(len(manifest["files"]) == count, "Source declared count")
    for relative, expected in manifest["files"].items():
        require(
            hashlib.sha256((root / relative).read_bytes()).hexdigest() == expected,
            "Source file " + relative,
        )
    return manifest


def metadata_review(workspace, output):
    study = workspace / "experiments/sampled_ndu_training"
    evidence = study / "evidence"
    dev_root = workspace / "runtime/complete_dev_metadata"
    selection_root = workspace / "runtime/complete_selection_metadata"
    for directory in (dev_root, selection_root):
        manifest = load(directory / "MANIFEST.json")
        for entry in manifest["files"]:
            path = directory / entry["path"]
            require(path.stat().st_size == entry["bytes"], "Transferred byte count")
            load(path, entry["sha256"])
    development = load(dev_root / "DEV-analysis/DEVELOPMENT.json", PINS["development"])
    result = load(dev_root / "DEV-analysis/RESULTS.json")
    collection = load(
        dev_root / "analysis-inputs-DEV-v1/DEV_COLLECTION.json", PINS["collection"]
    )
    command = load(dev_root / "analysis-inputs-DEV-v1/DEV_ANALYSIS_COMMAND.json")
    registry = load(evidence / "MODEL_REGISTRY.json", PINS["registry"])
    selection = load(
        selection_root / "SELECTION-analysis/SELECTION.json", PINS["selection"]
    )
    protocol = load(evidence / "TRAIN_SHARD_00_PLAN.json")["protocol"]
    dispatch = load(evidence / "EVALUATION_DISPATCH_POPULATION.json", PINS["dispatch"])
    models = registry_population(registry, protocol)
    manifest = verify_bundle_manifest(
        study / "evaluation_source_v1", PINS["evaluation_source"], 95
    )
    verify_bundle_manifest(study / "source_v2", PINS["training_source"], 85)
    require(
        manifest["evaluation_declaration_sha256"] == PINS["declaration"],
        "Declaration source binding",
    )
    require(
        development["binding"]["source_sha256"] == PINS["evaluation_source"],
        "DEV source",
    )
    for field, key in (
        ("protocol_sha256", "protocol"),
        ("registry_sha256", "registry"),
        ("rows_sha256", "rows"),
    ):
        require(development["binding"][field] == PINS[key], "DEV binding " + field)
    require(
        development["binding"]["registry_payload_sha256"] == digest(models),
        "Registry complete payload",
    )
    require(
        development["selection_receipt_payload_sha256"] == digest(selection),
        "Frozen selection payload",
    )
    require(
        development["selection_result_rows_sha256"] == PINS["selection_rows"],
        "Selection row binding",
    )
    require(
        result["role"] == "DEV" and result["complete_population"] is True,
        "Actual result complete role",
    )
    require(
        result["actual_rows"] == development["actual_requests"] == 46080,
        "Full DEV denominator",
    )
    require(
        result["observed_failure_rows_dropped"]
        == development["failed_requests_retained"]
        == 0,
        "Failure accounting",
    )
    for field, key in (
        ("result_sha256", "development"),
        ("collection_sha256", "collection"),
        ("selection_sha256", "selection"),
        ("registry_sha256", "registry"),
        ("rows_sha256", "rows"),
        ("evaluation_declaration_sha256", "declaration"),
    ):
        require(result[field] == PINS[key], "Result binding " + field)
    require(
        result["source"]["manifest_sha256"] == PINS["evaluation_source"],
        "Execution source",
    )
    require(
        result["execution_runtime"] == registry["runtime"],
        "Same frozen model execution profile",
    )
    require(
        result["model_or_controller_executed_during_analysis"] is False,
        "Read-only analysis",
    )
    require(
        collection["dispatch_population_sha256"] == PINS["dispatch"], "Frozen dispatch"
    )
    require(
        collection["source_sha256"] == PINS["evaluation_source"], "Collection source"
    )
    require(collection["selection_sha256"] == PINS["selection"], "Collection selection")
    require(command["collection_sha256"] == PINS["collection"], "Command collection")
    require(
        command["dispatch_population_sha256"] == PINS["dispatch"], "Command dispatch"
    )
    require(
        len(collection["shards"])
        == len(command["shards"])
        == len(dispatch["dev"])
        == 32,
        "32 complete DEV shards",
    )
    for index, (shard, seal, part) in enumerate(
        zip(collection["shards"], command["shards"], dispatch["dev"], strict=True)
    ):
        require(
            shard["root"].endswith(f"/DEV/shard-{index:02d}"), "Shard canonical order"
        )
        require(
            shard["results_sha256"] == seal["results_sha256"]
            and seal["index"] == index,
            "Shard seal",
        )
        require(
            part
            == {
                "index": index,
                "start": index * 1440,
                "stop": (index + 1) * 1440,
                "source_id": index // 2,
                "draws": [0, 1] if index % 2 == 0 else [2, 3],
            },
            "Shard full interval",
        )
    require(
        set(development["models"]) == {m["model_id"] for m in models},
        "36 result endpoints",
    )
    require(
        development["bootstrap_sources"] == 16
        and development["bootstrap_replicates"] == 2000,
        "Frozen source bootstrap size",
    )
    require(
        development["bootstrap_seed"] == 2026120703 and development["gamma"] == 2.0,
        "Fixed seed and risk",
    )
    require(
        development["budget_aggregation"]
        == "uniform_population_exponential_moment_then_one_log; not_average_budget_CE",
        "Uniform exponential population",
    )
    for flag, expected in {
        "paired_source_indices_shared_across_models_arms_policies_and_metrics": True,
        "within_source_draws_and_budgets_retained_together": True,
        "training_replicates_reported_separately_no_seed_selection": True,
        "nominal_development_CI_only": True,
        "training_seed_uncertainty_covered": False,
        "multiplicity_correction_claimed": False,
        "physical_cross_request_independence_certified": False,
        "threshold_or_policy_selection_from_DEV": False,
        "auto_promotion": False,
        "population_optimality_claimed": False,
        "foundation_model_qualification_claimed": False,
    }.items():
        require(development[flag] is expected, "Inferential scope: " + flag)
    indices = (
        np.random.default_rng(2026120703).integers(0, 16, size=(2000, 16)).tolist()
    )
    require(
        digest(indices)
        == development["bootstrap_indices_sha256"]
        == PINS["bootstrap_indices"],
        "Exact complete paired indices",
    )
    errors = defaultdict(float)
    estimates, boot = {}, {}
    denominator = 0
    for model in models:
        model_id = model["model_id"]
        entry = development["models"][model_id]
        require(
            entry["model"] == model and set(entry["policies"]) == set(POLICIES),
            "Exact endpoint and policy payload",
        )
        for policy in POLICIES:
            row = entry["policies"][policy]
            require(
                row["request_count"] == 320
                and row["failure_count"] == 0
                and row["failure_rate"] == 0.0,
                "Policy actual denominator and all failures",
            )
            require(set(row["by_budget"]) == set(map(str, BUDGETS)), "Five budgets")
            denominator += row["request_count"]
            for budget in BUDGETS:
                require(
                    row["by_budget"][str(budget)]["request_count"] == 64
                    and row["by_budget"][str(budget)]["failure_count"] == 0,
                    "Budget denominator",
                )
            for metric in METRICS:
                moments = row["source_moments"][metric]
                require(len(moments) == 16, "Retained complete source clusters")
                key = model_id, policy, metric
                estimates[key] = ce(moments)
                compare(estimates[key], row["CE"][metric], errors, "CE:" + str(key))
                budget_ce = ce(
                    [
                        math.exp(-2 * row["by_budget"][str(b)]["CE"][metric])
                        for b in BUDGETS
                    ]
                )
                compare(
                    estimates[key], budget_ce, errors, "budget_aggregation:" + str(key)
                )
                boot[key] = [
                    ce([moments[source] for source in sampled]) for sampled in indices
                ]
    require(denominator == 46080, "Sum of complete policy cells")

    contrast_rows = []

    def check_contrast(actual, left_id, left_policy, right_id, right_policy, category):
        require(
            all(
                actual[key] == value
                for key, value in {
                    "left_model": left_id,
                    "left_policy": left_policy,
                    "right_model": right_id,
                    "right_policy": right_policy,
                }.items()
            ),
            "Contrast direction and endpoint",
        )
        for metric in METRICS:
            left, right = (
                (left_id, left_policy, metric),
                (right_id, right_policy, metric),
            )
            difference = estimates[left] - estimates[right]
            draws = [x - y for x, y in zip(boot[left], boot[right], strict=True)]
            interval = [quantile(draws, 0.025), quantile(draws, 0.975)]
            compare(
                difference,
                actual["metrics"][metric]["CE_difference"],
                errors,
                "contrast_point:" + category,
            )
            for independent, reported in zip(
                interval,
                actual["metrics"][metric]["nominal_source_bootstrap_CI95"],
                strict=True,
            ):
                compare(independent, reported, errors, "bootstrap_interval:" + category)
            contrast_rows.append(
                {
                    "category": category,
                    "left_model": left_id,
                    "left_policy": left_policy,
                    "right_model": right_id,
                    "right_policy": right_policy,
                    "metric": metric,
                    "CE_difference": difference,
                    "CI95_low": interval[0],
                    "CI95_high": interval[1],
                }
            )

    require(
        set(development["policy_contrasts"]) == {m["model_id"] for m in models},
        "All 36 policy contrast groups",
    )
    for model in models:
        mid = model["model_id"]
        require(
            set(development["policy_contrasts"][mid])
            == {"dynamic_minus_train_selected_fixed", "dynamic_minus_stop0"},
            "Exact predeclared policy comparisons",
        )
        for baseline in ("train_selected_fixed", "stop0"):
            check_contrast(
                development["policy_contrasts"][mid]["dynamic_minus_" + baseline],
                mid,
                "dynamic",
                mid,
                baseline,
                "dynamic_minus_" + baseline,
            )
    require(
        len(development["arm_contrasts"]) == 32, "Complete predeclared arm contrasts"
    )
    position = 0
    for ancestor in protocol["ancestors"]:
        for seed in SEEDS:
            for left_arm, right_arm in ARM_PAIRS:
                actual = development["arm_contrasts"][position]
                comparison = left_arm + "_minus_" + right_arm
                require(
                    actual["ancestor"] == ancestor["label"]
                    and actual["replicate"] == seed
                    and actual["comparison"] == comparison,
                    "All same-ancestor same-seed comparisons",
                )
                check_contrast(
                    actual,
                    f"{ancestor['label']}--r{seed}--{left_arm}",
                    "dynamic",
                    f"{ancestor['label']}--r{seed}--{right_arm}",
                    "dynamic",
                    comparison,
                )
                position += 1
    require(len(contrast_rows) == 208, "104 comparisons for both metrics")
    policy_rows = []
    seed_spreads = []
    for ancestor in protocol["ancestors"]:
        label = ancestor["label"]
        for arm in ARMS:
            values = []
            for seed in SEEDS:
                mid = f"{label}--r{seed}--{arm}"
                row = {
                    "ancestor": label,
                    "arm": arm,
                    "training_seed": seed,
                    "model_id": mid,
                }
                for policy in POLICIES:
                    row[policy + "_service_CE"] = estimates[mid, policy, METRICS[0]]
                dynamic = row["dynamic_service_CE"]
                for baseline in ("train_selected_fixed", "stop0", "greedy"):
                    row["dynamic_minus_" + baseline] = (
                        dynamic - estimates[mid, baseline, METRICS[0]]
                    )
                    if baseline != "greedy":
                        match = next(
                            r
                            for r in contrast_rows
                            if r["left_model"] == mid
                            and r["category"] == "dynamic_minus_" + baseline
                            and r["metric"] == METRICS[0]
                        )
                        row["dynamic_minus_" + baseline + "_CI95_low"] = match[
                            "CI95_low"
                        ]
                        row["dynamic_minus_" + baseline + "_CI95_high"] = match[
                            "CI95_high"
                        ]
                policy_rows.append(row)
                values.append(dynamic)
            seed_spreads.append(
                {
                    "ancestor": label,
                    "arm": arm,
                    "seed_2026120701_dynamic_service_CE": values[0],
                    "seed_2026120702_dynamic_service_CE": values[1],
                    "seed2_minus_seed1": values[1] - values[0],
                    "observed_range": abs(values[1] - values[0]),
                    "training_seed_confidence_interval": None,
                }
            )
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in (
        ("DEV_TRAINED_POLICY_SERVICE_CE.csv", policy_rows),
        ("DEV_ALL_PREDECLARED_CONTRASTS.csv", contrast_rows),
        ("DEV_TWO_TRAINING_SEED_SPREADS.csv", seed_spreads),
    ):
        with (output / name).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    direction_counts = {}
    for category in sorted({r["category"] for r in contrast_rows}):
        values = [
            r
            for r in contrast_rows
            if r["category"] == category
            and r["metric"] == METRICS[0]
            and not r["left_model"].endswith("--initial")
        ]
        direction_counts[category] = {
            "trained_comparisons": len(values),
            "point_positive": sum(r["CE_difference"] > 0 for r in values),
            "nominal_CI_entirely_positive": sum(r["CI95_low"] > 0 for r in values),
            "nominal_CI_entirely_negative": sum(r["CI95_high"] < 0 for r in values),
            "nominal_CI_contains_zero": sum(
                r["CI95_low"] <= 0 <= r["CI95_high"] for r in values
            ),
            "multiplicity_adjusted_claim": False,
        }
    review = {
        "schema": "hepta.independent-complete-development-review.v1",
        "status": "passed_metadata_bindings_and_all_exported_moment_bootstrap_arithmetic",
        "pins": PINS,
        "reviewer_script_sha256": hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest(),
        "execution": {
            "python": sys.version.split()[0],
            "numpy_rng_only": np.__version__,
            "study_analysis_module_imported": False,
            "torch_imported": False,
            "model_or_controller_executed": False,
        },
        "independently_verified": {
            "training_source_files": 85,
            "evaluation_source_files": 95,
            "models": 36,
            "trained_models": 32,
            "initial_models": 4,
            "policy_cells": 144,
            "budget_cells": 720,
            "requests_from_complete_cell_denominators": 46080,
            "aggregate_metric_CEs": 288,
            "budget_aggregation_checks": 288,
            "contrasts": 104,
            "contrast_metric_results": 208,
            "interval_endpoints": 416,
            "bootstrap_replicates": 2000,
            "source_indices_per_replicate": 16,
            "paired_draw_indices_exact_sha256": digest(indices),
        },
        "maximum_absolute_errors": dict(errors),
        "service_direction_counts_trained_only": direction_counts,
        "limitations": [
            "This metadata mode starts from the retained 16 source exponential moments; actual per-request means and case cells are independently checked by the companion raw mode.",
            "No original media, raw core tensors, or fee ledger files are reread by this script; their strict verification remains the separately pinned immutable collector's receipt.",
            "The 2000 percentile intervals are conditional nominal source-cluster DEV intervals, not training-seed uncertainty, multiplicity-corrected evidence, or physical-runtime independence certification.",
            "Two training replicates are shown separately. Their observed range is descriptive and is not a confidence interval.",
            "The dynamic-minus-greedy point differences in the table are descriptive; no new primary comparison or bootstrap interval was introduced after DEV.",
        ],
    }
    write(output / "DEV_INDEPENDENT_REVIEW.json", review)
    write(output / "FROZEN_PROTOCOL_FOR_RAW_REVIEW.json", protocol)
    return review


def raw_review(args):
    development = load(args.development, PINS["development"])
    registry = load(args.registry, PINS["registry"])
    selection = load(args.selection, PINS["selection"])
    protocol = load(args.protocol)
    models = registry_population(registry, protocol)
    model_map = {m["model_id"]: m for m in models}
    rows = load(args.rows, PINS["rows"])
    require(
        len(rows) == 46080
        and digest(rows) == development["binding"]["rows_payload_sha256"],
        "Actual row file and complete payload binding",
    )
    require(
        digest(selection) == development["selection_receipt_payload_sha256"],
        "Raw frozen selection",
    )
    library = protocol["static_selection"]["candidates"]
    planned = []
    for source, draw, budget in itertools.product(range(16), range(4), BUDGETS):
        seed = int(
            digest(
                {
                    "schema": EVALUATION_SCHEMA,
                    "role": "DEV",
                    "source_id": source,
                    "draw": draw,
                    "budget": budget,
                    "stream": "runtime",
                }
            )[:15],
            16,
        )
        block = []
        for model, policy in itertools.product(models, POLICIES):
            choice = (
                selection["selected_candidate_indices"][model["model_id"]][str(budget)]
                if policy == "train_selected_fixed"
                else None
            )
            block.append(
                {
                    "role": "DEV",
                    "qualification": False,
                    "model_id": model["model_id"],
                    "source_id": source,
                    "draw": draw,
                    "budget": budget,
                    "policy": policy,
                    "candidate_index": choice,
                    "namespace": NAMESPACE,
                    "seed": seed,
                }
            )
        block.sort(
            key=lambda case: (
                digest({"schema": EVALUATION_SCHEMA, "order": case}),
                digest(case),
            )
        )
        planned.extend(block)
    require(len(planned) == len(rows), "Exact full Cartesian population")
    unique_ids, cells, episodes = set(), set(), set()
    returns = defaultdict(list)
    failures = Counter()
    transitions = Counter()
    action_count_checks = 0
    for row, case in zip(rows, planned, strict=True):
        require(
            row["case"] == case and row["case_id"] == digest(case),
            "Independently reconstructed case/order/seed/choice",
        )
        mid, policy = case["model_id"], case["policy"]
        cell = (mid, policy, case["source_id"], case["draw"], case["budget"])
        require(
            row["case_id"] not in unique_ids
            and cell not in cells
            and row["episode"] not in episodes,
            "No duplicate identity/cell/episode",
        )
        unique_ids.add(row["case_id"])
        cells.add(cell)
        episodes.add(row["episode"])
        require(
            row["model_sha256"] == model_map[mid]["model_sha256"],
            "Actual checkpoint endpoint",
        )
        require(
            "failure" in row
            and (
                row["failure"] is None
                or isinstance(row["failure"], str)
                and row["failure"]
            ),
            "Explicit failure",
        )
        failures[mid, policy] += row["failure"] is not None
        require(
            -1 <= row["observed_utility"] <= 1
            and math.isfinite(row["observed_utility"]),
            "Finite observed utility",
        )
        for field in ("trajectory_sha256", "audit_close_sha256"):
            require(
                len(row[field]) == 64 and not set(row[field]) - set("0123456789abcdef"),
                "Retained actual file digest",
            )
        if policy == "stop0":
            require(row["actions"] == ["stop"], "STOP0 executed action sequence")
        if policy == "train_selected_fixed":
            chosen = library[case["candidate_index"]]
            require(
                chosen["required_credits"] <= case["budget"],
                "Legal frozen fixed choice",
            )
            require(
                row["actions"] == chosen["schedule"] + ["stop"],
                "Actual fixed action sequence",
            )
        require(
            row["content_transitions"]
            == sum(
                action in {"shared", "text", "image", "audio", "video"}
                for action in row["actions"]
            ),
            "Content transition count vs actual action names",
        )
        transitions[row["content_transitions"]] += 1
        action_count_checks += 1
        for metric in METRICS:
            value = row[metric]
            require(
                type(value) in (int, float) and math.isfinite(value),
                "Finite complete return",
            )
            returns[mid, policy, metric].append(
                (case["source_id"], case["draw"], case["budget"], value)
            )
    errors = defaultdict(float)
    source_moment_checks = budget_checks = 0
    for model, policy, metric in itertools.product(models, POLICIES, METRICS):
        mid = model["model_id"]
        retained = returns[mid, policy, metric]
        reported = development["models"][mid]["policies"][policy]
        require(
            len(retained) == reported["request_count"] == 320,
            "Actual per-policy denominator",
        )
        require(
            failures[mid, policy] == reported["failure_count"],
            "Actual failure count retained",
        )
        compare(
            math.fsum(v for _, _, _, v in retained) / 320,
            reported["means"][metric],
            errors,
            "mean",
        )
        moments = []
        for source in range(16):
            group = [math.exp(-2 * value) for s, _, _, value in retained if s == source]
            require(
                len(group) == 20, "Every source retains four draws and five budgets"
            )
            moment = math.fsum(group) / 20
            compare(
                moment,
                reported["source_moments"][metric][source],
                errors,
                "source_moment",
            )
            source_moment_checks += 1
            moments.append(moment)
        compare(ce(moments), reported["CE"][metric], errors, "aggregate_CE")
        for budget in BUDGETS:
            group = [math.exp(-2 * value) for _, _, b, value in retained if b == budget]
            require(
                len(group) == reported["by_budget"][str(budget)]["request_count"] == 64,
                "Actual budget denominator",
            )
            compare(
                ce(group),
                reported["by_budget"][str(budget)]["CE"][metric],
                errors,
                "budget_CE",
            )
            budget_checks += 1
    review = {
        "schema": "hepta.independent-actual-development-rows-review.v1",
        "status": "passed",
        "pins": PINS,
        "reviewer_script_sha256": hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest(),
        "actual_rows": len(rows),
        "independent_expected_cases": len(planned),
        "unique_case_ids": len(unique_ids),
        "unique_cartesian_cells": len(cells),
        "unique_episode_paths": len(episodes),
        "model_endpoint_checks": len(rows),
        "frozen_selection_executions": 11520,
        "failure_rows_retained": sum(failures.values()),
        "source_moment_values_recomputed": source_moment_checks,
        "arithmetic_return_means_recomputed": 288,
        "aggregate_CEs_recomputed": 288,
        "budget_CEs_recomputed": budget_checks,
        "actions_vs_content_transition_checks": action_count_checks,
        "actual_content_transitions": dict(sorted(transitions.items())),
        "maximum_absolute_errors": dict(errors),
        "original_analyzer_or_case_generator_imported": False,
        "torch_imported": False,
        "model_or_controller_executed": False,
        "optimizer_updates": 0,
        "media_and_core_tensor_files_reopened": False,
        "scope": "Actual collected row bytes, every planned identity/order/seed/selection/model/return, all exported moments/means/budget CEs; separately pinned strict collector owns direct media/core/ledger verification.",
    }
    write(args.output, review)
    return review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="mode", required=True)
    metadata = subparsers.add_parser("metadata")
    metadata.add_argument("--workspace", type=Path, required=True)
    metadata.add_argument("--output", type=Path, required=True)
    raw = subparsers.add_parser("raw")
    for name in ("development", "registry", "selection", "protocol", "rows", "output"):
        raw.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = (
        metadata_review(args.workspace, args.output)
        if args.mode == "metadata"
        else raw_review(args)
    )
    print(
        json.dumps(
            {
                "status": result["status"],
                "mode": args.mode,
                "maximum_absolute_errors": result["maximum_absolute_errors"],
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
