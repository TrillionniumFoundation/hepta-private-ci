"""Equal-seed proper scores and pooled-within-seed diagnostic confidence ECE."""

import numpy as np
from calibration_core import charge, ece
from study_evidence import complete_cases


def mean_scores(rows, meter, scope):
    if not rows or any(set(row) != set(rows[0]) for row in rows):
        raise ValueError("aggregation score keys differ")
    result = {}
    for key in rows[0]:
        values = np.array([row[key] for row in rows], dtype=np.float64)
        if not np.isfinite(values).all():
            raise ValueError("nonfinite score in aggregation")
        result[key] = float(np.mean(values))
        charge(meter, scope, scalar_additions=len(values) - 1, scalar_divisions=1)
    return result


def deltas(scores, uniform, meter):
    result = {
        "calibrated_coupled8_minus_uniform": scores["coupled8"]["calibrated"]["nll"]
        - uniform["nll"],
        "raw_coupled8_minus_uniform": scores["coupled8"]["raw"]["nll"] - uniform["nll"],
        "calibrated_replay_logistic_minus_uniform": scores["replay_logistic"][
            "calibrated"
        ]["nll"]
        - uniform["nll"],
        "calibrated_coupled8_minus_calibrated_replay_logistic": scores["coupled8"][
            "calibrated"
        ]["nll"]
        - scores["replay_logistic"]["calibrated"]["nll"],
        "calibrated_coupled8_minus_calibrated_independent36": scores["coupled8"][
            "calibrated"
        ]["nll"]
        - scores["independent36"]["calibrated"]["nll"],
    }
    charge(meter, "aggregation", scalar_subtractions=len(result))
    return result


def aggregate(records, retained, p, meter):
    complete_cases(records, p)
    base, spec, arms = p["base_fit_protocol"], p["confirmation"], p["prediction_arms"]
    expected_panels = {
        (task, family) for task in spec["tasks"] for family in spec["families"]
    }
    for row in records:
        if (
            len(row["panels"]) != len(expected_panels)
            or {(item["task"], item["family"]) for item in row["panels"]}
            != expected_panels
            or any(item["rows"] != spec["rows_per_panel"] for item in row["panels"])
        ):
            raise ValueError("equal, complete confirmation panels are required")
    by_seed = []
    for seed in base["seeds"]:
        cases = sorted(
            [row for row in records if row["seed"] == seed], key=lambda row: row["rho"]
        )
        arrays = [retained[(seed, row["rho"])] for row in cases]
        labels = np.concatenate([row["labels"] for row in arrays])
        expected_rows = (
            len(base["correlations"]) * len(expected_panels) * spec["rows_per_panel"]
        )
        if len(labels) != expected_rows:
            raise ValueError("seed-level prediction rows differ")
        scores, diagnostics = {}, {}
        for arm in arms:
            scores[arm] = {}
            for version in ("raw", "calibrated"):
                name = version + "_" + arm
                scores[arm][version] = mean_scores(
                    [row["arms"][arm][version] for row in cases], meter, "aggregation"
                )
                pooled = np.concatenate([row[name] for row in arrays])
                diagnostics[name] = ece(pooled, labels, 10, meter, "seed_ece_" + name)
                scores[arm][version]["ece_10bin"] = diagnostics[name]["ece"]
        uniform = mean_scores([row["uniform"] for row in cases], meter, "aggregation")
        diagnostics["uniform"] = ece(
            np.concatenate([row["uniform"] for row in arrays]),
            labels,
            10,
            meter,
            "seed_ece_uniform",
        )
        uniform["ece_10bin"] = diagnostics["uniform"]["ece"]
        by_seed.append(
            {
                "seed": seed,
                "rows": len(labels),
                "arms": scores,
                "uniform": uniform,
                "deltas": deltas(scores, uniform, meter),
                "ece_diagnostics": diagnostics,
            }
        )
    means = {
        arm: {
            version: mean_scores(
                [row["arms"][arm][version] for row in by_seed], meter, "aggregation"
            )
            for version in ("raw", "calibrated")
        }
        for arm in arms
    }
    comparisons = [p["primary_comparison"], *p["secondary_comparisons"]]
    mean_deltas = mean_scores([row["deltas"] for row in by_seed], meter, "aggregation")
    signs = {
        name: {
            "improved_seeds": sum(row["deltas"][name] < 0 for row in by_seed),
            "worse_seeds": sum(row["deltas"][name] > 0 for row in by_seed),
            "tied_seeds": sum(row["deltas"][name] == 0 for row in by_seed),
        }
        for name in comparisons
    }
    charge(
        meter,
        "aggregation",
        scalar_comparisons=3 * len(by_seed) * len(comparisons),
        boolean_sum_reductions=3 * len(comparisons),
        boolean_sum_rows=3 * len(by_seed) * len(comparisons),
    )
    alphas = {arm: [row["profiles"][arm]["alpha"] for row in records] for arm in arms}
    zero_counts = {
        arm: sum(alpha == 0 for alpha in values) for arm, values in alphas.items()
    }
    charge(
        meter,
        "aggregation",
        scalar_comparisons=sum(len(values) for values in alphas.values()),
        boolean_sum_reductions=len(alphas),
        boolean_sum_rows=sum(len(values) for values in alphas.values()),
    )
    return {
        "number_cases": len(records),
        "sampling_units": len(by_seed),
        "by_seed": by_seed,
        "mean_scores": means,
        "uniform": mean_scores(
            [row["uniform"] for row in by_seed], meter, "aggregation"
        ),
        "mean_deltas": mean_deltas,
        "comparison_signs": signs,
        "alphas": alphas,
        "alpha_zero_cases": zero_counts,
        "ece_scope": spec["ece_scope"],
        "aggregation": p["aggregation"],
        "sampling_unit": p["sampling_unit"],
    }
