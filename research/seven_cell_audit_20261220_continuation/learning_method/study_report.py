"""Descriptive seed-level proper scores with complete task/family diagnostics."""

import math

import numpy as np
from calibration_core import ece, metrics
from study_io import cases
from study_models import ARMS


def aggregate(p, observations, costs):
    registry = cases(p)
    expected = {
        (c["index"], task, family)
        for c in registry
        for task in (0, 1)
        for family in (0, 1)
    }
    got = {(r["case_index"], r["task"], r["family"]) for r in observations}
    if got != expected or len(observations) != len(expected):
        raise ValueError(
            "confirmation panels must retain every case/task/family exactly once"
        )
    base = {arm + ":" + kind for arm in ARMS for kind in ("raw", "calibrated")} | {
        "uniform:uniform"
    }
    for row in observations:
        needed = base | ({"ordinary_source:raw"} if row["task"] == 0 else set())
        if set(row["predictions"]) != needed or len(row["labels"]) != 64:
            raise ValueError(
                "a complete prediction profile or confirmation row set is missing"
            )
    specifications = {
        "all": {},
        "old": {"task": 0},
        "new": {"task": 1},
        "gaussian": {"family": 0},
        "shifted_laplace": {"family": 1},
    }
    specifications.update(
        {
            f"task{task}_family{family}": {"task": task, "family": family}
            for task in (0, 1)
            for family in (0, 1)
        }
    )
    specifications.update(
        {f"rho{rho}": {"rho": rho} for rho in range(len(p["correlations"]))}
    )
    groups = {}
    for group, filters in specifications.items():
        selected = [
            r
            for r in observations
            if all(r[key] == value for key, value in filters.items())
        ]
        keys = set.intersection(*(set(row["predictions"]) for row in selected))
        profiles = {}
        for key in sorted(keys):
            seed_rows = []
            for seed in p["seeds"]:
                rows = [r for r in selected if r["seed"] == seed]
                margin = np.concatenate([r["predictions"][key] for r in rows])
                labels = np.concatenate([r["labels"] for r in rows])
                value = metrics(margin, labels, costs, "report_scores")
                value["accuracy"] = 1.0 - value["error"]
                value["ece_10bin"] = ece(margin, labels, 10, costs, "report_ece")["ece"]
                seed_rows.append(dict(seed=seed, rows=len(labels), **value))
            mean = {
                name: float(math.fsum(row[name] for row in seed_rows) / len(seed_rows))
                for name in ("nll", "brier", "error", "accuracy", "ece_10bin")
            }
            profiles[key] = {
                "mean": mean,
                "seeds": seed_rows,
                "sampling_units": len(seed_rows),
            }
        groups[group] = profiles
    return groups


def difference(groups, group, left, right, metric):
    a, b = groups[group][left]["seeds"], groups[group][right]["seeds"]
    if [r["seed"] for r in a] != [r["seed"] for r in b]:
        raise ValueError("seed pairing differs")
    rows = [
        {"seed": x["seed"], "difference": x[metric] - y[metric]}
        for x, y in zip(a, b, strict=True)
    ]
    return {
        "group": group,
        "left": left,
        "right": right,
        "metric": metric,
        "mean": float(math.fsum(r["difference"] for r in rows) / len(rows)),
        "seeds": rows,
        "negative": sum(r["difference"] < 0 for r in rows),
        "positive": sum(r["difference"] > 0 for r in rows),
        "zero": sum(r["difference"] == 0 for r in rows),
    }


def comparisons(p, groups):
    result = {}
    for metric in ("nll", "brier"):
        for arm in ("ordinary26", "parallel_joint", "coupled_joint"):
            result[f"new_calibrated_{arm}_minus_uniform_{metric}"] = difference(
                groups, "new", arm + ":calibrated", "uniform:uniform", metric
            )
        for other in ("parallel_joint", "ordinary26"):
            result[f"new_calibrated_coupled_joint_minus_{other}_{metric}"] = difference(
                groups, "new", "coupled_joint:calibrated", other + ":calibrated", metric
            )
    for arm in ("parallel_joint", "coupled_joint"):
        result["raw_old_change_" + arm] = difference(
            groups, "old", arm + ":raw", "frozen_joint:raw", "nll"
        )
    result["raw_old_change_ordinary26"] = difference(
        groups, "old", "ordinary26:raw", "ordinary_source:raw", "nll"
    )
    primary = result["new_calibrated_coupled_joint_minus_uniform_nll"]
    return {
        "primary_name": p["primary_comparison"],
        "primary": primary,
        "predeclared_secondary": result,
    }


def alpha_summary(profiles):
    out = {}
    for arm in ARMS:
        values = [float(row[arm]["alpha"]) for row in profiles.values()]
        out[arm] = {
            "values": values,
            "zero": sum(v == 0 for v in values),
            "one": sum(v == 1 for v in values),
            "minimum": min(values),
            "median": float(np.median(values)),
            "maximum": max(values),
        }
    return out


def dense_mac(costs):
    return sum(value for key, value in costs.items() if key.endswith("_dense_mac"))


LIMITS = [
    "Descriptive seed-level results; no confidence bound, significance or universal superiority.",
    "The linear family contains this conditional synthetic generator; this does not generalize to arbitrary temporal tasks.",
    "Replay and common composed loss changed together; their separate causal contributions are not isolated.",
    "Models share released information and gradient-loss-row budgets, not identical actual MAC or parameter priors.",
    "Ordinary replay begins at the warmup source, not zero; the step-size proof concerns descent of regularized J in exact arithmetic, without a universal training <= log(2) claim.",
    "Ordinary old-task movement also reflects its effective ridge coefficient changing from lambda to 2*lambda under macro weighting; it is not purely interference or forgetting.",
    "Calibration includes uniform only on its own released panel; confirmation improvement is not guaranteed.",
    "Fixed quality profiles do not inherit raw CellOwner admission or old-guard qualification.",
    "No seven learned competencies, HIA-only deployment, or RSI claim.",
]
