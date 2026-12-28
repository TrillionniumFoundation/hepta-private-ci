"""Fixed readout targets and protected input geometry."""

import numpy as np

from .support import pinv


def prepare(inputs, labels, protected, readout, mode, protocol, ledger):
    classes, _ = readout.shape
    if labels.ndim != 1 or not np.issubdtype(labels.dtype, np.integer) or labels.size != inputs.shape[1]:
        raise ValueError("one integer label per input is required")
    if np.any(labels < 0) or np.any(labels >= classes) or classes < 2:
        raise ValueError("label range or class count is invalid")
    one_hot = np.eye(classes)[:, labels]
    threshold = protocol["algorithm"]["svd_relative_rank_threshold"]
    with ledger.measure("readout_svd_and_direction"):
        ledger.count("readout_svd_calls")
        readout_inverse, readout_info = pinv(readout, threshold)
        gram = readout @ readout.T / 400
        row_norm_error = float(np.max(np.abs(np.diag(gram) - 1)))
        differences = np.diag(gram)[None, :] - gram
        minimum_gap = float(differences[~np.eye(classes, dtype=bool)].min())
        if mode == "orthogonal_pseudoinverse":
            if readout_info["rank"] != classes:
                raise ValueError("pseudoinverse mode requires full row rank")
            direction = readout_inverse @ one_hot
        elif mode == "equal_norm_rows":
            if row_norm_error > 1e-12 or minimum_gap <= 0:
                raise ValueError("equal-norm mode requires distinct norm-20 readout rows")
            direction = readout.T @ one_hot / 400
        else:
            raise ValueError("unknown target mode")
        logit_direction = readout @ direction
        label_gaps = logit_direction[labels, np.arange(labels.size)][None, :] - logit_direction
        minimum_label_gap = float(label_gaps[~one_hot.astype(bool)].min())
        if minimum_label_gap <= 0:
            raise ValueError("target direction does not improve every correct-label margin")
        readout_info.update({"mode": mode, "full_row_rank": readout_info["rank"] == classes,
                             "norm20_squared_relative_error": row_norm_error,
                             "minimum_all_class_margin_factor": minimum_gap,
                             "minimum_label_margin_factor": minimum_label_gap})
    with ledger.measure("input_projection"):
        ledger.count("input_projection_calls")
        orthogonality = np.linalg.norm(protected.T @ protected - np.eye(protected.shape[1]))
        if orthogonality > 1e-12:
            raise ValueError("protected columns must be orthonormal")
        projection = np.eye(inputs.shape[0]) - protected @ protected.T
        projected = projection @ inputs
    with ledger.measure("input_svd"):
        ledger.count("input_svd_calls")
        inverse, input_info = pinv(projected, threshold)
        row_projection = inverse @ projected
        input_info.update({"full_column_rank": input_info["rank"] == inputs.shape[1],
                           "protected_rank": protected.shape[1],
                           "orthogonality_residual": float(orthogonality)})
    arrays = {"readout_pseudoinverse": readout_inverse, "raw_direction": direction,
              "readout_row_norms": np.linalg.norm(readout, axis=1),
              "readout_pairwise_margin_factors": differences,
              "logit_direction": logit_direction, "input_projection": projection,
              "projected_inputs": projected, "projected_input_pseudoinverse": inverse,
              "input_row_projection": row_projection}
    return arrays, {"readout": readout_info, "inputs": input_info}
