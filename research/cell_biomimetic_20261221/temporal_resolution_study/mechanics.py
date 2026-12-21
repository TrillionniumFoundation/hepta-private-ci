"""Host-only linear state and exact-integer reference mechanics."""

import math

import numpy as np


def schedule(cfg, grid, bins):
    patterns = cfg["grids"][grid]
    return [(i, tick) for i in range(bins) for tick in patterns[i % len(patterns)]]


def coefficients(cfg, arm, tick):
    delta = tick / cfg["ticks_per_unit_time"]
    if arm == "diag8_shared_input":
        lam = np.array(cfg["diag8_lambda_q8"], dtype=float) / 256
        q = 1 / (1 + delta * lam)
        return np.diag(q), delta * q / math.sqrt(8)
    matrix, drive = np.zeros((8, 8)), np.zeros(8)
    for j, (lcode, ocode) in enumerate(zip(cfg["lambda_q8"], cfg["omega_q8"])):
        a, b = 1 + delta * lcode / 256, delta * ocode / 256
        q0, qr = 1 / a, 1 / math.hypot(a, b)
        mr = np.array([[a, -b], [b, a]]) / (a * a + b * b)
        g0, gr = np.array([delta * q0 / 2, 0.0]), delta * mr[:, 0] / 2
        if arm == "diag_be":
            m, g = q0 * np.eye(2), g0
        elif arm == "rot_be":
            m, g = mr, gr
        elif arm == "rot_shared_input":
            m, g = mr, g0
        elif arm == "diag_q_shared_input":
            m, g = qr * np.eye(2), g0
        elif arm == "diag_q_rot_input":
            m, g = qr * np.eye(2), gr
        elif arm == "rot_q0_shared_input":
            m, g = q0 * mr / qr, g0
        else:
            raise ValueError(arm)
        ix = slice(2 * j, 2 * j + 2)
        matrix[ix, ix], drive[ix] = m, g
    return matrix, drive


def history_matrix(arm, bins):
    matrix = np.zeros((8, bins))
    recent = 8 if arm == "history8" else 7
    for k in range(min(bins, recent)):
        matrix[k, bins - 1 - k] = 1
    if arm == "history7_first":
        matrix[7, 0] = 1
    return matrix


def response_matrix(cfg, arm, grid, bins):
    """Assemble K in h(T)=K u without simulating a batch of input examples."""
    if arm.startswith("history"):
        return history_matrix(arm, bins)
    result = np.zeros((8, bins))
    for i, tick in schedule(cfg, grid, bins):
        matrix, drive = coefficients(cfg, arm, tick)
        result = matrix @ result
        result[:, i] += drive
    return result


def features(cfg, inputs, arm, grid, rounded=False):
    if arm.startswith("history"):
        return inputs @ history_matrix(arm, inputs.shape[1]).T
    state = np.zeros((len(inputs), 8))
    scale = cfg["state_scale"]
    for i, tick in schedule(cfg, grid, inputs.shape[1]):
        matrix, drive = coefficients(cfg, arm, tick)
        state = state @ matrix.T + inputs[:, i, None] * drive
        if rounded:
            state = np.floor(state * scale + 0.5) / scale
    return state


def target_weights(cfg, bins):
    """Exact continuous held-input filters, a fixed lag and first-event recall."""
    delta = cfg["event_interval_ticks"] / cfg["ticks_per_unit_time"]
    lag = bins - 1 - np.arange(bins)
    weights = np.zeros((4, bins))
    for row, key in enumerate(("target_lowpass", "target_oscillator")):
        p = cfg[key]
        generator = complex(-p["lambda"], p["omega"])
        gain = p["drive_gain"] * np.expm1(generator * delta) / generator
        weights[row] = (gain * np.exp(generator * delta * lag)).real
    weights[2, bins - 5] = 1
    weights[3, 0] = 1
    return weights


def input_variance(cfg):
    radius = cfg["input_code_max"]
    assert cfg["input_code_min"] == -radius
    return radius * (radius + 1) / (3 * cfg["input_scale"] ** 2)


def rounding_bound(cfg, grid, bins):
    """Ideal exact-coefficient Q24 Euclidean state bound, not an FP proof."""
    error = 0.0
    eta = math.sqrt(cfg["state_width"]) / (2 * cfg["state_scale"])
    lam_min = min(cfg["lambda_q8"] + cfg["diag8_lambda_q8"]) / 256
    for _, tick in schedule(cfg, grid, bins):
        qbar = 1 / (1 + lam_min * tick / cfg["ticks_per_unit_time"])
        error = qbar * error + eta
    return error


def population_diagnostics(cfg, matrix, targets):
    """Noiseless real-valued information diagnostic, not a fitted test model."""
    left, singular, right = np.linalg.svd(matrix, full_matrices=False)
    rank = int(np.sum(singular > singular[0] * cfg["population_projection_rcond"]))
    projected = (targets @ right[:rank].T) @ right[:rank]
    residual = np.sum((targets - projected) ** 2, axis=1) / np.sum(targets ** 2, axis=1)
    oracle = (left[:, :rank] / singular[:rank]) @ (right[:rank] @ targets.T)
    return {
        "rank_rcond": rank,
        "singular_values": singular.tolist(),
        "full_rank_condition": float(singular[0] / singular[-1]) if rank == 8 else None,
        "population_projection_nmse_rcond": residual.tolist(),
        "projection_readout_norm": np.linalg.norm(oracle, axis=0).tolist(),
    }


def conditional_observability(cfg):
    """C=(1,0) on one block, known inputs subtracted, common physical horizon."""
    result = []
    bins = round(cfg["train_horizon"] * cfg["ticks_per_unit_time"] / cfg["event_interval_ticks"])
    for arm in cfg["arms"]:
        if arm.startswith("history") or arm == "diag8_shared_input":
            continue
        for grid in cfg["grids"]:
            for block in range(4):
                product, rows = np.eye(2), [np.array([1.0, 0.0])]
                steps = schedule(cfg, grid, bins)
                ix = slice(block * 2, block * 2 + 2)
                for step, (event, tick) in enumerate(steps):
                    matrix = coefficients(cfg, arm, tick)[0][ix, ix]
                    product = matrix @ product
                    if step == len(steps) - 1 or steps[step + 1][0] != event:
                        rows.append(product[0])
                singular = np.linalg.svd(np.stack(rows), compute_uv=False)
                result.append({
                    "arm": arm, "grid": grid, "block": block,
                    "observation_times": [k / 2 for k in range(bins + 1)],
                    "known_input_subtraction_required": True,
                    "singular_values": singular.tolist(),
                    "condition": float(singular[0] / singular[1]) if singular[1] > 1e-15 else None,
                })
    return result


def exact_integer_step(cfg, state, tick, input_code, rotating):
    """Arbitrary precision Python integers; mirrors the documented BE ABI."""
    result = []
    for j, (x, y) in enumerate(state):
        lcode = cfg["lambda_q8"][j]
        ocode = cfg["omega_q8"][j] if rotating else 0
        a, b = 65536 + lcode * tick, ocode * tick
        den = a * a + b * b
        rx, ry = x + 16 * tick * int(input_code), y
        nx, ny = 65536 * (a * rx - b * ry), 65536 * (b * rx + a * ry)
        result.append([(nx + den // 2) // den, (ny + den // 2) // den])
    return result


def native_probe(cfg, codes):
    bins = int(cfg["native_probe"]["horizon"] * 2)
    grid = cfg["native_probe"]["grid"]
    result = {"execution": "host exact Python integers only; native has not run", "arms": {}}
    scale = cfg["state_scale"]
    for arm in cfg["native_probe"]["arms"]:
        state, shadow = [[0, 0] for _ in range(4)], np.zeros(8)
        records, mismatches = [], []
        for index, (i, tick) in enumerate(schedule(cfg, grid, bins)):
            before = state
            state = exact_integer_step(cfg, state, tick, int(codes[i]), arm == "rot_be")
            matrix, drive = coefficients(cfg, arm, tick)
            shadow = np.floor((matrix @ shadow + drive * int(codes[i]) / cfg["input_scale"]) * scale + 0.5) / scale
            shadow_codes = np.rint(shadow * scale).astype(np.int64).reshape(4, 2).tolist()
            if shadow_codes != state:
                mismatches.append({"step": index, "max_lsb": int(np.max(np.abs(np.array(state) - shadow_codes)))})
            records.append({
                "step": index, "event_index": i, "T": tick, "state_in_q24": before,
                "parameters": [[l, o if arm == "rot_be" else 0, int(codes[i]), 0] for l, o in zip(cfg["lambda_q8"], cfg["omega_q8"])],
                "expected_state_out_q24": state,
            })
        result["arms"][arm] = {"steps": records, "float_shadow_discrepancies": mismatches}
    return result
