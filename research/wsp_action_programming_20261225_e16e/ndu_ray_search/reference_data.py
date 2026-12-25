from collections import Counter
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys

import numpy as np


def load_module(path, name):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def pinned(path, identity=None):
    content = path.read_bytes()
    if identity is not None:
        assert len(content) == identity["bytes"] and hashlib.sha256(content).hexdigest() == identity["sha256"]
    return content


def load_reference(reference, protocol):
    descriptor = {}
    if reference.is_file():
        descriptor = json.loads(reference.read_bytes())
        origin = reference.parent
        reference = origin / descriptor["reference"]
        descriptor = {key: origin / value for key, value in descriptor.items() if key != "reference"}
    scientific_raw = pinned(reference / "PROTOCOL.json")
    assert hashlib.sha256(scientific_raw).hexdigest() == protocol["scientific_protocol_sha256"]
    scientific = json.loads(scientific_raw)
    evaluation_raw = pinned(reference / "EVALUATION_PROTOCOL.json")
    assert hashlib.sha256(evaluation_raw).hexdigest() == protocol["prior_evaluation_protocol_sha256"]
    evaluation = json.loads(evaluation_raw)
    pinned(reference.parent / "io_tools.py", scientific["shared_files"]["io_tools.py"])
    for filename in ("risk_graph.py", "prepare_teacher.py", "risk_summary.py", "policy.py"):
        pinned(reference / filename, scientific["source_files"][filename])
    core_path = descriptor.get("original_value_core", Path(scientific["original_value_core"]["file"]))
    pinned(core_path, scientific["original_value_core"])
    sys.path[:0] = [str(reference), str(reference.parent)]
    storage = load_module(reference.parent / "io_tools.py", "ray_storage")
    risk = load_module(reference / "risk_graph.py", "ray_risk")
    teacher = load_module(reference / "prepare_teacher.py", "ray_teacher")
    summary = load_module(reference / "risk_summary.py", "ray_summary")
    policy = load_module(reference / "policy.py", "ray_policy")
    original = load_module(core_path, "ray_original")
    dataset_root = descriptor.get("dataset_root", Path(scientific["dataset_root"]))
    prepared_root = descriptor.get("preparation_output", Path(scientific["preparation_output"]))
    dataset = storage.load(dataset_root / "DATASET.json", scientific["dataset"])
    preparation = storage.load(reference / "PREPARATION_RESULT.json", evaluation["preparation"])
    assert len(dataset["cases"]) == len(preparation["cases"]) == 177
    arrays = {}
    for name, shape, dtype in (("out", (-1, 4), "<f8"), ("actions", (-1,), "u1")):
        entry = dataset["global_arrays"][name]
        arrays[name] = np.frombuffer(pinned(dataset_root / entry["file"], entry), dtype=dtype).reshape(shape)
    return {"scientific": scientific, "dataset": dataset, "preparation": preparation, "arrays": arrays,
            "dataset_root": dataset_root, "prepared_root": prepared_root, "storage": storage, "risk": risk,
            "teacher": teacher, "summary": summary, "policy": policy, "original": original,
            "eta": Fraction(scientific["risk"]["eta"]), "counts": Counter(), "reference": reference}


def load_cases(reference):
    storage, risk, teacher, original = (reference[key] for key in ("storage", "risk", "teacher", "original"))
    cases = []
    for case, prepared in zip(reference["dataset"]["cases"], reference["preparation"]["cases"], strict=True):
        world = storage.load(reference["dataset_root"] / case["world"]["file"], case["world"])
        saved = storage.load(reference["prepared_root"] / prepared["case"]["file"], prepared["case"])
        assert case["name"] == prepared["name"] == saved["name"]
        assert case["world"] == saved["world"] and case["features"] == saved["features"]
        keys = [(position, Fraction(fee)) for position, fee in saved["keys"]]
        assert keys[0] == (0, Fraction()) and keys == sorted(keys) and len(keys) == len(set(keys))
        hidden = np.load(io.BytesIO(pinned(reference["dataset_root"] / case["features"]["file"], case["features"])), allow_pickle=False)
        physical, features = teacher.feature_rows(np, hidden, world, keys, reference["eta"])
        posterior_physical = [Fraction(value) for value in world["raw_laws"]["learned"]["posterior"]]
        law = original.parse_law(world["raw_laws"]["learned"], world["states"], world["masks"])
        augmented = {"keys": keys, "index": {key: number for number, key in enumerate(keys)}}
        edges = risk.rebind(law, keys, augmented["index"])
        parent = reference["arrays"]["out"][case["start"] + physical, :3]
        masks = [world["masks"][position] for position in physical]
        posterior = [posterior_physical[position] for position in physical]
        belief = np.array([float(2 * value - 1) for value in posterior])
        scores = np.column_stack((np.zeros(len(keys)), parent, -belief - features[:, 51], belief - features[:, 51]))
        zero_actions = np.argmax(np.where(masks, scores, -np.inf), axis=1).astype("u1").tobytes()
        e6_actions = reference["arrays"]["actions"][case["start"] + physical].tobytes()
        cases.append({"name": case["name"], "features": features, "physical": physical, "parent": parent,
                      "world": world, "keys": keys, "masks": masks, "fees": [key[1] for key in keys],
                      "posterior": posterior, "edges": edges, "scores": scores, "zero_actions": zero_actions,
                      "e6_actions": e6_actions, "law": law, "augmented": augmented,
                      "posterior_physical": posterior_physical})
    assert sum(len(case["keys"]) for case in cases) == 80425
    return cases
