"""Artifact identities, frozen selection persistence, and descriptive summaries."""

import hashlib
import json
from pathlib import Path

import numpy as np

import canonical_generator as canonical

SEEDS = (1103, 2207, 3301)
STRATEGIES = tuple("static_" + (route or "STOP") for route in canonical.ROUTES) + (
    "risk_dynamic", "risk_deployed", "original_RN_dynamic", "original_RN_deployed")
ACTUAL_STRATEGIES = ("risk_dynamic", "risk_deployed", "original_RN_deployed", "eta_static")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def jsonable(value):
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    return value


def write_json(path, value):
    Path(path).write_text(json.dumps(jsonable(value), indent=2, sort_keys=True, allow_nan=False) + "\n")


def load_npz(path):
    with np.load(path, allow_pickle=False) as content:
        return {name: content[name] for name in content.files}


def verify_inputs(root, protocol):
    receipt = json.loads((root / "RESTORE_RECEIPT.json").read_text())
    if receipt["archive_sha256"] != protocol["source_archive_sha256"]:
        raise ValueError("Archive identity changed")
    for name, expected in receipt["members"].items():
        path = root / name
        if path.stat().st_size != expected["bytes"] or sha256(path) != expected["sha256"]:
            raise ValueError("Restored member identity changed: " + name)
    return receipt


def load_split(root, split):
    directory = root / "old_bundle/data"
    visible = load_npz(directory / (split + "_inputs.npz"))
    targets = load_npz(directory / (split + "_targets.npz"))
    if not np.array_equal(visible["id"], targets["id"]):
        raise ValueError("Input/target ID mismatch")
    return {**visible, **targets}


def load_confirmation(root):
    data = load_npz(root / "confirmation_inputs.npz")
    return {"x": data["x"], "target": data["clean_target"], "label": data["label"],
            "id": data["official_tra_row_id"]}


def prepare_policy(policy):
    result = dict(policy)
    for name in ("root", "after_t", "after_i"):
        result[name] = dict(policy[name])
        for coefficient in ("weight", "bias"):
            result[name][coefficient] = np.asarray(policy[name][coefficient], np.float64)
    return result


def specifications(selection):
    risk = selection["policy"]
    old = selection["original_RN_policy"]
    fixed = selection["eta_static_route"]
    dynamic = selection["risk_deployed_dynamic"]
    old_dynamic = selection["original_RN_deployed_dynamic"]
    old_route = selection["original_RN_static_route"]
    evaluated = [(name, {"route": route}) for name, route in zip(STRATEGIES[:5], canonical.ROUTES)]
    evaluated += [("risk_dynamic", {"policy": risk}),
                  ("risk_deployed", {"policy": risk} if dynamic else {"route": fixed}),
                  ("original_RN_dynamic", {"policy": old}),
                  ("original_RN_deployed", {"policy": old} if old_dynamic else {"route": old_route})]
    actual = [(name, kwargs) for name, kwargs in evaluated if name in ACTUAL_STRATEGIES]
    actual.append(("eta_static", {"route": fixed}))
    if [name for name, _ in actual] != list(ACTUAL_STRATEGIES):
        raise AssertionError("Actual strategy order changed")
    return evaluated, actual


def summary_metrics(metrics):
    return {"global_ce": float(canonical.global_ce(metrics["moment"])),
            "mean_conditional_ce": float(metrics["conditional_ce"].mean()),
            "mean_net_utility": float(metrics["utility"].mean()),
            "mean_quality": float(metrics["quality"].mean()),
            "mean_macs": float(metrics["macs"].mean()),
            "route_mass": dict(zip(canonical.ROUTES, metrics["route_mass"].mean(0).tolist()))}


def bootstrap_contrasts(moments, selections, code):
    indices = {name: STRATEGIES.index(name) for name in STRATEGIES}
    n = moments.shape[-1]
    static = [canonical.ROUTES.index(selections[str(seed)]["eta_static_route"]) for seed in SEEDS]
    pairs = [(indices["risk_deployed"], static),
             (indices["risk_dynamic"], [indices["original_RN_dynamic"]] * 3),
             (indices["risk_deployed"], [indices["original_RN_deployed"]] * 3)]
    names = ("risk_deployed_minus_eta_static", "risk_dynamic_minus_original_RN_dynamic",
             "risk_deployed_minus_original_RN_deployed")
    rng = np.random.default_rng(np.random.SeedSequence([2026122604, code]))
    values = np.empty((1000, len(pairs)))
    for draw in range(1000):
        rows = rng.integers(0, n, size=n)
        ce = canonical.global_ce(moments[:, :, rows])
        for column, (left, right) in enumerate(pairs):
            values[draw, column] = np.mean(ce[:, left] - ce[np.arange(3), right])
    ce = canonical.global_ce(moments)
    result = {}
    for column, (name, (left, right)) in enumerate(zip(names, pairs)):
        per_seed = ce[:, left] - ce[np.arange(3), right]
        result[name] = {"per_fixed_seed": per_seed.tolist(), "mean_fixed_seed_contrast": float(per_seed.mean()),
                        "paired_row_bootstrap_percentile95": np.quantile(values[:, column], [0.025, 0.975]).tolist()}
    return result, values
