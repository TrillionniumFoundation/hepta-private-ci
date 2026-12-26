"""Publish aggregate training moments, sufficient for the finite-menu proof."""

import argparse
import base64
import hashlib
import json
import math
import zlib
from pathlib import Path

import numpy as np
from policy_tree import FROM, MENU

from reservation import MODES, PRICES

HERE = Path(__file__).resolve().parent
MASS = HERE / "conditions_v1.json"
FAMILIES = ("HE", "HS", "FE")
SEEDS = (17, 71, 131)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compress(a):
    raw = a.astype("<f8").tobytes()
    return {
        "aggregate": base64.b64encode(zlib.compress(raw, 9)).decode(),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def decompress(record):
    data = zlib.decompress(base64.b64decode(record["aggregate"], validate=True))
    if hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("corrupt conditional table")
    return np.frombuffer(data, dtype="<f8").reshape(len(MODES), 4, 4, len(MENU))


def tables():
    data = json.loads(MASS.read_text())
    if data["script"] != digest(Path(__file__)) or data["training"] != digest(
        HERE / "training_v1.json"
    ):
        raise ValueError("wrong empirical law")
    for key in data["books"]:
        file = HERE / ("moments_" + key + "_v1.json")
        if data["books"][key] != digest(file):
            raise ValueError("moment digest")
        data["books"][key] = decompress(json.loads(file.read_text()))
    return data


def rewards(q):
    if q.ndim != 3 or q.shape[1:] != (5, 4) or not np.all((q >= 0) & (q <= 1)):
        raise ValueError("incomplete histories")
    values = q[:, FROM, np.arange(4)]
    return values, values.sum(2) / 8 + values.min(2) / 2


def generate(repo, root, folder):
    import recursive_value as rv
    from blend_rule import sample_weights
    from train_coverage import frozen_context

    import material_dynamic as md

    lock = json.loads(md.TRAIN.read_text())
    if lock["versions"] != md.version():
        raise ValueError("changed ingredients")
    _, _, _, _, meta, law = frozen_context(repo, root)
    if (
        meta["panel_sha256"] != lock["meta"]["panel_sha256"]
        or hashlib.sha256(
            law.b.tobytes() + law.z.tobytes() + law.actor.tobytes()
        ).hexdigest()
        != lock["law"]
    ):
        raise ValueError("changed train panel")
    weight = sample_weights(law.actor)
    idx = 4 * law.b + law.z
    raw_mass = np.bincount(idx, weights=weight, minlength=16).reshape(4, 4)
    mass = (raw_mass + rv.TAU * raw_mass.mean(1, keepdims=True)) / (1 + rv.TAU)
    result = {}
    for seed in SEEDS:
        for fam in FAMILIES:
            block = []
            for mode in MODES:
                name = str(seed) + mode + fam
                q = md.saved(folder, "train", name, lock["models"][name])
                _, gross = rewards(q)
                moment = np.exp(-4 * gross)
                control = rv.estimate(law, -np.expm1(-4 * gross) / 4)
                sums = np.zeros((16, len(MENU)))
                np.add.at(sums, idx, weight[:, None] * moment)
                sums = sums.reshape(4, 4, -1)
                m = (
                    (sums + rv.TAU * sums.mean(1, keepdims=True))
                    / (1 + rv.TAU)
                    / mass[:, :, None]
                )
                np.testing.assert_allclose(m, 1 - 4 * control.q, atol=4e-15, rtol=0)
                np.testing.assert_array_equal(mass, control.mass)
                block.append(m)
            a = np.stack(block)
            record = compress(a)
            np.testing.assert_array_equal(a, decompress(record))
            if min(np.bincount(idx)) < 2:
                raise ValueError("singleton cell")
            key = str(seed) + fam
            fn = HERE / f"moments_{key}_v1.json"
            with fn.open("x") as f:
                print(json.dumps(record, sort_keys=True), file=f)
            result[key] = digest(fn)
    return {
        "script": digest(Path(__file__)),
        "training": digest(md.TRAIN),
        "mass": mass.tolist(),
        "books": result,
        "factors": {str(k): [math.exp(4 * i / k) for i in range(9)] for k in PRICES},
        "counts": np.bincount(idx).tolist(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repo", "root", "folder"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    report = generate(args.repo, args.root, args.folder)
    with MASS.open("x") as f:
        print(json.dumps(report, sort_keys=True, indent=2), file=f)
    print(len(tables()["books"]), report["counts"])
