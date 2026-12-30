"""Fixed representation diagnostics and five source-preserving interface controls.

This module has no top-level data/model computation. It receives frozen weights
and cached genuine A/C outputs; it never changes model parameters.
"""
from fractions import Fraction
import hashlib
import math


TOL = 2.0 ** -40
METHODS = ["original_cached", "zero_output", "original_kernel_interface", "zero_kernel_interface", "identity_source"]


def require(value, message):
    if not value:
        raise ValueError(message)


def raw(torch, value):
    return value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()


def projection(torch, weight, n, counts):
    require(weight.shape == (32, 64) and 1 <= n <= 64, "one fixed frame prefix")
    counts["frame_projection_SVDs"] += 1
    require(counts["frame_projection_SVDs"] <= 256, "fixed frame SVD cap")
    matrix = weight[:, :n]
    _, singular, vh = torch.linalg.svd(matrix, full_matrices=False)
    threshold = max(matrix.shape) * torch.finfo(torch.float64).eps * float(singular[0])
    if threshold:
        require(not bool(((singular >= threshold / 16) & (singular <= threshold * 16)).any()),
                "ambiguous numerical input-projection rank")
    rank = int((singular > threshold).sum())
    basis = vh[:rank]
    p = basis.T @ basis
    q = torch.eye(n, dtype=torch.float64) - p
    norm = lambda value: float(torch.linalg.matrix_norm(value, ord=float("inf")))
    residuals = {"symmetry_inf": norm(p - p.T), "idempotence_inf": norm(p @ p - p),
                 "normalized_kernel_inf": norm(matrix @ q) / max(1., norm(matrix))}
    require(max(residuals.values()) <= TOL, "fixed projection residual qualification")
    return p, {"valid_frame_samples": n, "rank": rank, "nullity": n - rank,
               "rank_threshold": threshold, "singular_values": [float(v) for v in singular], **residuals}


def interface_outputs(torch, weight, source, original, lengths, counts, guard):
    require(source.shape == original.shape == (64, 4096) and lengths.shape == (64,), "fixed original 64 rows")
    cache, declarations = {}, []
    repaired, null_source = torch.zeros_like(source), torch.zeros_like(source)
    for row, count in enumerate(lengths.tolist()):
        guard()
        for start in range(0, count, 64):
            n = min(64, count - start)
            if n not in cache:
                cache[n], declaration = projection(torch, weight, n, counts)
                declarations.append(declaration)
            p = cache[n]
            x = source[row, start:start + n]
            r = original[row, start:start + n]
            qx = x - p @ x
            repaired[row, start:start + n] = p @ r + qx
            null_source[row, start:start + n] = qx
    unclipped_repaired, unclipped_null = repaired.clone(), null_source.clone()
    repaired.clamp_(-1., 1.)
    null_source.clamp_(-1., 1.)
    outputs = [original, torch.zeros_like(source), repaired, null_source, source.clone()]
    return dict(zip(METHODS, outputs)), {
        "projections": sorted(declarations, key=lambda row: row["valid_frame_samples"]),
        "repaired_clipped_coordinates": int((unclipped_repaired != repaired).sum()),
        "null_source_clipped_coordinates": int((unclipped_null != null_source).sum()),
        "padding_excluded_from_every_projection": True,
        "repair_formula": "P_n r + (I-P_n) source, then clip[-1,1]",
    }


def terminal(torch, reconstruction, target, lengths, counts):
    require(reconstruction.shape == target.shape == (64, 4096)
            and reconstruction.dtype == target.dtype == torch.float64
            and bool(torch.isfinite(reconstruction).all()) and bool((reconstruction.abs() <= 1).all()),
            "bounded actual reconstruction")
    ys, losses = [], []
    for start in range(0, 64, 8):
        counts["terminal_batches"] += 1
        require(counts["terminal_batches"] <= 160, "twenty fixed controls in original eight-row batches")
        value, truth, length = reconstruction[start:start + 8], target[start:start + 8], lengths[start:start + 8]
        mask = torch.arange(4096)[None, :] < length[:, None]
        mse = ((value - truth).square() * mask).sum(1) / length
        y = -.25 - .5 * mse
        require(bool(torch.isfinite(y).all()) and bool(((y >= -2.25) & (y <= -.25)).all()), "terminal support")
        ys.append(y)
        losses.append(mse)
    return torch.cat(ys), torch.cat(losses)


def energy_decomposition(torch, source, original, lengths, original_loss):
    mask = torch.arange(4096)[None, :] < lengths[:, None]
    target_energy = (source.square() * mask).sum(1) / lengths
    prediction_energy = (original.square() * mask).sum(1) / lengths
    cross = ((source * original) * mask).sum(1) / lengths
    expanded = target_energy + prediction_energy - 2 * cross
    residual = float((expanded - original_loss).abs().max())
    require(residual <= TOL, "fixed MSE energy decomposition residual")
    energy = float(prediction_energy.mean())
    target = float(target_energy.mean())
    alignment = float(cross.mean())
    return {"mean_target_energy": target, "mean_prediction_energy": energy, "mean_cross_term": alignment,
            "zero_gain_from_energy_minus_twice_cross": energy - 2 * alignment,
            "aggregate_output_target_cosine": None if energy * target == 0 else alignment / math.sqrt(energy * target),
            "max_abs_MSE_identity_residual": residual,
            "target_energy_by_row": target_energy.tolist(), "prediction_energy_by_row": prediction_energy.tolist(),
            "cross_by_row": cross.tolist()}


def representation_statistics(torch, h, context_head, weight, counts):
    require(h.shape == (64, 64) and bool(torch.isfinite(h).all()), "actual A/C hidden representation")
    centered = h - h.mean(0, keepdim=True)
    counts["hidden_SVDs"] += 1
    singular = torch.linalg.svdvals(centered)
    threshold = 64 * torch.finfo(torch.float64).eps * float(singular[0])
    norm = float(torch.linalg.vector_norm(h))
    result = {"hidden_raw_sha256": hashlib.sha256(raw(torch, h)).hexdigest(),
              "centered_singular_values": singular.tolist(), "diagnostic_rank_threshold": threshold,
              "diagnostic_centered_rank": int((singular > threshold).sum()),
              "centered_to_total_norm": None if norm == 0 else float(torch.linalg.vector_norm(centered)) / norm,
              "distinct_hidden_rows_by_bits": len({raw(torch, row) for row in h}),
              "diagnostic_rank_does_not_select_candidates": True}
    if context_head is not None:
        require(context_head.shape == (32, 2048), "original ordered context head")
        matrix = torch.einsum("otd,ds->ots", context_head.reshape(32, 64, 32), weight).reshape(32, 4096)
        counts["context_SVDs"] += 1
        values = torch.linalg.svdvals(matrix)
        threshold = 4096 * torch.finfo(torch.float64).eps * float(values[0])
        result["context_full_length_diagnostic"] = {
            "matrix_shape": [32, 4096], "matrix_sha256": hashlib.sha256(raw(torch, matrix)).hexdigest(),
            "singular_values": values.tolist(), "diagnostic_rank_threshold": threshold,
            "diagnostic_rank": int((values > threshold).sum()), "real_rank_upper_bound": 32,
            "real_kernel_dimension_lower_bound": 4064,
            "scope": "rounded composite linear matrix at length4096; not a floating rank proof"}
    return result


def exact_kernel_certificate(torch, weight, bias, counts, guard):
    """A rational kernel vector of the actual dyadic 32x64 W; no data fitting."""
    require(weight.shape == (32, 64) and bias.shape == (32,), "fixed actual projection")
    counts["exact_kernel_certificates"] += 1
    source = [[Fraction.from_float(float(value)) for value in row[:33]] for row in weight.tolist()]
    a = [row.copy() for row in source]
    pivots, row_index, operations = [], 0, 0
    for col in range(33):
        guard()
        selected = next((i for i in range(row_index, 32) if a[i][col]), None)
        if selected is None:
            continue
        a[row_index], a[selected] = a[selected], a[row_index]
        pivot = a[row_index][col]
        for i in range(row_index + 1, 32):
            if not a[i][col]:
                continue
            ratio = a[i][col] / pivot
            for j in range(col + 1, 33):
                a[i][j] -= ratio * a[row_index][j]
                operations += 1
                require(operations <= 100000 and max(a[i][j].numerator.bit_length(), a[i][j].denominator.bit_length()) <= 16384,
                        "bounded rational elimination")
            a[i][col] = Fraction(0)
        pivots.append(col)
        row_index += 1
        if row_index == 32:
            break
    free = next(col for col in range(33) if col not in pivots)
    vector = [Fraction(0)] * 33
    vector[free] = Fraction(1)
    for i, col in reversed(list(enumerate(pivots))):
        vector[col] = -sum((a[i][j] * vector[j] for j in range(col + 1, 33)), Fraction(0)) / a[i][col]
        require(max(vector[col].numerator.bit_length(), vector[col].denominator.bit_length()) <= 16384,
                "bounded rational back substitution")
    scale = 4 * max(map(abs, vector))
    vector = [value / scale for value in vector]
    residual = [sum((w * v for w, v in zip(row, vector)), Fraction(0)) for row in source]
    require(all(value == 0 for value in residual) and max(map(abs, vector)) == Fraction(1, 4),
            "exact nonzero rational kernel and input bound")
    vector += [Fraction(0)] * 31
    mse_lower = sum((value * value for value in vector), Fraction(0)) / 64
    approximate = torch.tensor([float(value) for value in vector], dtype=torch.float64)
    counts["floating_pair_projection_calls"] += 1
    pair = torch.nn.functional.linear(torch.stack((approximate, -approximate)), weight, bias)
    certificate = {"weight_sha256": hashlib.sha256(raw(torch, weight)).hexdigest(),
                   "vector": vector, "exact_rows_zero": 32, "rank_of_first_33_columns": len(pivots),
                   "free_column": free, "rational_elimination_updates": operations,
                   "source_length": 64, "average_pair_MSE_lower_bound": mse_lower,
                   "maximum_abs_coordinate": Fraction(1, 4),
                   "mathematical_domain": "exact real arithmetic on dyadic checkpoint weights and rational source samples",
                   "floating_pair_projection_equal_bits": raw(torch, pair[0]) == raw(torch, pair[1]),
                   "floating_pair_projection_max_abs_difference": float((pair[0] - pair[1]).abs().max()),
                   "rounded_vector_sha256": hashlib.sha256(raw(torch, approximate)).hexdigest(),
                   "rounded_vector_is_selected_original_dataset_sample": False,
                   "PCM_grid_membership_checked": False,
                   "complete_Predictor_called_for_constructed_pair": False}
    public = {key: value for key, value in certificate.items() if key != "vector"}
    return certificate, public
