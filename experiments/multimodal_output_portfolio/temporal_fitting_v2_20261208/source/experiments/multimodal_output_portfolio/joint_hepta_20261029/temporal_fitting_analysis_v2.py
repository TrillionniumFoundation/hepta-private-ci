"""Complete frozen-population temporal evaluation and paired source inference.

This module imports no model or optimizer. The strict collector verifies the
bound artifacts; this pure analysis independently verifies the entire declared
case population and structural undefinedness before it computes any averages.
"""

import math
import re

import numpy as np

from .temporal_fitting_plan_v2 import (
    ANCESTORS,
    BOOTSTRAP_REPLICATES,
    BOOTSTRAP_SEED,
    CONDITIONS,
    EVALUATION_HORIZONS,
    PARTICLES,
    REPLICATES,
    RUN_ID_PREFIX,
    SUBSETS,
    TEST_SOURCES,
    evaluation_case,
    identity,
    model_entries,
    protocol,
    run_id,
)


SCHEMA = "hepta.temporal-proper-kernel-complete-analysis.v2"
MODEL_KEYS = (
    "model_id",
    "ancestor",
    "kind",
    "condition",
    "replicate",
    "completed_updates",
)
METRICS = (
    "joint_kernel_K4",
    "joint_log_mean_K1",
    "joint_log_mean_K4",
    "shape_Brier_U",
    "shape_known_law_L2_U",
    "shape_outside_task_mass",
    "shape_log_mean_K1",
    "shape_log_mean_K4",
    "shape_actual_accuracy",
    "tone_Brier_U",
    "tone_known_law_L2_U",
    "tone_outside_task_mass",
    "tone_log_mean_K1",
    "tone_log_mean_K4",
    "tone_actual_accuracy",
    "image_MSE",
    "image_known_integer_mismatch_rate",
    "audio_MSE",
    "audio_known_integer_mismatch_rate",
    "video_MSE",
    "video_known_integer_mismatch_rate",
)
REQUIRED_BINDINGS = (
    "source_manifest_sha256",
    "protocol_sha256",
    "qualification_sha256",
    "registry_sha256",
    "row_collection_sha256",
)


def structurally_undefined(metric, subset):
    if metric == "shape_known_law_L2_U":
        return not (subset & 8) and subset != 2
    if metric == "tone_known_law_L2_U":
        return not (subset & 8) and bool(subset & 2)
    for name, bit in (("image", 1), ("audio", 2), ("video", 4)):
        if metric == name + "_known_integer_mismatch_rate":
            return not (subset & bit)
    return False


def direction(metric):
    return (
        "lower_is_better"
        if (
            metric.endswith(
                (
                    "_Brier_U",
                    "_known_law_L2_U",
                    "_outside_task_mass",
                    "_MSE",
                    "_known_integer_mismatch_rate",
                )
            )
        )
        else "higher_is_better"
    )


def _pin(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def validate_population(rows, models, *, bindings):
    """Return complete numeric cells only after every identity/domain check."""
    if not isinstance(bindings, dict) or any(
        not _pin(bindings.get(key)) for key in REQUIRED_BINDINGS
    ):
        raise ValueError(
            "All source/protocol/qualification/registry/row-collection SHA256 bindings are required"
        )
    if bindings["protocol_sha256"] != identity(protocol()):
        raise ValueError(
            "Analysis protocol payload differs from the frozen temporal plan"
        )
    expected_models = model_entries()
    if not isinstance(models, (list, tuple)) or len(models) != len(expected_models):
        raise ValueError(
            "Exactly four initial and twenty-four final models are required"
        )
    projections = []
    for actual, expected in zip(models, expected_models, strict=True):
        if not isinstance(actual, dict):
            raise ValueError("Malformed model registry entry")
        projection = {key: actual.get(key) for key in MODEL_KEYS}
        if identity(projection) != identity(expected):
            raise ValueError(
                "Model order, identity, ancestor, condition, replicate or completed updates changed"
            )
        projections.append(projection)
    expected_count = (
        len(expected_models) * len(EVALUATION_HORIZONS) * TEST_SOURCES * len(SUBSETS)
    )
    if not isinstance(rows, (list, tuple)) or len(rows) != expected_count:
        raise ValueError(
            "Missing or extra rows cannot be a complete temporal TEST analysis"
        )
    if identity(rows) != bindings["row_collection_sha256"]:
        raise ValueError("Complete canonical row-collection identity mismatch")
    model_index = {
        model["model_id"]: index for index, model in enumerate(expected_models)
    }
    horizon_index = {h: i for i, h in enumerate(EVALUATION_HORIZONS)}
    values = np.full(
        (
            len(models),
            len(EVALUATION_HORIZONS),
            len(METRICS),
            TEST_SOURCES,
            len(SUBSETS),
        ),
        np.nan,
    )
    seen = set()
    actual_counts = {
        "actual_latent_particle_paths": 0,
        "actual_bundles": 0,
        "actual_generation_media_files": 0,
        "actual_core_transitions": 0,
    }
    for row in rows:
        if not isinstance(row, dict) or row.get("failure") is not False:
            raise ValueError(
                "Every declared TEST row must complete; failed rows are retained and block analysis"
            )
        model_id, case = row.get("model_id"), row.get("case")
        if model_id not in model_index or not isinstance(case, dict):
            raise ValueError("An unknown model or malformed case entered TEST")
        expected_case = evaluation_case(
            case.get("source_id"), case.get("subset"), case.get("horizon")
        )
        expected_id = identity(expected_case)
        if identity(case) != expected_id or row.get("case_id") != expected_id:
            raise ValueError(
                "TEST case, namespace, owned streams, schedule or identity changed"
            )
        source, subset, horizon = case["source_id"], case["subset"], case["horizon"]
        cell = (model_id, source, subset, horizon)
        if cell in seen:
            raise ValueError("Duplicate model/source/mask/horizon cell")
        seen.add(cell)
        if (
            not _pin(row.get("result_sha256"))
            or not isinstance(row.get("directory"), str)
            or not row["directory"]
        ):
            raise ValueError(
                "Every actual conditional result requires its directory and complete receipt SHA256"
            )
        counts = {
            "actual_latent_particle_paths": PARTICLES,
            "actual_bundles": PARTICLES,
            "actual_generation_media_files": 4 * PARTICLES,
            "actual_core_transitions": horizon * PARTICLES,
        }
        for key, expected in counts.items():
            if type(row.get(key)) is not int or row[key] != expected:
                raise ValueError(
                    "A latent path, core transition or actual four-modal delivery is missing"
                )
            actual_counts[key] += row[key]
        metrics = row.get("metrics")
        if not isinstance(metrics, dict) or set(metrics) != set(METRICS):
            raise ValueError(
                "All twenty-one registered metrics, and only those metrics, are required"
            )
        for metric_index, metric in enumerate(METRICS):
            value = metrics[metric]
            undefined = structurally_undefined(metric, subset)
            if undefined:
                if value is not None:
                    raise ValueError(
                        "An unavailable conditional oracle or public coordinate became a fabricated observation"
                    )
                continue
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(
                    "A structurally defined finite metric is missing or invalid"
                )
            if metric.endswith("_MSE") and value < 0:
                raise ValueError("Mean squared error cannot be negative")
            if (
                metric.endswith(
                    (
                        "_outside_task_mass",
                        "_actual_accuracy",
                        "_known_integer_mismatch_rate",
                    )
                )
                and not 0 <= value <= 1
            ):
                raise ValueError(
                    "A probability, accuracy or mismatch rate lies outside [0,1]"
                )
            values[
                model_index[model_id],
                horizon_index[horizon],
                metric_index,
                source,
                subset - 1,
            ] = value
    if len(seen) != expected_count:
        raise ValueError("Incomplete full model/source/mask/horizon population")
    return values, projections, actual_counts


def analyze(rows, models, *, bindings):
    """Analyze all 13,440 cases; never select endpoints or omit bad outcomes."""
    values, projections, actual_counts = validate_population(
        rows, models, bindings=bindings
    )
    source_means = np.empty(values.shape[:-1])
    denominators = {}
    for metric_index, metric in enumerate(METRICS):
        included = [
            subset - 1
            for subset in SUBSETS
            if not structurally_undefined(metric, subset)
        ]
        denominators[metric] = {
            "defined_masks_per_source": len(included),
            "structurally_undefined_masks_per_source": len(SUBSETS) - len(included),
            "defined_conditional_cells_per_model_horizon": TEST_SOURCES * len(included),
            "source_denominator": TEST_SOURCES,
            "included_masks": [index + 1 for index in included],
        }
        for model_index in range(len(models)):
            for horizon_index in range(len(EVALUATION_HORIZONS)):
                for source in range(TEST_SOURCES):
                    entries = values[
                        model_index, horizon_index, metric_index, source, included
                    ].tolist()
                    if not entries or not all(math.isfinite(x) for x in entries):
                        raise ValueError(
                            "An unobserved execution cannot be treated as structural undefinedness"
                        )
                    source_means[model_index, horizon_index, metric_index, source] = (
                        math.fsum(entries) / len(entries)
                    )
    rng = np.random.Generator(np.random.PCG64(BOOTSTRAP_SEED))
    indices = rng.integers(
        0, TEST_SOURCES, size=(BOOTSTRAP_REPLICATES, TEST_SOURCES), dtype=np.int64
    )
    counts = np.stack(
        [np.bincount(row, minlength=TEST_SOURCES) for row in indices]
    ).astype(np.float64)
    weights = counts.T / TEST_SOURCES
    bootstrap_means = source_means @ weights
    means = np.asarray(
        [
            math.fsum(row) / TEST_SOURCES
            for row in source_means.reshape(-1, TEST_SOURCES)
        ]
    ).reshape(source_means.shape[:-1])
    if (
        not np.isfinite(source_means).all()
        or not np.isfinite(bootstrap_means).all()
        or not np.isfinite(means).all()
    ):
        raise ArithmeticError(
            "Nonfinite source aggregate or bootstrap result; do not publish a partial analysis"
        )
    index = {model["model_id"]: i for i, model in enumerate(projections)}
    summaries = []
    for model_index, model in enumerate(projections):
        for hi, horizon in enumerate(EVALUATION_HORIZONS):
            summaries.append(
                {
                    "model": model,
                    "evaluation_horizon": horizon,
                    "metrics": {
                        metric: {
                            "mean": float(means[model_index, hi, mi]),
                            "source_means": source_means[model_index, hi, mi].tolist(),
                            "direction": direction(metric),
                            **denominators[metric],
                        }
                        for mi, metric in enumerate(METRICS)
                    },
                }
            )
    contrasts = []
    primary = (("H3-U24", "H1-U24"), ("H3-U24", "H1-U72"), ("H1-U72", "H1-U24"))
    for ancestor, _ in ANCESTORS:
        for replicate in REPLICATES:
            comparisons = [(left, right, "primary") for left, right in primary]
            comparisons += [
                (condition, "initial", "secondary_trained_minus_initial")
                for condition in CONDITIONS
            ]
            for hi, horizon in enumerate(EVALUATION_HORIZONS):
                for left, right, role in comparisons:
                    left_id = run_id(ancestor, left, replicate)
                    right_id = (
                        RUN_ID_PREFIX + ancestor + "--initial"
                        if right == "initial"
                        else run_id(ancestor, right, replicate)
                    )
                    li, ri = index[left_id], index[right_id]
                    difference = source_means[li, hi] - source_means[ri, hi]
                    draws = bootstrap_means[li, hi] - bootstrap_means[ri, hi]
                    bounds = np.quantile(
                        draws, [0.025, 0.975], axis=-1, method="linear"
                    )
                    contrasts.append(
                        {
                            "ancestor": ancestor,
                            "training_replicate": replicate,
                            "evaluation_horizon": horizon,
                            "role": role,
                            "left_model_id": left_id,
                            "right_model_id": right_id,
                            "difference_definition": "left_minus_right",
                            "primary_metric": "joint_kernel_K4",
                            "metrics": {
                                metric: {
                                    "mean_difference": math.fsum(
                                        difference[mi].tolist()
                                    )
                                    / TEST_SOURCES,
                                    "nominal_percentile_95": [
                                        float(bounds[0, mi]),
                                        float(bounds[1, mi]),
                                    ],
                                    "paired_source_differences": difference[
                                        mi
                                    ].tolist(),
                                    "direction": direction(metric),
                                    **denominators[metric],
                                }
                                for mi, metric in enumerate(METRICS)
                            },
                        }
                    )
    if len(contrasts) != 96 or sum(row["role"] == "primary" for row in contrasts) != 48:
        raise AssertionError("The complete predeclared paired contrast family changed")
    return {
        "schema": SCHEMA,
        "status": "complete",
        "bindings": dict(bindings),
        "binding_convention": {
            "protocol_sha256": "canonical plan.protocol payload, not formatted file bytes",
            "row_collection_sha256": "canonical complete input rows in collector order",
            "registry_sha256": "actual registry file bytes, verified by the strict collector",
        },
        "artifact_bytes_verified_by_this_pure_function": False,
        "model_entries_payload_sha256": identity(list(models)),
        "registered_model_projection_sha256": identity(projections),
        "complete_rows": len(rows),
        "model_count": len(models),
        "evaluation_horizons": list(EVALUATION_HORIZONS),
        "underlying_source_count": TEST_SOURCES,
        "masks_per_source": len(SUBSETS),
        **actual_counts,
        "metric_names": list(METRICS),
        "metric_denominators": denominators,
        "aggregation": "equal defined masks within each source, then all sixteen sources; structural None cells never imputed",
        "bootstrap": {
            "generator": "NumPy PCG64",
            "seed": BOOTSTRAP_SEED,
            "replicates": BOOTSTRAP_REPLICATES,
            "unit": "complete_source_cluster",
            "indices_sha256": identity(indices.tolist()),
            "quantile_method": "linear",
            "paired_over_all_models_horizons_masks_and_metrics": True,
            "nominal_conditional_description": True,
            "multiplicity_adjusted": False,
            "retraining_seed_distribution_covered": False,
            "training_replicates_pooled": False,
        },
        "model_horizon_summaries": summaries,
        "contrasts": contrasts,
        "primary_contrasts": 48,
        "secondary_contrasts": 48,
        "metric_contrast_pairs": len(contrasts) * len(METRICS),
        "negative_U_statistics_retained": True,
        "failure_or_success_filter_used": False,
        "checkpoint_or_method_selected_from_TEST": False,
        "new_neural_requests_or_optimizer_updates": 0,
        "natural_semantic_or_NDU_control_performance_claimed": False,
    }
