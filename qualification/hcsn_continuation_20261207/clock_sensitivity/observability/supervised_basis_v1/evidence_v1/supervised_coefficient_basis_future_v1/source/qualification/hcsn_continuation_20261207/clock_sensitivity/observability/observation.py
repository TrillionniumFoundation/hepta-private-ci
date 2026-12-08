"""Target-independent three-observable intervention; native states are never edited."""
import hashlib
import time

import numpy as np

SEEDS = (930823, 930827)
PROJECTION_SEED = 930829
TRAIN_END = 104
FUTURE_END = 168
RIDGE = 1e-4
MESH = 10.


def inputs(original, seed, end):
    if seed not in SEEDS or end not in (TRAIN_END, FUTURE_END):
        raise ValueError("frozen_observation_input_profile")
    raw = np.zeros((4, end, 5), dtype=np.float64)
    raw[:, :40] = original[:, :40]
    rng = np.random.default_rng(seed)
    for block in range((end - 40) // 8):
        for member in range(4):
            channel = 2 * int(rng.integers(0, 2))
            value = float(rng.uniform(-1, 1))
            start = 40 + 8 * block
            raw[member, start:start + 3, channel] = value
            raw[member, start:start + 3, channel + 1] = 1.
    return raw


def fixed_projection():
    began = time.perf_counter()
    source = np.random.default_rng(PROJECTION_SEED).normal(size=(28, 3))
    matrix, upper = np.linalg.qr(source, mode="reduced")
    matrix *= np.where(np.diag(upper) < 0, -1., 1.)
    if abs(matrix.T @ matrix - np.eye(3)).max() > 2e-12:
        raise ArithmeticError("fixed_observer_orthogonality")
    return matrix, time.perf_counter() - began


def aligned(value, backend, factor):
    if backend == "ordinary_linear":
        if value.shape[-1] != 28:
            raise ValueError("ordinary_native_width")
        return value.copy()
    if backend != "hcsn" or value.shape[-1] != 26 + 2 * factor:
        raise ValueError("native_probability_queue_extent")
    age = value[..., 26:].reshape(*value.shape[:-1], 2, factor).sum(-1)
    return np.concatenate((value[..., :26], age), axis=-1)


def snapshot(engine, readout, projection):
    began = time.perf_counter()
    protected = {n: hashlib.sha256(a.tobytes()).hexdigest()
                 for n, a in engine.a.items() if n.startswith(("fast.", "eligibility.", "slow."))}
    tracks = {name: engine.a["fast." + name].copy() for name in engine.meta["tracks"]}
    values = list(tracks.values())
    native = values[0].copy() if len(values) == 1 else values[0] - values[1]
    common = aligned(native, engine.backend, engine.meta["input_factor"])
    feature = engine.model.features
    if engine.backend == "hcsn":
        feature = np.concatenate((feature[:26], np.repeat(feature[26:27], 2, axis=0)))
    old = (common @ feature).reshape(len(common), 24)
    mismatch = float(abs(old - readout["feature"][:, :24]).max())
    if mismatch > 2e-12:
        raise ArithmeticError("legacy_observable_not_nested_in_aligned_state")
    projected = (common @ projection).reshape(len(common), 24)
    slow = engine.a["slow.value"].copy()
    result = {"native_effective": native.reshape(len(common), -1),
              "aligned": np.column_stack((common.reshape(len(common), -1), slow)),
              "legacy": readout["feature"].copy(), "fixed": np.column_stack((projected, slow)),
              "frozen_prediction": readout["prediction"].copy()}
    result.update({"native_" + name: value for name, value in tracks.items()})
    for name, expected in protected.items():
        if hashlib.sha256(engine.a[name].tobytes()).hexdigest() != expected:
            raise ArithmeticError("observer_modified_native_state")
    return result, {"seconds": time.perf_counter() - began, "nested_observable_maximum": mismatch,
                    "exported_array_bytes": sum(a.nbytes for a in result.values()),
                    "native_fast_scalars_per_member_all_tracks": sum(a.shape[1] * a.shape[2] for a in tracks.values()),
                    "native_effective_width": native.shape[1] * native.shape[2],
                    "aligned_width_including_slow": 226, "predictive_width": 26,
                    "fixed_projection_matmul_multiplies_per_member": 8 * 28 * 3,
                    "h_fine_queue_additions_per_member": 16 if engine.backend == "hcsn" and engine.meta["input_factor"] == 2 else 0}
