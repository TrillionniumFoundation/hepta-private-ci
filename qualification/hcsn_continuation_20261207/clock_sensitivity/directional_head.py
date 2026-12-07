"""Matched readout fitting with a task-retention gate for mesh regularization."""
import numpy as np

from study_profiles import DIRECTIONAL, RIDGES


def predict(feature, weights, center, scale):
    return ((np.asarray(feature, dtype=np.float64)-center)/scale) @ weights[:-1] + weights[-1]


def fit(train, target, validation, validation_target):
    if train.shape != (6, 256, 24) or validation.shape != (6, 128, 24):
        raise ValueError("predeclared training/validation views required")
    if target.shape != (6, 256) or validation_target.shape != (6, 128):
        raise ValueError("matching task targets required")
    if any(not np.isfinite(v).all() for v in (train, target, validation, validation_target)):
        raise ValueError("finite task features and labels required")
    x, y = train.reshape(-1, 24), target.reshape(-1)
    center, scale = x.mean(0), x.std(0)
    scale = np.where(scale == 0, 1., scale)
    z = (train-center)/scale
    design = np.column_stack((z.reshape(-1, 24), np.ones(len(y))))
    # Paired copies of the same latent examples; no nuisance view is a new label.
    delta = np.concatenate((z[0]-z[4], z[4]-z[5]), axis=0)
    mesh = np.column_stack((delta, np.zeros(len(delta))))
    penalty = np.diag(np.r_[np.ones(24), 0.])
    zero = np.mean(validation_target**2, axis=1)
    records, weights, predictions = [], [], []
    for lam in RIDGES:
        for gamma in DIRECTIONAL:
            augmented = np.vstack((design / np.sqrt(len(y)), np.sqrt(lam)*penalty,
                                   np.sqrt(gamma/len(mesh))*mesh))
            rhs = np.r_[y/np.sqrt(len(y)), np.zeros(25 + len(mesh))]
            w = np.linalg.lstsq(augmented, rhs, rcond=None)[0]
            pv = predict(validation, w, center, scale)
            pt = predict(train, w, center, scale)
            mse = np.mean((pv-validation_target)**2, axis=1)
            clock = max(np.mean((pv[0]-pv[4])**2), np.mean((pv[4]-pv[5])**2))
            records.append({"lambda": lam, "gamma": gamma, "validation_mse": mse.tolist(),
                            "validation_nmse": (mse/zero).tolist(), "worst_nmse": float(max(mse/zero)),
                            "validation_clock_mse": float(clock), "training_mse": float(np.mean((pt-target)**2)),
                            "raw_weight_norm": float(np.linalg.norm(w[:-1]/scale))})
            weights.append(w)
            predictions.append(pv)
    ordinary = [i for i, r in enumerate(records) if r["gamma"] == 0]
    reference = min(ordinary, key=lambda i: (records[i]["worst_nmse"], records[i]["lambda"]))
    reference_mse = np.asarray(records[reference]["validation_mse"])
    admitted = [i for i, r in enumerate(records)
                if np.all(np.asarray(r["validation_mse"]) <= 1.05*reference_mse + 1e-10)]
    stable = min(admitted, key=lambda i: (records[i]["validation_clock_mse"], records[i]["worst_nmse"],
                                        records[i]["gamma"], records[i]["lambda"]))
    return {"center": center, "scale": scale, "grid_weights": np.asarray(weights),
            "grid_validation_predictions": np.asarray(predictions), "grid": records,
            "ordinary_index": reference, "stable_index": stable, "admitted_indices": admitted,
            "design_singular_values": np.linalg.svd(design, compute_uv=False).tolist(),
            "training_mesh_singular_values": np.linalg.svd(mesh[:, :-1], compute_uv=False).tolist()}
