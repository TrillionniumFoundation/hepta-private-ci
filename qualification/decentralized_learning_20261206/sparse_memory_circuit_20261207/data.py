"""Original task law with hidden randomized placement and independent distractors."""
import hashlib
import json
from pathlib import Path
import numpy as np
import original_policy

Q = 1 << 24
TEMPLATES = (65201, 65203, 65209, 65311, 65317, 65323)
SUFFIXES = (201, 203, 209, 311, 317, 323)
LAWS = ("wide", "late")
SIZES = {"qualify": 32, "train": 1024, "valid": 256, "fresh": 1024}
BASE = {("train", "wide"): 917000, ("train", "late"): 927000,
        ("valid", "wide"): 937000, ("valid", "late"): 947000,
        ("fresh", "wide"): 957000, ("fresh", "late"): 967000,
        ("qualify", "wide"): 977000, ("qualify", "late"): 987000}
ORIGINAL_SHA = "bd9fe3668265f785c41d73bf9196511b669415e619e599f5479c655a500ae78e"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def save_npz(path, **values):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **values)


def load_npz(path):
    with np.load(path, allow_pickle=False) as record:
        return {key: record[key] for key in record.files}


def quantize(value):
    if value.dtype != np.float32 or not np.isfinite(value).all():
        raise ValueError("finite FP32 source required")
    scaled = value.astype(np.float64) * Q
    exact = np.copysign(np.floor(abs(scaled) + .5), scaled)
    if np.any(abs(exact) > (1 << 31) - 1):
        raise ValueError("Q24 overflow")
    return exact.astype(np.int32)


def generate(output, template, phase, law):
    if digest(Path(original_policy.__file__)) != ORIGINAL_SHA:
        raise ValueError("original task sampler changed")
    slot = TEMPLATES.index(template)
    suffix = SUFFIXES[slot]
    seed = BASE[(phase, law)] + suffix
    n = SIZES[phase]
    task = original_policy.sample(seed, n, law)
    roles = np.random.default_rng(902000 + suffix).permutation(7)
    observed = np.zeros((n, 40, 7, 2), dtype=np.float32)
    observed[:, :, roles[0]] = task["x"][:, :, :2]
    observed[:, :, roles[1]] = task["x"][:, :, 2:4]
    for position, source in enumerate(roles[2:]):
        other_seed = 2000000 + 17 * seed + 1000 * (position + 1)
        other = original_policy.sample(other_seed, n, law)
        begin = 2 * (position % 2)
        observed[:, :, source] = other["x"][:, :, begin:begin + 2]
    prefix = "{}_{}_{}".format(template, law, phase)
    source_path = output / (prefix + "_source.npz")
    label_path = output / (prefix + "_labels.npz")
    save_npz(source_path, source_q24=quantize(observed),
             local_query=task["query"].astype(np.int8))
    save_npz(label_path, target=task["y"])
    owner_path = output / (prefix + "_owner_metadata.json")
    write_json(owner_path, {"hidden_roles": [int(x) for x in roles], "seed": seed})
    return {"prefix": prefix, "source": source_path.name, "labels": label_path.name,
            "source_sha256": digest(source_path), "labels_sha256": digest(label_path),
            "owner_metadata": owner_path.name,
            "episodes": n, "law": law, "template": template, "phase": phase}


def source_only(path):
    value = load_npz(path)
    if set(value) != {"source_q24", "local_query"}:
        raise ValueError("undeclared source field")
    observed, query = value["source_q24"], value["local_query"]
    if observed.dtype != np.int32 or observed.ndim != 4 or observed.shape[1:] != (40, 7, 2):
        raise ValueError("source shape or dtype")
    if query.dtype != np.int8 or query.shape != (len(observed),) or not np.isin(query, [-1, 1]).all():
        raise ValueError("local query schema")
    if not np.isin(observed[:, :, :, 1], [0, Q]).all():
        raise ValueError("availability marker schema")
    if np.any(abs(observed[:, :, :, 0].astype(np.int64)) > 3 * Q // 2):
        raise ValueError("source amplitude bound")
    inactive = observed[:, :, :, 1] == 0
    if np.any(observed[:, :, :, 0][inactive] != 0):
        raise ValueError("inactive source value")
    return observed, query
