"""Bind preprocessing, weights, fold structure, paid policies and validation choices."""

import argparse
import hashlib
import json
import os
import platform
from pathlib import Path

import av
import backward
import counterfactual
import learn
import numpy as np
import scipy
import score
import torch
from calibrate import Model
from joint import T
from portfolio import ARMS, SEEDS, Set, columns, endpoints

import fit
import segments
from evidence import cluster

CAP = 6
FILES = (
    "PROTOCOL_ZH.md",
    "source.py",
    "segments.py",
    "fit.py",
    "evidence.py",
    "freeze.py",
    "confirm.py",
    "../content/shared/backward.py",
    "../content/shared/portfolio.py",
    "../content/learn.py",
    "../content/score.py",
    "../content/counterfactual.py",
    "../content/calibrate.py",
    "../content/joint.py",
    "../content/panel.py",
    "../speech/media.py",
    "../qvi_torch.py",
)


def sources():
    base = Path(__file__).resolve().parent
    return {name: learn.sha(base / name) for name in FILES}


def environment():
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "av": av.__version__,
        "torch": str(torch.__version__),
        "threads": torch.get_num_threads(),
    }


def canonical(data):
    return (
        json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2)
        + "\n"
    )


def write(path, data):
    with path.open("x") as f:
        f.write(canonical(data))


def presentation(raw, root):
    return torch.as_tensor(score.features_from_fit(raw, root / "training.npz"), dtype=T)


@torch.no_grad()
def infer(raw, x, model):
    _, _, out = score.predictions(model, x)
    z = counterfactual.predictors(raw, out, x)
    q = score.forms(raw, {"x": x}, out)
    m = endpoints(q)
    return Set(z, m[:, [0]] - m, np.tile(raw["actor"], 2)), m, q


def weights(law):
    return {
        f"{i}_{field}": getattr(part, field)
        for i, part in enumerate((law.start, law.one[1], law.one[2], law.two))
        for field in ("center", "sd", "weights", "bias")
    }


def model_hash(law):
    h = hashlib.sha256()
    for name, v in weights(law).items():
        if v.dtype != np.float64 or not np.isfinite(v).all():
            raise ValueError("invalid controller weights")
        h.update(name.encode())
        h.update(str(v.shape).encode())
        h.update(v.astype("<f8").tobytes())
    return h.hexdigest()


def restore_law(root, key, digest):
    with np.load(root / (key + "-law.npz"), allow_pickle=False) as f:
        models = [
            Model(*(f[f"{i}_{name}"] for name in ("center", "sd", "weights", "bias")))
            for i in range(4)
        ]
    law = backward.Controller(models[0], {1: models[1], 2: models[2]}, models[3])
    if model_hash(law) != digest:
        raise ValueError("controller changed")
    return law


def verify(root, seal):
    if (
        seal["sources"] != sources()
        or seal["runtime"] != environment()
        or seal["training"] != learn.sha(root / "training.npz")
        or seal["budget"] != CAP
    ):
        raise ValueError("frozen inputs changed")
    for arm in ARMS:
        for seed in SEEDS:
            key = f"{arm}-{seed}"
            record, _ = fit.recover(root, arm, seed)
            if record != seal["fit"][key]:
                raise ValueError("content model changed")
            restore_law(root, key, seal["controller"][key])
        values = seal["validation"][arm]
        selected = min(columns(CAP), key=lambda j: values["static_ce"][str(j)] * -1)
        if selected != values["chosen"]:
            raise ValueError("validation choice changed")


def freeze(root):
    torch.set_num_threads(1)
    tech = {
        "sources": sources(),
        "runtime": environment(),
        "budget": CAP,
        "fit": {},
        "controller": {},
        "validation": {},
    }
    _, tech["training"] = fit.prepare(root)
    (raw, train_info), (val, valid_info) = [
        segments.load(root / "bins", stage) for stage in ("train", "validation")
    ]
    tech["integrity"] = {"train": train_info, "validation": valid_info}
    x, y = presentation(raw, root), presentation(val, root)
    legal = columns(CAP)
    for arm in ARMS:
        static = []
        for seed in SEEDS:
            key = f"{arm}-{seed}"
            record, model = fit.recover(root, arm, seed)
            data, _, _ = infer(raw, x, model)
            law = backward.learn(data, fold=(data.group - 1001) // 8)
            tech["fit"][key] = record
            digest = model_hash(law)
            tech["controller"][key] = digest
            path = root / (key + "-law.npz")
            if not path.exists():
                with path.open("xb") as f:
                    np.savez(f, **weights(law))
            check = restore_law(root, key, digest)
            valid, m, _ = infer(val, y, model)
            np.testing.assert_array_equal(
                check.execute(valid.x, CAP), law.execute(valid.x, CAP)
            )
            static.append(cluster(m[:, legal], valid.group))
        moments = np.stack(static).mean((0, 1))
        v = -np.log(moments) / 4
        best = int(legal[moments.argmin()])
        tech["validation"][arm] = {
            "static_ce": {str(j): float(val) for j, val in zip(legal, v, strict=True)},
            "chosen": best,
        }
        print("validated", arm, best, float(v.max()), flush=True)
    verify(root, tech)
    return tech


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    os.umask(0o077)
    write(a.output, freeze(a.root))
