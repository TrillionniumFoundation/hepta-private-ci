"""Frozen paired-family scoring; all arms remain in the result."""
import numpy as np


def score(prediction, target, scale):
    value = prediction / scale
    truth = target / scale
    error = np.mean((value - truth[None]) ** 2, axis=(1, 2))
    zero = np.mean(truth ** 2, axis=(0, 1))
    family_mse = error.reshape(2, 2, 2).mean(-1)
    return {"per_view_output_mse": error.tolist(), "family_mse": family_mse.tolist(),
            "family_nmse": (family_mse / zero.reshape(2, 2).mean(-1)).tolist(),
            "mesh_nmse": np.mean((value[0] - value[1]) ** 2, axis=(0, 1)).tolist()}


def compare(arrays, labels, model_roster):
    rows = []
    for seed, model, output_scale in model_roster:
        prefix = f"{seed}__{model}"
        target = labels[f"{seed}__target_10"]
        values = {}
        for arm in ("legacy", "fixed", "frozen"):
            prediction = np.asarray([arrays[prefix + f"__{dt}__" + arm + "_prediction"]
                                     for dt in ("0.025", "0.0125")])
            values[arm] = score(prediction, target, output_scale)
        ratio = np.asarray(values["fixed"]["family_mse"]) / np.maximum(values["legacy"]["family_mse"], 1e-300)
        passed = bool(np.all(ratio <= .9) and max(values["fixed"]["mesh_nmse"]) <= 1e-4)
        rows.append({"seed": seed, "model": model, "scores": values,
                     "fixed_to_refitted_legacy_family_mse_ratio": ratio.tolist(),
                     "fixed_state_observation_gate": passed, "original_retention": "NOT_ASSESSED"})
    for row in rows:
        if row["model"].endswith("__hcsn"):
            ordinary = next(v for v in rows if v["seed"] == row["seed"] and
                            v["model"] == row["model"].replace("__hcsn", "__ordinary_linear"))
            row["same_representation_h_to_ordinary_nmse_ratio"] = {
                arm: (np.asarray(row["scores"][arm]["family_nmse"]) /
                      np.asarray(ordinary["scores"][arm]["family_nmse"])).tolist()
                for arm in ("legacy", "fixed", "frozen")}
    return rows
