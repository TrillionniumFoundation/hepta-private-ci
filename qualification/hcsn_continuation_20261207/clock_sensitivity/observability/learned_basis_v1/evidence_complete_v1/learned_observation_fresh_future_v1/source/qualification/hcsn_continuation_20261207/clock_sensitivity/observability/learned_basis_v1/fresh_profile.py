"""Fixed fresh input fork and score gates; all arrays are created only on request."""
import hashlib

import numpy as np

SUFFIX_SEEDS = {930823: 940901, 930827: 940903}
TRAIN_END = 104
FUTURE_END = 168
RUN_NAMESPACE = "hepta.pca-observer-fresh-continuation.v1"


def fresh_stream(train, original_seed, stream_type):
    if train.frames != TRAIN_END or len(train.members) != 4 or original_seed not in SUFFIX_SEEDS:
        raise ValueError("fixed_fresh_continuation_roster")
    prefix = train.raw()
    raw = np.zeros((4, FUTURE_END, 5), dtype=np.float64)
    raw[:, :TRAIN_END] = prefix
    rng = np.random.default_rng(SUFFIX_SEEDS[original_seed])
    for block in range((FUTURE_END - TRAIN_END) // 8):
        for member in range(4):
            channel = 2 * int(rng.integers(0, 2))
            value = float(rng.uniform(-1, 1))
            start = TRAIN_END + 8 * block
            raw[member, start:start + 3, channel] = value
            raw[member, start:start + 3, channel + 1] = 1.
    if raw[:, :TRAIN_END].tobytes() != prefix.tobytes():
        raise ValueError("retained_prefix_bytes_changed")
    stream = stream_type.from_array(train.episode, train.members, raw)
    if stream.prefix(TRAIN_END) != train.prefix(TRAIN_END):
        raise ValueError("retained_episode_history_changed")
    return stream


def history_negatives(backend, stream, checkpoint, period_ns, stream_type):
    raw = stream.raw().copy()
    raw[0, 0, 0] = .125 if raw[0, 0, 0] != .125 else .25
    altered = stream_type.from_array(stream.episode, stream.members, raw)
    different = hashlib.sha256(b"explicit-invalid-episode" + bytes.fromhex(stream.episode)).hexdigest()
    other = stream_type.from_array(different, stream.members, stream.raw())
    start, end = TRAIN_END * period_ns, FUTURE_END * period_ns
    cases = (("changed_consumed_prefix", altered, start, "consumed_event_history_changed"),
             ("changed_episode", other, start, "history_episode_or_schema_changed"),
             ("shifted_start_clock", stream, start + period_ns, "history_start_clock"))
    rows = []
    before = sum(e.kernel_calls for e in backend.backend.engines)
    for name, value, begin, expected_error in cases:
        try:
            backend.history.admit(checkpoint, value, begin, end)
        except ValueError as error:
            if str(error) != expected_error:
                raise
            rows.append({"case": name, "error": str(error), "new_kernel_calls": 0})
        else:
            raise AssertionError("invalid_continuation_was_admitted:" + name)
    if sum(e.kernel_calls for e in backend.backend.engines) != before:
        raise AssertionError("history_negative_executed_dynamics")
    return rows


def compare(arrays, labels, roster, score):
    rows = []
    for seed, model, output_scale in roster:
        prefix = f"{seed}__{model}"
        scores = {}
        for arm in ("legacy", "fixed", "pca", "frozen"):
            prediction = np.asarray([arrays[prefix + f"__{dt}__" + arm + "_prediction"]
                                     for dt in ("0.025", "0.0125")])
            scores[arm] = score(prediction, labels[f"{seed}__target_10"], output_scale)
        pca = np.asarray(scores["pca"]["family_mse"])
        ratio = {arm: pca / np.maximum(scores[arm]["family_mse"], 1e-300)
                 for arm in ("legacy", "fixed", "frozen")}
        stable = max(scores["pca"]["mesh_nmse"]) <= 1e-4
        gate = bool(stable and all(np.all(ratio[arm] <= .9) for arm in ("legacy", "fixed")))
        rows.append({"seed": seed, "model": model, "scores": scores,
                     "pca_to_reference_family_mse_ratio": {k: v.tolist() for k, v in ratio.items()},
                     "pca_representation_gate": gate, "mesh_gate": bool(stable),
                     "old_capability_retention": "NOT_ASSESSED"})
    for row in rows:
        if row["model"].endswith("__hcsn"):
            other = next(r for r in rows if r["seed"] == row["seed"] and
                         r["model"] == row["model"].replace("__hcsn", "__ordinary_linear"))
            ratio = np.asarray(row["scores"]["pca"]["family_nmse"]) / np.maximum(
                other["scores"]["pca"]["family_nmse"], 1e-300)
            row["pca_h_to_pca_ordinary_nmse_ratio"] = ratio.tolist()
            row["matched_backend_accuracy_gate"] = bool(row["mesh_gate"] and np.all(ratio <= .9))
    return rows
