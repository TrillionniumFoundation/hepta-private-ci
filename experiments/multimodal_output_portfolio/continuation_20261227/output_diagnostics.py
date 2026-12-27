"""Independent descriptive checks of sampled outputs; no fitting or data fetch."""

import numpy as np

ROUTES = ("STOP", "T", "TI", "I", "IT")
STATIC_MACS = np.array((5792, 8992, 13920, 10720, 13920))
DYNAMIC_MACS = np.array((5992, 9292, 14220, 11020, 14220))


def collect(chunks, data, expected_rows=10000):
    """Join every row once; check actual scores/costs; make no subgroup inference."""
    if not chunks:
        raise ValueError("No actual output chunks")
    names = np.asarray(chunks[0]["names"]).tolist()
    if len(set(names)) != len(names):
        raise ValueError("Duplicate strategies")
    if any(np.asarray(chunk["names"]).tolist() != names for chunk in chunks):
        raise ValueError("Strategy identities changed between chunks")
    row_ids = np.concatenate([chunk["id"] for chunk in chunks])
    order = np.argsort(row_ids)
    row_ids = row_ids[order]
    if len(row_ids) != expected_rows or len(np.unique(row_ids)) != expected_rows:
        raise ValueError("Missing or duplicate benchmark row IDs")
    data_order = np.argsort(data["id"])
    if not np.array_equal(row_ids, data["id"][data_order]):
        raise ValueError("Outputs and inputs have different IDs")
    fields = ("token", "image", "macs", "route", "quality", "utility")
    actual = {key: np.concatenate([chunk[key] for chunk in chunks], axis=1)[:, order] for key in fields}
    shape = (len(names), expected_rows)
    if any(actual[key].shape != shape for key in fields if key != "image") or actual["image"].shape != shape + (64,):
        raise ValueError("Actual output tensor shape mismatch")
    if any(not np.isfinite(actual[key]).all() for key in fields):
        raise ValueError("Nonfinite actual output or saved score")
    if not np.isfinite(actual["image"]).all() or ((actual["image"] < 0) | (actual["image"] > 1)).any():
        raise ValueError("Invalid generated pixels")
    if not np.issubdtype(actual["route"].dtype, np.integer) or not np.isin(actual["route"], np.arange(5)).all():
        raise ValueError("Invalid route indices")
    if not np.issubdtype(actual["token"].dtype, np.integer) or not np.isin(actual["token"], np.arange(10)).all():
        raise ValueError("Invalid generated tokens")
    target = data["target"][data_order].astype(np.float64)
    label, sigma = data["label"][data_order], data["noise_sigma"][data_order]
    if (target.shape != (expected_rows, 64) or label.shape != (expected_rows,)
            or sigma.shape != (expected_rows,) or not np.isfinite(target).all()
            or ((target < 0) | (target > 1)).any() or not np.isfinite(sigma).all()
            or not np.issubdtype(label.dtype, np.integer) or not np.isin(label, np.arange(10)).all()):
        raise ValueError("Invalid registered target/label/noise array")
    weight = 1.0 + 3.0 * target
    errors = actual["image"].astype(np.float64) - target[None, :, :]
    mse = ((errors * errors) * weight[None, :, :]).sum(-1) / weight.sum(-1)[None, :]
    correct = actual["token"] == label[None, :]
    quality = correct * (1.0 - mse)
    utility = quality - 5e-6 * actual["macs"]
    quality_error = float(np.max(np.abs(quality - actual["quality"])))
    utility_error = float(np.max(np.abs(utility - actual["utility"])))
    if max(quality_error, utility_error) > 2e-12:
        raise ArithmeticError("Stored sampled quality/net utility does not reproduce")
    for index, name in enumerate(names):
        table = STATIC_MACS if name.startswith("static_") else DYNAMIC_MACS
        if not np.array_equal(actual["macs"][index], table[actual["route"][index]]):
            raise ArithmeticError("Selected-path MAC differs from the declared contract")
    groups = {"all": np.ones(expected_rows, bool)}
    groups.update({"noise_" + str(level): np.isclose(sigma, level, rtol=0, atol=1e-7)
                   for level in (0.05, 0.2, 0.4)})
    groups.update({"label_" + str(digit): label == digit for digit in range(10)})
    if sum(int(groups["noise_" + str(level)].sum()) for level in (0.05, 0.2, 0.4)) != expected_rows:
        raise ValueError("Unexpected registered noise level")
    result = {}
    for index, name in enumerate(names):
        result[name] = {}
        for group, selected in groups.items():
            count = int(selected.sum())
            metrics = {"rows": count}
            if count:
                metrics.update(token_accuracy=float(correct[index, selected].mean()),
                               mean_weighted_pixel_mse_all_outputs=float(mse[index, selected].mean()),
                               mean_joint_quality=float(quality[index, selected].mean()),
                               mean_actual_net=float(utility[index, selected].mean()),
                               mean_selected_linear_macs=float(actual["macs"][index, selected].mean()),
                               route_counts={route: int(np.count_nonzero(actual["route"][index, selected] == k))
                                             for k, route in enumerate(ROUTES)})
            result[name][group] = metrics
    return {"rows": expected_rows, "strategy_names": names, "diagnostics": result,
            "quality_reconstruction_max_error": quality_error,
            "utility_reconstruction_max_error": utility_error,
            "inferential_or_selection_use": False,
            "scope": "Actual sampled paths; complete-law root CE remains a separate primary metric."}
