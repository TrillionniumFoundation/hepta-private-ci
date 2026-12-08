"""One fixed three-backend configuration; no adaptive candidate generation."""
import hashlib
import io

import numpy as np

from kinetic_clock import THETA_LIMIT
from kinetic_inputs import MESHS
from kinetic_readout import accept, evaluate, prepare_head, units
from kinetic_state_values import bits_equal, records
from kinetic_trace import compare_slow, new_trial, old_tanh
from step_journal import write_new

ARMS = (("sham", 0.0), ("slower", -THETA_LIMIT), ("faster", THETA_LIMIT))


def memory_trace(feature, original, cost, capture):
    values = []
    try:
        for frame in range(64):
            slow, columns = feature[frame, :, -2:], []
            for sign in (-1.0, 1.0):
                query = np.full(4, sign)
                obs = np.column_stack((slow, slow * query[:, None], query))
                value = ((obs - original["memory.center"]) / original["memory.scale"]) @ original["memory.weights"][:-1] + original["memory.weights"][-1]
                columns.append(value)
                cost["baseline_memory_matmuls"] += 1
            values.append(np.column_stack(columns))
        return np.asarray(values)
    finally:
        capture["baseline_memory_return"] = np.asarray(values)


def head_carrier(path, head, q, record, capture, costs):
    arrays = {**head, "original_output_scale": q}
    capture.update({"head_carrier__" + n: v for n, v in arrays.items()})
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    raw = buffer.getvalue()
    write_new(path / "HEAD.npz", raw, costs["journal"])
    actual = (path / "HEAD.npz").read_bytes()
    costs["journal"]["journal_readback_bytes"] += len(actual)
    costs["journal"]["journal_readback_files"] += 1
    if actual != raw:
        raise OSError("full readout head readback differs")
    return {"path": str(path / "HEAD.npz"), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "arrays": records(arrays, costs["head"]), "head_record": record, "authority": "UNANCHORED"}


def run_point(seed, model_seed, backend, cut, frozen, evidence, root, pins, costs, fd_centers, cold_items):
    model = f"{model_seed}__{backend}"
    label = f"s{seed}-{model}"
    event, target = frozen.events[seed], frozen.arrays[f"{seed}__target_10"]
    old_values, old_memory, old_full = [], [], []
    for dt in MESHS:
        identifier = model + "__" + dt
        if backend == "tanh":
            with evidence.stage(label + "-old-" + dt, {"backend": backend, "old_suffix_only": True}) as (record, capture, path):
                read, values = old_tanh(cut, identifier, event, capture, costs)
                old_values.append(values)
                old_memory.append(read["memory"])
                old_full.append(read["full_feature"])
                record["new_old_prefix_steps"] = 0
        else:
            with evidence.stage(label + "-old-cache-" + dt, {"original_complete_trace": True, "new_forward": 0}) as (record, capture, path):
                values = frozen.old_final[seed][identifier]
                feature = frozen.arrays[f"{seed}__{identifier}__aligned"]
                capture["original_cached_feature"] = feature
                old_values.append(values)
                old_full.append(feature)
                old_memory.append(memory_trace(feature, values, costs["diagnostics"], capture))
    old_feature = np.asarray(old_full)
    q = old_values[0]["head.output_scale"]
    if not bits_equal(q, old_values[1]["head.output_scale"]):
        raise ValueError("original output scale differs across physical meshes")
    with evidence.stage(label + "-old-head", {"fixed_recipe": True, "cache_expected": backend != "tanh"}) as (record, capture, path):
        scale, output = units(old_feature, target, capture, costs["head"])
        cached = None if backend == "tanh" else frozen.old_head(seed, model)
        old_head, old_record = prepare_head(old_feature, target, scale, output, cached, capture, costs["head"])
        record["head"] = old_record
        head_carrier(path, old_head, q, old_record, capture, costs)
    results = {}
    for arm, theta in ARMS:
        results[arm] = []
        for mesh, dt in enumerate(MESHS):
            identifier = model + "__" + dt
            with evidence.stage(label + "-" + arm + "-" + dt,
                    {"theta": theta, "context": identifier, "frames": [40, 104], "complete_carry": True}) as (record, capture, path):
                trial = new_trial(cut, identifier, theta, event, path, root, pins, capture, costs)
                compare_slow(trial, old_values[mesh], old_feature[mesh], capture)
                if not bits_equal(trial["read"]["memory"], old_memory[mesh]):
                    raise ArithmeticError("actual same-mesh memory outputs changed")
                if arm == "sham" and backend != "hcsn":
                    if not bits_equal(trial["read"]["full_feature"], old_feature[mesh]):
                        raise ArithmeticError("ordinary old/new zero-update sham is not bit identical")
                    for name, value in old_values[mesh].items():
                        if name.startswith("fast.") and not bits_equal(trial["final"]["current." + name], value):
                            raise ArithmeticError("ordinary complete sham fast state differs")
                        if name.startswith("eligibility.") and not bits_equal(trial["final"]["current." + name][:2], value):
                            raise ArithmeticError("ordinary original R eligibility sham differs")
                record["old_new_feature_linf"] = float(abs(trial["read"]["full_feature"] - old_feature[mesh]).max())
                record["memory_and_full_slow_exact"] = True
                if seed == 930823 and arm == "sham":
                    center = trial["fd"]
                    center["fast.__feature"] = trial["read"]["full_feature"][3].copy()
                    center["eligibility.__feature"] = trial["read"]["full_feature_eligibility"][3].copy()
                    fd_centers[identifier] = center
                results[arm].append(trial)
    features = {arm: np.asarray([trial["read"]["full_feature"] for trial in trials]) for arm, trials in results.items()}
    with evidence.stage(label + "-sham-head", {"fixed_old_units": True, "new_fit": True}) as (record, capture, path):
        head, head_record = prepare_head(features["sham"], target, scale, output, None, capture, costs["head"])
        record["head"] = head_record
        carrier = head_carrier(path, head, q, head_record, capture, costs)
    with evidence.stage(label + "-joint-gate", {"candidates": ["slower", "faster"], "zero_positive_tolerance": True}) as (record, capture, path):
        metrics = {}
        for arm, feature, current_head in (("old", old_feature, old_head), *((a, features[a], head) for a, _ in ARMS)):
            returned = {}
            metrics[arm] = evaluate(feature, target, current_head, q, returned, costs["head"])
            capture.update({arm + "__" + name: value for name, value in returned.items()})
        gates = {arm: accept(metrics[arm], metrics["old"], metrics["sham"]) for arm in ("slower", "faster")}
        eligible = [arm for arm in ("slower", "faster") if gates[arm]["passed"]]
        chosen = min(eligible, key=lambda arm: (metrics[arm]["J"], 0 if arm == "slower" else 1)) if eligible else None
        row = {"seed": seed, "model": model, "metrics": metrics, "gates": gates,
            "selected": chosen, "status": "TRAIN_ONLY_CANDIDATE" if chosen else "HOLD", "adoption": False,
            "retention": "NOT_ASSESSED", "future": "NOT_ASSESSED"}
        record.update(row)
        for arm, trials in results.items():
            for mesh, trial in enumerate(trials):
                warm = {name: value[-1] for name, value in trial["read"].items()}
                costs["head"]["predict_matmuls"] += 1
                warm["complete_head_prediction"] = (warm["full_feature"] / head["scale"]) @ head["weights"] * head["units"]
                capture.update({f"warm__{arm}__{mesh}__{name}": value for name, value in warm.items()})
                cold_items.append({"point": label, "arm": arm, "seed": seed, "context": model + "__" + MESHS[mesh],
                    "state_path": trial["capsule"], "state_receipt": trial["receipt"], "head": carrier,
                    "expected_complete_arrays": records(trial["final"], costs["state"]),
                    "expected_read": records(warm, costs["state"]), "expected_state": trial["metadata"],
                    "from_tick": 103 * (mesh + 1), "to_tick": 104 * (mesh + 1)})
    return row
