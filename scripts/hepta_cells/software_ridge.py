"""Ordinary small-sample dual ridge with counted solves and TRAIN-group selection."""

import hashlib

import numpy as np

from .software_retention import canonical
from .software_retention_metrics import prediction_metrics
from .subspace_retention import product, solve_spd


def fitted_digest(fitted):
    return hashlib.sha256(
        canonical({key: value.tolist() for key, value in fitted.items()})
    ).hexdigest()


def fit_dual_ridge(features, target, normalization, relative_lambda, budget):
    x, y = np.asarray(features, dtype=np.float64), np.asarray(target, dtype=np.float64)
    if (
        x.ndim != 2
        or y.shape != (len(x), 1)
        or not 2 <= len(x) <= 128
        or not 1 <= x.shape[1] <= 1024
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
    ):
        raise ValueError("bounded finite small-sample ridge inputs required")
    if (
        normalization not in ("center_only", "standardize_train_only")
        or type(relative_lambda) not in (int, float)
        or not np.isfinite(relative_lambda)
        or relative_lambda <= 0
    ):
        raise ValueError("declared positive ridge and TRAIN normalization required")
    before = budget.used
    n, d = x.shape
    mean_x, mean_y = x.mean(axis=0), y.mean(axis=0)
    centered = x - mean_x
    scale = np.ones(d)
    scalar = dict(
        additions=d * (n - 1) + n - 1,
        subtractions=n * d + n,
        divisions=d + 1,
        square_roots=0,
    )
    if normalization == "standardize_train_only":
        budget.charge("training", int(n * d))
        scale = np.sqrt(np.sum(centered * centered, axis=0) / n)
        scale[scale == 0] = 1.0
        scalar["divisions"] += d
        scalar["square_roots"] += d
    z = centered / scale
    yc = y - mean_y
    scalar["divisions"] += n * d
    gram = product(z, z.T, budget)
    ridge = float(relative_lambda * max(float(np.trace(gram)) / n, 1e-12))
    scalar["additions"] += 2 * n - 1
    scalar["divisions"] += 1
    system = gram.copy()
    system.flat[:: n + 1] += ridge
    dual, solve = solve_spd(system, yc, budget)
    normalized_weight = product(z.T, dual, budget)
    weight = normalized_weight / scale[:, None]
    bias = mean_y - product(mean_x[None], weight, budget)[0]
    scalar["divisions"] += d
    scalar["subtractions"] += 1
    fitted = dict(
        weight=weight,
        bias=bias,
        mean_x=mean_x,
        mean_y=mean_y,
        scale=scale,
        normalized_weight=normalized_weight,
        dual=dual,
    )
    return fitted, dict(
        normalization=normalization,
        relative_lambda=relative_lambda,
        effective_lambda=ridge,
        fitted_sha256=fitted_digest(fitted),
        rows=n,
        width=d,
        dense_mac=budget.used - before,
        solver=solve,
        preprocessing_scalar_operations=scalar,
        ridge_scalar_multiplications=1,
        zero_variance_columns=int(np.sum(np.all(centered == 0, axis=0))),
        zero_variance_comparisons=int(n * d),
        feature_basis="Original raw features; TRAIN-only affine transformation folded into stored linear head",
    )


def predict(fitted, features, budget):
    return (
        product(np.asarray(features), fitted["weight"], budget, kind="validation")
        + fitted["bias"]
    )


def select_train_groups(features, target, groups, reference, budget):
    """Leave whole TRAIN sources out; never accepts a development panel argument."""
    x, y, groups = np.asarray(features), np.asarray(target), np.asarray(groups)
    held_out = sorted(set(groups.tolist()))
    if len(groups) != len(x) or not 2 <= len(held_out) <= 8:
        raise ValueError("two to eight complete TRAIN source groups required")
    candidates, best, selected = [], float("inf"), None
    for normalization in reference["normalizations"]:
        for ridge in reference["relative_lambdas"]:
            folds, failed = [], False
            before = budget.used
            for group in held_out:
                valid = groups == group
                fold_before = budget.used
                try:
                    fitted, receipt = fit_dual_ridge(
                        x[~valid], y[~valid], normalization, ridge, budget
                    )
                    predictions = predict(fitted, x[valid], budget)
                    metric = prediction_metrics(predictions, y[valid])
                    folds.append(
                        dict(
                            held_out_train_group=group,
                            status="completed",
                            fit=receipt,
                            metrics=metric,
                            dense_mac=budget.used - fold_before,
                        )
                    )
                except (ValueError, FloatingPointError, OverflowError) as error:
                    folds.append(
                        dict(
                            held_out_train_group=group,
                            status="failed",
                            error=f"{type(error).__name__}: {error}",
                            dense_mac=budget.used - fold_before,
                        )
                    )
                    failed = True
                    break
            score = (
                None
                if failed
                else float(np.mean([row["metrics"]["mse"] for row in folds]))
            )
            record = dict(
                normalization=normalization,
                relative_lambda=ridge,
                train_group_cv_mse=score,
                dense_mac=budget.used - before,
                folds=folds,
                admissible=not failed,
            )
            candidates.append(record)
            if score is not None and score < best:
                best, selected = (
                    score,
                    dict(normalization=normalization, relative_lambda=ridge),
                )
    return selected, dict(
        selection=selected,
        train_group_cv_mse=None if selected is None else best,
        complete_train_groups=held_out,
        candidates=candidates,
        development_used_for_selection=False,
    )
