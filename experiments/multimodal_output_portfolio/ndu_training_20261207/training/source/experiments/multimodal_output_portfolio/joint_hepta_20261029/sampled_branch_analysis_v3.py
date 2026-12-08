"""Source-grouped public headroom analysis; private selectors stay diagnostics."""

import json
import math
from pathlib import Path

import numpy as np

from .sampled_branch_predictor_v3 import fit_public_ridge, load_head, save_head, source_cross_validation
from .sampled_branch_study_v3 import static_schedules


PRIMARY = "full_invocation_return"
RETURNS = (PRIMARY, "net_with_audit_close", "net_return", "service_only_return", "observed_utility")
COMPONENTS = ("service_cost", "invocation_cpu_seconds", "invocation_wall_seconds", "full_invocation_cost")
FAILURE = "failure_indicator"
VIEWS = ("innovation", "input_history")


class UndefinedPublicSelection(ValueError):
    """Keep all rows and report the whole affected public comparison unavailable."""


def _write(path, value):
    with Path(path).open("x") as file:
        json.dump(value, file, indent=2, sort_keys=True, allow_nan=False); file.write("\n")


def _risk(return_values):
    result = np.exp(-2. * return_values)
    if not np.isfinite(result).all() or not (result > 0).all():
        raise ValueError("A complete risk population must be finite; no clipping or deleting failures")
    return result


def _ce_from_source_moments(moment):
    return -math.log(float(np.mean(moment))) / 2.


def _choose(cube, actions):
    actions = np.asarray(actions)
    if actions.ndim == 2:
        actions = np.broadcast_to(actions[:, :, None], cube.shape[:-1])
    if actions.shape != cube.shape[:-1] or (actions < 0).any() or (actions >= cube.shape[-1]).any():
        raise ValueError("Selector does not cover exactly every prefix and future draw")
    return np.take_along_axis(cube, actions[..., None], axis=3)[..., 0]


def branch_arrays(rows, features, plan, ancestor, *, role):
    sources = plan.sizes[role]; prefixes = plan.sizes["prefix"]; futures = plan.sizes["future"]
    selected = [row for row in rows if row["case"]["ancestor"] == ancestor and row["case"]["phase"] == role + "_BRANCH"]
    expected = {(s, p, f, a) for s in range(sources) for p in range(prefixes)
                for f in range(futures) for a in range(5)}
    observed, arrays = set(), {key: np.empty((sources, prefixes, futures, 5), dtype=np.float64)
                              for key in RETURNS + COMPONENTS}
    arrays[FAILURE] = np.empty((sources, prefixes, futures, 5), dtype=np.bool_)
    public_complete = True
    for row in selected:
        case = row["case"]; key = (case["source_id"], case["prefix_draw"], case["future_draw"], case["choice"])
        if key not in expected or key in observed:
            raise ValueError("Unknown or duplicate conditional-branch cell")
        observed.add(key); public_complete &= row["prefix_state_sha256"] is not None
        for metric, values in arrays.items():
            values[key] = row["failure"] is not None if metric == FAILURE else row[metric]
    if observed != expected:
        raise ValueError("Conditional-branch population is incomplete, including failed cells")
    matrices, metadata = {}, []
    for source in range(sources):
        for prefix in range(prefixes):
            key = (plan.namespace, role, source, ancestor, prefix)
            feature = features.get(key)
            if feature is None:
                public_complete = False
            metadata.append((source, prefix, feature))
    if public_complete:
        for view in VIEWS:
            matrices[view] = np.stack([item[2][view] if isinstance(item[2][view], np.ndarray)
                                      else item[2][view].detach().cpu().numpy() for item in metadata])
    return {"arrays": arrays, "features": matrices, "public_complete": public_complete,
            "source_ids": np.repeat(np.arange(sources, dtype=np.int64), prefixes),
            "prefix_rows": sources * prefixes, "late_and_early_failures_retained": sum(r["failure"] is not None for r in selected)}


def fit_train_predictors(rows, features, plan, directory):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    heads, fixed, reports = {}, {}, {}
    for ancestor, _ in plan.ancestors:
        data = branch_arrays(rows, features, plan, ancestor, role="TRAIN")
        if not data["public_complete"]:
            raise UndefinedPublicSelection("TRAIN contains an unobserved decision state; preserve the full table and stop fitting")
        cube = data["arrays"][PRIMARY]
        labels = _risk(cube).mean(axis=2).reshape(data["prefix_rows"], 5)
        fixed[ancestor] = int(labels.mean(axis=0).argmin())
        heads[ancestor], reports[ancestor] = {}, {}
        for view in VIEWS:
            x = data["features"][view]
            validation = source_cross_validation(x, labels, data["source_ids"])
            shape = (plan.sizes["TRAIN"], plan.sizes["prefix"])
            predicted = _choose(cube, validation["actions"].reshape(shape))
            fold_fixed = _choose(cube, validation["fold_fixed_actions"].reshape(shape))
            source_moments = _risk(predicted).mean(axis=(1, 2))
            head = fit_public_ridge(x, labels)
            heads[ancestor][view] = save_head(directory / ancestor / view, head)
            np.savez(directory / ancestor / (view + "_SOURCE_CV.npz"),
                     predictions=validation["predictions"], labels=labels,
                     source_ids_for_grouping_only=data["source_ids"])
            reports[ancestor][view] = {key: value for key, value in validation.items()
                                      if key not in {"predictions", "actions", "fold_fixed_actions"}}
            reports[ancestor][view].update(
                out_of_fold_table_CE=_ce_from_source_moments(source_moments),
                out_of_fold_conditional_fixed_CE=_ce_from_source_moments(_risk(fold_fixed).mean(axis=(1, 2))),
                out_of_fold_source_moments=source_moments.tolist(),
                out_of_fold_selected_failure_count=int(_choose(data["arrays"][FAILURE], validation["actions"].reshape(shape)).sum()),
                out_of_fold_selected_request_count=int(predicted.size),
                interpretation="source-held-out_regression_diagnostic;_not_one_deployed_policy")
    _write(directory / "SOURCE_CV.json", reports)
    return {"heads": heads, "conditional_fixed_suffix": fixed, "source_cv_file": "SOURCE_CV.json",
            "primary_return": PRIMARY, "target": "mean_future_exp_minus2_complete_invocation_return"}


def select_global_static(rows, plan):
    choices, statistics = {}, {}
    count = len(static_schedules())
    for ancestor, _ in plan.ancestors:
        selected = [r for r in rows if r["case"]["ancestor"] == ancestor and r["case"]["phase"] == "TRAIN_STATIC"]
        cells, values = set(), np.empty((plan.sizes["TRAIN_STATIC"], plan.sizes["static_draw"], count))
        failures = np.empty(values.shape, dtype=np.bool_)
        for row in selected:
            case = row["case"]; key = (case["source_id"], case["prefix_draw"], case["choice"])
            if (key in cells or not 0 <= key[0] < values.shape[0] or not 0 <= key[1] < values.shape[1]
                    or not 0 <= key[2] < count or case["future_draw"] != case["prefix_draw"]):
                raise ValueError("Static selection has duplicate or invalid cells")
            cells.add(key); values[key] = row[PRIMARY]; failures[key] = row["failure"] is not None
        if len(cells) != values.size:
            raise ValueError("Static selection dropped a requested candidate/draw/failure")
        moment = _risk(values).mean(axis=(0, 1))
        choices[ancestor] = int(moment.argmin())
        statistics[ancestor] = {"choice": choices[ancestor], "schedule": static_schedules()[choices[ancestor]],
            "candidate_mean_risk_moments": moment.tolist(), "candidate_CE": (-np.log(moment) / 2.).tolist(),
            "candidate_failure_counts": failures.sum(axis=(0, 1)).tolist(),
            "selected_failure_count": int(failures[:, :, choices[ancestor]].sum()),
            "selected_request_count": int(values.shape[0] * values.shape[1]),
            "selection_rows": len(selected), "failures_retained": sum(r["failure"] is not None for r in selected)}
    return {"choices": choices, "statistics": statistics, "calibration_accessed": False}


def _global_arrays(rows, plan, ancestor, phase):
    shape = (plan.sizes["CAL"], plan.sizes["prefix"], plan.sizes["future"])
    arrays = {key: np.empty(shape, dtype=np.float64) for key in RETURNS + COMPONENTS}
    arrays[FAILURE] = np.empty(shape, dtype=np.bool_)
    cells = set()
    for row in rows:
        case = row["case"]
        if case["phase"] != phase or case["ancestor"] != ancestor:
            continue
        key = (case["source_id"], case["prefix_draw"], case["future_draw"])
        if key in cells or any(not 0 <= index < bound for index, bound in zip(key, shape)):
            raise ValueError("Global CAL control has duplicate or invalid cells")
        cells.add(key)
        for metric, values in arrays.items():
            values[key] = row["failure"] is not None if metric == FAILURE else row[metric]
    if len(cells) != math.prod(shape):
        raise ValueError("Global CAL control lost a request or failed row")
    return arrays


def _summary(values):
    failures = values[FAILURE]
    if failures.shape != values[PRIMARY].shape or failures.dtype != np.bool_:
        raise ValueError("Policy failure mass must follow the same complete selector population")
    result = {"CE": {}, "means": {}, "source_primary_moments": _risk(values[PRIMARY]).mean(axis=(1, 2)).tolist(),
              "selected_failure_count": int(failures.sum()), "selected_request_count": int(failures.size),
              "selected_failure_rate": float(failures.mean())}
    for metric in RETURNS:
        result["CE"][metric] = _ce_from_source_moments(_risk(values[metric]).mean(axis=(1, 2)))
        result["means"][metric] = float(values[metric].mean())
    result["means"].update({key: float(values[key].mean()) for key in COMPONENTS})
    return result


def analyze_calibration(rows, features, plan, frozen, predictor_directory, *, bootstrap=2000):
    if type(bootstrap) is not int or bootstrap < 1:
        raise ValueError("A positive frozen bootstrap population is required")
    rng = np.random.default_rng(9700300)
    indices = rng.integers(0, plan.sizes["CAL"], size=(bootstrap, plan.sizes["CAL"]))
    models = {}
    for ancestor, _ in plan.ancestors:
        data = branch_arrays(rows, features, plan, ancestor, role="CAL")
        arrays = data["arrays"]; shape = arrays[PRIMARY].shape[:2]
        policies = {"STOP0": _global_arrays(rows, plan, ancestor, "CAL_STOP0"),
                    "global_strong_fixed": _global_arrays(rows, plan, ancestor, "CAL_STRONG_FIXED")}
        selectors = {"conditional_fixed": np.full(shape, frozen["predictors"]["conditional_fixed_suffix"][ancestor], dtype=np.int64)}
        selectors.update({"conditional_suffix_" + str(a): np.full(shape, a, dtype=np.int64) for a in range(5)})
        predictions = {}
        if data["public_complete"]:
            for view in VIEWS:
                receipt = frozen["predictors"]["heads"][ancestor][view]
                head = load_head(Path(predictor_directory) / ancestor / view, receipt)
                predicted = head.predict(data["features"][view])
                selectors[view] = predicted.argmin(axis=1).reshape(shape)
                predictions[view] = {"negative_values": int((predicted < 0).sum()),
                                     "minimum": float(predicted.min()), "maximum": float(predicted.max()),
                                     "choices_by_source_prefix": selectors[view].tolist(),
                                     "private_return_passed_to_predict": False}
        # This target-aware cross-future diagnostic is kept out of public heads.
        half = plan.sizes["future"] // 2
        risk = _risk(arrays[PRIMARY])
        private = np.empty(arrays[PRIMARY].shape[:-1], dtype=np.int64)
        private[:, :, :half] = risk[:, :, half:].mean(axis=2).argmin(axis=2)[:, :, None]
        private[:, :, half:] = risk[:, :, :half].mean(axis=2).argmin(axis=2)[:, :, None]
        selectors["private_cross_future_diagnostic"] = private
        for name, actions in selectors.items():
            policies[name] = {metric: _choose(values, actions) for metric, values in arrays.items()}
        summaries = {name: _summary(values) for name, values in policies.items()}
        pairs = [("global_strong_fixed", "STOP0"), ("conditional_fixed", "global_strong_fixed")]
        if data["public_complete"]:
            pairs.extend((a, b) for a, b in (("innovation", "input_history"),
                ("innovation", "conditional_fixed"), ("input_history", "conditional_fixed"),
                ("innovation", "global_strong_fixed"), ("innovation", "STOP0"),
                ("input_history", "global_strong_fixed"), ("input_history", "STOP0")))
        contrasts = {}
        for left, right in pairs:
            lm = np.asarray(summaries[left]["source_primary_moments"])
            rm = np.asarray(summaries[right]["source_primary_moments"])
            differences = -.5 * np.log(lm[indices].mean(axis=1)) + .5 * np.log(rm[indices].mean(axis=1))
            contrasts[left + "_minus_" + right] = {
                "CE_difference": _ce_from_source_moments(lm) - _ce_from_source_moments(rm),
                "nominal_source_bootstrap_CI95": np.quantile(differences, [.025, .975]).tolist()}
        models[ancestor] = {"policies": summaries, "contrasts": contrasts, "public_predictions": predictions,
            "public_selection_available": data["public_complete"],
            "conditional_failures_retained": data["late_and_early_failures_retained"],
            "global_fixed_schedule": static_schedules()[frozen["global_static"]["choices"][ancestor]],
            "unavailable_reason": None if data["public_complete"] else "a_prefix_state_was_not_observed;_no_sibling_imputation_or_success_subset"}
    return {"schema": "hepta.sampled-innovation.headroom-analysis.v3", "models": models,
        "primary_return": PRIMARY, "bootstrap_replicates": bootstrap, "bootstrap_seed": 9700300,
        "paired_source_indices_shared_across_models": True, "scope": "publicly_predictable_branch_headroom_with_actual_global_controls",
        "deployed_public_query_cost_included": False, "nominal_source_CI_only": True,
        "physical_cross_request_independence_certified": False, "semantic_qualification": False,
        "private_cross_future_is_deployable_or_proven_upper_bound": False}
