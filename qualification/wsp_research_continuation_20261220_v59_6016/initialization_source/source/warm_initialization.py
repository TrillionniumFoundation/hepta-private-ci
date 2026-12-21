"""SOURCE_ONLY; no CLI, NumPy import, training, forward, data reader or test."""
def _need(ok, message):
    if not bool(ok):
        raise ValueError(message)

def _add(counts, key, value=1):
    counts[key] = counts.get(key, 0) + int(value)

def _finite64(np, x, shape, label):
    _need(x.dtype == np.dtype("float64") and tuple(x.shape) == tuple(shape),
          label + ": exact dtype/shape")
    _need(bool(np.isfinite(x).all()), label + ": finite")

def apply_saved_standardizer(np, phi, state, *, role, counts):
    """Apply producer-bound train-only statistics without refitting."""
    _need(role in ("training", "heldout"), "fixed application role")
    _need(phi.ndim == 2 and phi.shape[1] == 43 and len(phi) > 0,
          "Credit fixed width")
    _finite64(np, phi, (len(phi), 43), "phi")
    mean, scale = state["mean"], state["scale"]
    _finite64(np, mean, (43,), "mean")
    _finite64(np, scale, (43,), "scale")
    _need(bool((scale > 0).all()), "positive saved scale")
    _add(counts, "bound_standardizer_" + role + "_started")
    normalized = np.ascontiguousarray((phi - mean) / scale, dtype=np.float64)
    _finite64(np, normalized, (len(phi), 43), "normalized")
    _add(counts, "bound_standardizer_" + role + "_completed")
    _add(counts, "bound_standardizer_" + role + "_rows", len(phi))
    return normalized

def written_to_standardized(np, original_layers, state, counts):
    """Real-arithmetic identity; actual F64 mapping differences are retained."""
    _need(len(original_layers) == 2, "Credit two affine layers")
    shapes = (((1, 43), (1,)), ((1, 1), (1,)))
    for (w, b), (ws, bs) in zip(original_layers, shapes):
        _finite64(np, w, ws, "original W")
        _finite64(np, b, bs, "original b")
    mean, scale = state["mean"], state["scale"]
    _finite64(np, mean, (43,), "mean")
    _finite64(np, scale, (43,), "scale")
    _need(bool((scale > 0).all()), "positive saved scale")
    _add(counts, "written_coordinate_mapping_started")
    layers = [(w.copy(order="C"), b.copy(order="C"))
              for w, b in original_layers]
    w_phi, b_phi = original_layers[0]
    layers[0][0][...] = w_phi * scale[None, :]
    _add(counts, "written_coordinate_scale_products", 43)
    _add(counts, "written_coordinate_matvec_started")
    shift = w_phi @ mean
    _add(counts, "written_coordinate_matvec_completed")
    layers[0][1][...] = b_phi + shift
    _add(counts, "written_coordinate_bias_additions")
    for (w, b), (ws, bs) in zip(layers, shapes):
        _finite64(np, w, ws, "mapped W")
        _finite64(np, b, bs, "mapped b")
    for part in (0, 1):
        _need(layers[1][part].tobytes(order="C") ==
              original_layers[1][part].tobytes(order="C"),
              "output layer original bytes")
    _add(counts, "written_coordinate_mapping_completed")
    return layers

