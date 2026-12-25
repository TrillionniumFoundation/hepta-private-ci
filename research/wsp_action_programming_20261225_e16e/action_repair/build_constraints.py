import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import time

import numpy as np


def import_file(path, name):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def pair_constraint(features, scores, desired, competitor):
    coefficient = np.zeros((3, len(features)), dtype=np.float64)
    if desired in (1, 2, 3):
        coefficient[desired - 1] += features
    if competitor in (1, 2, 3):
        coefficient[competitor - 1] -= features
    return coefficient.ravel(), float(scores[competitor] - scores[desired])


def exact_radius_witness(features, scores, desired, competitor, radius):
    coefficient, _ = pair_constraint(features, scores, desired, competitor)
    gap = Fraction(float(scores[competitor])) - Fraction(float(scores[desired]))
    squared_norm = sum((Fraction(float(value)) ** 2 for value in coefficient), Fraction())
    excluded = gap > 0 and gap * gap > radius * radius * squared_norm
    return {"excluded": excluded, "gap": str(gap), "coefficient_squared_norm": str(squared_norm),
            "radius_squared": str(radius * radius), "desired": desired, "competitor": competitor,
            "minimum_norm_lower_bound": 0.0 if gap <= 0 else None if not squared_norm else float(gap * gap / squared_norm) ** 0.5,
            "scope": "real affine residual scores; original F64 forward must be checked separately"}


def formal_support(edges, actions):
    reachable = {0}
    for position, selected in enumerate(actions):
        if position in reachable and selected in (1, 2, 3):
            reachable.update(child for _, child, _ in edges[position][selected])
    return reachable


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    started = time.process_time()
    options.output.mkdir(parents=True, exist_ok=False)
    reference = options.reference
    sys.path[:0] = [str(reference), str(reference.parent)]
    protocol_raw = (reference / "PROTOCOL.json").read_bytes()
    assert hashlib.sha256(protocol_raw).hexdigest() == "d4614bd44dfef980d168f26dac99e2c5ce0b63cf0618ff9917ff99ce12e20cbe"
    protocol = json.loads(protocol_raw)
    assert hashlib.sha256((reference.parent / "io_tools.py").read_bytes()).hexdigest() == protocol["shared_files"]["io_tools.py"]["sha256"]
    storage = import_file(reference.parent / "io_tools.py", "action_storage")
    for filename in ("risk_graph.py", "prepare_teacher.py"):
        storage.read(reference / filename, protocol["source_files"][filename])
    storage.read(Path(protocol["original_value_core"]["file"]), protocol["original_value_core"])
    risk = import_file(reference / "risk_graph.py", "action_risk")
    teacher = import_file(reference / "prepare_teacher.py", "action_teacher")
    original = import_file(Path(protocol["original_value_core"]["file"]), "action_value_core")
    storage.read(Path(protocol["original_value_core"]["file"]), protocol["original_value_core"])
    prior_evaluation_raw = storage.read(reference / "EVALUATION_PROTOCOL.json")
    assert hashlib.sha256(prior_evaluation_raw).hexdigest() == "816261dec454f0d3075a65a6de8f7b76c685d13515d300745ec61356c85796bc"
    preparation = storage.load(reference / "PREPARATION_RESULT.json", json.loads(prior_evaluation_raw)["preparation"])
    dataset_root = Path(protocol["dataset_root"])
    preparation_root = Path(protocol["preparation_output"])
    dataset = storage.load(dataset_root / "DATASET.json", protocol["dataset"])
    output_entry = dataset["global_arrays"]["out"]
    parent_output = np.frombuffer(storage.read(dataset_root / output_entry["file"], output_entry), dtype="<f8").reshape(-1, 4)
    radius = Fraction(protocol["fit"]["radius"])
    threshold = Fraction(protocol["risk"]["eta"])
    matrices = {scope: [] for scope in ("root", "teacher_support")}
    right_sides = {scope: [] for scope in matrices}
    world_indices = {scope: [] for scope in matrices}
    counts = Counter()
    witnesses, fixed_conflicts, alias_conflicts = [], [], []
    identities = {}
    input_pins = []
    for world_number, (case, prepared) in enumerate(zip(dataset["cases"], preparation["cases"], strict=True)):
        world = storage.load(dataset_root / case["world"]["file"], case["world"])
        saved = storage.load(preparation_root / prepared["case"]["file"], prepared["case"])
        assert case["name"] == prepared["name"] == saved["name"]
        assert case["world"] == saved["world"] and case["features"] == saved["features"]
        hidden = np.load(io.BytesIO(storage.read(dataset_root / case["features"]["file"], case["features"])), allow_pickle=False)
        keys = [(position, Fraction(fee)) for position, fee in saved["keys"]]
        physical, features = teacher.feature_rows(np, hidden, world, keys, threshold)
        law = original.parse_law(world["raw_laws"]["learned"], world["states"], world["masks"])
        edges = risk.rebind(law, keys, {key: index for index, key in enumerate(keys)})
        actions = bytes.fromhex(saved["teacher_actions_hex"])
        reachable = formal_support(edges, actions)
        posterior = [Fraction(value) for value in world["raw_laws"]["learned"]["posterior"]]
        worst = {scope: None for scope in ("all_states", "teacher_support", "root")}
        for row_index, position in enumerate(physical):
            counts["all_states"] += 1
            memberships = ["all_states"]
            if row_index in reachable:
                counts["teacher_support_states"] += 1
                memberships.append("teacher_support")
            if row_index == 0:
                memberships.append("root")
            desired = actions[row_index]
            parent_q = parent_output[case["start"] + position, :3]
            belief = float(2 * posterior[position] - 1)
            shift = float(features[row_index, 51])
            scores = np.array([0.0, *parent_q, -belief - shift, belief - shift])
            mask = world["masks"][position]
            signature = (features[row_index].tobytes(), scores.tobytes(), bytes(mask))
            prior = identities.setdefault(signature, (desired, case["name"], row_index))
            if prior[0] != desired:
                counts["indistinguishable_conflicting_actions"] += 1
                if len(alias_conflicts) < 16:
                    alias_conflicts.append({"prior": prior, "current": [desired, case["name"], row_index]})
            for competitor, legal in enumerate(mask):
                if not legal or competitor == desired:
                    continue
                coefficient, gap = pair_constraint(features[row_index], scores, desired, competitor)
                adjustable = bool(np.any(coefficient))
                if not adjustable:
                    if gap > 0 or (gap == 0 and competitor < desired):
                        counts["fixed_decoder_conflicts"] += 1
                        if len(fixed_conflicts) < 16:
                            fixed_conflicts.append({"world": case["name"], "row": row_index,
                                                   "desired": desired, "competitor": competitor, "gap": gap})
                    continue
                norm = float(np.linalg.norm(coefficient))
                necessary = max(0.0, gap) / norm
                for scope in memberships:
                    counts[scope + "_constraints"] += 1
                    if necessary > float(radius):
                        counts[scope + "_float_screen_excluded"] += 1
                    if worst[scope] is None or necessary > worst[scope][0]:
                        worst[scope] = (necessary, row_index, desired, competitor, scores.copy())
                    if scope in matrices:
                        matrices[scope].append(coefficient)
                        right_sides[scope].append(gap + 2.0 ** -20)
                        world_indices[scope].append(world_number)
        for scope, strongest in worst.items():
            if strongest is None:
                continue
            _, row_index, desired, competitor, scores = strongest
            witness = exact_radius_witness(features[row_index], scores, desired, competitor, radius)
            if witness["excluded"]:
                witnesses.append(dict(witness, world=case["name"], row=row_index, constraint_scope=scope))
        input_pins.append({"world": case["world"], "features": case["features"], "prepared": prepared["case"]})
    arrays = {}
    for scope in matrices:
        arrays[scope + "_matrix"] = np.asarray(matrices[scope], dtype="<f8")
        arrays[scope + "_rhs"] = np.asarray(right_sides[scope], dtype="<f8")
        labels = np.asarray(world_indices[scope])
        frequencies = np.bincount(labels, minlength=177)
        arrays[scope + "_weights"] = 1.0 / (177 * frequencies[labels])
    np.savez_compressed(options.output / "CONSTRAINTS.private.npz", **arrays)
    payload = (options.output / "CONSTRAINTS.private.npz").read_bytes()
    summary = {"schema": "hepta.wsp.action-realizability.e16e.v1", "counts": dict(counts),
               "radius": str(radius), "fit_margin": "1/1048576", "exact_radius_witnesses": witnesses,
               "fixed_conflicts": fixed_conflicts, "alias_conflicts": alias_conflicts,
               "matrix_shapes": {key: list(value.shape) for key, value in arrays.items()},
               "source_protocol": storage.pin(storage.read(reference / "PROTOCOL.json")),
               "input_manifest_sha256": hashlib.sha256(storage.encoded(input_pins)).hexdigest(),
               "constraints": storage.pin(payload), "CPU_seconds": time.process_time() - started,
               "new_worlds": 0, "model_backward_calls": 0, "full_actor_calls": 0,
               "production_adoption": False, "scientific_scope": "previously exposed development177 only"}
    (options.output / "AUDIT.json").write_bytes(storage.encoded(summary))
    print(json.dumps({key: summary[key] for key in ("counts", "matrix_shapes", "constraints", "CPU_seconds")}, indent=2))


if __name__ == "__main__":
    main()
